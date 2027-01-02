"""Work model loading, the max_solutions=2 objective tables and loss aggregation.

These tests need no built library; test_tuning_interface.py runs the
interface itself.
"""
import io
import json
import math
import os
import re
import sqlite3
import tempfile
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from skyscraper_tools.tuning import spsa_tune
from skyscraper_tools.tuning import sweep_tune
from skyscraper_tools.tuning.spsa_metrics import SGM_SHIFTS, get_sgm_shifts, mean_log_shifted, size_group
from skyscraper_tools.tuning.tuning_objective import (WORK, TIME_NODES, DEFAULT_OBJECTIVE, DEFAULT_MAX_SOLUTIONS,
                              DEFAULT_BATCH_SIZES, GROUP_SIZES, REFERENCES, SIZE_WEIGHTS, group_losses,
                              size_losses, spsa_components, sweep_score)
from skyscraper_tools.tuning.tuning_work_runtime import (ROW_TIMEOUTS, DEFAULT_MODEL, WORK_TIMEOUTS, Evaluation,
                                 _available_cpus, apportion, effective_work_budget, load_model,
                                 model_coefficients, predict_rows, resolve_budget, size_shares)
from skyscraper_tools.calibration.calibrate_work import COUNTER_NAMES, SCHEMA
from skyscraper_tools.tuning.spsa_run_metadata import ROOT_DIR, build_run_metadata, save_run_metadata
from skyscraper_native.param_metadata import PARAM_METADATA, from_unit, to_unit
from skyscraper_tools.calibration.work_model_export import predict_seconds


def fixture_model(directory):
    fixture = {
        "format": "skyscraper-work-model",
        "format_version": 1,
        "fit": "pooled",
        "counter_schema": SCHEMA,
        "intercept_seconds": 0.002,
        "seconds_per_count": {name: 1e-9 * (i + 1) for i, name in enumerate(COUNTER_NAMES)},
    }
    file = Path(directory) / "work_calibration.model.json"
    file.write_text(json.dumps(fixture), encoding="utf-8")
    return file


class WorkModelTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def write(self, model, name="model.json"):
        target = self.directory / name
        target.write_text(json.dumps(model), encoding="utf-8")
        return target

    def test_bundled_default_calibration_is_ready_for_tuning(self):
        model, sha = load_model(DEFAULT_MODEL)
        self.assertTrue(model["usable_for_tuning"])
        self.assertEqual(model["status"], "complete")
        self.assertFalse(model.get("provisional_allocation", False))
        self.assertFalse(model.get("unresolved_groups"))
        self.assertEqual(DEFAULT_MODEL.parent.name, "calibration")
        self.assertEqual(model["fit"], "pooled")
        self.assertEqual(len(model["seconds_per_count"]), 11)
        self.assertEqual(len(sha), 64)

    def test_unavailable_fresh_calibration_is_rejected(self):
        with self.assertRaises(FileNotFoundError):
            load_model(self.directory / "nonexistent.json")

    def test_incomplete_saved_model_is_rejected_for_tuning(self):
        model, _ = load_model(fixture_model(self.directory))
        model.update(status="incomplete", usable_for_tuning=False)
        model["seconds_per_count"]["assignment"] = None
        with self.assertRaisesRegex(ValueError, "Unresolved work calibration"):
            load_model(self.write(model))

    def test_schema_and_coefficients_are_exact(self):
        model, _ = load_model(fixture_model(self.directory))
        for change in (dict(counter_schema="v99"), dict(fit="per-size")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                load_model(self.write(dict(model, **change)))
        broken = json.loads(json.dumps(model))
        broken["seconds_per_count"]["assignment"] = -1.0
        with self.assertRaisesRegex(ValueError, "coefficient"):
            load_model(self.write(broken))
        del broken["seconds_per_count"]["assignment"]
        with self.assertRaisesRegex(ValueError, "names"):
            load_model(self.write(broken))

    def test_provisional_and_unvalidated_models_warn_but_remain_usable(self):
        model, _ = load_model(fixture_model(self.directory))
        for change, warning in ((dict(provisional_allocation=True), "Provisional"),
                                (dict(allocated_validation_status="not_evaluated"),
                                 "not been evaluated")):
            with self.subTest(warning=warning):
                with self.assertWarnsRegex(RuntimeWarning, warning):
                    loaded, _ = load_model(self.write(dict(model, **change)))
                self.assertEqual(loaded["fit"], "pooled")

    def test_vectorised_prediction_matches_predict_seconds(self):
        model, _ = load_model(fixture_model(self.directory))
        names = tuple(reversed(COUNTER_NAMES))  # any library order
        intercept, coefficients = model_coefficients(model, names)
        rng = np.random.default_rng(3)
        work = rng.integers(0, 10**6, size=(5, len(names)), dtype=np.uint64)
        predicted = predict_rows(intercept, coefficients, work)
        for row, value in zip(work, predicted):
            counters = {name: int(count) for name, count in zip(names, row)}
            self.assertAlmostEqual(value, predict_seconds(model, counters), places=12)
        with self.assertRaises(ValueError):
            model_coefficients(model, names[:-1])


class ObjectiveTableTests(unittest.TestCase):
    def test_default_objective_and_solution_limit(self):
        self.assertEqual(DEFAULT_OBJECTIVE, WORK)
        self.assertEqual(DEFAULT_MAX_SOLUTIONS, 2)
        args = spsa_tune.parse_args(["--size", "9"])
        self.assertEqual((args.objective, args.max_solutions), (WORK, 2))
        self.assertEqual(spsa_tune.parse_args(["--size", "9", "--nodes-time"]).objective,
                         TIME_NODES)
        # Enumeration cannot be tuned: most puzzles would time out.
        for parse, argv in ((spsa_tune.parse_args, ["--size", "9"]),
                            (sweep_tune.parse_args, ["--mode", "math9"])):
            with self.assertRaises(SystemExit), patch("sys.stderr", io.StringIO()) as stderr:
                parse([*argv, "--max-solutions", "0"])
            self.assertIn("argument --max-solutions: invalid choice", stderr.getvalue())
        self.assertEqual(sweep_tune.parse_args(["--mode", "math8"]).objective, WORK)
        self.assertEqual(sweep_tune.parse_args(["--mode", "math8", "--nodes-time",
                                                "--max-solutions", "1"]).max_solutions, 1)
        self.assertEqual(spsa_components(.1, .8, WORK), (.1, .1))
        self.assertEqual(spsa_components(.1, .8, TIME_NODES), (.1, .8))
        self.assertAlmostEqual(sweep_score(8, 1.1, 3.0, WORK), 1.1)

    def test_every_size_and_limit_has_shifts_and_references(self):
        for size in range(5, 10):
            for limit in (0, 1, 2):
                for measure in ("work", "elapsed"):
                    with self.subTest(size=size, limit=limit, measure=measure):
                        time_shift, node_shift = get_sgm_shifts(size, limit, measure)
                        self.assertGreater(time_shift, 0)
                        self.assertGreater(node_shift, 0)
                        if limit:
                            self.assertGreater(REFERENCES[(size, limit)][measure], 0)
        self.assertEqual({key for key in SGM_SHIFTS if key[1]}, set(REFERENCES))
        with self.assertRaises(ValueError):
            get_sgm_shifts(9, 3)
        with self.assertRaises(ValueError):
            get_sgm_shifts(9, 2, "wall")

    def test_shift_scale_multiplies_the_loss_shifts_only(self):
        """The scale moves the training loss towards an arithmetic mean; the
        reported SGMs keep the measured p75 shifts."""
        seconds = [0.001] * 99 + [1.5]
        nodes = [100] * 99 + [150000]
        shift, node_shift = get_sgm_shifts(9, 2, "work")
        ref, node_ref = REFERENCES[(9, 2)]["work"], REFERENCES[(9, 2)]["nodes"]
        plain = size_losses(9, 2, seconds, nodes, "work")
        scaled = size_losses(9, 2, seconds, nodes, "work", 10.0)
        self.assertAlmostEqual(scaled[0], mean_log_shifted(seconds, 10 * shift, ref))
        self.assertAlmostEqual(scaled[1], mean_log_shifted(nodes, 10 * node_shift, node_ref))
        self.assertEqual(scaled[2:], plain[2:])
        # A 10% gain on 999 puzzles that makes the 1000th 1500 times slower wins at
        # the p75 shift but loses at the sweep's scale.
        faster = [0.9 * ref] * 999 + [1500 * ref]
        clean = [ref] * 1000
        for scale, worse in ((1.0, False), (sweep_tune.SWEEP_SHIFT_SCALE, True)):
            def loss(values):
                return size_losses(9, 2, values, [100] * len(values), "work", scale)[0]
            self.assertEqual(loss(faster) > loss(clean), worse)
        self.assertEqual(group_losses(9, 2, {9: (seconds, nodes)}, "work", 10.0)[0], scaled[0])
        with self.assertRaises(ValueError):
            size_losses(9, 2, seconds, nodes, "work", 0.0)
        self.assertEqual(spsa_tune.parse_args(["--size", "9"]).shift_scale, 30.0)
        self.assertEqual(spsa_tune.parse_args(["--size", "9", "--shift-scale", "10"]).shift_scale, 10.0)
        self.assertEqual(spsa_tune.objective_metadata(9, WORK, 2, 10.0)["shift_scale"], 10.0)

    def test_cpu_is_read_as_the_elapsed_measure(self):
        """'cpu', the name stored by earlier runs, still reads the elapsed tables."""
        for size in range(5, 10):
            self.assertEqual(get_sgm_shifts(size, 2, "cpu"), get_sgm_shifts(size, 2, "elapsed"))
            self.assertEqual(size_losses(size, 2, [0.001], [100], "cpu"),
                             size_losses(size, 2, [0.001], [100], "elapsed"))
        self.assertEqual(spsa_tune.OBJECTIVE_TIME_MEASURE[TIME_NODES], "elapsed")

    def test_shifts_and_references_match_the_documented_measurement(self):
        """docs/development/spsa-workflow.md records the measured p75 / SGM / max of the defaults;
        the shifts are the 75th percentiles and the references the SGMs, each to
        two significant figures. The first table is for -s 2, the second for -s 1."""
        text = (Path(__file__).resolve().parents[2] / "docs" / "development" / "spsa-workflow.md").read_text()
        rows = [(int(m[1]), [[float(x.replace(",", "")) for x in cell.split(" / ")]
                             for cell in m.group(2, 3, 4)])
                for m in re.finditer(r"^\| (\d) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$",
                                     text, re.M)]
        self.assertEqual([size for size, _ in rows], [5, 6, 7, 8, 9] * 2)

        def close(rounded, measured):
            # Within half a unit of the second significant figure (+2% slack
            # for the table's own rounding of the measured value).
            unit = 10 ** (math.floor(math.log10(measured)) - 1)
            return abs(rounded - measured) <= 0.51 * unit

        for index, (size, columns) in enumerate(rows):
            key = (size, 2 if index < 5 else 1)
            for measure, (p75, sgm, _) in zip(("work", "elapsed", "nodes"), columns):
                with self.subTest(key=key, measure=measure):
                    self.assertTrue(close(SGM_SHIFTS[key][measure], p75),
                                    (SGM_SHIFTS[key][measure], p75))
                    self.assertTrue(close(REFERENCES[key][measure], sgm),
                                    (REFERENCES[key][measure], sgm))

    def test_default_steps_change_every_tuned_parameter(self):
        # A step below half a unit never changes the rounded value of an integer.
        perturb = spsa_tune.parse_args(["--size", "8"]).perturb
        rows = {row[0]: row for row in PARAM_METADATA}
        values = sweep_tune.default_values()
        for mode in sweep_tune.SWEEP_MODES:
            for name in sweep_tune.active_parameters(mode):
                with self.subTest(mode=mode, name=name):
                    row = rows[name]
                    width = perturb * row[5]
                    start = to_unit(row, values[name])
                    self.assertGreater(from_unit(row, start + width), from_unit(row, start - width))
                    self.assertGreater(len(sweep_tune.candidate_values(name, values, perturb)), 2)

    def test_le7_sizes_contribute_by_documented_weights(self):
        self.assertEqual(GROUP_SIZES[7], (5, 6, 7))
        self.assertAlmostEqual(sum(SIZE_WEIGHTS[7].values()), 1.0)
        self.assertEqual([round(SIZE_WEIGHTS[7][s] * 7, 12) for s in (5, 6, 7)], [1, 2, 4])
        by_size = {5: ([0.01], [100]), 6: ([0.02], [200]), 7: ([0.03], [300])}
        time_loss, nodes_loss, per_size = group_losses(7, 2, by_size, "elapsed")
        expected = sum(SIZE_WEIGHTS[7][s] * size_losses(s, 2, *by_size[s], "elapsed")[0]
                       for s in by_size)
        self.assertAlmostEqual(time_loss, expected)
        self.assertAlmostEqual(per_size[6]["weight"], 2 / 7)
        # A panel missing a size renormalises the remaining weights.
        partial = group_losses(7, 2, {6: by_size[6], 7: by_size[7]}, "elapsed")[0]
        self.assertAlmostEqual(partial, (2 * size_losses(6, 2, *by_size[6], "elapsed")[0]
                                         + 4 * size_losses(7, 2, *by_size[7], "elapsed")[0]) / 6)

    def test_budgets_and_apportioning(self):
        self.assertEqual(resolve_budget(WORK_TIMEOUTS, 5), WORK_TIMEOUTS[7])
        self.assertEqual(resolve_budget(ROW_TIMEOUTS, 9), ROW_TIMEOUTS[9])
        self.assertEqual(resolve_budget(0.25, 8), 0.25)
        self.assertEqual([size_group(s) for s in range(5, 10)], [7, 7, 7, 8, 9])
        self.assertEqual(apportion(26, [1, 5, 20]), [1, 5, 20])
        self.assertEqual(sum(apportion(32, [100, 500, 2000])), 32)
        self.assertEqual(apportion(32, [100, 500, 2000]), [1, 6, 25])
        self.assertEqual(apportion(0, [1, 1]), [0, 0])

    def test_size_shares_follow_weights_and_availability(self):
        class Database:
            def __init__(self, counts):
                self.counts = counts
                self.sizes = sorted(counts)

            def puzzle_count(self, split, size):
                return self.counts[size]

        plenty = Database({5: 10**6, 6: 10**6, 7: 10**6})
        # Unchanged 1:2:4 split whenever every size has enough puzzles.
        self.assertEqual(size_shares(plenty, "train", 1024), {5: 146, 6: 293, 7: 585})
        self.assertEqual(size_shares(plenty, "val", 10000, [6]), {6: 10000})
        self.assertEqual(size_shares(plenty, "train", 0), {5: 0, 6: 0, 7: 0})
        # A short size gives all it has; the rest goes 2:4 to sizes 6 and 7.
        self.assertEqual(size_shares(Database({5: 50, 6: 10**6, 7: 10**6}), "train", 1400),
                         {5: 50, 6: 450, 7: 900})
        # Redistribution can make another size short in turn.
        self.assertEqual(size_shares(Database({5: 50, 6: 60, 7: 10**6}), "train", 700),
                         {5: 50, 6: 60, 7: 590})
        self.assertEqual(size_shares(Database({5: 0, 6: 10, 7: 10}), "train", 20),
                         {5: 0, 6: 10, 7: 10})
        with self.assertRaisesRegex(ValueError, "cannot sample 21 train puzzles"):
            size_shares(Database({5: 0, 6: 10, 7: 10}), "train", 21)
        with self.assertRaisesRegex(ValueError, r"no loss weight for puzzle size\(s\) \[4\]"):
            size_shares(Database({4: 100, 5: 100}), "train", 10)
        with self.assertRaisesRegex(ValueError, r"\[10\]"):
            size_shares(plenty, "train", 10, [10])

    def test_spsa_and_sweep_share_the_group_loss(self):
        class Fake:
            def evaluate(self, batch, parameters=None):
                seconds = np.array(batch.seconds, float)
                return Evaluation(size=batch.size, seconds=seconds,
                                  nodes=np.array(batch.nodes, float), timeouts=1, limits=0,
                                  budget=1.0)
        panel = {8: SimpleNamespace(size=8, seconds=[.004, .009], nodes=[500, 900])}
        theta = spsa_tune.project_constraints(spsa_tune.get_default_theta())
        spsa_loss = spsa_tune.build_loss_evaluator(Fake(), panel, 8, WORK, 2,
                                                   shift_scale=1.0)(theta)
        sweep_loss = sweep_tune.PanelObjective({8: panel}, Fake(), WORK, 2, names=[],
                                               shift_scale=1.0)(
            sweep_tune.default_values(), [8])[8]
        expected = size_losses(8, 2, [.004, .009], [500, 900], "work")[0]
        self.assertAlmostEqual(spsa_loss[0], expected)
        self.assertAlmostEqual(sweep_loss["score"], expected)
        self.assertEqual(spsa_loss[2]["timeouts"], 1)
        self.assertEqual(sweep_loss["timeouts"], 1)
        shift = get_sgm_shifts(8, 2, "work")[0]
        self.assertAlmostEqual(expected, mean_log_shifted(
            [.004, .009], shift, REFERENCES[(8, 2)]["work"]))


class MetadataTests(unittest.TestCase):
    def test_spsa_startup_metadata_is_portable_json(self):
        args = spsa_tune.parse_args(["--size", "9", "--iterations", "400", "--batch-size", "256",
                                     "--seed", "13959159128998499823"])
        self.assertIsInstance(args.work_model, Path)
        metadata = build_run_metadata(
            args, {"train": {"group": "s9", "sha256": "0" * 64}, "legacy": ["a", "b"]},
            PARAM_METADATA, set(), 4, {})
        self.assertEqual(metadata["config"]["work_model"],
                         "calibration/work_calibration.model.json")
        self.assertEqual(metadata["config"]["data_dir"], "puzzle_bank/tuning_data")
        self.assertEqual(metadata["datasets"]["train"]["group"], "s9")
        self.assertEqual(metadata["datasets"]["legacy"]["count"], 2)
        self.assertEqual(metadata["config"]["max_solutions"], 2)
        self.assertEqual(metadata["numpy_version"], np.__version__)
        self.assertEqual(metadata["sqlite_version"], sqlite3.sqlite_version)
        recorded = {row["name"]: row for row in metadata["parameter_metadata"]}
        self.assertEqual({name: recorded[name]["perturb_scale"] for name in recorded},
                         {row[0]: row[5] for row in PARAM_METADATA})
        metadata["nested"] = {"extra": [Path(ROOT_DIR) / "scratch" / "calibration.json"],
                              "numpy": np.int64(3), "names": {"B", "A"}}
        with tempfile.TemporaryDirectory() as directory:
            winners = Path(directory) / "spsa_winners_s9_0.txt"
            save_run_metadata(winners, metadata, "Started")
            saved = json.loads(winners.with_suffix(".json").read_text())
            self.assertEqual(saved["nested"], {"extra": ["scratch/calibration.json"],
                                               "numpy": 3, "names": ["A", "B"]})
            self.assertFalse(saved["complete"])
            save_run_metadata(winners, metadata, "Final")
            self.assertTrue(json.loads(winners.with_suffix(".json").read_text())["complete"])

    def test_budget_options_are_validated(self):
        for argv in (["--work-timeout", "0"], ["--work-timeout", "nan"],
                     ["--work-timeout", "20"], ["--timeout-penalty", "0.5"],
                     ["--row-timeout", "-1"], ["--main-node-limit", "-1"],
                     ["--comparison-count", "0"], ["--perturb", "0"], ["--perturb", "nan"],
                     ["--perturb", "-0.03"], ["--lr", "nan"], ["--trust-radius", "-1"],
                     ["--trust-radius", "inf"], ["--spike-ratio", "-5"], ["--step-cap", "nan"],
                     ["--shift-scale", "inf"], ["--alpha", "nan"], ["--gamma", "-1"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit), \
                    patch("sys.stderr"):
                spsa_tune.parse_args(["--size", "8", *argv])
        args = spsa_tune.parse_args(["--size", "8", "--work-timeout", "0.5",
                                     "--main-node-limit", "1000"])
        self.assertEqual((args.work_timeout, args.main_node_limit), (0.5, 1000))
        self.assertTrue(math.isfinite(args.work_watchdog))

    def test_watchdog_must_exceed_the_effective_group_budget(self):
        self.assertEqual(effective_work_budget(None, [8]), WORK_TIMEOUTS[8])
        self.assertEqual(effective_work_budget(None, [8, 9]), WORK_TIMEOUTS[9])
        self.assertEqual(effective_work_budget(0.3, [9]), 0.3)
        for parse, argv in ((spsa_tune.parse_args, ["--size", "9", "--work-watchdog", str(WORK_TIMEOUTS[9])]),
                            (spsa_tune.parse_args, ["--size", "8", "--work-watchdog", str(WORK_TIMEOUTS[8] / 2)]),
                            (sweep_tune.parse_args, ["--mode", "math8", "--mode", "math9",
                                                     "--work-watchdog", str(WORK_TIMEOUTS[9] / 2)])):
            with self.subTest(argv=argv), self.assertRaises(SystemExit), \
                    patch("sys.stderr", io.StringIO()) as stderr:
                parse(argv)
            self.assertIn("work budget", stderr.getvalue())
        # Each group is checked against its own default budget ...
        self.assertEqual(spsa_tune.parse_args(["--size", "8", "--work-watchdog", "0.01"]).work_watchdog, 0.01)
        self.assertEqual(sweep_tune.parse_args(["--mode", "math8", "--work-watchdog", "0.01"]).work_watchdog, 0.01)
        # ... and the watchdog only applies to the work objective.
        spsa_tune.parse_args(["--size", "9", "--nodes-time", "--work-watchdog", "0.01"])

    def test_evaluator_checks_the_watchdog_against_the_evaluated_groups(self):
        from skyscraper_tools.tuning.tuning_work_runtime import TuningEvaluator
        with self.assertRaisesRegex(ValueError, "work budget"):
            TuningEvaluator(WORK, work_watchdog=WORK_TIMEOUTS[9] / 2, groups=[9])
        with self.assertRaisesRegex(ValueError, "work budget"):
            TuningEvaluator(WORK, work_watchdog=WORK_TIMEOUTS[9] / 2)  # all groups
        # Size 8 alone passes the check and fails later, on the missing model.
        with self.assertRaises(FileNotFoundError):
            TuningEvaluator(WORK, work_watchdog=WORK_TIMEOUTS[9] / 2, groups=[8],
                            work_model=Path(tempfile.gettempdir()) / "no-such-model.json")

    def test_directions_must_not_exceed_the_batch_size(self):
        for argv in (["--size", "8", "--directions", "4097"],
                     ["--size", "9", "--batch-size", "4", "--directions", "5"],
                     ["--size", "9", "--batch-size", "4"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit), \
                    patch("sys.stderr", io.StringIO()) as stderr:
                spsa_tune.parse_args(argv)
            self.assertIn("batch size", stderr.getvalue())
        self.assertEqual(spsa_tune.parse_args(["--size", "8", "--directions", "4096"]).directions, 4096)

    def test_default_batches_directions_and_validation_subset(self):
        self.assertEqual(DEFAULT_BATCH_SIZES, {7: 4096, 8: 4096, 9: 8192})
        args = spsa_tune.parse_args(["--size", "7"])
        self.assertEqual(args.directions, 8)
        self.assertEqual((args.comparison_count, args.comparison_seed), (10000, 271828))
        self.assertFalse(args.compare_train)
        self.assertTrue(spsa_tune.parse_args(["--size", "7", "--compare-train"]).compare_train)

    def test_tuners_read_the_masked_tuning_databases(self):
        from skyscraper_tools.benchmarking import compare_performance
        from skyscraper_tools.repository import ROOT
        from skyscraper_tools.tuning.tuning_work_runtime import DEFAULT_DATA_DIR
        self.assertEqual(DEFAULT_DATA_DIR, ROOT / "puzzle_bank" / "tuning_data")
        for parse, argv in ((spsa_tune.parse_args, ["--size", "8"]),
                            (sweep_tune.parse_args, ["--mode", "math8"]),
                            (compare_performance.parse_args, ["--size", "8"])):
            self.assertEqual(parse(argv).data_dir, DEFAULT_DATA_DIR)
        # No tuning or comparison module falls back to the retired text banks.
        modules = [ROOT / "src/python/skyscraper_tools/benchmarking/compare_performance.py",
                   *sorted((ROOT / "src/python/skyscraper_tools/tuning").glob("*.py"))]
        for module in modules:
            self.assertNotIn("spsa_datasets", module.read_text(), module.name)

    def test_shift_measurement_statistics(self):
        from skyscraper_tools.tuning import measure_objective_shifts as measure
        stats = measure.summarize([1.0, 2.0, 3.0, 4.0, 5.0], 0.75)
        self.assertEqual((stats["shift"], stats["median"], stats["max"]), (4.0, 3.0, 5.0))
        self.assertAlmostEqual(stats["sgm"], math.exp(sum(math.log(x + 4) for x in range(1, 6)) / 5) - 4)
        self.assertEqual(measure.round_significant(0.000378), 0.00038)
        self.assertEqual(measure.round_significant(1170.0), 1200.0)
        with self.assertRaises(SystemExit), patch("sys.stderr", io.StringIO()):
            measure.parse_args(["--quantile", "1"])

    def test_shift_measurement_labels_the_measured_solution_limit(self):
        """The printed table entries name --max-solutions, not the default."""
        from contextlib import contextmanager
        from types import SimpleNamespace
        from skyscraper_tools.tuning import measure_objective_shifts as measure
        limits = []

        class FakeEvaluator:
            build_info = {"variant": "fake"}

            def __init__(self, objective, max_solutions, **options):
                limits.append(max_solutions)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def evaluate(self, batch):
                values = np.arange(1.0, 5.0)
                return SimpleNamespace(timeouts=0, seconds=values / 1000, nodes=values * 10)

        @contextmanager
        def fake_database(path):
            yield SimpleNamespace(group=path.stem, sample=lambda *args: None,
                                  materialize=lambda refs: None)

        with patch.object(measure, "TuningEvaluator", FakeEvaluator), \
                patch.object(measure, "open_database", fake_database), \
                patch.object(measure, "database_identity", lambda db: {}), \
                patch("sys.stdout", io.StringIO()) as stdout, patch("sys.stderr", io.StringIO()):
            self.assertEqual(measure.main(["--max-solutions", "1"]), 0)
        self.assertEqual(limits, [1, 1])
        output = stdout.getvalue()
        self.assertIn("# SGM_SHIFTS, -s 1 entries", output)
        self.assertIn("# REFERENCES, -s 1 entries", output)
        self.assertIn("    (9, 1): {", output)
        self.assertNotIn("-s 2", output)
        self.assertNotIn(", 2): {", output)

    def test_training_seed_differs_from_the_validation_seed(self):
        for parse, argv in ((spsa_tune.parse_args, ["--size", "8"]),
                            (sweep_tune.parse_args, ["--mode", "math8"])):
            with self.subTest(parser=parse.__module__), self.assertRaises(SystemExit), \
                    patch("sys.stderr", io.StringIO()) as stderr:
                parse([*argv, "--seed", "271828"])
            self.assertIn("comparison seed", stderr.getvalue())
            # Another comparison seed frees the value; a drawn seed never collides.
            self.assertEqual(parse([*argv, "--seed", "271828", "--comparison-seed", "5"]).seed, 271828)
        with patch("random.SystemRandom.getrandbits", side_effect=[271828, 7]):
            self.assertEqual(spsa_tune.training_seed(271828), 7)

    def test_missing_inputs_exit_2_with_one_line(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "nowhere")
            for main, argv in (
                    (spsa_tune.main, ["--size", "8", "--data-dir", missing, "--no-compare"]),
                    (sweep_tune.main, ["--mode", "math8", "--data-dir", missing, "--no-compare"])):
                with self.subTest(main=main.__module__), \
                        patch("sys.stderr", io.StringIO()) as stderr, \
                        patch("sys.stdout", io.StringIO()):
                    self.assertEqual(main(argv), 2)
                message = stderr.getvalue()
                self.assertEqual(message.count("\n"), 1, message)
                self.assertIn("error: Puzzle database missing", message)
            from skyscraper_tools.benchmarking import compare_performance
            with patch("sys.stderr", io.StringIO()) as stderr, patch("sys.stdout", io.StringIO()):
                status = compare_performance.main(["--database", missing + ".sqlite"])
            self.assertEqual(status, 2)
            self.assertEqual(stderr.getvalue().count("\n"), 1)
            with patch.object(spsa_tune, "open_database", side_effect=ValueError("bad database")), \
                    patch("sys.stderr", io.StringIO()) as stderr, patch("sys.stdout", io.StringIO()):
                self.assertEqual(spsa_tune.main(["--size", "8", "--no-compare"]), 2)
            self.assertEqual(stderr.getvalue(), "spsa_tune.py: error: bad database\n")

    def test_workers_are_capped_by_the_cpu_affinity(self):
        if hasattr(os, "sched_getaffinity"):
            self.assertEqual(_available_cpus(), len(os.sched_getaffinity(0)))
            with patch("os.sched_getaffinity", return_value={3}):
                self.assertEqual(_available_cpus(), 1)
        with patch.object(os, "sched_getaffinity", side_effect=OSError, create=True), \
                patch("os.cpu_count", return_value=6):
            self.assertEqual(_available_cpus(), 6)
        seen = []

        class Database:
            group = "s8"

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        class Evaluator:
            def __init__(self, *args, workers, **kwargs):
                seen.append(workers)
                raise ValueError("stop")
        with patch.object(spsa_tune, "_available_cpus", return_value=1), \
                patch.object(spsa_tune, "open_database", return_value=Database()), \
                patch.object(spsa_tune, "database_identity",
                             return_value={"path": "p", "group": "s8", "seed": 1, "sha256": "0" * 64}), \
                patch.object(spsa_tune, "TuningEvaluator", Evaluator), \
                patch("sys.stderr", io.StringIO()), patch("sys.stdout", io.StringIO()):
            self.assertEqual(spsa_tune.main(["--size", "8", "--max-workers", "4", "--no-compare"]), 2)
        self.assertEqual(seen, [1])

if __name__ == "__main__":
    unittest.main()
