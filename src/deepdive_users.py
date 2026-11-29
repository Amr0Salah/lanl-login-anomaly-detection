"""
Deep-dive on specific users from the LANL auth dataset.
Usage:  .venv/bin/python src/deepdive_users.py U4075 U5204
Output: results/investigations/deepdive_<user>.md + deepdive_<user>.png
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from paths import INVESTIGATIONS_DIR, LANL_TXT

TXT = LANL_TXT
OUT = INVESTIGATIONS_DIR
os.makedirs(OUT, exist_ok=True)
TARGETS = sys.argv[1:] or ["U4075", "U5204"]
BASELINE_DAYS = 7

df = pd.read_csv(TXT, header=None, names=["time", "user", "computer"],
                 dtype={"time": "int32", "user": "category", "computer": "category"},
                 engine="pyarrow")
# The 25 logins in the final second are counted on day 27, not as a separate "day 28"
df["day"] = (df["time"] // 86400).clip(upper=27).astype("int16")
df["hour"] = ((df["time"] // 3600) % 24).astype("int8")

# Global context per computer: how many users use it, who is its "owner"
pairs = df.groupby(["computer", "user"], observed=True).size().rename("n").reset_index()
comp_users = pairs.groupby("computer", observed=True)["user"].nunique()
owner = pairs.sort_values("n", ascending=False).drop_duplicates("computer").set_index("computer")
owner_share = owner["n"] / pairs.groupby("computer", observed=True)["n"].sum()
comp_first = df.groupby("computer", observed=True)["time"].min()   # when the computer first appears at all


def classify(c):
    k = comp_users.get(c, 0)
    if k >= 100:
        return "hub (>=100 users)"
    if k >= 10:
        return "shared (10-99 users)"
    if k >= 2:
        return "small group (2-9 users)"
    return "single-user"


for U in TARGETS:
    L = []
    say = L.append
    d = df[df["user"] == U].copy()
    if d.empty:
        print(f"{U}: no events"); continue
    d["computer"] = d["computer"].astype(str)
    say(f"# Deep-dive: {U}\n")

    # --- profile
    comps = d["computer"].unique()
    say("## Profile")
    say(f"- Events: {len(d):,}; distinct computers: {len(comps)}; active days: {d['day'].nunique()} of 28")
    say(f"- First seen t={d['time'].min()} (day {d['day'].min()}), last seen t={d['time'].max()} (day {d['day'].max()})")
    cls = pd.Series({c: classify(c) for c in comps})
    say("- Computers by type: " + ", ".join(f"{k}: {v}" for k, v in cls.value_counts().items()))
    ev_per_comp = d.groupby("computer").size()
    say(f"- Events per computer: median {ev_per_comp.median():.0f}, max {ev_per_comp.max():,} "
        f"({ev_per_comp.idxmax()}); computers touched only once: {(ev_per_comp == 1).sum()}")

    # Whose machines are these?  (computers where U is NOT the dominant user)
    ow = owner.loc[comps, "user"].astype(str)
    foreign = ow[ow != U]
    say(f"- Computers where {U} is NOT the main user: {len(foreign)} of {len(comps)} "
        f"({len(foreign)/len(comps):.0%}); distinct 'owners' of those machines: {foreign.nunique()}")

    # --- daily timeline
    seen = set(); rows = []
    for day, g in d.sort_values("time").groupby("day"):
        cs = set(g["computer"]); new = cs - seen; seen |= cs
        rows.append({"day": day, "events": len(g), "computers": len(cs), "new_computers": len(new),
                     "first_hour": int(g["hour"].min()), "last_hour": int(g["hour"].max())})
    daily = pd.DataFrame(rows).set_index("day")
    say("\n## Daily timeline\n")
    say(daily.to_markdown())

    # --- hour-of-day + regularity
    hours = d.groupby("hour").size().reindex(range(24), fill_value=0)
    say("\n## Time-of-day profile")
    say(f"- Top hours: " + ", ".join(f"{h}h:{v}" for h, v in hours.nlargest(5).items()))
    say(f"- Share of events in quiet hours (23–05): {hours[[23,0,1,2,3,4,5]].sum()/len(d):.1%}")
    secs = (d["time"] % 86400)
    top_sec = secs.value_counts().head(5)
    say(f"- Most common second-of-day values (repeated times could come from a scheduled job): "
        + ", ".join(f"{s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d} ×{n}" for s, n in top_sec.items()))
    gaps = np.diff(np.sort(d["time"].values))
    gaps = gaps[gaps > 0]
    if len(gaps):
        gvc = pd.Series(gaps).value_counts().head(5)
        say(f"- Most common gaps between events (s): " + ", ".join(f"{g}s ×{n}" for g, n in gvc.items()))

    # --- burst anatomy: biggest new-computer day after baseline
    post = daily[daily.index >= BASELINE_DAYS]
    if len(post) and post["new_computers"].max() > 0:
        bday = int(post["new_computers"].idxmax())
        prior = set(d[d["day"] < bday]["computer"])
        b = d[(d["day"] == bday)].sort_values("time")
        bnew = b[~b["computer"].isin(prior)].drop_duplicates("computer")
        say(f"\n## Burst anatomy — day {bday} ({len(bnew)} never-before-seen computers)")
        span = bnew["time"].max() - bnew["time"].min()
        say(f"- New computers reached between {int(bnew['hour'].min())}h and {int(bnew['hour'].max())}h "
            f"({span/60:.0f} min span); median gap between new hosts: "
            f"{np.median(np.diff(bnew['time'].values)) if len(bnew)>1 else 0:.0f}s")
        bt = pd.DataFrame({
            "computer": bnew["computer"].values,
            "t": bnew["time"].values,
            "hh:mm": [f"{(s%86400)//3600:02d}:{(s%3600)//60:02d}" for s in bnew["time"].values],
            "type": [classify(c) for c in bnew["computer"]],
            "users_on_host": [int(comp_users[c]) for c in bnew["computer"]],
            "main_user": [str(owner.loc[c, "user"]) for c in bnew["computer"]],
            "host_new_to_network": [comp_first[c] >= bday * 86400 for c in bnew["computer"]],
            f"{U}_events_on_it_later": [int((d[(d['computer']==c)&(d['day']>bday)]).shape[0]) for c in bnew["computer"]],
        })
        say("- Type of newly reached hosts: " + ", ".join(f"{k}: {v}" for k, v in bt["type"].value_counts().items()))
        say(f"- Hosts that were themselves brand-new to the whole network that day: {int(bt['host_new_to_network'].sum())}")
        say(f"- Hosts never touched again by {U} after the burst: {int((bt[f'{U}_events_on_it_later']==0).sum())}")
        say("\n" + bt.head(40).to_markdown(index=False))
        if len(bt) > 40:
            say(f"\n…{len(bt)-40} more rows")

    # --- peers: other users with the most overlapping computer sets
    others = pairs[pairs["computer"].astype(str).isin(comps) & (pairs["user"].astype(str) != U)]
    others = others[others["computer"].map(comp_users) < 100]  # ignore hubs everyone uses
    peer = others.groupby("user", observed=True)["computer"].nunique().nlargest(8)
    say("\n## Peer accounts (overlap on non-hub computers)")
    say("Accounts that share many of the same machines could be related, but this does not confirm it.\n")
    say(pd.DataFrame({"user": peer.index.astype(str), "shared_computers": peer.values,
                      "their_total_computers": [df.loc[df['user']==u, 'computer'].nunique() for u in peer.index]}
                     ).to_markdown(index=False))

    # --- chart
    fig, ax = plt.subplots(1, 3, figsize=(16, 4))
    # Include days with no activity, so the dashed line is always between days 6 and 7
    all_days = daily[["computers", "new_computers"]].reindex(range(28), fill_value=0)
    all_days.plot(kind="bar", ax=ax[0], color=["#3b6ea5", "#c0504d"])
    ax[0].axvline(BASELINE_DAYS - 0.5, ls="--", c="gray"); ax[0].set_title(f"{U}: computers per day")
    hours.plot(kind="bar", ax=ax[1], color="#3b6ea5"); ax[1].set_title(f"{U}: events by hour")
    ax[2].scatter(d["time"] / 86400, d["computer"].astype("category").cat.codes, s=1, c="#3b6ea5")
    ax[2].set_title(f"{U}: which computer, when"); ax[2].set_xlabel("day"); ax[2].set_ylabel("computer (index)")
    plt.tight_layout(); plt.savefig(os.path.join(OUT, f"deepdive_{U}.png"), dpi=110); plt.close()
    say(f"\n![{U}](deepdive_{U}.png)")

    path = os.path.join(OUT, f"deepdive_{U}.md")
    with open(path, "w") as f:
        f.write("\n".join(L))
    print("\n".join(L)); print(f"\n[saved {path}]\n" + "=" * 80)
