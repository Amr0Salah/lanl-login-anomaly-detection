"""
Unsupervised anomaly detection on the LANL auth dataset (user-day level).

Idea
----
Each row of the model is one (user, day). Features describe how much the user did that day,
how wide they spread, and how much NEW access they gained. An Isolation Forest learns
"normal" from a training window and scores later days.

  days 0-6   : warm-up only (builds each user's access history; everything is "new" on day 0)
  days 7-17  : training window
  days 18-27 : test window (scored)

Two model versions are compared:
  v1 "global"   : absolute features (how unusual is this day compared with ALL users)
  v2 "personal" : access features expressed as deviation from the user's OWN history,
                  so accounts whose job is to touch many machines every day (e.g. a nightly
                  admin script) stop flooding the alert list.

The dataset has no attack labels, so models are evaluated by INJECTING synthetic
lateral-movement attacks (a user suddenly touches k never-before-used hosts) into the test
window and measuring how many land in the alert list at a fixed budget.

Run    : .venv/bin/python src/ml_anomaly.py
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

from paths import ANOMALY_DIR, LANL_TXT

TXT = LANL_TXT
OUT = ANOMALY_DIR
os.makedirs(OUT, exist_ok=True)
RNG = np.random.default_rng(42)

WARMUP_END, TRAIN_END, LAST_DAY = 7, 18, 27
NIGHT = [23, 0, 1, 2, 3, 4, 5]
ATTACK_SIZES = [3, 5, 10, 20]
PER_SIZE = 25
ROUTINE_ATTACKS = 15            # extra attacks planted on high-fan-out (routine admin) accounts
ALERT_PCT = 0.1                 # strict real-alert budget (top 0.1% of user-days)

BLUE, GREY, ORANGE, INK, INK2 = "#2a78d6", "#a8a7a1", "#e5801c", "#0b0b0b", "#52514e"
plt.rcParams.update({
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "axes.edgecolor": "#d9d8d3",
    "axes.labelcolor": INK2, "axes.titlecolor": INK, "axes.titlesize": 11, "axes.titleweight": "bold",
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": "#ecebe7",
    "axes.spines.top": False, "axes.spines.right": False,
})

L = []
def say(s=""):
    print(s); L.append(s)


# ============================================================ load
raw = pd.read_csv(TXT, header=None, names=["time", "user", "computer"],
                  dtype={"time": "int32", "user": "category", "computer": "category"}, engine="pyarrow")
USERS = raw["user"].cat.categories
df = pd.DataFrame({"time": raw["time"].values,
                   "u": raw["user"].cat.codes.values.astype("int32"),
                   "c": raw["computer"].cat.codes.values.astype("int32")})
del raw
df = df[df["time"] < (LAST_DAY + 1) * 86400]           # drop the lone final second (day 28)

# Reference facts learned ONLY from the training window (no look-ahead)
ref = df[df["time"] < TRAIN_END * 86400]
ref_pairs = ref.groupby(["c", "u"]).size().rename("n").reset_index()
users_per_comp = ref_pairs.groupby("c")["u"].nunique()
HUBS = set(users_per_comp[users_per_comp >= 100].index)
OWNER = ref_pairs.sort_values("n", ascending=False).drop_duplicates("c").set_index("c")["u"]
# "routine" accounts: normally touch >= 20 computers a day in the training window (admin scripts, IT staff)
ref_ud = ref[ref["time"] >= WARMUP_END * 86400].assign(day=lambda x: x["time"] // 86400) \
    .groupby(["u", "day"])["c"].nunique()
ROUTINE = set(ref_ud.groupby("u").median().loc[lambda s: s >= 20].index)
del ref, ref_pairs, ref_ud

ACCESS = ["computers", "new_computers", "new_single_touch", "new_foreign", "new_to_network", "new_unmanaged"]
CONTEXT = ["log_events", "hours_active", "night_share", "hub_share"]
BASE5 = ACCESS[:5]
VARIANTS = {
    "v1 global": CONTEXT + [f"log_{c}" for c in BASE5] + ["computers_vs_own_avg", "new_vs_own_avg"],
    "v2 personal": CONTEXT + [f"dev_{c}" for c in BASE5] + ["computers_vs_own_avg", "new_vs_own_avg"],
    "v3 tuned": CONTEXT + [f"dev_{c}" for c in ACCESS] + ["computers_vs_own_avg", "new_vs_own_avg"],
}
# v3 only raises an alert when the user actually gained new access that day
GATED = {"v3 tuned": 2}         # minimum number of never-before-used computers
LABEL = {
    "computers": "computers touched", "new_computers": "computers never used before",
    "new_single_touch": "new computers touched only 1-2 times",
    "new_foreign": "new non-server computers that belong to someone else",
    "new_to_network": "computers brand-new to the whole network",
    "new_unmanaged": "new computers no IT/admin account had touched before",
}
EXPLAIN = {
    "log_events": "events that day", "hours_active": "distinct hours active",
    "night_share": "share of events at night", "hub_share": "share of events on servers",
    "computers_vs_own_avg": "computers vs the user's own daily average",
    "new_vs_own_avg": "new computers vs the user's own daily average",
    **{f"log_{c}": v for c, v in LABEL.items()},
    **{f"dev_{c}": f"{v}, vs the user's own history" for c, v in LABEL.items()},
}


def build_features(d):
    """d: columns time,u,c  ->  one row per (u, day) with model features."""
    d = d.assign(day=(d["time"] // 86400).astype("int16"), hour=((d["time"] // 3600) % 24).astype("int8"))
    g = d.groupby(["u", "day"])
    f = pd.DataFrame({"events": g.size()})
    f["hours_active"] = d[["u", "day", "hour"]].drop_duplicates().groupby(["u", "day"]).size()
    f["night_share"] = d[d["hour"].isin(NIGHT)].groupby(["u", "day"]).size().reindex(f.index, fill_value=0) / f["events"]
    f["hub_share"] = d[d["c"].isin(HUBS)].groupby(["u", "day"]).size().reindex(f.index, fill_value=0) / f["events"]

    pdays = d.groupby(["u", "c", "day"]).size().rename("n").reset_index()
    pdays["first_day"] = pdays.groupby(["u", "c"])["day"].transform("min")
    comp_first_day = (d.groupby("c")["time"].min() // 86400)
    f["computers"] = pdays.groupby(["u", "day"]).size()
    new = pdays[(pdays["day"] == pdays["first_day"]) & (pdays["day"] > 0)]
    cnt = lambda m: new[m].groupby(["u", "day"]).size().reindex(f.index, fill_value=0)
    f["new_computers"] = cnt(np.ones(len(new), bool))
    f["new_single_touch"] = cnt((new["n"] <= 2).values)
    owner = new["c"].map(OWNER)
    f["new_foreign"] = cnt((~new["c"].isin(HUBS) & (owner != new["u"])).values)
    f["new_to_network"] = cnt((new["c"].map(comp_first_day) == new["day"]).values)
    # hosts that no routine admin account had reached BEFORE today: IT work stays inside
    # machines IT already manages, an attacker using a stolen admin account usually does not
    rt_first_day = d[d["u"].isin(ROUTINE)].groupby("c")["time"].min() // 86400
    f["new_unmanaged"] = cnt((~(new["c"].map(rt_first_day) < new["day"])).values)

    f = f.sort_index()
    gu = f.groupby(level=0)
    n_prev = gu.cumcount()                                   # number of earlier active days
    for col in ACCESS:
        x = f[col].astype(float)
        s_prev = gu[col].cumsum() - x
        ss_prev = (x ** 2).groupby(level=0).cumsum() - x ** 2
        mean = s_prev / n_prev.replace(0, np.nan)
        var = (ss_prev - n_prev * mean ** 2) / (n_prev - 1).replace(0, np.nan).clip(lower=1)
        sd = np.sqrt(var.clip(lower=0)).fillna(0)
        # deviation from the user's own past days (in "std-devs", +1 to keep tiny-variance users sane)
        # signed log so a jump from 0->3 still counts, but 1000 isn't a million times louder
        dev = ((x - mean) / (sd + 1)).fillna(x)              # no history yet -> raw count
        f[f"dev_{col}"] = np.sign(dev) * np.log1p(dev.abs())
        f[f"log_{col}"] = np.log1p(x)
    for col, name in [("computers", "computers_vs_own_avg"), ("new_computers", "new_vs_own_avg")]:
        mean = (gu[col].cumsum() - f[col]) / n_prev.replace(0, np.nan)
        f[name] = f[col] / (mean.fillna(f[col]) + 1)
    f["log_events"] = np.log1p(f["events"])
    return f.reset_index()


def explain_row(row, train, feats):
    """Top-3 features where this row is most extreme vs the training distribution."""
    top = sorted(((train[c].values < row[c]).mean(), c) for c in feats)[::-1][:3]
    return "; ".join(f"{EXPLAIN[c]} (top {max(100*(1-p), 0.01):.2g}%)" for p, c in top)


# ============================================================ features (clean + injected)
say("# Anomaly Detection Model — Isolation Forest on user-days\n")
feat = build_features(df)
train = feat[(feat["day"] >= WARMUP_END) & (feat["day"] < TRAIN_END)]
test_clean = feat[feat["day"] >= TRAIN_END].copy()
say(f"- User-day rows: train (days {WARMUP_END}-{TRAIN_END-1}) **{len(train):,}**, "
    f"test (days {TRAIN_END}-{LAST_DAY}) **{len(test_clean):,}**")
for name, fs in VARIANTS.items():
    say(f"- **{name}** features ({len(fs)}): " + ", ".join(f"`{c}`" for c in fs))
say("\n`dev_*` = how far today is from the user's own previous days, in standard deviations "
    "(signed log scale). A script that touches 40 new hosts every day has dev ≈ 0; "
    "a user who normally touches 0-1 and suddenly touches 10 has a large dev.")

weekday_days = [dd for dd in range(TRAIN_END, LAST_DAY + 1) if dd % 7 not in (5, 6)]
tw = test_clean[test_clean["day"].isin(weekday_days)]
victims = tw[tw["computers"] <= 19].drop_duplicates("u").sample(PER_SIZE * len(ATTACK_SIZES), random_state=1)
# "routine" accounts: those that normally touch >=20 computers a day (admin scripts, IT staff)
routine_users = pd.Index(sorted(ROUTINE))
say(f"- Routine admin accounts (median ≥20 computers/day in training): **{len(routine_users)}**")
routine_victims = tw[tw["u"].isin(routine_users) & ~tw["u"].isin(victims["u"])].drop_duplicates("u")
routine_victims = routine_victims.sample(min(ROUTINE_ATTACKS, len(routine_victims)), random_state=2)

user_hist = df.groupby("u")["c"].unique()
candidate_hosts = np.array([c for c in users_per_comp.index if users_per_comp[c] <= 9])
inj_rows, labels = [], []
plan = [(v, ATTACK_SIZES[i // PER_SIZE], "ordinary") for i, (_, v) in enumerate(victims.iterrows())]
plan += [(v, 10, "routine admin") for _, v in routine_victims.iterrows()]
for v, k, kind in plan:
    owned = set(user_hist[v["u"]])
    targets = [c for c in RNG.choice(candidate_hosts, k * 3, replace=False) if c not in owned][:k]
    start = int(v["day"]) * 86400 + int(RNG.integers(9, 16)) * 3600
    for c in targets:
        for _ in range(int(RNG.integers(1, 3))):                    # 1-2 logons per host
            inj_rows.append((start + int(RNG.integers(0, 3600)), int(v["u"]), int(c)))
    labels.append((int(v["u"]), int(v["day"]), k, kind))
inj = pd.DataFrame(inj_rows, columns=["time", "u", "c"]).astype("int32")
feat_inj = build_features(pd.concat([df, inj], ignore_index=True).sort_values("time", kind="stable"))
test_inj = feat_inj[feat_inj["day"] >= TRAIN_END].merge(
    pd.DataFrame(labels, columns=["u", "day", "attack_size", "victim"]), on=["u", "day"], how="left")
test_inj["is_attack"] = test_inj["attack_size"].notna()

say("\n## How the models were tested\n")
say(f"Planted **{len(plan)} fake lateral-movement attacks** in the test window: "
    f"{PER_SIZE} each of {ATTACK_SIZES} new hosts on ordinary users, plus {len(routine_victims)} attacks of 10 new hosts "
    f"on *routine admin* accounts (users who normally touch ≥20 computers/day — the hardest case for a noise-reduced model). "
    "Each attack = 1-2 logons per host inside one working hour.")

# ============================================================ train + evaluate each variant
n_test_days = test_inj["day"].nunique()
budgets = [0.1, 0.5, 1.0]
results, noise_rows, scored = {}, [], {}
for name, fs in VARIANTS.items():
    model = IsolationForest(n_estimators=300, max_samples=4096, random_state=0, n_jobs=-1).fit(train[fs].values)
    gate = GATED.get(name, 0)
    # score; gated days (no real new access) are pushed below every other day
    sc = lambda fr: -model.score_samples(fr[fs].values) - 10 * (fr["new_computers"].values < gate)
    t = test_inj.copy(); t["score"] = sc(t)
    t["rank_pct"] = t["score"].rank(pct=True, ascending=False) * 100
    a = t[t["is_attack"]]
    groups = [(f"{k} hosts", a[(a.victim == "ordinary") & (a.attack_size == k)]) for k in ATTACK_SIZES]
    groups += [("all ordinary", a[a.victim == "ordinary"]), ("10 hosts on routine admin", a[a.victim == "routine admin"])]
    results[name] = {g: {b: (x["rank_pct"] <= b).mean() for b in budgets} for g, x in groups}
    results[name]["auc"] = roc_auc_score(t["is_attack"], t["score"])

    c = test_clean.copy(); c["score"] = sc(c)
    thr = c["score"].quantile(1 - ALERT_PCT / 100)
    al = c[c["score"] >= thr].copy()
    per_user = al.groupby("u").size()
    u4075 = USERS.get_loc("U4075")
    noise_rows.append({"model": name, "alerts": len(al), "distinct users": al["u"].nunique(),
                       "alerts from U4075": int(per_user.get(u4075, 0)),
                       "max alerts from one user": int(per_user.max()),
                       "alerts from repeat users (≥3 days)": int(per_user[per_user >= 3].sum()),
                       "alerts from routine accounts": int(al["u"].isin(routine_users).sum()),
                       "alerts with <2 new computers": int((al["new_computers"] < 2).sum())})
    allf = feat[feat["day"] >= WARMUP_END].copy(); allf["score"] = sc(allf)
    scored[name] = (c, al, allf, fs)

say("\n## Results: noise in the real alert list (top 0.1% ≈ 7 alerts/day, clean data)\n")
say(pd.DataFrame(noise_rows).to_markdown(index=False))

say("\n## Results: detection of planted attacks\n")
rows = []
for g in results["v1 global"]:
    if g == "auc":
        continue
    r = {"attack": g}
    for name in VARIANTS:
        for b in budgets:
            r[f"{name.split()[0]} @top{b}%"] = f"{results[name][g][b]:.0%}"
    rows.append(r)
say(pd.DataFrame(rows).to_markdown(index=False))
say(f"\nAlert budgets: top 0.1% ≈ {len(test_inj)*0.001/n_test_days:.0f}/day, "
    f"0.5% ≈ {len(test_inj)*0.005/n_test_days:.0f}/day, 1% ≈ {len(test_inj)*0.01/n_test_days:.0f}/day. "
    + " · ".join(f"ROC-AUC {n}: {results[n]['auc']:.3f}" for n in VARIANTS))

# chart: detection at 0.5% budget per group, both variants
fig, ax = plt.subplots(figsize=(9, 4.4))
gs = [g for g in results["v1 global"] if g not in ("auc", "all ordinary")]
x = np.arange(len(gs)); w = 0.27
for i, (name, col) in enumerate([("v1 global", GREY), ("v2 personal", "#86b6ef"), ("v3 tuned", BLUE)]):
    vals = [results[name][g][0.5] * 100 for g in gs]
    xs = x + (i - 1) * (w + .02)
    ax.bar(xs, vals, w, color=col, label=name)
    for xi, v in zip(xs, vals): ax.text(xi, v + 1.5, f"{v:.0f}%", ha="center", fontsize=8, color=INK2)
ax.set(xticks=x, xticklabels=[g.replace(" on routine admin", "\n(routine admin)") for g in gs],
       ylim=(0, 125), yticks=range(0, 101, 20), ylabel="% of planted attacks caught",
       title="Detection at a top-0.5% alert budget (~34 alerts/day)")
ax.legend(frameon=False, fontsize=8, loc="upper center", ncol=3)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "detection_by_model.png"), dpi=115); plt.close(fig)

# chart: who fills the alert list
fig, ax = plt.subplots(1, 3, figsize=(15, 4), sharex=True)
for a_, (name, col) in zip(ax, [("v1 global", GREY), ("v2 personal", "#86b6ef"), ("v3 tuned", BLUE)]):
    al = scored[name][1]
    top = al.groupby("u").size().nlargest(8)[::-1]
    a_.barh([USERS[u] for u in top.index], top.values, color=col, height=0.6)
    a_.set(title=f"{name}: users with most alerts", xlabel="alert days (top 0.1%, days 18-27)")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "alert_concentration.png"), dpi=115); plt.close(fig)
say("\n![detection](detection_by_model.png)\n![concentration](alert_concentration.png)")

# ============================================================ real alerts with the chosen model
CHOSEN = "v3 tuned"
c, al, allf, fs = scored[CHOSEN]
al = al.sort_values("score", ascending=False)
al["user"] = USERS[al["u"].values]
al["why"] = [explain_row(r, train, fs) for _, r in al.iterrows()]
say(f"\n## Real alerts — {CHOSEN} model (test days {TRAIN_END}-{LAST_DAY}, top {ALERT_PCT}%)\n")
say(f"**{len(al)} alerts** from {al['u'].nunique()} users.\n")
say(al.head(20)[["user", "day", "score", "events", "computers", "new_computers", "new_foreign", "why"]]
    .round(3).to_markdown(index=False))
al.to_csv(os.path.join(OUT, "alerts_top0.1pct.csv"), index=False)

allf["rank_pct"] = allf["score"].rank(pct=True, ascending=False) * 100
say(f"\n**Accounts from the manual deep-dives under {CHOSEN} (worst user-day, days 7-27):**\n")
rows = []
for u in ["U8060", "U5204", "U4258", "U4075"]:
    r = allf[allf["u"] == USERS.get_loc(u)].sort_values("score", ascending=False).iloc[0]
    rows.append({"user": u, "worst day": int(r["day"]), "rank (top %)": f"{r['rank_pct']:.3f}",
                 "new computers": int(r["new_computers"]), "why": explain_row(r, train, fs)})
say(pd.DataFrame(rows).to_markdown(index=False))
user_rank = allf.groupby("u")["score"].max().sort_values(ascending=False)
pd.DataFrame({"user": USERS[user_rank.index[:50]], "max_score": user_rank.values[:50].round(3)}) \
    .to_csv(os.path.join(OUT, "top_users.csv"), index=False)
say("\n**Top 15 users by their most anomalous day (days 7-27):** " +
    ", ".join(f"{USERS[u]} ({s:.3f})" for u, s in user_rank.head(15).items()))

with open(os.path.join(OUT, "ml_report.md"), "w") as f:
    f.write("\n".join(L))
print(f"\n[saved to {OUT}]")
