from argparse import Namespace
import unittest

from skyscraper_tools.calibration.benchmark_work_calibration import (
    benchmark_puzzles, model_sizes, reconstruct_calibration, resolve_seed, training_overlap)
from skyscraper_tools.tuning.tuning_work_runtime import DEFAULT_MODEL, load_model
from unittest.mock import patch


def puzzle(square, mask=0):
    return {"database": "s9", "square": square, "mask": mask, "size": 9}


class BenchmarkSeedTests(unittest.TestCase):
    def test_saved_seed_is_exact(self):
        self.assertEqual(resolve_seed({"calibration_seed": "18446744073709551615"}),
                         18446744073709551615)

    def test_cli_overrides_saved_seed(self):
        self.assertEqual(resolve_seed({"calibration_seed": "123"}, 0), 0)

    def test_legacy_model_requires_seed(self):
        with self.assertRaisesRegex(ValueError, "--seed"):
            resolve_seed({})

    def test_legacy_model_accepts_cli(self):
        self.assertEqual(resolve_seed({}, 42), 42)

    def test_training_overlap_is_model_specific(self):
        model = {"calibration_seed": "123"}
        selected = [puzzle(s) for s in (1, 2, 3)]
        with patch("skyscraper_tools.calibration.benchmark_work_calibration.reconstruct_calibration",
                   return_value={"train": [puzzle(1), puzzle(1, mask=1)]}) as rebuild:
            overlap, independent = training_overlap(model, selected, {})
        rebuild.assert_called_once_with(model, {}, "123")
        self.assertEqual(overlap["status"], "overlap")
        self.assertEqual(overlap["training_puzzles"], 1)
        self.assertEqual(overlap["training_puzzle_ids"], ["s9:1:0"])
        self.assertEqual(independent, {("s9", 2, 0), ("s9", 3, 0)})

    def test_overlap_needs_square_and_mask(self):
        with patch("skyscraper_tools.calibration.benchmark_work_calibration.reconstruct_calibration",
                   return_value={"train": [puzzle(1, mask=1)]}):
            overlap, independent = training_overlap(
                {"calibration_seed": "1"}, [puzzle(1)], {})
        self.assertEqual(overlap["status"], "disjoint")
        self.assertEqual(independent, {("s9", 1, 0)})

    def test_averaged_model_overlap_uses_every_seed(self):
        model = {"calibration_seed": "1", "averaged_calibration_seeds": ["1", "2"]}
        trains = {"1": [puzzle(1)], "2": [puzzle(2)]}
        selected = [puzzle(s) for s in (1, 2, 3)]
        with patch("skyscraper_tools.calibration.benchmark_work_calibration.reconstruct_calibration",
                   side_effect=lambda model, databases, seed: {"train": trains[seed]}):
            overlap, independent = training_overlap(model, selected, {})
            pooled = {"calibration_seed": "1", "pooled_calibration_seeds": ["1", "2"]}
            self.assertEqual(training_overlap(pooled, selected, {}), (overlap, independent))
        self.assertEqual(overlap["training_puzzles"], 2)
        self.assertEqual(independent, {("s9", 3, 0)})

    def test_legacy_or_changed_database_overlap_is_unknown(self):
        overlap, independent = training_overlap({}, [], {})
        self.assertEqual(overlap["status"], "unknown")
        self.assertIsNone(independent)
        legacy = {"calibration_seed": "1", "calibration_puzzles_per_size": 2,
                  "calibration_validation_fraction": .5, "dataset_sha256": {"bank": "abc"}}
        overlap, independent = training_overlap(legacy, [], {})
        self.assertEqual(overlap["status"], "unknown")
        self.assertIn("puzzle_databases", overlap["reason"])
        with patch("skyscraper_tools.calibration.benchmark_work_calibration.reconstruct_calibration",
                   side_effect=ValueError("Database s9.sqlite differs")):
            overlap, independent = training_overlap({"calibration_seed": "1"}, [], {})
        self.assertEqual(overlap["status"], "unknown")
        self.assertIsNone(independent)

    def test_reconstruction_uses_per_size_puzzle_counts(self):
        model = {"calibration_seed": "5", "calibration_validation_fraction": .25,
                 "calibration_puzzles_per_size": {"7": 8, "9": 1},
                 "calibration_sizes": [7, 9], "puzzle_databases": {}}
        module = "skyscraper_tools.calibration.benchmark_work_calibration"
        with patch(f"{module}.check_databases"), \
                patch(f"{module}.cal.sample_puzzles", return_value=([], {})) as sample:
            reconstruct_calibration(model, {})
        self.assertEqual(sample.call_args.args[2], {7: 8, 9: 1})

    def test_benchmark_sizes_follow_the_model(self):
        """A model without calibration_sizes is benchmarked on the sizes it
        was trained on, never on today's calibration default (5 to 9)."""
        # A CLI-era model: fitted on sizes 7 to 9, without calibration_sizes.
        legacy = {"training_sizes": [7, 8, 9], "calibration_seed": "1"}
        self.assertEqual(model_sizes(legacy), (7, 8, 9))
        committed = load_model(DEFAULT_MODEL)[0]
        expected = committed.get("calibration_sizes") or committed.get("training_sizes")
        self.assertEqual(model_sizes(committed), tuple(int(size) for size in expected))
        self.assertEqual(model_sizes({"calibration_sizes": [5, 6, 7, 8, 9],
                                      "training_sizes": [7, 8, 9]}), (5, 6, 7, 8, 9))
        self.assertEqual(model_sizes({"training_sizes": ["8", "9"]}), (8, 9))
        self.assertEqual(model_sizes({}), (7, 8, 9))
        module = "skyscraper_tools.calibration.benchmark_work_calibration"
        args = Namespace(source="val", puzzles_per_size=3, seed=11)
        with patch(f"{module}.cal.sample_puzzles", return_value=([], {})) as sample:
            benchmark_puzzles(args, legacy, {})
        self.assertEqual(sample.call_args.args[1], (7, 8, 9))


if __name__ == "__main__":
    unittest.main()
