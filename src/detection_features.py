"""
Features for the anomaly detectors. See docs/EVALUATION_PLAN.md.

Computer owners, hubs, routine accounts, first-use dates and user history for a day come
ONLY from earlier days. The same code is used for training, validation, testing and
simulated attacks. Simulated attacks never change the reference data.

Input: one row per user (u), computer (c) and day, with these columns:
  n      logins
  night  logins at hours 23 and 0-5
  off    logins before hour 7 or from hour 19
  hours  hours with activity, using one bit for each hour

Likely owner: the user with most of a computer's logins on earlier days, if there is enough
evidence. Otherwise, the owner is unknown. This is an estimate, not an ownership record.
"""
import numpy as np
import pandas as pd

HUB_USERS = 100
ROUTINE_COMPUTERS = 20
MIN_HISTORY = 5           # earlier active days needed to identify a routine account
OWNER_MIN_LOGINS = 10
OWNER_MIN_SHARE = 0.5     # the owner's share must be ABOVE this
NEVER = 9999              # this user-computer pair or computer has not been seen
AFFINITY_LIMITS = (0.02, 0.05, 0.10)

OWNERSHIP = {             # options compared in the evaluation plan
    "A none": [],
    "B foreign": ["new_foreign"],
    "C both": ["new_foreign", "new_unknown_owner"],
    "D strength": ["owner_strength"],
}
ACCESS = ["computers", "new_computers", "new_single_touch", "new_to_network", "new_unmanaged",
          "new_foreign", "new_unknown_owner", "owner_strength"]
CONTEXT = ["log_events", "hours_active", "night_share", "hub_share"]
RATIOS = ["computers_vs_own_avg", "new_vs_own_avg"]


def feature_list(version, ownership):
    """Return the features used by v1, v2 or v3."""
    access = ["computers", "new_computers", "new_single_touch", *OWNERSHIP[ownership], "new_to_network"]
    if version == "v3":
        access.append("new_unmanaged")
    prefix = {"v1": "log_", "v2": "dev_", "v3": "dev_"}[version]
    return CONTEXT + [prefix + c for c in access] + RATIOS


def ueba_features(limit):
    """Return the features used by the second UEBA detector."""
    return ["log_events", "computers", "new_computers", low_affinity(limit), "frac_off_hours", "affinity_min",
            "affinity_mean", "rare_computers", "z_events", "z_computers", "z_new", "is_weekend"]


def low_affinity(limit):
    return f"new_low_affinity_{round(limit * 100):02d}"


class References:
    """What was known before each day. Index [day, ...] uses only days before `day`."""

    def __init__(self, pairs, min_logins=OWNER_MIN_LOGINS, min_share=OWNER_MIN_SHARE):
        if min_share < 0.5:
            raise ValueError("min_share must be at least 0.5, so there can be only one owner")
        self.n_days = int(pairs["day"].max()) + 2  # includes the day after the last one
        self.n_users, self.n_computers = int(pairs["u"].max()) + 1, int(pairs["c"].max()) + 1
        u, c, day = (pairs[x].to_numpy(np.int64) for x in ("u", "c", "day"))
        n = pairs["n"].to_numpy(np.float64)

        # One entry per user-computer pair, with the first day it was used
        key = u * self.n_computers + c
        self.pair_key, index = np.unique(key, return_inverse=True)
        self.pair_first = np.full(len(self.pair_key), NEVER)
        np.minimum.at(self.pair_first, index, day)
        self.pair_u, self.pair_c = self.pair_key // self.n_computers, self.pair_key % self.n_computers
        self.computer_first = np.full(self.n_computers, NEVER)
        np.minimum.at(self.computer_first, c, day)

        # Number of different users on each computer before each day
        shape = (self.n_days, self.n_computers)
        self.users_before = np.zeros(shape, np.int32)
        np.add.at(self.users_before, (self.pair_first + 1, self.pair_c), 1)
        self.users_before = self.users_before.cumsum(axis=0)
        self.hub = self.users_before >= HUB_USERS

        # Likely owner before each day. 0 = unknown (LANL user numbers start at 1).
        self.owner = np.zeros(shape, np.int32)
        self.owner_share = np.zeros(shape, np.float32)
        order = np.argsort(day, kind="stable")
        bounds = np.searchsorted(day[order], np.arange(self.n_days + 1))
        so_far = np.zeros(len(self.pair_key))
        for d in range(self.n_days):
            total = np.bincount(self.pair_c, weights=so_far, minlength=self.n_computers)[self.pair_c]
            share = np.divide(so_far, total, out=np.zeros_like(so_far), where=total > 0)
            known = (total >= min_logins) & (share > min_share)
            self.owner[d, self.pair_c[known]] = self.pair_u[known]
            self.owner_share[d, self.pair_c[known]] = share[known]
            rows = order[bounds[d]:bounds[d + 1]]  # add this day only AFTER its references are set
            np.add.at(so_far, index[rows], n[rows])

        # Routine accounts before each day, and the computers they had already used
        daily = np.full((self.n_users, self.n_days), np.nan)
        counts = pairs.groupby(["u", "day"]).size()
        daily[counts.index.get_level_values(0), counts.index.get_level_values(1)] = counts.to_numpy()
        busy = np.flatnonzero(np.nanmax(np.nan_to_num(daily), axis=1) >= ROUTINE_COMPUTERS)
        self.routine = np.zeros((self.n_days, self.n_users), bool)
        self.managed = np.zeros(shape, bool)
        for d in range(1, self.n_days):
            past = daily[busy, :d]
            enough = np.isfinite(past).sum(axis=1) >= MIN_HISTORY
            if enough.any():
                self.routine[d, busy[enough]] = np.nanmedian(past[enough], axis=1) >= ROUTINE_COMPUTERS
            used = (self.pair_first < d) & self.routine[d, self.pair_u]
            self.managed[d, self.pair_c[used]] = True

    def first_use(self, u, c):
        """First day each user used each computer, or NEVER."""
        key = np.asarray(u, np.int64) * self.n_computers + np.asarray(c, np.int64)
        i = np.minimum(np.searchsorted(self.pair_key, key), len(self.pair_key) - 1)
        return np.where(self.pair_key[i] == key, self.pair_first[i], NEVER)


