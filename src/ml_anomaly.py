"""
Compare v1, v2 and v3 on days 18-27, before and after the new_foreign fix.

  days 0-6    build user history
  days 7-17   train the models
  days 18-27  compare the models

Days 18-27 were used to choose the original v3. These results show what the fix changed, but
they are NOT an independent test. For that, see evaluate_detectors.py and
docs/EVALUATION_PLAN.md.

  old    owners, hubs and routine accounts come from fixed periods up to day 17, and new
         computers with an unknown owner are counted as another user's
  fixed  everything uses only earlier days, and unknown owners are not counted in new_foreign

Both methods use the same simulated attacks. Seed 42 uses the original 115 attacks.

Run    : .venv/bin/python src/ml_anomaly.py
Needs  : data/processed/pair_days.parquet (see prepare_evaluation_data.py)
Output : results/anomaly_detection/
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score

from attack_simulation import AttackSimulator
from detection_features import HUB_USERS, References, add_history, daily_features, feature_list, real_rows
from paths import ANOMALY_DIR, PAIR_DAYS

OUT = ANOMALY_DIR
os.makedirs(OUT, exist_ok=True)

WARMUP_END, TRAIN_END, LAST_DAY = 7, 18, 27
ATTACK_SIZES = [3, 5, 10, 20]
PER_SIZE = 25
ROUTINE_ATTACKS = 15
SEEDS = [42, 1, 2, 3, 4]          # 42 = the original attacks
BUDGETS = [0.1, 0.5, 1.0]         # percentage of user-days that create alerts
ALERT_PCT = 0.1
CHOSEN = "v3 tuned"
VERSIONS = {"v1 global": "v1", "v2 personal": "v2", "v3 tuned": "v3"}
FEATURES = {name: feature_list(v, "B foreign") for name, v in VERSIONS.items()}
GATE = {"v3 tuned": 2}            # minimum number of new computers for priority
COLOURS = {"v1 global": "#00b894", "v2 personal": "#f47230", "v3 tuned": "#257de0"}
INK, INK2 = "#0b0b0b", "#52514e"
plt.rcParams.update({
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "axes.edgecolor": "#d9d8d3",
    "axes.labelcolor": INK2, "axes.titlecolor": INK, "axes.titlesize": 11, "axes.titleweight": "bold",
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "axes.axisbelow": True, "grid.color": "#ecebe7",
    "axes.spines.top": False, "axes.spines.right": False,
})

LABEL = {
    "computers": "computers used", "new_computers": "new computers",
    "new_single_touch": "new computers with 1-2 logins",
    "new_foreign": "new computers with another likely owner",
    "new_to_network": "computers first seen in the data that day",
    "new_unmanaged": "new computers with no earlier routine-account login",
}
EXPLAIN = {
    "log_events": "logins that day", "hours_active": "hours with activity",
    "night_share": "share of logins at hours 23 and 0-5", "hub_share": "share of logins to hubs",
    "computers_vs_own_avg": "computers used, compared with the user's average",
    "new_vs_own_avg": "new computers, compared with the user's average",
    **{f"dev_{c}": f"{v}, compared with the user's earlier days" for c, v in LABEL.items()},
}

L = []
def say(s=""):
    print(s); L.append(s)


def text_order(ids):
    """Return positions that sort IDs like text (1, 10, 100, 2).

    The original script used this order, so it is needed to create the same attacks and models.
    """
    return np.argsort(np.asarray(ids).astype(str), kind="stable")


def original_order(days):
    """Sort user-days in the same order as the original script."""
    days = days.sort_values(["u", "day"], kind="stable").reset_index(drop=True)
    return days.iloc[text_order(days["u"])].reset_index(drop=True)


class OldReferences(References):
    """The old method, kept only for comparison."""

    def __init__(self, pairs):
        super().__init__(pairs)
        ref = pairs[pairs["day"] < TRAIN_END]
        totals = ref.groupby(["c", "u"], as_index=False)["n"].sum()
        users = totals.groupby("c")["u"].nunique()
        # Use the original order and sorting method, so tied owners are the same
        totals = totals.iloc[text_order(totals["u"])]
        totals = totals.iloc[text_order(totals["c"])].reset_index(drop=True)
        top = totals.sort_values("n", ascending=False).drop_duplicates("c")
        owner = np.zeros(self.n_computers, np.int32)
        owner[top["c"]] = top["u"]
        hub = np.zeros(self.n_computers, bool)
        hub[users.index[users >= HUB_USERS]] = True
        daily = ref[ref["day"] >= WARMUP_END].groupby(["u", "day"]).size().groupby("u").median()
        self.old_routine = np.sort(daily.index[daily >= 20].to_numpy())
        self.old_users = users
        self.owner[:], self.hub[:] = owner, hub
        self.routine[:] = False
        self.routine[:, self.old_routine] = True
        for d in range(self.n_days):
            self.managed[d] = False
            self.managed[d, self.pair_c[(self.pair_first < d) & np.isin(self.pair_u, self.old_routine)]] = True


def make_features(rows, refs, method):
    f = daily_features(rows, refs)
    if method == "old":  # the old method counted unknown owners as other users
        f["new_foreign"] += f["new_unknown_owner"]
    return f


class Simulator(AttackSimulator):
    """Recalculate attacked days using the same method as the real days."""

    def __init__(self, pairs, days, refs, method):
        super().__init__(pairs, days, refs, TRAIN_END, LAST_DAY)
        self.method = method

    def attacked_days(self, added):
        attacked = added[["attack", "u", "day"]].drop_duplicates()
        both = pd.concat([attacked.merge(self.pairs, on=["u", "day"]), added], ignore_index=True)
        rows = both.groupby(["attack", "u", "day", "c"], as_index=False).agg(
            n=("n", "sum"), night=("night", "sum"), off=("off", "sum"),
            hours=("hours", lambda x: np.bitwise_or.reduce(x.to_numpy())))
        changed = make_features(rows.rename(columns={"attack": "key"}), self.refs, self.method)
        past = [self.base[(self.base["u"] == a.u) & (self.base["day"] < a.day)].assign(key=a.attack)
                for a in attacked.itertuples()]
        f = add_history(pd.concat([*past, changed], ignore_index=True)[changed.columns])
        return f.rename(columns={"key": "attack"}).merge(attacked, on=["attack", "u", "day"])


def plan_attacks(pairs, real, old_refs, seed):
    """Choose the attacks in the same way as the original script."""
    rng = np.random.default_rng(seed)
    state = (1, 2) if seed == 42 else (seed * 10 + 1, seed * 10 + 2)
    test = real[(real["day"] >= TRAIN_END) & (real["day"] % 7 < 5)]  # already in the original order
    victims = test[test["computers"] <= 19].drop_duplicates("u").sample(
        PER_SIZE * len(ATTACK_SIZES), random_state=state[0])
    routine = test[test["u"].isin(old_refs.old_routine) & ~test["u"].isin(victims["u"])].drop_duplicates("u")
    routine = routine.sample(min(ROUTINE_ATTACKS, len(routine)), random_state=state[1])
    candidates = old_refs.old_users.index[old_refs.old_users <= 9].to_numpy()
    candidates = candidates[text_order(candidates)]
    plan = [(v.u, v.day, ATTACK_SIZES[i // PER_SIZE], "ordinary") for i, v in enumerate(victims.itertuples())]
    plan += [(v.u, v.day, 10, "routine") for v in routine.itertuples()]
    used = {u: set(c) for u, c in pairs[pairs["u"].isin([p[0] for p in plan])].groupby("u")["c"]}
    rows, labels = [], []
    for i, (u, day, k, kind) in enumerate(plan):
        targets = [c for c in rng.choice(candidates, k * 3, replace=False) if c not in used[u]][:k]
        hour = int(rng.integers(9, 16))
        for c in targets:
            n = int(rng.integers(1, 3))
            for _ in range(n):
                rng.integers(0, 3600)  # the original script chose a second for each login
            rows.append({"attack": i, "u": u, "day": day, "c": c, "n": n, "night": 0, "off": 0, "hours": 1 << hour})
        labels.append({"attack": i, "size": k, "kind": kind})
    return pd.DataFrame(rows), pd.DataFrame(labels)


def score(model, rows, name):
    return (-model.score_samples(rows[FEATURES[name]].to_numpy())
            - 10 * (rows["new_computers"].to_numpy() < GATE.get(name, 0)))


def groups(a):
    out = {f"{k} hosts": a[(a["kind"] == "ordinary") & (a["size"] == k)] for k in ATTACK_SIZES}
    out["all ordinary"] = a[a["kind"] == "ordinary"]
    out["10 hosts on routine accounts"] = a[a["kind"] == "routine"]
    return out


def explain(row, train, feats):
    top = sorted(((train[c].to_numpy() < row[c]).mean(), c) for c in feats)[::-1][:3]
    return "; ".join(f"{EXPLAIN[c]} (top {max(100 * (1 - p), 0.01):.2g}%)" for p, c in top)


# ============================================================ train and compare
pairs = pd.read_parquet(PAIR_DAYS, filters=[("day", "<=", LAST_DAY)])
old_refs = OldReferences(pairs)
results, noise, comparison, scored = {}, [], [], {}
plans = None
for method, refs in (("old", old_refs), ("fixed", References(pairs))):
    base = make_features(real_rows(pairs), refs, method)
    real = original_order(add_history(base))
    if plans is None:
        plans = {seed: plan_attacks(pairs, real, old_refs, seed) for seed in SEEDS}
    train = real[real["day"].between(WARMUP_END, TRAIN_END - 1)]
    test = real[real["day"].between(TRAIN_END, LAST_DAY)]
    simulator = Simulator(pairs, base, refs, method)
    attacked = {seed: simulator.attacked_days(added).merge(labels, on="attack")
                for seed, (added, labels) in plans.items()}
    for name in VERSIONS:
        model = IsolationForest(n_estimators=300, max_samples=4096, random_state=0, n_jobs=-1).fit(
            train[FEATURES[name]].to_numpy())
        for seed, a in attacked.items():
            # Replace each victim's real day with its attacked day, then rank all the days
            keep = ~pd.MultiIndex.from_frame(test[["u", "day"]]).isin(pd.MultiIndex.from_frame(a[["u", "day"]]))
            real_scores = score(model, test[keep], name)
            attack_scores = score(model, a, name)
            everything = np.r_[real_scores, attack_scores]
            rank = pd.Series(everything).rank(pct=True, ascending=False).to_numpy()[len(real_scores):] * 100
            for group, x in groups(a.assign(rank=rank)).items():
                for b in BUDGETS:
                    recall = float((x["rank"] <= b).mean())
                    comparison.append({"method": method, "model": name, "seed": seed, "attack group": group,
                                       "alert limit (%)": b, "recall": recall, "attacks": len(x)})
                    if method == "fixed" and seed == 42:
                        results.setdefault(name, {}).setdefault(group, {})[b] = recall
            y = np.r_[np.zeros(len(real_scores)), np.ones(len(attack_scores))]
            comparison.append({"method": method, "model": name, "seed": seed, "attack group": "ROC-AUC",
                               "alert limit (%)": np.nan, "recall": roc_auc_score(y, everything), "attacks": len(a)})

        s = score(model, test, name)
        limit = np.quantile(s, 1 - ALERT_PCT / 100)
        al = test.assign(score=s)[s >= limit].copy()
        per_user = al.groupby("u").size()
        noise.append({"method": method, "model": name, "alerts": len(al), "distinct users": al["u"].nunique(),
                      "alerts from U4075": int(per_user.get(4075, 0)),
                      "max alerts from one user": int(per_user.max()),
                      "alerts from repeat users (≥3 days)": int(per_user[per_user >= 3].sum()),
                      "alerts from routine accounts": int(al["u"].isin(old_refs.old_routine).sum()),
                      "alerts with <2 new computers": int((al["new_computers"] < 2).sum())})
        ranked = real[real["day"] >= WARMUP_END]
        scored[method, name] = (al, train, ranked.assign(score=score(model, ranked, name)))

comparison, noise = pd.DataFrame(comparison), pd.DataFrame(noise)
comparison.round(4).to_csv(os.path.join(OUT, "ownership_fix_by_seed.csv"), index=False)
noise.to_csv(os.path.join(OUT, "ownership_fix_alerts.csv"), index=False)

# ============================================================ report
say("# v1-v3 comparison after the `new_foreign` fix\n")
say("**Days 18-27 were used to choose the original v3, so this is not an independent test.** For the final test on "
    "days 42-69, see `results/evaluation/`.\n")
say(f"- User-days: **{len(train):,}** for training (days {WARMUP_END}-{TRAIN_END - 1}) and **{len(test):,}** for "
    f"comparison (days {TRAIN_END}-{LAST_DAY})")
for name in VERSIONS:
    say(f"- **{name}** features ({len(FEATURES[name])}): " + ", ".join(f"`{c}`" for c in FEATURES[name]))
say("\nOwners, hubs and routine accounts for each day use only earlier days. `new_foreign` counts new non-hub computers "
    "with **another likely owner**. This is an estimate and does not include computers with an unknown owner.")

plan = plans[42][1]
say("\n## How the models were tested\n")
say(f"**{len(plan)} simulated lateral-movement attacks** were added: {PER_SIZE} each with {ATTACK_SIZES} new computers on "
    f"ordinary users, and {int((plan['kind'] == 'routine').sum())} with 10 new computers on routine accounts. Each "
    "computer has 1-2 logins, all within one hour. Here, \"routine\" means the original fixed group, so the attacks "
    "match the original test. Their administrator role is not confirmed.")

say("\n## Results: noise in the real alert list (top 0.1%, no simulated attacks)\n")
say(noise[noise["method"] == "fixed"].drop(columns="method").to_markdown(index=False))

say("\n## Results: detection of planted attacks\n")
rows = []
for g in results["v1 global"]:
    rows.append({"attack": g, **{f"{name.split()[0]} @top{b}%": f"{results[name][g][b]:.0%}"
                                 for name in VERSIONS for b in BUDGETS}})
say(pd.DataFrame(rows).to_markdown(index=False))
auc = comparison[(comparison["attack group"] == "ROC-AUC") & (comparison["seed"] == 42)
                 & (comparison["method"] == "fixed")].set_index("model")["recall"]
say("\nROC-AUC: " + ", ".join(f"{m} {v:.3f}" for m, v in auc.items()))

say("\n## Old and fixed methods on the same attacks\n")
say("These results use the original 115 attacks (seed 42).\n")
main = comparison[comparison["attack group"].isin(["3 hosts", "all ordinary", "10 hosts on routine accounts"])]
one = main[main["seed"] == 42].pivot_table(index=["model", "attack group", "alert limit (%)"], columns="method",
                                          values="recall")[["old", "fixed"]]
say(one.map("{:.0%}".format).reset_index().to_markdown(index=False))
say(f"\nThis table shows the average across {len(SEEDS)} attack seeds, including the original. The lowest and highest "
    "results are in brackets.\n")
agg = main.groupby(["model", "attack group", "alert limit (%)", "method"])["recall"].agg(["mean", "min", "max"])
text = agg.apply(lambda r: f"{r['mean']:.0%} ({r['min']:.0%}-{r['max']:.0%})", axis=1).unstack()[["old", "fixed"]]
say(text.reset_index().to_markdown(index=False))
say("\nReal alerts in the top 0.1%:\n")
say(noise.to_markdown(index=False))
key = lambda m: set(map(tuple, scored[m, CHOSEN][0][["u", "day"]].to_numpy()))
before, after = key("old"), key("fixed")
say(f"\nv3: {len(before & after)} of its {len(after)} alerts after the fix were also in its {len(before)} alerts from the "
    f"old method. {len(after - before)} are new, and {len(before - after)} are no longer alerts.")

# ============================================================ charts
fig, ax = plt.subplots(figsize=(9, 4.4))
gs = [g for g in results["v1 global"] if g != "all ordinary"]
x, w = np.arange(len(gs)), 0.27
for i, name in enumerate(VERSIONS):
    vals = [results[name][g][0.5] * 100 for g in gs]
    xs = x + (i - 1) * (w + .02)
    ax.bar(xs, vals, w, color=COLOURS[name], label=name)
    for xi, v in zip(xs, vals): ax.text(xi, v + 1.5, f"{v:.0f}%", ha="center", fontsize=8, color=INK2)
labels = [g.replace("hosts on routine accounts", "computers\n(routine accounts)").replace("hosts", "computers") for g in gs]
ax.set(xticks=x, xticklabels=labels, ylim=(0, 125), yticks=range(0, 101, 20),
       ylabel="% of simulated attacks caught", title="Simulated attacks caught in the top 0.5% (after the fix, days 18-27)")
ax.grid(axis="x", visible=False)
ax.legend(frameon=False, fontsize=8, loc="upper center", ncol=3)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "detection_by_model.png"), dpi=115); plt.close(fig)

fig, ax = plt.subplots(1, 3, figsize=(15, 4), sharex=True)
for a_, name in zip(ax, VERSIONS):
    top = scored["fixed", name][0].groupby("u").size().nlargest(8)[::-1]
    a_.barh([f"U{u}" for u in top.index], top.values, color=COLOURS[name], height=0.6)
    a_.set(title=f"{name}: users with the most alerts", xlabel="alert days (top 0.1%, days 18-27)")
    a_.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    a_.grid(axis="y", visible=False)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "alert_concentration.png"), dpi=115); plt.close(fig)
say("\n![Simulated attacks caught](detection_by_model.png)\n![Users with the most alerts](alert_concentration.png)")

# ============================================================ real alerts
al, train, ranked = scored["fixed", CHOSEN]
al = al.sort_values("score", ascending=False)
al["user"] = "U" + al["u"].astype(str)
al["why"] = [explain(r, train, FEATURES[CHOSEN]) for _, r in al.iterrows()]
say(f"\n## Real alerts: {CHOSEN} (days {TRAIN_END}-{LAST_DAY}, top {ALERT_PCT}%)\n")
say(f"**{len(al)} alerts** from {al['u'].nunique()} users. An alert is a reason to investigate, not proof of an attack.\n")
say(al.head(20)[["user", "day", "score", "events", "computers", "new_computers", "new_foreign", "new_unknown_owner",
                 "why"]].round(3).to_markdown(index=False))
al.drop(columns=["key", "routine"]).to_csv(os.path.join(OUT, "alerts_top0.1pct.csv"), index=False)

ranked = ranked.assign(rank_pct=ranked["score"].rank(pct=True, ascending=False) * 100)
say("\n**Investigated accounts (highest-scoring user-day, days 7-27).** Days 7-17 were used for training.\n")
rows = []
for u in (8060, 5204, 4258, 4075):
    r = ranked[ranked["u"] == u].sort_values("score", ascending=False).iloc[0]
    rows.append({"user": f"U{u}", "day": int(r["day"]), "rank (top %)": f"{r['rank_pct']:.3f}",
                 "new computers": int(r["new_computers"]), "why": explain(r, train, FEATURES[CHOSEN])})
say(pd.DataFrame(rows).to_markdown(index=False))
user_rank = ranked.groupby("u")["score"].max().sort_values(ascending=False).head(50)
pd.DataFrame({"user": [f"U{u}" for u in user_rank.index], "max_score": user_rank.round(3).to_numpy()}).to_csv(
    os.path.join(OUT, "top_users.csv"), index=False)

with open(os.path.join(OUT, "ml_report.md"), "w") as f:
    f.write("\n".join(L) + "\n")
print(f"\n[saved to {OUT}]")
