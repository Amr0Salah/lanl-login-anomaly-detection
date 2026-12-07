"""Tests for CE, using small made-up data. They never load a saved model or the real data."""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from made_up_data import make_pairs  # noqa: E402
from mlops import evaluate, promote, settings  # noqa: E402

import evaluate_detectors as ev  # noqa: E402
from attack_simulation import SCENARIOS  # noqa: E402
from detection_features import low_affinity  # noqa: E402


def made_up_affinity(u, c, day):
    """Repeatable made-up ALS scores from 0 to 1."""
    return ((u * 31 + c * 17 + day // 7) % 100) / 100


class EvaluateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = settings.load()
        cls.benchmark = {**cls.settings["benchmark"], "attack_seeds": [2000, 2001]}  # fewer seeds, for speed
        cls.bench = evaluate.Benchmark(make_pairs(), cls.benchmark, made_up_affinity)
        candidate = cls.settings["candidate"]
        cls.forest = ev.Forest(cls.bench.between([7, 27]), candidate["features"],
                               gate=candidate["minimum_new_computers"], max_samples=256)
        cls.rule_2 = ev.build("Rule 2", {"affinity_limit": 0.1}, None)

    def test_periods_are_used_as_set_in_the_benchmark(self):
        self.assertEqual(set(self.bench.limit_rows["day"]), set(range(42, 56)) & set(self.bench.days["day"]))
        self.assertTrue(self.bench.real["day"].between(56, 69).all())
        self.assertTrue(self.bench.attacks["day"].between(56, 69).all())
        self.assertEqual(set(self.bench.attacks["scenario"]), set(SCENARIOS))
        self.assertEqual(set(self.bench.attacks["seed"]), {2000, 2001})
        self.assertIn(low_affinity(0.1), self.bench.attacks)

    def test_a_repeated_evaluation_gives_the_same_results(self):
        first, caught = evaluate.evaluate_model("v3", self.forest, self.bench, saved_limit=0.5)
        again, caught_again = evaluate.evaluate_model("v3", self.forest, self.bench, saved_limit=0.5)
        self.assertEqual(first, again)
        pd.testing.assert_frame_equal(caught, caught_again)

    def test_limits_come_from_the_limit_days(self):
        result, _ = evaluate.evaluate_model("v3", self.forest, self.bench)
        scores = ev.break_ties(self.forest.score(self.bench.limit_rows), "v3", 2)
        self.assertAlmostEqual(result["limits"]["0.5"], float(np.quantile(scores, 0.995)))
        self.assertNotIn("alerts_with_saved_limit", result)

    def test_results_can_be_used_by_the_promotion_rules(self):
        result, _ = evaluate.evaluate_model("v3", self.forest, self.bench)
        scores = evaluate.decision_input(result, 0.5)
        promote.check_result("champion", scores)
        decision = promote.decide(scores, scores, (0.0, 0.0), True, self.settings["promotion"])
        self.assertFalse(decision["promote"])

    def test_rule_2_can_be_evaluated(self):
        result, caught = evaluate.evaluate_model("Rule 2", self.rule_2, self.bench)
        self.assertEqual(set(result["recall"]), set(SCENARIOS))
        self.assertEqual(len(caught), self.bench.attacks.groupby(["scenario", "seed", "attack"]).ngroups)

    def test_rule_2_is_named_when_it_scores_higher(self):
        def results(champion, rule_2):
            return {evaluate.CHAMPION: {"average_recall": {"0.5": champion}},
                    evaluate.RULE_2: {"average_recall": {"0.5": rule_2}}}
        self.assertTrue(evaluate.rule_2_note(results(0.5, 0.6), 0.5).startswith("Rule 2 scored higher"))
        self.assertTrue(evaluate.rule_2_note(results(0.6, 0.6), 0.5).startswith("Rule 2 did not"))

    def test_data_changes_are_measured(self):
        changes = evaluate.data_changes(self.bench, ["log_events", "new_computers"], [7, 27])
        self.assertEqual(set(changes["features"]), {"log_events", "new_computers"})
        for row in changes["features"].values():
            self.assertTrue(np.isfinite(row["standardised_difference"]))

    def test_data_changes_do_not_depend_on_the_order_of_additions(self):
        # Reversing the rows changes the order of additions. With ordinary sums this can change the
        # last digit, as happened between two CE runs on different GitHub machines.
        features = self.settings["candidate"]["features"]
        expected = evaluate.data_changes(self.bench, features, [7, 27])
        original = self.bench.days
        try:
            self.bench.days = original.iloc[::-1].reset_index(drop=True)
            self.bench.real = self.bench.between(self.benchmark["comparison_days"])
            self.assertEqual(evaluate.data_changes(self.bench, features, [7, 27]), expected)
        finally:
            self.bench.days = original
            self.bench.real = self.bench.between(self.benchmark["comparison_days"])

    def test_exact_averages(self):
        values = np.array([1e16, 1.0, -1e16, np.nan, 3.0])
        self.assertEqual(evaluate.exact_mean(values), 1.0)   # ordinary sums give 0.75 here
        self.assertEqual(evaluate.exact_spread(np.array([2.0, 4.0, np.nan])), 1.0)
        self.assertTrue(np.isnan(evaluate.exact_mean(np.array([np.nan]))))

    def test_the_results_checksum_ignores_the_reason_and_run(self):
        output = {"results": {"a": 1}, "reason": "one", "run_link": "x", "code_commit": "y", "seconds": 3}
        same = {**output, "reason": "two", "run_link": "z", "seconds": 9}
        self.assertEqual(evaluate.results_checksum(output), evaluate.results_checksum(same))
        self.assertNotEqual(evaluate.results_checksum(output), evaluate.results_checksum({**output, "results": {}}))

    def test_a_full_comparison_gives_a_complete_and_repeatable_output(self):
        details = {"alert_limit": 0.5, "training_days": [7, 27], "champion_version": 1,
                   "model_version": "made-up", "model_sha256": "0" * 64}
        settings_ = {**self.settings, "benchmark": self.benchmark}

        def output():
            return evaluate.compare(self.bench, self.forest, details, self.rule_2, settings_, "test", "1" * 64)

        first = output()
        self.assertEqual(first["results_sha256"], output()["results_sha256"])
        self.assertEqual(set(first["results"]), {evaluate.CHAMPION, evaluate.RULE_2})
        self.assertIn("champion minus Rule 2", first["confidence_intervals"]["difference_points"])
        self.assertIn("alerts_with_saved_limit", first["results"][evaluate.CHAMPION])
        report = evaluate.summary_table(first)
        self.assertIn("simulated attacks", report)
        self.assertIn(first["results_sha256"], report)
        for scenario in SCENARIOS:
            self.assertIn(f"| {scenario} |", report)


class BootstrapTests(unittest.TestCase):
    def caught(self, a, b):
        users = np.repeat(np.arange(40), len(SCENARIOS))
        return pd.DataFrame({"u": users, "scenario": SCENARIOS * 40, "a": a, "b": b})

    def test_identical_models_have_no_difference(self):
        hits = np.random.default_rng(1).random(40 * len(SCENARIOS)) < 0.5
        out = evaluate.bootstrap(self.caught(hits, hits), ["a", "b"], 1000, 95, [("b", "a")])
        self.assertEqual(out["difference_points"]["b minus a"], [0.0, 0.0])
        self.assertEqual(out["samples_used"], 1000)

    def test_a_model_that_catches_everything_is_clearly_better(self):
        n = 40 * len(SCENARIOS)
        out = evaluate.bootstrap(self.caught(np.zeros(n, bool), np.ones(n, bool)), ["a", "b"], 1000, 95, [("b", "a")])
        self.assertEqual(out["difference_points"]["b minus a"], [100.0, 100.0])
        self.assertEqual(out["average_recall_points"]["a"], [0.0, 0.0])

    def test_the_same_seed_gives_the_same_interval(self):
        hits = np.random.default_rng(2).random(40 * len(SCENARIOS)) < 0.3
        caught = self.caught(hits, ~hits)
        self.assertEqual(evaluate.bootstrap(caught, ["a", "b"], 1000, 95, [("b", "a")]),
                         evaluate.bootstrap(caught, ["a", "b"], 1000, 95, [("b", "a")]))


if __name__ == "__main__":
    unittest.main()
