"""Regression tests for the offline Kaggle calibration reports."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "scripts" / "kaggle"), *sys.path]):
    import average_models
    import cross_score


def model(seed, accuracy):
    return {
        "calibration_seed": seed,
        "intercept_seconds": 1.5,
        "seconds_per_count": {"assignment": 1.0},
        "held_out_score": {"r2": 0.9, "mae_seconds": 0.1 * seed,
                           "ranking_accuracy": accuracy, "clear_ranking_accuracy": None},
    }


class KaggleModelTests(unittest.TestCase):
    def test_single_unperturbed_seed_has_no_ranking(self):
        seed = model(1, None)
        result = average_models.average({"1": seed}, {}, False)
        self.assertEqual(result["held_out_score"], seed["held_out_score"])

    def test_missing_metric_does_not_change_other_means(self):
        seeds = {"1": model(1, 0.8), "2": model(2, 1.0)}
        seeds["1"]["held_out_score"]["clear_ranking_accuracy"] = 0.7
        scores = average_models.average(seeds, {"1": (1, {}), "2": (1, {})}, False)["held_out_score"]
        self.assertIsNone(scores["clear_ranking_accuracy"])
        self.assertAlmostEqual(scores["ranking_accuracy"], 0.9)
        self.assertAlmostEqual(scores["mae_seconds"], 0.15)

    def test_tied_predictions_are_incorrect_in_either_order(self):
        rows = [{"identity": "puzzle", "block": "pair", "size": 7,
                 "runtime_median_seconds": t,
                 "counters": {"assignment": 0, "solution_copy": t}}
                for t in (1.0, 2.0)]
        for order in (rows, rows[::-1]):
            self.assertEqual(cross_score.score(model(1, None), order)["rank"], 0.0)
        rows[1]["counters"]["assignment"] = 1
        self.assertEqual(cross_score.score(model(1, None), rows)["rank"], 1.0)
        # Identical searches differ only by noise and do not count.
        same = [{**rows[0], "identity": "same", "runtime_median_seconds": t} for t in (1.0, 2.0)]
        self.assertEqual(cross_score.score(model(1, None), rows + same)["rank"], 1.0)
