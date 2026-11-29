"""
Simulated attacks for the evaluation. See docs/EVALUATION_PLAN.md, section 5.

Attacks add logins to a real user's active day. They never change the reference data or the
scores of real user-days. Features are calculated using the same code as for real activity.
"""
import numpy as np
import pandas as pd

from detection_features import NEVER, add_history, daily_features

PER_SEED = 50
BURSTS = (3, 5, 10, 20)
SCENARIOS = [*[f"burst {k}" for k in BURSTS], "routine account", "popular computers",
             "one new computer", "slow", "familiar computers at night"]
NIGHT_HOURS = np.array([23, 0, 1, 2, 3, 4, 5])
MAX_ORDINARY_COMPUTERS = 19
MIN_PREVIOUS_DAYS = 5


class AttackSimulator:
    def __init__(self, pairs, days, refs, first_day, last_day):
        """`days` is the output of daily_features() for real activity, up to last_day."""
        self.refs = refs
        self.first_day, self.last_day = first_day, last_day
        self.base = days.sort_values(["u", "day"]).reset_index(drop=True)
        self.base_start = self.base["u"].searchsorted(np.arange(refs.n_users + 1))
        self.pairs = pairs.sort_values(["u", "day"]).reset_index(drop=True)
        self.pair_start = self.pairs["u"].searchsorted(np.arange(refs.n_users + 1))

        # Earlier active days and earlier night share for each user-day
        g = self.base.groupby("u", sort=False)
        night = self.base["events"] * self.base["night_share"]
        earlier_events = g["events"].cumsum() - self.base["events"]
        earlier_night = night.groupby(self.base["u"], sort=False).cumsum() - night
        table = self.base[["u", "day", "computers", "routine"]].copy()
        table["previous"] = g.cumcount()
        table["night_before"] = np.where(earlier_events > 0, earlier_night / earlier_events.clip(lower=1), np.nan)
        table = table[table["day"].between(first_day, last_day) & (table["day"] % 7 < 5)]
        self.routine = table[table["routine"]]
        self.ordinary = table[~table["routine"] & (table["computers"] <= MAX_ORDINARY_COMPUTERS)
                              & (table["previous"] >= MIN_PREVIOUS_DAYS)]

    # ------------------------------------------------------------ choosing users and computers
    @staticmethod
    def _victims(table, rng):
        """Choose one random user-day for each account, up to PER_SEED accounts."""
        return table.iloc[rng.permutation(len(table))].drop_duplicates("u").head(PER_SEED)

    def _used(self, u, day):
        """Computers the user has used up to and including this day."""
        r = self.refs
        a, b = np.searchsorted(r.pair_key, [u * r.n_computers, (u + 1) * r.n_computers])
        return r.pair_c[a:b][r.pair_first[a:b] <= day]

    def _new_computers(self, u, day, k, rng, popular=False, exclude=()):
        users = self.refs.users_before[day].astype(float)
        weight = users.copy() if popular else ((users >= 1) & (users <= 9)).astype(float)
        weight[self._used(u, day)] = 0
        weight[list(exclude)] = 0
        return rng.choice(len(weight), size=k, replace=False, p=weight / weight.sum())

    @staticmethod
    def _logins(u, day, c, hours):
        """Create one row for one computer, with one login for each hour in `hours`."""
        hours = np.asarray(hours)
        return {"u": int(u), "day": int(day), "c": int(c), "n": len(hours),
                "night": int(np.isin(hours, NIGHT_HOURS).sum()),
                "off": int(((hours < 7) | (hours >= 19)).sum()),
                "hours": int(np.bitwise_or.reduce(1 << hours))}

    # ------------------------------------------------------------ scenarios
    def make(self, scenario, seed):
        """Return the added logins. `attack` numbers each simulated attack."""
        rng = np.random.default_rng([seed, SCENARIOS.index(scenario)])
        rows = []

        def add(attack, *args):
            rows.append({"attack": attack, **self._logins(*args)})

        if scenario.startswith("burst") or scenario == "routine account":
            routine = scenario == "routine account"
            k = 10 if routine else int(scenario.split()[1])
            for i, v in enumerate(self._victims(self.routine if routine else self.ordinary, rng).itertuples()):
                hour = rng.integers(9, 16)
                for c in self._new_computers(v.u, v.day, k, rng):
                    add(i, v.u, v.day, c, np.full(rng.integers(1, 3), hour))

        elif scenario == "popular computers":
            for i, v in enumerate(self._victims(self.ordinary, rng).itertuples()):
                for c in self._new_computers(v.u, v.day, 3, rng, popular=True):
                    add(i, v.u, v.day, c, rng.integers(9, 17, rng.integers(1, 4)))

        elif scenario == "one new computer":
            for i, v in enumerate(self._victims(self.ordinary, rng).itertuples()):
                c = self._new_computers(v.u, v.day, 1, rng)[0]
                add(i, v.u, v.day, c, rng.integers(9, 17, rng.integers(1, 3)))

        elif scenario == "slow":
            active = {u: g.to_numpy() for u, g in self.ordinary.groupby("u")["day"]}
            order = self.ordinary.iloc[rng.permutation(len(self.ordinary))]
            chosen = set()
            for v in order.itertuples():
                days = active[v.u]
                days = days[(days >= v.day) & (days <= v.day + 6)][:5]
                if v.u in chosen or len(days) < 3:
                    continue
                targets = []
                for day in days:
                    # do not choose a computer the user really uses on any of these days
                    real = self._used(v.u, days[-1])
                    c = self._new_computers(v.u, day, 1, rng, exclude=[*targets, *real])[0]
                    targets.append(c)
                    add(len(chosen), v.u, day, c, rng.integers(9, 17, rng.integers(1, 3)))
                chosen.add(v.u)
                if len(chosen) == PER_SEED:
                    break

        elif scenario == "familiar computers at night":
            for i, v in enumerate(self._victims(self.ordinary[self.ordinary["night_before"] < 0.05], rng).itertuples()):
                known = self._used(v.u, v.day - 1)
                targets = rng.choice(known, size=min(3, len(known)), replace=False)
                for c, n in zip(targets, rng.multinomial(20, np.full(len(targets), 1 / len(targets)))):
                    if n:
                        add(i, v.u, v.day, c, rng.choice(NIGHT_HOURS, n))
        else:
            raise ValueError(f"unknown scenario: {scenario}")
        return pd.DataFrame(rows)

    # ------------------------------------------------------------ features
    def features(self, added, affinity=None):
        """Return one feature row for each attacked user-day."""
        attacked = added[["attack", "u", "day"]].drop_duplicates()
        real = attacked.merge(self.pairs, on=["u", "day"])  # the user's real activity that day
        both = pd.concat([real, added], ignore_index=True)
        rows = both.groupby(["attack", "u", "day", "c"], as_index=False).agg(
            n=("n", "sum"), night=("night", "sum"), off=("off", "sum"),
            hours=("hours", lambda x: np.bitwise_or.reduce(x.to_numpy())))
        changed = daily_features(rows.rename(columns={"attack": "key"}), self.refs, affinity)

        # Use the same user's real earlier days, plus earlier attacked days in slow attacks
        history = []
        for (attack, u), days in attacked.groupby(["attack", "u"])["day"]:
            past = self.base.iloc[self.base_start[u]:self.base_start[u + 1]]
            past = past[(past["day"] < days.max()) & ~past["day"].isin(days)]
            history.append(past.assign(key=attack))
        f = add_history(pd.concat([*history, changed], ignore_index=True)[changed.columns])
        f = f.rename(columns={"key": "attack"}).merge(attacked, on=["attack", "u", "day"])
        assert len(f) == len(attacked)
        return f

    def check(self, scenario, added):
        """Stop if the added logins break the rules in the plan."""
        assert added["day"].between(self.first_day, self.last_day).all()
        assert (added["day"] % 7 < 5).all()
        assert added.groupby("u")["attack"].nunique().max() == 1
        assert added["attack"].nunique() <= PER_SEED
        first = self.refs.first_use(added["u"], added["c"])
        if scenario == "familiar computers at night":
            assert (first < added["day"]).all() and (added["night"] == added["n"]).all()
            assert (added.groupby("attack")["n"].sum() == 20).all()
        else:
            assert (first > added["day"]).all() and (first <= NEVER).all()
            assert not added.duplicated(["attack", "c"]).any()
