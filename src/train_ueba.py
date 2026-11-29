"""UEBA: baseline normal user + peer behaviour and flag unusual user-days.

There are no attack labels in this dataset, so the detector is unsupervised
(Isolation Forest) and is evaluated by injecting simulated attacks.

  days  1–14  baseline: each user's normal activity + peer model (ALS)
  days 15–21  fit the anomaly detector on normal user-days
  days 22–28  test: real user-days + injected account takeovers
"""
import os
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score

from experiment_results import save_results
from lanl_common import MODEL_DIR, count_matrix, load_events, train_als
from paths import EXPERIMENTS_DIR

BASELINE_END, FIT_END = 14, 21
N_ATTACKS = 300
ALERT_BUDGET = 0.01  # analysts review the top 1% of user-days
LOW_AFFINITY = 0.05  # peer-model score below which a new computer is "implausible"
FEATURES = ["log_events", "n_computers", "n_new_computers", "new_low_affinity", "frac_off_hours",
            "affinity_min", "affinity_mean", "rare_computers", "z_events", "z_computers", "z_new",
            "is_weekend"]

os.makedirs(EXPERIMENTS_DIR, exist_ok=True)
rng = np.random.default_rng(0)
t_start = time.time()

df = load_events()
n_users = len(df["user"].cat.categories)
n_computers = len(df["computer"].cat.categories)
users = df["user"].cat.categories.astype(str)
events = df[["u", "c", "day", "hour", "day_of_week"]]
baseline = events[events["day"] <= BASELINE_END]

# ---- Peer model + baselines from days 1–14 -----------------------------------
print("Training peer model (ALS) on the baseline period ...")
R = count_matrix(baseline, n_users, n_computers)
X, Y = train_als(R, verbose=False)
popularity = np.asarray((R > 0).sum(axis=0)).ravel()  # distinct users per computer
first_day = events.groupby(["u", "c"])["day"].min().rename("first_day")  # first use of each pair


def user_day_features(ev, ref_stats=None):
    """One row per (user, day) describing that day's behaviour."""
    ev = ev.assign(off=(ev["hour"] < 7) | (ev["hour"] >= 19))
    f = ev.groupby(["u", "day"]).agg(
        n_events=("c", "size"), n_computers=("c", "nunique"),
        frac_off_hours=("off", "mean"), dow=("day_of_week", "first"))
    t = ev[["u", "day", "c"]].drop_duplicates().join(first_day, on=["u", "c"])
    t["new"] = t["first_day"].isna() | (t["first_day"] >= t["day"])  # first time this user used it
    t["aff"] = (X[t["u"].values] * Y[t["c"].values]).sum(1)          # peer-model plausibility
    t["rare"] = popularity[t["c"].values] <= 1                       # nobody else uses it
    t["new_low"] = t["new"] & (t["aff"] < LOW_AFFINITY)              # new AND unlike peers
    f = f.join(t.groupby(["u", "day"]).agg(
        n_new_computers=("new", "sum"), new_low_affinity=("new_low", "sum"),
        affinity_min=("aff", "min"),
        affinity_mean=("aff", "mean"), rare_computers=("rare", "sum")))
    f["log_events"] = np.log1p(f["n_events"])
    f["is_weekend"] = (f["dow"] >= 5).astype(int)
    return f


def add_zscores(f, stats):
    """How far today is from this user's own normal (days 1–14)."""
    u = f.index.get_level_values("u")
    for col, name in (("log_events", "z_events"), ("n_computers", "z_computers"),
                      ("n_new_computers", "z_new")):
        mean = stats[col]["mean"].reindex(u).fillna(stats[col]["mean"].mean()).values
        std = stats[col]["std"].reindex(u).fillna(1.0).clip(lower=0.5).values
        f[name] = (f[col].values - mean) / std
    return f


base_days = user_day_features(baseline)
# Days 8–14 only: by then "new computer" means new after a week of history
stats = (base_days[base_days.index.get_level_values("day") >= 8]
         .groupby("u")[["log_events", "n_computers", "n_new_computers"]].agg(["mean", "std"]))
fit_days = add_zscores(user_day_features(events[(events["day"] > BASELINE_END) & (events["day"] <= FIT_END)]), stats)
print(f"Features built ({time.time() - t_start:.0f}s): {len(fit_days):,} user-days to fit on")

