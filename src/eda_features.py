"""
Feature-by-feature exploratory analysis of the LANL auth dataset.

Raw features : time, user, computer
Derived      : the (user, computer) pair, plus per-user engineered features
Output       : results/features/features_report.md, *.png, user_features.csv
Run          : .venv/bin/python src/eda_features.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from paths import FEATURES_DIR, LANL_TXT

TXT = LANL_TXT
OUT = FEATURES_DIR
os.makedirs(OUT, exist_ok=True)

# ---- chart style: one hue, recessive grid/axes, thin marks
BLUE, GREY, INK, INK2 = "#2a78d6", "#a8a7a1", "#0b0b0b", "#52514e"
plt.rcParams.update({
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
    "axes.edgecolor": "#d9d8d3", "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.labelsize": 9,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": "#ecebe7", "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "font.family": "sans-serif",
})

L = []
say = L.append


def gini(x):
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    return (2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum())


def pct(s, qs=(.5, .9, .99)):
    return ", ".join(f"p{int(q*100)}={s.quantile(q):,.0f}" for q in qs)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name), dpi=115)
    plt.close(fig)
    say(f"\n![{name}]({name})")


# ===================================================================== load
df = pd.read_csv(TXT, header=None, names=["time", "user", "computer"],
                 dtype={"time": "int32", "user": "category", "computer": "category"},
                 engine="pyarrow")
N = len(df)
df["u"] = df["user"].cat.codes.astype("int32")
df["c"] = df["computer"].cat.codes.astype("int32")
U = df["user"].cat.categories
C = df["computer"].cat.categories
# The 25 logins in the final second are counted on day 27, not as a separate "day 28"
df["day"] = (df["time"] // 86400).clip(upper=27).astype("int16")
df["hour"] = ((df["time"] // 3600) % 24).astype("int8")
df["dow"] = (df["day"] % 7).astype("int8")
T = int(df["time"].max())

say("# LANL Authentication Data — Feature-by-Feature Analysis\n")
say("Each row is one authentication event: **user U authenticated to computer C at second t**. "
    "There are only 3 raw columns, so most insight comes from how they combine.\n")
say("| Column | Type | Meaning |\n|---|---|---|\n"
    "| `time` | integer seconds | seconds since the start of collection (real date anonymised) |\n"
    "| `user` | categorical ID `U<n>` | anonymised account (the data does not say whether it is a person or a service) |\n"
    "| `computer` | categorical ID `C<n>` | anonymised host the user authenticated **to** |")
say(f"\nRows: **{N:,}** · missing values: {int(df[['time','user','computer']].isna().sum().sum())} · "
    f"exact duplicates: {int(df.duplicated(['time','u','c']).sum())}")

# ===================================================================== F1 TIME
say("\n---\n## Feature 1 — `time`\n")
say("**What it is:** an integer counter of seconds. Resolution is 1 second, so several events can share the same value.")
per_sec = np.bincount(df["time"].values, minlength=T + 1)[1:]
empty = (per_sec == 0)
runs = np.diff(np.flatnonzero(np.diff(np.r_[0, empty.astype(int), 0])))[::2] if empty.any() else np.array([0])
say(f"- Range: {df['time'].min()} → {T} s = **{T/86400:.0f} days** ({T/604800:.0f} weeks)")
say(f"- Sorted ascending: {bool(df['time'].is_monotonic_increasing)} (rows are already in time order)")
say(f"- Seconds with at least one event: {(~empty).mean():.2%} ({int(empty.sum()):,} seconds have none); longest gap: {runs.max():,} s")
s = pd.Series(per_sec)
say(f"- Events per second: mean {s.mean():.1f}, {pct(s)}, max {s.max():,} (at t={s.idxmax()+1})")
per_day = df.groupby("day").size()
say(f"- Events per day: mean {per_day.mean():,.0f}, min {per_day.min():,} (day {per_day.idxmin()}), "
    f"max {per_day.max():,} (day {per_day.idxmax()}). The 25 logins in the final second are counted on day 27.")
per_hour = df.groupby("hour").size()
say(f"- Hour-of-day (offset) profile: peak hour {per_hour.idxmax()} ({per_hour.max()/per_hour.min():.1f}× the quietest hour {per_hour.idxmin()}). "
    f"Activity rises at hour 7 and falls after 16 → offsets roughly match a local working day.")
say(f"- Night floor: even the quietest hour carries {per_hour.min()/per_hour.max():.0%} of peak volume. "
    "Automated accounts could explain this, but the data does not confirm it.")
dow = df[df["day"] < 28].groupby("dow").size()
lo = dow.nsmallest(2).index.tolist()
say(f"- 7-day cycle: offsets {sorted(lo)} are the two quietest weekdays (~{dow[lo].mean()/dow.drop(lo).mean():.0%} of the others). This fits a weekend but does not prove it.")

hm = df[df["day"] < 28].groupby(["dow", "hour"]).size().unstack() / 4  # avg per week
fig, ax = plt.subplots(2, 2, figsize=(13, 8))
ax[0, 0].bar(per_day.index, per_day.values / 1e6, color=BLUE, width=0.75)
ax[0, 0].set(title="Events per day", xlabel="day", ylabel="million events")
ax[0, 1].bar(per_hour.index, per_hour.values / 1e6, color=BLUE, width=0.75)
ax[0, 1].set(title="Events by hour-of-day (offset)", xlabel="hour", ylabel="million events")
im = ax[1, 0].imshow(hm.values / 1e3, aspect="auto", cmap="Blues")
ax[1, 0].set(title="Avg events per weekday × hour (thousands)", xlabel="hour", ylabel="day-of-week offset")
ax[1, 0].grid(False); fig.colorbar(im, ax=ax[1, 0], fraction=0.04)
top = int(np.percentile(per_sec, 99.9))  # higher values are not shown
ax[1, 1].hist(per_sec, bins=np.arange(-0.5, top + 1), color=BLUE)  # one bar for each value
ax[1, 1].set(title="Logins per second", xlabel=f"logins in one second (up to {top})", ylabel="seconds", yscale="log")
save(fig, "f1_time.png")

# ===================================================================== F2 USER
say("\n---\n## Feature 2 — `user`\n")
say("**What it is:** an anonymised account ID. The data does not say whether an account belongs to a person or a service.")
ue = df.groupby("u").size()
first = df.groupby("u")["time"].min(); last = df.groupby("u")["time"].max()
uday = df[["u", "day"]].drop_duplicates().groupby("u").size()
ucomp = df[["u", "c"]].drop_duplicates().groupby("u").size()
uid = pd.Series(U.str[1:].astype(int), index=range(len(U)))
say(f"- Distinct users: **{len(U):,}**; all IDs match `U<number>`: {bool(U.str.fullmatch(r'U[0-9]+').all())}")
say(f"- Events per user: {pct(ue)}, max {ue.max():,} ({U[ue.idxmax()]}). Mean {ue.mean():,.0f} ≫ median → heavily skewed.")
say(f"- Concentration: Gini = **{gini(ue):.2f}** (0 = equal, 1 = one user does everything). "
    f"Top 10 users = {ue.nlargest(10).sum()/N:.1%} of events; top 1% = {ue.nlargest(len(ue)//100).sum()/N:.1%}; "
    f"bottom 50% = {ue.nsmallest(len(ue)//2).sum()/N:.1%}.")
say(f"- Active days per user: {pct(uday)}; active on all 28 days: {(uday == 28).mean():.1%}; only 1 day: {(uday == 1).sum():,}")
say(f"- Distinct computers per user: {pct(ucomp)}, max {ucomp.max()} ")
nu = first.groupby(first // 86400).size()
say(f"- First appearance: {nu.iloc[0]:,} users ({nu.iloc[0]/len(U):.0%}) are seen on day 0; after day 7 only ~{nu.iloc[7:].median():.0f} new users/day.")
rho = pd.Series(uid.values).rank().corr(pd.Series(first.reindex(range(len(U))).values).rank())
say(f"- ID numbering: Spearman correlation between the ID number and first-seen time = **{rho:.2f}** "
    "→ IDs were assigned in order of first appearance, so the number itself carries *time* information (don't use it as a numeric feature).")
evd = ue / uday
say(f"- Events per active day: {pct(evd)}")

fig, ax = plt.subplots(2, 2, figsize=(13, 8))
bins = np.logspace(0, np.log10(ue.max()) + 0.1, 40)
ax[0, 0].hist(ue, bins=bins, color=BLUE); ax[0, 0].set(xscale="log", title="Events per user", xlabel="events (log)", ylabel="users")
srt = np.sort(ue.values)[::-1]
ax[0, 1].plot(np.arange(1, len(srt) + 1) / len(srt) * 100, np.cumsum(srt) / N * 100, color=BLUE, lw=2)
ax[0, 1].plot([0, 100], [0, 100], color=GREY, lw=1, ls="--")
ax[0, 1].set(title=f"Concentration curve (Gini {gini(ue):.2f})", xlabel="% of users (most active first)", ylabel="% of all events")
ax[1, 0].hist(uday, bins=np.arange(0.5, 29.5), color=BLUE, rwidth=0.85); ax[1, 0].set(title="Active days per user", xlabel="days active", ylabel="users")
ax[1, 1].bar(nu.index, nu.values, color=BLUE, width=0.75); ax[1, 1].set(yscale="log", title="New users first seen per day", xlabel="day", ylabel="users (log)")
save(fig, "f2_user.png")

# ===================================================================== F3 COMPUTER
say("\n---\n## Feature 3 — `computer`\n")
say("**What it is:** the anonymised destination host. The data does not include computer types. LANL also removed some Active Directory servers and their login events.")
ce = df.groupby("c").size()
cu = df[["u", "c"]].drop_duplicates().groupby("c").size()
cfirst = df.groupby("c")["time"].min()
cday = df[["c", "day"]].drop_duplicates().groupby("c").size()
cid = pd.Series(C.str[1:].astype(int), index=range(len(C)))
say(f"- Distinct computers: **{len(C):,}** (≈{len(C)/len(U):.1f} per user)")
say(f"- Events per computer: {pct(ce)}, max {ce.max():,} ({C[ce.idxmax()]}); Gini **{gini(ce):.2f}**")
say(f"- Distinct users per computer: {pct(cu)}, max {cu.max():,} ({C[cu.idxmax()]})")
bands = pd.cut(cu, [0, 1, 9, 99, 1e9], labels=["1 user", "2–9 users", "10–99 users", "100+ users (hub)"])
bt = pd.DataFrame({"computers": bands.value_counts().sort_index()})
bt["events"] = ce.groupby(bands, observed=False).sum()
bt["% computers"] = (bt["computers"] / len(C) * 100).round(1)
bt["% events"] = (bt["events"] / N * 100).round(1)
say("\n**Computer groups by number of distinct users:**\n")
say(bt.to_markdown())
say(f"\n→ The {int(bt.iloc[-1,0])} hub computers are {bt.iloc[-1,2]}% of hosts but carry {bt.iloc[-1,3]}% of events.")
say(f"- Active days per computer: {pct(cday)}")
nc = cfirst.groupby(cfirst // 86400).size()
say(f"- New computers: {nc.iloc[0]:,} seen on day 0; after day 7 ~{nc.iloc[7:].median():.0f} new hosts/day "
    f"(highest-numbered IDs such as C14xxx appear late).")
rho_c = pd.Series(cid.values).rank().corr(pd.Series(cfirst.reindex(range(len(C))).values).rank())
say(f"- ID numbering vs first-seen time: Spearman **{rho_c:.2f}** → same as users, IDs follow order of first appearance.")

fig, ax = plt.subplots(2, 2, figsize=(13, 8))
bins = np.logspace(0, np.log10(ce.max()) + 0.1, 40)
ax[0, 0].hist(ce, bins=bins, color=BLUE); ax[0, 0].set(xscale="log", title="Events per computer", xlabel="events (log)", ylabel="computers")
vc = cu.value_counts().sort_index()
ax[0, 1].scatter(vc.index, vc.values, s=10, color=BLUE)
ax[0, 1].set(xscale="log", yscale="log", title="Distinct users per computer", xlabel="users on host (log)", ylabel="computers (log)")
ax[1, 0].barh(bt.index.astype(str), bt["% events"], color=BLUE, height=0.55, label="% of events")
ax[1, 0].barh(bt.index.astype(str), bt["% computers"], color=GREY, height=0.25, label="% of computers")
ax[1, 0].set(title="Computer groups: share of computers and logins", xlabel="%"); ax[1, 0].legend(frameon=False, fontsize=8)
ax[1, 1].bar(nc.index, nc.values, color=BLUE, width=0.75); ax[1, 1].set(yscale="log", title="New computers first seen per day", xlabel="day", ylabel="computers (log)")
save(fig, "f3_computer.png")

# ===================================================================== F4 PAIR
say("\n---\n## Feature 4 — the `(user, computer)` pair (relationship)\n")
say("**What it is:** not a column, but the most useful unit for security — *who logs on where*. "
    "Together the pairs form a bipartite graph (users ↔ computers). Lateral movement shows up as a user gaining new edges.")
pe = df.groupby(["u", "c"]).size()
P = len(pe)
say(f"- Distinct pairs (edges): **{P:,}** — only {P/(len(U)*len(C)):.4%} of all possible user×computer combinations, so the graph is very sparse.")
say(f"- Events per pair: {pct(pe)}, max {pe.max():,}; pairs seen exactly once: {(pe == 1).mean():.1%}")
top_share = pe.groupby(level=0).max() / ue
say(f"- 'Home computer' loyalty — share of a user's events on their single most-used computer: {pct(top_share*100, (.1,.5,.9))} (%). "
    f"{(top_share >= .9).mean():.0%} of users do ≥90% of their activity on one host.")
w = df[["u", "c", "day"]].drop_duplicates(["u", "c", "day"])
w1 = set(map(tuple, w[w.day < 7][["u", "c"]].values)); w4 = set(map(tuple, w[(w.day >= 21) & (w.day < 28)][["u", "c"]].values))
say(f"- Stability: of pairs active in week 1, **{len(w1 & w4)/len(w1):.0%}** are still active in week 4; "
    f"{len(w4 - w1)/len(w4):.0%} of week-4 pairs did not exist in week 1.")
pfirst = df.groupby(["u", "c"])["day"].min()
npd = pfirst.value_counts().sort_index()
say(f"- New edges per day: {npd.iloc[0]:,} on day 0 (start-up effect), then median {npd.iloc[7:].median():,.0f}/day after the first week "
    "→ this is the 'normal' rate of new access that an anomaly detector must beat.")
pdays = w.groupby(["u", "c"]).size()
say(f"- Days a pair is active: {pct(pdays)}; one-day-only pairs: {(pdays == 1).mean():.1%} (this can be normal, but attackers may also use a computer only briefly).")

fig, ax = plt.subplots(2, 2, figsize=(13, 8))
bins = np.logspace(0, np.log10(pe.max()) + 0.1, 40)
ax[0, 0].hist(pe, bins=bins, color=BLUE); ax[0, 0].set(xscale="log", yscale="log", title="Events per (user, computer) pair", xlabel="events (log)", ylabel="pairs (log)")
ax[0, 1].hist(top_share * 100, bins=40, color=BLUE); ax[0, 1].set(title="Share of a user's events on their top computer", xlabel="%", ylabel="users")
ax[1, 0].bar(npd.index, npd.values, color=BLUE, width=0.75); ax[1, 0].set(yscale="log", title="New (first-seen) pairs per day", xlabel="day", ylabel="pairs (log)")
ax[1, 1].hist(pdays, bins=np.arange(0.5, 29.5), color=BLUE, rwidth=0.85); ax[1, 1].set(yscale="log", title="Days each pair is active", xlabel="days", ylabel="pairs (log)")
save(fig, "f4_pairs.png")

# ===================================================================== F5 ENGINEERED
say("\n---\n## Feature 5 — engineered per-user features (for modelling)\n")
say("Three raw columns are too thin for a model, so we derive behaviour features per user. Saved to `user_features.csv`.\n")
night = df["hour"].isin([23, 0, 1, 2, 3, 4, 5])
wkend = df["dow"].isin(lo)
hub = cu[cu >= 100].index
uf = pd.DataFrame({
    "events": ue,
    "active_days": uday,
    "distinct_computers": ucomp,
    "events_per_day": ue / uday,
    "computers_per_day": df[["u", "c", "day"]].drop_duplicates().groupby(["u", "day"]).size().groupby("u").mean(),
    "max_computers_one_day": df[["u", "c", "day"]].drop_duplicates().groupby(["u", "day"]).size().groupby("u").max(),
    "top_computer_share": top_share,
    "night_share": df[night].groupby("u").size().reindex(ue.index, fill_value=0) / ue,
    "weekend_share": df[wkend].groupby("u").size().reindex(ue.index, fill_value=0) / ue,
    "hub_share": df[df["c"].isin(hub)].groupby("u").size().reindex(ue.index, fill_value=0) / ue,
    "new_computers_after_wk1": pfirst[pfirst >= 7].groupby(level=0).size().reindex(ue.index, fill_value=0),
    "single_event_computers": (pe == 1).groupby(level=0).sum(),
})
uf["burstiness"] = uf["max_computers_one_day"] / uf["computers_per_day"]
uf.index = U[uf.index]
uf.index.name = "user"
uf.round(4).to_csv(os.path.join(OUT, "user_features.csv"))
desc = uf.describe(percentiles=[.5, .9, .99]).T[["mean", "50%", "90%", "99%", "max"]]
say("| feature | meaning |\n|---|---|\n"
    "| events / active_days / events_per_day | how much and how regularly the account is used |\n"
    "| distinct_computers / computers_per_day | breadth of access |\n"
    "| max_computers_one_day, burstiness | peak breadth vs normal (spikes ⇒ fan-out) |\n"
    "| top_computer_share | share of logins to their most-used computer |\n"
    "| night_share / weekend_share | off-hours behaviour |\n"
    "| hub_share | share of logins to hubs (100+ users) |\n"
    "| new_computers_after_wk1 | access growth after a baseline week |\n"
    "| single_event_computers | computers with only one login from this user |")
say("\n**Distribution of each engineered feature:**\n")
say(desc.round(2).to_markdown())
corr = np.log1p(uf).corr(method="spearman")
say("\n**Strongest feature correlations (Spearman):** " + ", ".join(
    f"{a}↔{b} {corr.loc[a,b]:.2f}" for a, b in
    sorted({tuple(sorted((a, b))) for a in corr for b in corr if a != b}, key=lambda p: -abs(corr.loc[p]))[:6]))
say("\nHighly correlated pairs are redundant — pick one of each for a model.")

fig, ax = plt.subplots(figsize=(9, 7.5))
im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(corr))); ax.set_xticklabels(corr.columns, rotation=60, ha="right")
ax.set_yticks(range(len(corr))); ax.set_yticklabels(corr.columns); ax.grid(False)
for i in range(len(corr)):
    for j in range(len(corr)):
        ax.text(j, i, f"{corr.iloc[i,j]:.1f}", ha="center", va="center", fontsize=7,
                color="white" if abs(corr.iloc[i, j]) > .6 else INK)
ax.set_title("Spearman correlation of engineered user features")
fig.colorbar(im, ax=ax, fraction=0.04)
save(fig, "f5_feature_corr.png")

with open(os.path.join(OUT, "features_report.md"), "w") as f:
    f.write("\n".join(L))
print("\n".join(L))
print(f"\n[saved to {OUT}]")
