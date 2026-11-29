"""Tests for case records and training data rules."""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from triage_log import check_log, clean_for_training, new_cases, summary  # noqa: E402

REVIEWED = {"reason": "Checked", "reviewer": "Analyst A", "review_date": "2026-11-30"}


def make_log(*decisions):
    rows = pd.DataFrame({"user": [f"U{i + 1}" for i in range(len(decisions))], "day": 5, "score": 0.7})
    log = new_cases(rows, "model alert", "v3-test")
    for i, changes in enumerate(decisions):
        for column, value in changes.items():
            log.loc[i, column] = value
    return log


class CheckTests(unittest.TestCase):
    def test_new_cases_are_open_and_valid(self):
        log = make_log({}, {})
        self.assertEqual(set(log["decision"]), {"Open"})
        self.assertEqual(check_log(log), [])

    def test_malicious_needs_a_different_second_reviewer(self):
        base = {"decision": "Malicious", **REVIEWED}
        self.assertEqual(len(check_log(make_log(base))), 1)
        self.assertEqual(len(check_log(make_log({**base, "second_reviewer": " analyst a "}))), 1)
        self.assertEqual(check_log(make_log({**base, "second_reviewer": "Analyst B"})), [])

    def test_decisions_need_a_reason_reviewer_and_date(self):
        for column in REVIEWED:
            log = make_log({"decision": "Harmless", **REVIEWED, column: " "})
            self.assertEqual(len(check_log(log)), 1, column)

    def test_unknown_and_repeated_cases_are_reported(self):
        self.assertTrue(check_log(make_log({"decision": "Suspicious"})))
        log = make_log({})
        self.assertTrue(check_log(pd.concat([log, log])))
        self.assertTrue(check_log(log.drop(columns="reviewer")))


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.pairs = pd.DataFrame([(u, c, d, 1) for u in (1, 2, 3, 4) for c in (7, 8) for d in (4, 5)],
                                  columns=["u", "c", "day", "n"])
        self.log = make_log({"decision": "Malicious", **REVIEWED, "second_reviewer": "Analyst B"},
                            {"decision": "Unclear", **REVIEWED}, {"decision": "Harmless", **REVIEWED}, {})

    def test_only_malicious_and_unclear_days_are_left_out(self):
        before = self.pairs.copy()
        kept = set(map(tuple, clean_for_training(self.pairs, self.log)[["u", "day"]].drop_duplicates().to_numpy()))
        self.assertEqual(kept, {(1, 4), (2, 4), (3, 4), (3, 5), (4, 4), (4, 5)})
        pd.testing.assert_frame_equal(self.pairs, before)  # the original data is not changed

    def test_open_cases_with_high_scores_are_kept(self):
        log = make_log({"score": 0.99})
        self.assertEqual(len(clean_for_training(self.pairs, log)), len(self.pairs))

    def test_an_invalid_log_cannot_be_used(self):
        with self.assertRaises(ValueError):
            clean_for_training(self.pairs, make_log({"decision": "Malicious", **REVIEWED}))


class SummaryTests(unittest.TestCase):
    def test_measures_without_decisions_are_not_available(self):
        result = summary(make_log({}, {}))
        self.assertIsNone(result["precision"])
        self.assertIsNone(result["unclear_rate"])
        self.assertEqual(result["review_coverage"], 0)

    def test_random_samples_do_not_change_precision(self):
        log = make_log({"decision": "Malicious"}, {"decision": "Harmless"}, {"decision": "Unclear"}, {})
        sample = make_log({"decision": "Malicious"}).assign(source="random sample: at least 2 new computers")
        result = summary(pd.concat([log, sample]))
        self.assertEqual((result["precision"], result["other_cases"]), (0.5, 1))
        self.assertAlmostEqual(result["unclear_rate"], 1 / 3)
        self.assertEqual(result["review_coverage"], 0.75)


if __name__ == "__main__":
    unittest.main()