# ---- Fit the detector on normal user-days (15–21) ----------------------------
detector = IsolationForest(n_estimators=300, random_state=0, n_jobs=-1).fit(fit_days[FEATURES])

# ---- Test: days 22–28 with injected attacks ----------------------------------
test_events = events[events["day"] > FIT_END]
test_days = user_day_features(test_events)
victims = test_days.sample(N_ATTACKS, random_state=0).index  # random active (user, day)


def inject(scenario):
    """Simulated account takeover: attacker uses the victim's account."""
    rows = []
    user_computers = events[events["day"] <= FIT_END].groupby("u")["c"].unique()
    weights = popularity + 1.0
    for u, d in victims:
        if scenario == "lateral movement":
            k, hours = rng.integers(5, 16), (0, 6)    # many machines, at night
        else:
            k, hours = rng.integers(1, 4), (9, 17)    # 1–3 machines, office hours
        w = weights.copy()
        w[user_computers.get(u, [])] = 0              # machines the user never used
        targets = rng.choice(n_computers, size=k, replace=False, p=w / w.sum())
        dow = test_days.loc[(u, d), "dow"]
        for c in targets:
            for _ in range(rng.integers(1, 4)):
                rows.append((u, c, d, rng.integers(*hours), dow))
    fake = pd.DataFrame(rows, columns=["u", "c", "day", "hour", "day_of_week"]).astype(test_events.dtypes)
    return pd.concat([test_events, fake], ignore_index=True)


print(f"\n=== UEBA results: {len(test_days):,} test user-days, {N_ATTACKS} injected takeovers ===")
print(f"{'scenario':20s}{'method':34s}{'ROC-AUC':>9s}{'caught in top 1%':>18s}")
attack_results = {}
for scenario in ("lateral movement", "stealthy takeover"):
    f = add_zscores(user_day_features(inject(scenario)), stats)
    label = f.index.isin(victims).astype(int)
    methods = {
        "UEBA model (Isolation Forest)": -detector.score_samples(f[FEATURES]),
        "rule: # new computers": f["n_new_computers"].values,
        "rule: # new low-affinity computers": f["new_low_affinity"].values,
    }
    for name, score in methods.items():
        score = score + rng.uniform(0, 1e-6, len(score))  # break ties fairly
        cutoff = np.quantile(score, 1 - ALERT_BUDGET)
        caught = (score[label == 1] >= cutoff).mean()
        auc = roc_auc_score(label, score)
        attack_results.setdefault(scenario, {})[name] = {"auc": auc, "caught_top_1_percent": caught}
        print(f"{scenario:20s}{name:34s}{auc:9.3f}{caught:17.1%}")

# ---- Most anomalous REAL user-days in the test week (for an analyst) ---------
real = add_zscores(test_days.copy(), stats)
real["anomaly_score"] = -detector.score_samples(real[FEATURES])
top = real.sort_values("anomaly_score", ascending=False).head(20).reset_index()
top.insert(0, "user", users[top["u"].values])
cols = ["user", "day", "anomaly_score", "n_events", "n_computers", "n_new_computers",
        "frac_off_hours", "affinity_min", "rare_computers"]
top[cols].round(3).to_csv(os.path.join(EXPERIMENTS_DIR, "top_alerts_test_week.csv"), index=False)
print("\nTop 5 real anomalies in the test week:")
print(top[cols].head(5).round(2).to_string(index=False))

save_results("ueba", {
    "als_days": [1, BASELINE_END], "user_normal_days": [8, BASELINE_END],
    "fit_days": [BASELINE_END + 1, FIT_END], "test_days": [FIT_END + 1, 28], "trees": 300, "seed": 0,
    "low_affinity": LOW_AFFINITY, "alert_budget": ALERT_BUDGET, "attacks_per_scenario": N_ATTACKS, "features": FEATURES,
}, {
    "fit_user_days": len(fit_days), "test_user_days": len(test_days), "attacks": attack_results,
})

joblib.dump({"detector": detector, "features": FEATURES, "user_factors": X, "computer_factors": Y,
             "popularity": popularity, "user_stats": stats}, os.path.join(MODEL_DIR, "ueba_detector.joblib"))
print(f"\nSaved {MODEL_DIR}/ueba_detector.joblib and {EXPERIMENTS_DIR}/top_alerts_test_week.csv  (total {time.time() - t_start:.0f}s)")
