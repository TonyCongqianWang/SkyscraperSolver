"""Regression tests for the offline Kaggle calibration reports."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "scripts" / "kaggle"), *sys.path]):
    import average_models
    import cross_score
    import perturb_scales


def model(seed, accuracy):
    return {
        "calibration_seed": seed,
        "intercept_seconds": 1.5,
        "seconds_per_count": {"assignment": 1.0},
        "held_out_score": {"r2": 0.9, "mae_seconds": 0.1 * seed,
                           "ranking_accuracy": accuracy, "clear_ranking_accuracy": None},
    }


class KaggleModelTests(unittest.TestCase):
    def test_perturb_scales_do_not_depend_on_the_shift_scale(self):
        meta = {"name": "P", "min": 0.0, "max": 1.0, "perturb_scale": 1.0, "type": "float"}
        reports = []
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            summary = Path(folder) / "sweep_winners_math9_0_summary.json"
            summary.write_text("{}")
            for scale in (1.0, 30.0):
                path, output = Path(folder) / "sweep.json", Path(folder) / "out.json"
                trials = [{"value": v, "score": 1 + (v - 0.5) ** 2 / ((1 + scale) / 2)}
                          for v in (0.2, 0.35, 0.5, 0.65, 0.8)]
                path.write_text(json.dumps({
                    "mode": "math9", "parameter_metadata": [meta], "config": {"shift_scale": scale},
                    "history": [{"parameter": "P", "selected": 0.5, "trials": trials}]}))
                perturb_scales.main([str(path), str(summary), "--json", str(output)])
                reports.append(json.loads(output.read_text())["P"])
        self.assertFalse(reports[1]["dead"])
        for key in ("width", "max_rise", "proposed", "rise"):
            self.assertAlmostEqual(reports[0][key], reports[1][key])
        self.assertIn("not a sweep sidecar", stderr.getvalue())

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
