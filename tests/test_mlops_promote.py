"""Tests for the promotion rules, using made-up results."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mlops import settings  # noqa: E402
from mlops.promote import ROUTINE, InvalidResult, decide  # noqa: E402

from attack_simulation import SCENARIOS  # noqa: E402

RULES = settings.load()["promotion"]


def result(recall=0.60, alerts=20.0, **changes):
    values = dict.fromkeys(SCENARIOS, recall)
    values.update({name.replace("_", " "): value for name, value in changes.items()})
    return {"recall": values, "alerts_per_day": alerts}


class PromotionTests(unittest.TestCase):
    def decide(self, candidate, champion=None, interval=(0.5, 3.0), files_valid=True):
        return decide(champion or result(), candidate, interval, files_valid, RULES)

    def assert_only_failed(self, decision, *rules):
        self.assertFalse(decision["promote"])
        self.assertEqual(decision["failed"], list(rules))

    def test_candidate_that_passes_every_rule_is_promoted(self):
        decision = self.decide(result(0.62))
        self.assertTrue(decision["promote"])
        self.assertEqual((decision["failed"], decision["warnings"]), ([], []))
        self.assertAlmostEqual(decision["gain_points"], 2.0)

    def test_results_exactly_on_the_limits_pass(self):
        self.assertTrue(self.decide(result(0.61, alerts=22.0))["promote"])
        # a drop of exactly 3 points, with larger gains for the other types
        self.assertTrue(self.decide(result(0.63, slow=0.57))["promote"])

    def test_equal_and_worse_candidates_are_rejected(self):
        self.assert_only_failed(self.decide(result(0.60)), "average recall is higher")
        self.assert_only_failed(self.decide(result(0.59)), "average recall is higher",
                                "other eight attack types are not worse overall")

    def test_gain_below_one_point_is_rejected(self):
        self.assert_only_failed(self.decide(result(0.6099)), "average recall is higher")

    def test_interval_must_be_above_zero(self):
        for low in (0.0, -0.1):
            with self.subTest(low=low):
                self.assert_only_failed(self.decide(result(0.62), interval=(low, 3.0)), "gain is clear")

    def test_too_many_alerts_are_rejected(self):
        self.assert_only_failed(self.decide(result(0.62, alerts=22.01)), "not too many more alerts")
        self.assert_only_failed(self.decide(result(0.62, alerts=0.1), champion=result(alerts=0.0)),
                                "not too many more alerts")

    def test_large_drop_for_one_attack_type_is_rejected(self):
        decision = self.decide(result(0.65, slow=0.569))
        self.assert_only_failed(decision, "no large drop for one attack type")
        self.assertEqual(decision["large_drops"], ["slow"])

    def test_gain_only_for_routine_accounts_is_rejected(self):
        # The nine-type average rises by more than 1 point, but the other eight types get worse
        decision = self.decide(result(0.599, routine_account=0.80))
        self.assertGreater(decision["gain_points"], 1)
        self.assert_only_failed(decision, "other eight attack types are not worse overall")

    def test_drop_for_routine_accounts_is_only_a_warning(self):
        decision = self.decide(result(0.65, routine_account=0.50))
        self.assertTrue(decision["promote"])
        self.assertEqual(decision["warnings"], ["recall for routine accounts fell by 10.0 points"])

    def test_invalid_files_are_rejected(self):
        self.assert_only_failed(self.decide(result(0.62), files_valid=False), "files are valid")

    def test_missing_or_invalid_results_stop_the_decision(self):
        missing = result(0.62)
        del missing["recall"]["slow"]
        extra = result(0.62)
        extra["recall"]["another type"] = 1.0
        bad = [missing, extra, None, {}, {"recall": result()["recall"]}, result(0.62, slow=float("nan")),
               result(0.62, slow=1.1), result(0.62, slow=None), result(0.62, slow=True),
               result(0.62, alerts=-1), result(0.62, alerts=float("inf")), result(0.62, alerts=None)]
        for value in bad:
            with self.subTest(value=value):
                with self.assertRaises(InvalidResult):
                    self.decide(value)
                with self.assertRaises(InvalidResult):
                    self.decide(result(0.62), champion=value or {"missing": True})
        for interval in (None, (1,), (2, 1), (float("nan"), 1), ("0", 1)):
            with self.subTest(interval=interval), self.assertRaises(InvalidResult):
                self.decide(result(0.62), interval=interval)
        for files_valid in (None, 1, "yes"):
            with self.subTest(files_valid=files_valid), self.assertRaises(InvalidResult):
                self.decide(result(0.62), files_valid=files_valid)

    def test_decision_does_not_change_its_inputs(self):
        champion, candidate = result(), result(0.62)
        before = copy.deepcopy((champion, candidate))
        self.decide(candidate, champion=champion)
        self.assertEqual((champion, candidate), before)

    def test_routine_account_name_matches_the_simulation(self):
        self.assertIn(ROUTINE, SCENARIOS)
        self.assertEqual(len(SCENARIOS), 9)


if __name__ == "__main__":
    unittest.main()
