"""Tests for the champion score checksums. They use made-up scores and never load a model."""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mlops import champion  # noqa: E402

ROUNDED = f"scores_rounded_{champion.DECIMALS}_sha256"


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.keys = pd.DataFrame({"u": [1, 2, 3, 1], "day": [42, 42, 42, 43]})
        self.scores = np.array([0.1, 0.7, -9.5, 0.6])

    def summary(self, scores=None, keys=None, limit=0.5):
        return champion.summary(self.keys if keys is None else keys,
                                self.scores if scores is None else scores, limit)

    def test_alerts_are_scores_above_the_limit(self):
        result = self.summary()
        self.assertEqual(result["alerts"], 2)
        self.assertEqual(champion.alert_ids(self.keys, self.scores, 0.5), ["U1-day43", "U2-day42"])
        self.assertEqual(result["user_days"], 4)

    def test_the_same_scores_give_the_same_summary(self):
        self.assertEqual(self.summary(), self.summary(self.scores.copy()))

    def test_a_tiny_difference_changes_only_the_exact_checksum(self):
        changed = self.summary(np.nextafter(self.scores, 1))
        self.assertNotEqual(changed["scores_sha256"], self.summary()["scores_sha256"])
        self.assertEqual(changed[ROUNDED], self.summary()[ROUNDED])
        self.assertEqual(changed["alerts_sha256"], self.summary()["alerts_sha256"])

    def test_a_larger_difference_changes_both_checksums(self):
        changed = self.summary(self.scores + 1e-6)
        self.assertNotEqual(changed[ROUNDED], self.summary()[ROUNDED])

    def test_scores_for_different_user_days_do_not_match(self):
        keys = self.keys.assign(u=[1, 2, 4, 1])
        self.assertNotEqual(self.summary(keys=keys)["scores_sha256"], self.summary()["scores_sha256"])

    def test_a_different_alert_limit_changes_the_alerts(self):
        self.assertNotEqual(self.summary(limit=0.65)["alerts_sha256"], self.summary()["alerts_sha256"])


if __name__ == "__main__":
    unittest.main()