def daily_features(rows, refs, affinity=None):
    """Create one row per (key, day), without comparisons to earlier days.

    `key` identifies a history. Real activity uses the user number, and each simulated attack
    has its own key. There can be only one row per key, computer and day.
    `affinity(u, c, day)` returns ALS scores and is needed only for UEBA and Rule 2.
    """
    rows = rows.sort_values(["key", "day"], kind="stable")
    key, u, c, day = (rows[x].to_numpy(np.int64) for x in ("key", "u", "c", "day"))
    n, night, off = (rows[x].to_numpy(np.float64) for x in ("n", "night", "off"))
    start = np.flatnonzero(np.r_[True, (key[1:] != key[:-1]) | (day[1:] != day[:-1])])
    size = np.diff(np.r_[start, len(key)])

    def total(x):
        return np.add.reduceat(x.astype(np.float64), start)

    new = (refs.first_use(u, c) >= day) & (day > 0)
    hub, owner = refs.hub[day, c], refs.owner[day, c]
    foreign = new & ~hub & (owner != 0) & (owner != u)
    events = total(n)
    hours = np.bitwise_or.reduceat(rows["hours"].to_numpy(np.int64), start)
    out = pd.DataFrame({
        "key": key[start], "u": u[start], "day": day[start],
        "events": events,
        "log_events": np.log1p(events),
        "hours_active": np.bitwise_count(hours).astype(float),
        "night_share": total(night) / events,
        "hub_share": total(n * hub) / events,
        "computers": size.astype(float),
        "new_computers": total(new),
        "new_single_touch": total(new & (n <= 2)),
        "new_to_network": total(new & (refs.computer_first[c] >= day)),
        "new_unmanaged": total(new & ~refs.managed[day, c]),
        "new_foreign": total(foreign),
        "new_unknown_owner": total(new & ~hub & (owner == 0)),
        "owner_strength": total(foreign * refs.owner_share[day, c]),
        "frac_off_hours": total(off) / events,
        "rare_computers": total(refs.users_before[day, c] <= 1),
        "is_weekend": (day[start] % 7 >= 5).astype(float),
        "routine": refs.routine[day[start], u[start]],
    })
    if affinity is not None:
        score = affinity(u, c, day)
        out["affinity_min"] = np.minimum.reduceat(score, start)
        out["affinity_mean"] = total(score) / size
        for limit in AFFINITY_LIMITS:
            out[low_affinity(limit)] = total(new & (score < limit))
    return out


def add_history(days):
    """Compare each day with the same key's earlier active days."""
    f = days.sort_values(["key", "day"], kind="stable").reset_index(drop=True)
    by_key = f.groupby("key", sort=False)
    previous = by_key.cumcount().to_numpy(float)  # number of earlier active days
    history = f[["key"]].copy()

    def earlier(x, weight=None):
        """Return the count, sum and sum of squares of earlier values."""
        w = np.ones(len(x)) if weight is None else weight
        for name, value in (("k", w), ("s", w * x), ("q", w * x * x)):
            history[name] = value
        total = history.groupby("key", sort=False)[["k", "s", "q"]].cumsum().to_numpy()
        return (total - history[["k", "s", "q"]].to_numpy()).T

    for col in ACCESS:
        x = f[col].to_numpy(float)
        _, s, q = earlier(x)
        mean = np.divide(s, previous, out=np.full(len(x), np.nan), where=previous > 0)
        var = (q - previous * np.nan_to_num(mean) ** 2) / np.maximum(previous - 1, 1)
        z = (x - mean) / (np.sqrt(np.maximum(var, 0)) + 1)
        z = np.where(previous > 0, z, x)  # no history: use today's value
        f["dev_" + col] = np.sign(z) * np.log1p(np.abs(z))
        f["log_" + col] = np.log1p(x)
        if col in ("computers", "new_computers"):
            name = RATIOS[0] if col == "computers" else RATIOS[1]
            f[name] = x / (np.where(previous > 0, mean, x) + 1)

    # UEBA: day 0 is left out, because no computer is counted as new on that day
    after_first = (f["day"].to_numpy() > 0).astype(float)
    for col, name in (("log_events", "z_events"), ("computers", "z_computers"), ("new_computers", "z_new")):
        x = f[col].to_numpy(float)
        k, s, q = earlier(x, after_first)
        mean = np.divide(s, k, out=np.zeros(len(x)), where=k > 0)
        var = (q - k * mean ** 2) / np.maximum(k - 1, 1)
        std = np.where(k > 1, np.maximum(np.sqrt(np.maximum(var, 0)), 0.5), 1.0)
        f[name] = np.where(k > 0, (x - mean) / std, 0.0)  # no history: cannot be compared
    f["previous_days"] = previous
    return f


def real_rows(pairs):
    """Use each user's real activity as one history."""
    return pairs.assign(key=pairs["u"])
