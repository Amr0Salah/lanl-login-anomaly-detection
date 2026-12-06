"""
Train, evaluate and make a promotion decision using small made-up data.

This checks that the steps work together. Its scores say nothing about the real model.
It uses the CE confidence interval. Phase 5 will also test the training script here.
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from made_up_data import make_pairs  # noqa: E402
from mlops import evaluate, settings  # noqa: E402
from mlops.promote import decide  # noqa: E402

import evaluate_detectors as ev  # noqa: E402
from attack_simulation import SCENARIOS, AttackSimulator  # noqa: E402
from detection_features import References, add_history, daily_features, real_rows  # noqa: E402


class ExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = settings.load()
        benchmark = cls.settings["benchmark"]
        pairs = make_pairs()
        refs = References(pairs)
        base = daily_features(real_rows(pairs), refs)
        cls.days = add_history(base)
        simulator = AttackSimulator(pairs, base, refs, *benchmark["comparison_days"])
        attacks = []
        for scenario in SCENARIOS:
            added = simulator.make(scenario, seed=1)
            simulator.check(scenario, added)
            attacks.append(simulator.features(added).assign(scenario=scenario, seed=1))
        cls.attacks = pd.concat(attacks, ignore_index=True)
        cls.champion = cls.train([7, 27])
        cls.candidate = cls.train(cls.settings["candidate"]["training_days"])

    @classmethod
    def between(cls, days):
        return cls.days[cls.days["day"].between(*days)].reset_index(drop=True)

    @classmethod
    def train(cls, days):
        candidate = cls.settings["candidate"]
        return ev.Forest(cls.between(days), candidate["features"], gate=candidate["minimum_new_computers"],
                         max_samples=256, seed=candidate["seed"])  # smaller samples for the small dataset

    def evaluate(self, model, caught=None):
        benchmark = self.settings["benchmark"]
        percentages = [benchmark["alert_limit_percent"], *benchmark["other_alert_limits_percent"]]
        limit_scores = model.score(self.between(benchmark["limit_days"]))
        limits = {p: float(np.quantile(limit_scores, 1 - p / 100)) for p in percentages}
        real = self.between(benchmark["comparison_days"])
        attacks = ev.attack_level(self.attacks, model.score(self.attacks))
        measured = ev.measure(real, model.score(real), attacks, limits)
        if caught is not None:
            caught.append(attacks.assign(caught=attacks["score"] > limits[benchmark["alert_limit_percent"]]))
        return evaluate.decision_input(measured, benchmark["alert_limit_percent"])

    def test_all_attack_types_can_be_simulated(self):
        self.assertEqual(set(self.attacks["scenario"]), set(SCENARIOS))
        features = self.attacks[self.settings["candidate"]["features"]].to_numpy()
        self.assertTrue(np.isfinite(features).all())

    def test_training_again_gives_the_same_scores(self):
        again = self.train(self.settings["candidate"]["training_days"])
        np.testing.assert_array_equal(self.candidate.score(self.attacks), again.score(self.attacks))

    def test_models_can_be_compared_and_a_decision_made(self):
        caught = []
        champion, candidate = self.evaluate(self.champion, caught), self.evaluate(self.candidate, caught)
        self.assertGreater(champion["recall"]["burst 20"], 0)  # the check must include caught attacks
        both = caught[0].drop(columns=["score", "caught"]).assign(champion=caught[0]["caught"],
                                                                  candidate=caught[1]["caught"])
        level = self.settings["promotion"]["confidence_level_percent"]
        interval = evaluate.bootstrap(both, ["champion", "candidate"], 1000, level,
                                      [("candidate", "champion")])["difference_points"]["candidate minus champion"]
        decision = decide(champion, candidate, interval, True, self.settings["promotion"])
        self.assertEqual(decision["interval_points"], interval)
        self.assertLess(interval[0], 0)  # on this made-up data, the gain could be zero
        self.assertFalse(decision["promote"])
        self.assertIn("gain is clear", decision["failed"])

    def test_a_model_is_not_better_than_itself(self):
        scores = self.evaluate(self.champion)
        decision = decide(scores, scores, (0.0, 0.0), True, self.settings["promotion"])
        self.assertEqual(decision["failed"], ["average recall is higher", "gain is clear"])


if __name__ == "__main__":
    unittest.main()
