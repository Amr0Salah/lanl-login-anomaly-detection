"""Tests for the MLOps settings."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mlops import settings  # noqa: E402


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.settings = copy.deepcopy(settings.load())

    def assert_problem(self, text):
        problems = settings.check(self.settings)
        self.assertTrue(any(text in p for p in problems), problems)

    def test_rules_and_benchmark_match_the_approved_plan(self):
        # If an approved change is made, also update the plan and its change log
        self.assertEqual(self.settings["promotion"], {
            "minimum_gain_points": 1.0,
            "minimum_gain_without_routine_accounts_points": 0.0,
            "confidence_level_percent": 95,
            "interval_must_be_above_points": 0.0,
            "maximum_alert_increase_percent": 10.0,
            "maximum_drop_for_one_attack_type_points": 3.0,
            "maximum_attempts": 10,
        })
        self.assertEqual(self.settings["benchmark"], {
            "id": "phase1-days-56-69",
            "history_days": [0, 6],
            "limit_days": [42, 55],
            "comparison_days": [56, 69],
            "attack_seeds": list(range(2000, 2010)),
            "alert_limit_percent": 0.5,
            "other_alert_limits_percent": [0.1, 1.0],
            "bootstrap_samples": 2000,
        })

    def test_all_three_approved_candidates_are_valid(self):
        for change in ({}, {"features": [f for f in settings.V3_FEATURES if f != "dev_new_to_network"]},
                       {"minimum_new_computers": 3}):
            candidate = {**self.settings["candidate"], "training_days": [7, 41], **change}
            self.assertEqual(settings.check({**self.settings, "candidate": candidate}), [])

    def test_days_after_69_are_blocked(self):
        for part, name in (("benchmark", "comparison_days"), ("benchmark", "limit_days"),
                           ("candidate", "training_days")):
            with self.subTest(name):
                self.settings = copy.deepcopy(settings.load())
                self.settings[part][name][1] = 70
                self.assert_problem(f"{name}: days after 69 are blocked")

    def test_periods_cannot_overlap(self):
        for part, name, days, text in (
                ("candidate", "training_days", [6, 41], "history_days must end before training_days"),
                ("candidate", "training_days", [7, 42], "training_days must end before limit_days"),
                ("benchmark", "comparison_days", [55, 69], "limit_days must end before comparison_days")):
            with self.subTest(text):
                self.settings = copy.deepcopy(settings.load())
                self.settings[part][name] = days
                self.assert_problem(text)

    def test_periods_must_be_valid(self):
        for days in ([41, 7], [7], [7, 41.0], [True, 41], [-1, 41], "7-41", None):
            with self.subTest(days=days):
                self.settings["candidate"]["training_days"] = days
                self.assert_problem("training_days: must be [first day, last day]")

    def test_used_and_repeated_attack_seeds_are_blocked(self):
        for seeds, text in (([100], "cannot be used"), ([1019], "cannot be used"), ([2000, 2000], "more than once")):
            with self.subTest(seeds=seeds):
                self.settings["benchmark"]["attack_seeds"] = seeds
                self.assert_problem(text)

    def test_candidate_must_use_v3_seed_0_and_known_features(self):
        for name, value, text in (("model", "v2", "must be v3"), ("seed", 1, "seed must be 0"),
                                  ("seed", False, "seed must be 0"),
                                  ("features", ["not_a_feature"], "unknown features"),
                                  ("features", ["log_events", "log_events"], "more than once"),
                                  ("features", [], "list of names"), ("features", [["log_events"]], "list of names"),
                                  ("minimum_new_computers", -1, "0 or more"), ("trees", 0, "above 0")):
            with self.subTest(name=name, value=value):
                self.settings = copy.deepcopy(settings.load())
                self.settings["candidate"][name] = value
                self.assert_problem(text)

    def test_invalid_numbers_are_rejected(self):
        for part, name, value in (("promotion", "minimum_gain_points", -1),
                                  ("promotion", "minimum_gain_points", float("nan")),
                                  ("promotion", "minimum_gain_points", "1"),
                                  ("promotion", "maximum_attempts", 0),
                                  ("promotion", "maximum_attempts", 10.5),
                                  ("promotion", "confidence_level_percent", 100),
                                  ("benchmark", "alert_limit_percent", 0),
                                  ("benchmark", "other_alert_limits_percent", None),
                                  ("benchmark", "bootstrap_samples", 10)):
            with self.subTest(name=name, value=value):
                self.settings = copy.deepcopy(settings.load())
                self.settings[part][name] = value
                self.assertTrue(settings.check(self.settings))

    def test_missing_and_unexpected_settings_are_rejected(self):
        del self.settings["candidate"]["seed"]
        self.settings["promotion"]["skip_rules"] = True
        problems = " ".join(settings.check(self.settings))
        self.assertIn("missing ['seed']", problems)
        self.assertIn("unexpected ['skip_rules']", problems)

    def test_unclear_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "promotion.json"
            for text in ('{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}', "[1]", "{"):
                with self.subTest(text=text):
                    path.write_text(text)
                    with self.assertRaises(settings.SettingsError):
                        settings.read_json(path)

    def test_load_stops_if_there_is_a_problem(self):
        self.settings["candidate"]["training_days"] = [7, 60]
        with tempfile.TemporaryDirectory() as folder:
            for name, value in self.settings.items():
                (Path(folder) / f"{name}.json").write_text(json.dumps(value))
            with self.assertRaises(settings.SettingsError):
                settings.load(Path(folder))


if __name__ == "__main__":
    unittest.main()
