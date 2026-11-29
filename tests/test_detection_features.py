"""
Tests for owners, reference data and user history.

Run: .venv/bin/python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from detection_features import (  # noqa: E402
    OWNERSHIP, References, add_history, daily_features, feature_list, real_rows)


def make_pairs(*rows):
    """Each row is (user, computer, day, logins)."""
    df = pd.DataFrame(rows, columns=["u", "c", "day", "n"])
    return df.assign(night=0, off=0, hours=1 << 9)


def features(pairs, refs=None):
    return daily_features(real_rows(pairs), refs or References(pairs)).set_index(["u", "day"])


class OwnerTests(unittest.TestCase):
    def test_another_likely_owner(self):
        row = features(make_pairs((1, 50, 0, 20), (2, 60, 0, 5), (2, 50, 3, 1))).loc[(2, 3)]
        self.assertEqual((row["new_foreign"], row["new_unknown_owner"]), (1, 0))
        self.assertAlmostEqual(row["owner_strength"], 1.0)

    def test_computer_with_no_earlier_activity_has_unknown_owner(self):
        row = features(make_pairs((2, 60, 0, 5), (2, 50, 3, 1))).loc[(2, 3)]
        self.assertEqual((row["new_foreign"], row["new_unknown_owner"], row["new_to_network"]), (0, 1, 1))

    def test_too_few_logins_means_unknown_owner(self):
        self.assertEqual(References(make_pairs((1, 50, 0, 9))).owner[1, 50], 0)
        self.assertEqual(References(make_pairs((1, 50, 0, 10))).owner[1, 50], 1)

    def test_tie_means_unknown_owner(self):
        self.assertEqual(References(make_pairs((1, 50, 0, 20), (2, 50, 0, 20))).owner[1, 50], 0)

    def test_no_majority_means_unknown_owner(self):
        refs = References(make_pairs((1, 50, 0, 10), (2, 50, 0, 6), (3, 50, 0, 5)))
        self.assertEqual(refs.owner[1, 50], 0)  # user 1 has the most logins, but only 10 of 21

    def test_share_limit_can_be_stricter(self):
        pairs = make_pairs((1, 50, 0, 15), (2, 50, 0, 5))
        self.assertEqual(References(pairs).owner[1, 50], 1)
        self.assertEqual(References(pairs, min_share=0.8).owner[1, 50], 0)

    def test_share_limit_cannot_allow_two_owners(self):
        with self.assertRaises(ValueError):
            References(make_pairs((1, 50, 0, 20)), min_share=0.4)

    def test_same_day_and_later_logins_do_not_change_owner(self):
        before = make_pairs((1, 50, 0, 20), (2, 60, 0, 5))
        after = make_pairs((1, 50, 0, 20), (2, 60, 0, 5), (2, 50, 3, 999), (3, 50, 4, 9999))
        self.assertEqual(References(after).owner[3, 50], 1)
        self.assertEqual(References(before).owner[1, 50], References(after).owner[1, 50])
        self.assertEqual(References(after).owner[4, 50], 2)  # day 3 counts from day 4
        row = features(after).loc[(2, 3)]
        self.assertEqual((row["new_foreign"], row["new_unknown_owner"]), (1, 0))

    def test_every_new_non_hub_computer_has_another_or_unknown_owner(self):
        rng = np.random.default_rng(0)
        pairs = make_pairs(*{(int(u), int(c), int(d)): (int(u), int(c), int(d), int(n)) for u, c, d, n in zip(
            rng.integers(1, 30, 900), rng.integers(1, 80, 900), rng.integers(0, 12, 900), rng.integers(1, 30, 900)
        )}.values())
        f = features(pairs)  # no computer here can become a hub
        np.testing.assert_array_equal(f["new_foreign"] + f["new_unknown_owner"], f["new_computers"])

    def test_hubs_are_not_counted(self):
        many = [(u, 50, 0, 1) for u in range(1, 101)]
        pairs = make_pairs(*many, (200, 60, 0, 5), (200, 50, 3, 1))
        row = features(pairs).loc[(200, 3)]
        self.assertEqual((row["new_computers"], row["new_foreign"], row["new_unknown_owner"]), (1, 0, 0))
        self.assertEqual(row["hub_share"], 1.0)

    def test_computer_becomes_a_hub_only_on_the_next_day(self):
        refs = References(make_pairs(*[(u, 50, 2, 1) for u in range(1, 101)]))
        self.assertFalse(refs.hub[2, 50])
        self.assertTrue(refs.hub[3, 50])


class ReferenceTests(unittest.TestCase):
    def test_routine_account_uses_only_earlier_days(self):
        rows = [(1, c, d, 1) for d in range(5) for c in range(100, 125)] + [(1, 100, 5, 1), (2, 1, 6, 1)]
        refs = References(make_pairs(*rows))
        self.assertFalse(refs.routine[4, 1])  # only four earlier days
        self.assertTrue(refs.routine[5, 1])   # five earlier days; day 5 is not included
        self.assertFalse(refs.managed[4, 110])
        self.assertTrue(refs.managed[5, 110])

    def test_attack_rows_do_not_change_references(self):
        pairs = make_pairs((1, 50, 0, 20), (2, 60, 0, 5), (2, 60, 3, 5))
        refs = References(pairs)
        saved = {k: v.copy() for k, v in vars(refs).items() if isinstance(v, np.ndarray)}
        attack = pd.concat([pairs[(pairs.u == 2) & (pairs.day == 3)], make_pairs((2, 50, 3, 5000))]).assign(key=99)
        row = daily_features(attack, refs).iloc[0]
        self.assertEqual((row["new_computers"], row["new_foreign"]), (1, 1))
        for name, value in saved.items():
            np.testing.assert_array_equal(getattr(refs, name), value, err_msg=name)

    def test_future_days_do_not_change_earlier_features(self):
        rng = np.random.default_rng(1)
        unique = {(int(u), int(c), int(d)): (int(u), int(c), int(d), int(n)) for u, c, d, n in zip(
            rng.integers(1, 40, 3000), rng.integers(1, 120, 3000), rng.integers(0, 20, 3000), rng.integers(1, 40, 3000))}
        pairs = make_pairs(*unique.values())
        early = pairs[pairs["day"] < 12]

        def build(p):
            f = add_history(daily_features(real_rows(p), References(p)))
            return f[f["day"] < 12].reset_index(drop=True)

        full, cut = build(pairs), build(early)
        # Whether a pair or computer is new on a day depends only on that day and earlier days
        pd.testing.assert_frame_equal(full, cut)


class HistoryTests(unittest.TestCase):
    def test_deviation_uses_only_earlier_days(self):
        days = [2, 4, 3]  # number of computers on days 0, 1 and 2
        rows = [(1, c, d, 1) for d, k in enumerate(days) for c in range(1, k + 1)]
        f = add_history(daily_features(real_rows(make_pairs(*rows)), References(make_pairs(*rows))))
        self.assertAlmostEqual(f["dev_computers"][0], np.log1p(2))  # no history: uses today's value
        self.assertAlmostEqual(f["dev_computers"][1], np.log1p(2))  # (4 - 2) / (0 + 1)
        self.assertAlmostEqual(f["dev_computers"][2], 0.0)          # 3 is the average of 2 and 4
        self.assertAlmostEqual(f["computers_vs_own_avg"][2], 3 / 4)

    def test_each_history_is_separate(self):
        pairs = make_pairs((1, 5, 0, 1), (1, 5, 1, 1), (2, 6, 1, 1))
        f = add_history(daily_features(real_rows(pairs), References(pairs)))
        self.assertEqual(f.set_index(["u", "day"])["previous_days"].to_dict(), {(1, 0): 0, (1, 1): 1, (2, 1): 0})


class FeatureListTests(unittest.TestCase):
    def test_ownership_features_match_the_option(self):
        self.assertEqual(len(feature_list("v3", "B foreign")), 12)
        self.assertEqual(len(feature_list("v1", "B foreign")), 11)
        for option, names in OWNERSHIP.items():
            self.assertEqual(len(feature_list("v3", option)), 11 + len(names))
            for name in names:
                self.assertIn("dev_" + name, feature_list("v3", option))
                self.assertIn("log_" + name, feature_list("v1", option))


if __name__ == "__main__":
    unittest.main()
