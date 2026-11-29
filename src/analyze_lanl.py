"""
Analysis of the LANL "User-Computer Authentication Associations in Time" dataset.

Each line:  time,user,computer   (time = seconds since start of collection)
Outputs:    results/exploration/report.md + PNG charts + CSV tables
Run:        .venv/bin/python src/analyze_lanl.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["axes.axisbelow"] = True
import numpy as np
import pandas as pd

from paths import EXPLORATION_DIR, LANL_TXT

TXT = LANL_TXT
OUT = EXPLORATION_DIR
os.makedirs(OUT, exist_ok=True)

lines = []
def say(s=""):
    print(s)
    lines.append(s)

# ---------------------------------------------------------------- load
df = pd.read_csv(TXT, header=None, names=["time", "user", "computer"],
                 dtype={"time": "int32", "user": "category", "computer": "category"},
                 engine="pyarrow")
df["u"] = df["user"].cat.codes.astype("int32")
df["c"] = df["computer"].cat.codes.astype("int32")
users = df["user"].cat.categories
comps = df["computer"].cat.categories
# The 25 logins in the final second are counted on day 27, not as a separate "day 28"
df["day"] = (df["time"] // 86400).clip(upper=27).astype("int16")
df["hour"] = ((df["time"] // 3600) % 24).astype("int8")
df["dow"] = (df["day"] % 7).astype("int8")

# ---------------------------------------------------------------- 1. overview
say("# LANL Authentication Dataset – Analysis Report\n")
say("## 1. Overview")
n = len(df)
span = df["time"].max() - df["time"].min()
say(f"- Events: **{n:,}**")
say(f"- Unique users: **{len(users):,}**")
say(f"- Unique computers: **{len(comps):,}**")
say(f"- Time span: {df['time'].min()} → {df['time'].max()} s  (**{span/86400:.1f} days**)")
pairs = df[["u", "c"]].drop_duplicates()
say(f"- Unique user→computer pairs (edges): **{len(pairs):,}**")
dup = df.duplicated(["time", "u", "c"]).sum()
say(f"- Exact duplicate rows: {dup:,} ({dup/n:.2%})")
say(f"- Missing values: {int(df[['time','user','computer']].isna().sum().sum())}")
say(f"- Time sorted ascending: {bool(df['time'].is_monotonic_increasing)}")
say(f"- Avg events/sec: {n/span:.1f}")

# ---------------------------------------------------------------- 2. time
say("\n## 2. Temporal patterns")
per_day = df.groupby("day").size()
per_hour = df.groupby("hour").size()
per_dow = df.groupby("dow").size()
say(f"- Events/day: mean {per_day.mean():,.0f}, min {per_day.min():,} (day {per_day.idxmin()}), "
    f"max {per_day.max():,} (day {per_day.idxmax()})")
say(f"- Busiest hour-of-day offset: {per_hour.idxmax()} ({per_hour.max():,}); "
    f"quietest: {per_hour.idxmin()} ({per_hour.min():,})")
say(f"- Day-of-week offset (0 = first day of collection) totals: "
    + ", ".join(f"{d}:{v/1e6:.1f}M" for d, v in per_dow.items()))
say("  (The real start time is unknown. Quieter days and hours may be weekends and nights.)")

fig, ax = plt.subplots(1, 2, figsize=(14, 4))
per_day.plot(kind="bar", ax=ax[0], color="#3b6ea5")
ax[0].set_title("Logins per day"); ax[0].set_xlabel("day"); ax[0].set_ylabel("logins")
per_hour.plot(kind="bar", ax=ax[1], color="#3b6ea5")
ax[1].set_title("Logins by hour (from the start of the data)"); ax[1].set_xlabel("hour")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "temporal.png"), dpi=120); plt.close()

# ---------------------------------------------------------------- 3. users
say("\n## 3. User behaviour")
u_events = df.groupby("u").size()
u_ncomp = pairs.groupby("u").size()
u_days = df[["u", "day"]].drop_duplicates().groupby("u").size()
ustats = pd.DataFrame({"events": u_events, "distinct_computers": u_ncomp, "active_days": u_days})
ustats.index = users[ustats.index]
q = ustats["distinct_computers"].quantile([.5, .9, .99, .999])
say(f"- Distinct computers per user: median {q[.5]:.0f}, p90 {q[.9]:.0f}, p99 {q[.99]:.0f}, "
    f"p99.9 {q[.999]:.0f}, max {ustats['distinct_computers'].max():,}")
say(f"- Users touching exactly 1 computer: {(ustats['distinct_computers']==1).mean():.1%}")
say(f"- Users active on only 1 day: {(ustats['active_days']==1).sum():,}")
top_share = u_events.sort_values(ascending=False).head(int(len(u_events)*0.01)).sum() / n
say(f"- Top 1% of users generate **{top_share:.1%}** of all events")
say("\n**Top 10 users by distinct computers:**\n")
say(ustats.sort_values("distinct_computers", ascending=False).head(10).to_markdown())
say("\n**Top 10 users by event volume:**\n")
say(ustats.sort_values("events", ascending=False).head(10).to_markdown())
ustats.sort_values("distinct_computers", ascending=False).to_csv(os.path.join(OUT, "user_stats.csv"))

fig, ax = plt.subplots(figsize=(7, 4))
vc = ustats["distinct_computers"].value_counts().sort_index()
ax.loglog(vc.index, vc.values, ".", color="#3b6ea5")
ax.set_xlabel("distinct computers per user"); ax.set_ylabel("number of users")
ax.set_title("Users: computers-accessed distribution (log-log)")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "user_degree.png"), dpi=120); plt.close()

# ---------------------------------------------------------------- 4. computers
say("\n## 4. Computer behaviour")
c_events = df.groupby("c").size()
c_nuser = pairs.groupby("c").size()
cstats = pd.DataFrame({"events": c_events, "distinct_users": c_nuser})
cstats.index = comps[cstats.index]
q = cstats["distinct_users"].quantile([.5, .9, .99])
say(f"- Distinct users per computer: median {q[.5]:.0f}, p90 {q[.9]:.0f}, p99 {q[.99]:.0f}, "
    f"max {cstats['distinct_users'].max():,}")
say(f"- Computers used by a single user: {(cstats['distinct_users']==1).mean():.1%} (the data does not confirm computer types)")
say("\n**Top 10 computers by distinct users:**\n")
say(cstats.sort_values("distinct_users", ascending=False).head(10).to_markdown())
cstats.sort_values("distinct_users", ascending=False).to_csv(os.path.join(OUT, "computer_stats.csv"))

# ---------------------------------------------------------------- 5. anomalies
say("\n## 5. Security-relevant anomaly indicators")

# 5a. new (first-seen) user→computer edges per day
first_seen = df.groupby(["u", "c"])["day"].min()
new_per_day = first_seen.value_counts().sort_index()
say(f"- New user→computer edges on day 0: {new_per_day.iloc[0]:,}; "
    f"median per later day: {new_per_day.iloc[7:].median():,.0f}")

# 5b. after a 7-day baseline, users with the most NEW computers on a single day
fs = first_seen.reset_index()
fs = fs[fs["day"] >= 7]
new_ud = fs.groupby(["u", "day"]).size().rename("new_computers").reset_index()
new_ud["user"] = users[new_ud["u"]]
top_new = new_ud.sort_values("new_computers", ascending=False).head(15)[["user", "day", "new_computers"]]
say("\n**Largest single-day bursts of never-before-seen computers (after 7-day baseline):**\n")
say(top_new.to_markdown(index=False))

# 5c. users whose daily distinct-computer count spikes vs their own history (z-score)
ud = df[["u", "day", "c"]].drop_duplicates().groupby(["u", "day"]).size().rename("n").reset_index()
g = ud.groupby("u")["n"]
ud["mean"] = g.transform("mean"); ud["std"] = g.transform("std").fillna(0)
ud["z"] = (ud["n"] - ud["mean"]) / ud["std"].replace(0, np.nan)
spikes = ud[(ud["z"] > 4) & (ud["n"] >= 20)].copy()
spikes["user"] = users[spikes["u"]]
say(f"\n- User-days with distinct-computer count > 4σ above the user's own mean (and ≥ 20 computers): "
    f"**{len(spikes):,}** across **{spikes['u'].nunique():,}** users")
say("\n**Top 15 spikes:**\n")
say(spikes.sort_values("z", ascending=False).head(15)[["user", "day", "n", "mean", "z"]]
    .rename(columns={"n": "computers_that_day", "mean": "usual_avg"}).round(1).to_markdown(index=False))
spikes.to_csv(os.path.join(OUT, "daily_spikes.csv"), index=False)

# 5d. many computers within one hour
df["hbin"] = (df["time"] // 3600).astype("int32")
uh = df[["u", "hbin", "c"]].drop_duplicates().groupby(["u", "hbin"]).size().rename("n").reset_index()
uh["user"] = users[uh["u"]]
say("\n**Top 15 user-hours by distinct computers reached (fast fan-out):**\n")
say(uh.sort_values("n", ascending=False).head(15).assign(day=lambda x: x.hbin // 24, hour=lambda x: x.hbin % 24)
    [["user", "day", "hour", "n"]].rename(columns={"n": "computers_in_hour"}).to_markdown(index=False))

# 5e. off-hours activity: the 6 quietest hour offsets treated as "night"
night = per_hour.nsmallest(6).index.tolist()
df_n = df[df["hour"].isin(night)]
night_share = (df_n.groupby("u").size() / u_events).dropna()
night_share = night_share[u_events[night_share.index] >= 200]
ns = night_share.sort_values(ascending=False).head(10)
say(f"\n- 'Night' hour offsets (quietest 6): {sorted(night)}")
say("\n**Users (≥200 events) with highest share of activity in quiet hours:**\n")
say(pd.DataFrame({"user": users[ns.index], "night_share": ns.values.round(3),
                  "events": u_events[ns.index].values}).to_markdown(index=False))

fig, ax = plt.subplots(figsize=(10, 4))
new_per_day.plot(kind="bar", ax=ax, color="#c0504d")
ax.set_yscale("log"); ax.set_title("New user-computer pairs per day (log scale)")
ax.set_xlabel("day")
plt.tight_layout(); plt.savefig(os.path.join(OUT, "new_edges.png"), dpi=120); plt.close()

say("\n## Charts\n![temporal](temporal.png)\n![degree](user_degree.png)\n![new edges](new_edges.png)")

with open(os.path.join(OUT, "report.md"), "w") as f:
    f.write("\n".join(lines))
print(f"\nSaved to {OUT}")
