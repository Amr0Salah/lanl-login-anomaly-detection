"""Small made-up login data for tests. It contains no LANL data."""
import numpy as np
import pandas as pd

ORDINARY, ROUTINE = 110, 3   # more than 100 users share computer 1, so it becomes a hub
OWN, POOL = 4, 45            # computers for each ordinary user and each routine account
DAYS = 70


def make_pairs(seed=0):
    """Return one row for each user, computer and day, like pair_days.parquet."""
    rng = np.random.default_rng(seed)
    first_routine = 2 + ORDINARY * OWN
    rows = []
    for u in range(1, ORDINARY + ROUTINE + 1):
        routine = u > ORDINARY
        if routine:
            start = first_routine + (u - ORDINARY - 1) * POOL
            own = np.arange(start, start + POOL)
        else:
            own = np.arange(2 + (u - 1) * OWN, 2 + u * OWN)
        for day in range(DAYS):
            if day % 7 >= 5 and rng.random() < 0.8:
                continue  # most users are not active at weekends
            used = [1, *rng.choice(own, size=25 if routine else int(rng.integers(1, OWN + 1)), replace=False)]
            if not routine and rng.random() < 0.05:
                used.append(int(rng.integers(2, first_routine)))  # sometimes use another user's computer
            for c in dict.fromkeys(int(c) for c in used):
                hours = rng.integers(8, 18, int(rng.integers(1, 8)))
                rows.append((u, c, len(hours), 0, 0, int(np.bitwise_or.reduce(1 << hours)), day))
    return pd.DataFrame(rows, columns=["u", "c", "n", "night", "off", "hours", "day"])
