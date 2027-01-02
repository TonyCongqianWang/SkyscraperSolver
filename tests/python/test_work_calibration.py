"""Tests of the work-calibration fit, configurations, schedules and journal.

Nothing here runs the solver; test_work_calibration_interface covers the
measurement on the real interface.
"""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import skyscraper_tools.calibration.calibrate_work as calibration
from sample_parameters import setUpModule, tearDownModule  # noqa: E402,F401


def fake_blocks(per_block=1, sizes=(7, 8, 9), count=2):
    puzzles = [{"database": f"g{size}", "size": size, "square": i, "mask": i % 3,
                "index": i, "identity": f"g{size}:{i}:{i % 3}",
                "square_key": f"g{size}:{i}"}
               for size in sizes for i in range(count)]
    return puzzles, calibration.make_blocks(puzzles, per_block)


class CalibrationModelTests(unittest.TestCase):
    def test_partial_rows_excluded_from_ranking(self):
        model = {"intercept_seconds": 0.0, "seconds_per_count": {"setup_cell": 1}}
        rows = [dict(size=9, dataset="x", line=1, configuration=str(i),
                     counters={"setup_cell": i}, runtime_median_seconds=i,
                     complete=i == 1) for i in (1, 2)]
        result = calibration.diagnostics(rows, model)
        self.assertEqual(result["partial_samples"], 1)
        self.assertEqual(result["ranking_pairs"], 0)

    def test_work_counter_names_describe_current_operations(self):
        from skyscraper_tools.tuning.tuning_work_runtime import DEFAULT_MODEL
        actual = set(calibration.COUNTER_NAMES)
        self.assertIn("constraint_check_call", actual)
        self.assertFalse({"dp_candidate_check", "cache_build_candidate", "base_score"} & actual)
        self.assertEqual(DEFAULT_MODEL.name, "work_calibration.model.json")
        self.assertIn("hard_selection_line", actual)
        self.assertEqual(len(actual), 11)

    def test_refresh_rejects_averaged_model(self):
        from skyscraper_tools.tuning.tuning_work_runtime import DEFAULT_MODEL
        from skyscraper_tools.calibration.work_calibration_refresh import refresh
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "averaged.model.json"
            source.write_text(json.dumps({
                "format": "skyscraper-work-model", "calibration_seed": "1",
                "averaged_calibration_seeds": ["1", "2"]}))
            args = SimpleNamespace(micro_only=source, model_output=Path(tmp) / "out.json")
            with patch("skyscraper_tools.calibration.work_calibration_refresh.controlled_microbench") as bench, \
                    self.assertRaisesRegex(ValueError, "averaged work model"):
                refresh(args)
            bench.assert_not_called()
            self.assertFalse((Path(tmp) / "out.json").exists())
        if "averaged_calibration_seeds" in json.loads(DEFAULT_MODEL.read_text()):
            with self.assertRaisesRegex(ValueError, "averaged work model"):
                refresh(SimpleNamespace(micro_only=DEFAULT_MODEL))

    def test_refresh_rejects_joint_fit(self):
        from skyscraper_tools.calibration.work_calibration_refresh import refresh
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "joint.model.json"
            source.write_text(json.dumps({"pooled_calibration_seeds": ["1", "2"]}))
            with self.assertRaisesRegex(ValueError, "multi-seed"):
                refresh(SimpleNamespace(micro_only=source))

    def test_nonnegative_fit(self):
        samples = []
        for a, b in [(0, 1), (1, 1), (2, 2), (3, 0), (4, 3), (7, 1)]:
            samples.append({
                "counters": {"setup_cell": a, "constraint_check_cell": b},
                "runtime_median_seconds": 0.3 + 0.2 * a + 0.1 * b,
            })
        model = calibration.fit_nonnegative(
            samples, ("setup_cell", "constraint_check_cell"))
        for name, weight in model["seconds_per_count"].items():
            self.assertGreaterEqual(weight, 0.0, name)
        self.assertAlmostEqual(model["intercept_seconds"], 0.3, places=5)
        self.assertAlmostEqual(model["seconds_per_count"]["setup_cell"], 0.2, places=5)
        self.assertAlmostEqual(model["seconds_per_count"]["constraint_check_cell"], 0.1, places=5)

    def test_ridge_shrinks_coefficients_without_penalizing_intercept(self):
        data = [{"counters": {"setup_cell": n},
                 "runtime_median_seconds": 2.0 + n}
                for n in (0, 1, 2, 3)]
        ordinary = calibration.fit_nonnegative(data, ["setup_cell"])
        regularized = calibration.fit_nonnegative(
            data, ["setup_cell"], ridge_alpha=100)
        self.assertAlmostEqual(ordinary["intercept_seconds"], 2.0, places=5)
        self.assertLess(
            regularized["seconds_per_count"]["setup_cell"],
            ordinary["seconds_per_count"]["setup_cell"])
        self.assertGreater(regularized["intercept_seconds"], 2.0)
        self.assertEqual(ordinary["ridge_alpha"], 0.0)

    def test_contrast_penalty_changes_configuration_sensitivity(self):
        rows = []
        for puzzle, base in (("one", 0), ("two", 10)):
            for i in range(2):
                rows.append({
                    "identity": puzzle,
                    "counters": {"setup_cell": base + i},
                    "runtime_median_seconds":
                        (100.0 if puzzle == "two" else 0.0) + 0.1 * i,
                })
        plain = calibration.fit_nonnegative(rows, ["setup_cell"])
        contrasted = calibration.fit_nonnegative(
            rows, ["setup_cell"], contrast_weight=200)
        self.assertLess(
            contrasted["seconds_per_count"]["setup_cell"],
            plain["seconds_per_count"]["setup_cell"])

    def test_relative_weighting_fits_the_many_short_solves(self):
        # Ten short solves at 1 us per count and one long solve at 2 us per
        # count: the absolute fit follows the long solve, the relative fit
        # the short ones.
        rows = [{"counters": {"setup_cell": n}, "runtime_median_seconds": 1e-6 * n}
                for n in range(10, 20)]
        rows.append({"counters": {"setup_cell": 1000}, "runtime_median_seconds": 2e-3})
        absolute = calibration.fit_nonnegative(rows, ["setup_cell"], weighting="absolute")
        relative = calibration.fit_nonnegative(rows, ["setup_cell"])
        self.assertEqual(relative["weighting"], "relative")
        self.assertGreater(absolute["seconds_per_count"]["setup_cell"], 1.8e-6)
        self.assertLess(relative["seconds_per_count"]["setup_cell"], 1.2e-6)
        with self.assertRaisesRegex(ValueError, "weighting"):
            calibration.fit_nonnegative(rows, ["setup_cell"], weighting="log")

    def test_confident_ranking_filters_small_noisy_deltas(self):
        from skyscraper_tools.calibration.work_ranking import ranking_diagnostics
        rows = []
        for name, observed, count in (
                ("base", 1.0, 0), ("near", 1.00001, 3),
                ("clear", 1.01, 10), ("same search", 1.02, 10)):
            rows.append({
                "dataset": "fixture", "identity": "one", "size": 8,
                "configuration": name, "max_solutions": 1,
                "runtime_median_seconds": observed,
                "native_times_seconds": [
                    observed - 0.001, observed, observed + 0.001],
                "counters": {"setup_cell": count},
            })
        result = ranking_diagnostics(
            rows, lambda row: row["counters"]["setup_cell"] / 1000)
        # "clear" and "same search" did the same work: nothing to rank.
        self.assertEqual(result["identical_search_pairs"], 1)
        self.assertEqual(result["ranking_pairs"], 5)
        self.assertEqual(result["ranking_accuracy"], 1.0)
        self.assertEqual(result["clear_ranking_pairs"], 4)
        self.assertEqual(result["noise_excluded_pairs"], 1)
        self.assertEqual(result["clear_ranking_accuracy"], 1.0)
        self.assertIsNotNone(result["within_puzzle_r2"])

    def test_few_clear_pairs_are_enough_for_ranking_based_selection(self):
        rows = []
        for index in range(9600):
            for variant in (0, 1):
                counts = {name: 0 for name in calibration.COUNTER_NAMES}
                # Most changed searches differ by less than a clear difference.
                counts["assignment"] = 10 + index % 7 + variant * (
                    40 if index % 60 == 0 else index % 2)
                seconds = counts["assignment"] * 1e-6
                rows.append(dict(
                    dataset="fixture", line=index, identity=str(index), size=7,
                    max_solutions=2, configuration=str(variant), counters=counts,
                    runtime_median_seconds=seconds + variant * 1e-9,
                    native_times_seconds=[seconds, seconds]))
        chosen = calibration.choose_regularization(rows, 0.999, 1e-6, (0.0,), (0.0,))
        metrics = chosen["candidates"][0]["inner_validation"]
        self.assertGreater(metrics["identical_search_pairs"], 100)
        self.assertLess(metrics["clear_ranking_pairs"], metrics["ranking_pairs"] / 10)
        self.assertEqual(chosen["reason"], "clear_ranking_accuracy")

    def test_hyperparameter_selection_uses_only_inner_training(self):
        rows = []
        for index in range(12):
            for variant in (0, 1, 2):
                counts = {name: 0 for name in calibration.COUNTER_NAMES}
                counts["domain_invalidation"] = index ** 2 + variant
                counts["constraint_check_cell"] = index + 3 * variant
                rows.append({
                    "identity": str(index), "dataset": "fixture",
                    "line": index, "size": 8,
                    "configuration": str(variant),
                    "counters": counts,
                    "runtime_median_seconds":
                        0.02 + 0.00002 * counts["domain_invalidation"]
                        + 0.00001 * counts["constraint_check_cell"],
                    "native_times_seconds": [0.01, 0.011, 0.009],
                })
        choice = calibration.choose_regularization(
            rows, 0.995, 1e-3, (0.0, 0.0001), (0.0, 2.0), 72)
        self.assertEqual(len(choice["candidates"]), 4)
        self.assertLess(choice["inner_training_samples"], len(rows))
        self.assertGreater(choice["inner_validation_samples"], 0)
        self.assertIn(choice["ridge_alpha"], (0.0, 0.0001))
        self.assertIn(choice["contrast_weight"], (0.0, 2.0))

    def test_split_keeps_configuration_variants_together(self):
        rows = []
        for line in range(10):
            for configuration in ("baseline", "variant"):
                rows.append({"dataset": "one", "line": line, "size": 7,
                             "identity": str(line), "configuration": configuration})
        train, validation = calibration.split(rows, 0.3, 72)
        train_ids = {(r["dataset"], r["line"]) for r in train}
        val_ids = {(r["dataset"], r["line"]) for r in validation}
        self.assertFalse(train_ids & val_ids)
        self.assertEqual(len(val_ids), 3)

    def test_runtime_overlay_covers_every_spsa_parameter(self):
        from skyscraper_tools.benchmarking.cli_overrides import runtime_override_source
        from skyscraper_native.param_metadata import PARAM_MEMBERS, PARAM_METADATA
        code = runtime_override_source()
        self.assertEqual(code.count(" = getenv("), len(PARAM_METADATA))
        for name, *_ in PARAM_METADATA:
            self.assertIn(f'getenv("{name}")', code)
            self.assertIn(f"params.{PARAM_MEMBERS[name]} = ", code)

    def test_millisecond_optimizer_retains_second_unit_outputs(self):
        samples = [{"counters": {"setup_cell": i},
                    "runtime_median_seconds": 0.00025 + 0.00001 * i}
                   for i in range(10)]
        fit = calibration.fit_nonnegative(samples, ("setup_cell",))
        self.assertEqual(fit["optimizer_target_unit"], "milliseconds")
        self.assertAlmostEqual(fit["intercept_seconds"], 0.00025, places=8)
        self.assertAlmostEqual(
            fit["seconds_per_count"]["setup_cell"], 0.00001, places=8)

    def test_merge_exact_collinear_features(self):
        from skyscraper_tools.calibration.work_collinearity import analyze_and_merge
        rows = []
        for idx in range(16):
            counts = {name: 0 for name in calibration.COUNTER_NAMES}
            counts["constraint_check_cell"] = 3 * idx + 2
            counts["assignment"] = 2 * counts["constraint_check_cell"]
            counts["domain_invalidation"] = idx * idx
            rows.append({"counters": counts,
                         "runtime_median_seconds": idx + 1})
        analysis = analyze_and_merge(rows, calibration.COUNTER_NAMES)
        groups = [g["members"] for g in analysis["groups"]]
        self.assertTrue(any(
            set(["constraint_check_cell", "assignment"]).issubset(set(g))
            for g in groups))
        self.assertEqual(analysis["rank_after"]["effective_rank"], 2)
        self.assertIn("setup_cell", analysis["constant_counters"])

    def test_four_fits_and_puzzle_stratification(self):
        rows = []
        for n in (7, 8, 9):
            for i in range(8):
                for config, amount in (("baseline", 1), ("variant", 2)):
                    counts = {name: 0 for name in calibration.COUNTER_NAMES}
                    counts["domain_invalidation"] = n * i + amount
                    counts["constraint_check_cell"] = i * i + amount
                    rows.append({
                        "size": n, "dataset": str(n), "line": i,
                        "identity": str(n) + ":" + str(i),
                        "configuration": config, "counters": counts,
                        "runtime_median_seconds":
                            0.05 + 0.001 * counts["domain_invalidation"]
                            + 0.0001 * counts["constraint_check_cell"],
                    })
        train, validation = calibration.split(rows, 0.25, 72)
        for n in (7, 8, 9):
            self.assertEqual(sum(r["size"] == n for r in train), 12)
            self.assertEqual(sum(r["size"] == n for r in validation), 4)
        fits, comparisons = calibration.fit_four_models(
            train, validation, 0.995, 1e-3)
        self.assertEqual(set(fits), {"size7", "size8", "size9", "all"})
        self.assertTrue(all(f["status"] == "fitted" for f in fits.values()))
        self.assertEqual(set(comparisons), {"size7", "size8", "size9"})
        self.assertEqual(fits["all"]["validation"]["samples"], 12)

    def test_metric_ranking_uses_same_puzzle(self):
        coefficients = {"intercept_seconds": 0.0,
                        "seconds_per_count": {"setup_cell": 0.5}}
        rows = [{"dataset": "one", "line": 1, "configuration": config,
                 "runtime_median_seconds": runtime, "size": 7,
                 "counters": {"setup_cell": count}}
                for config, runtime, count in
                [("baseline", 1.0, 2), ("variant", 2.0, 4)]]
        metrics = calibration.diagnostics(rows, coefficients)
        self.assertEqual(metrics["ranking_pairs"], 1)
        self.assertEqual(metrics["ranking_accuracy"], 1.0)

    def test_blocks_group_same_size_puzzles_in_sample_order(self):
        puzzles, blocks = fake_blocks(per_block=3, sizes=(7, 9), count=7)
        self.assertEqual([b["name"] for b in blocks],
                         ["s7_b00000", "s7_b00001", "s7_b00002",
                          "s9_b00000", "s9_b00001", "s9_b00002"])
        self.assertEqual([len(b["puzzles"]) for b in blocks], [3, 3, 1, 3, 3, 1])
        self.assertEqual([p for b in blocks for p in b["puzzles"]], puzzles)
        with self.assertRaises(ValueError):
            calibration.make_blocks(puzzles, 0)

    def test_one_ellipsoid_pair_per_block_perturbs_all_active_parameters(self):
        from skyscraper_native.param_metadata import FROZEN_PARAMS, PARAM_METADATA, get_active_param_names
        _, blocks = fake_blocks()
        configs = calibration.variants(blocks, True, seed=1234)
        self.assertEqual(len(configs), len(blocks) * 2)
        self.assertEqual(configs, calibration.variants(blocks, True, seed=1234))
        self.assertNotEqual(configs, calibration.variants(blocks, True, seed=4321))
        rows = {row[0]: row for row in PARAM_METADATA}
        for i, block in enumerate(blocks):
            plus, minus = configs[2 * i:2 * i + 2]
            self.assertEqual((plus["block"], minus["block"]), (block["name"],) * 2)
            self.assertEqual((plus["name"], minus["name"]),
                             (block["name"] + "_plus", block["name"] + "_minus"))
            active = get_active_param_names(block["size"])
            self.assertFalse(active & FROZEN_PARAMS)
            for variant in (plus, minus):
                self.assertEqual(set(variant["parameters"]), active)
                for name, value in variant["parameters"].items():
                    _, low, high, _, kind, _ = rows[name]
                    self.assertTrue(low <= value <= high, name)
                    self.assertIs(type(value), kind, name)
            self.assertNotEqual(plus["parameters"], minus["parameters"])
        baseline = calibration.variants(blocks, False, seed=1234)
        self.assertEqual([c["parameters"] for c in baseline], [{}] * len(blocks))

    def test_antithetic_pair_is_symmetric_in_tuning_coordinates(self):
        from skyscraper_native.param_metadata import to_unit
        _, blocks = fake_blocks(sizes=(9,), count=1)
        plus, minus = calibration.variants(blocks, True, seed=7)
        default = dict(zip((row[0] for row in calibration.PARAM_METADATA),
                           calibration.default_theta()))
        symmetric = 0
        for name in plus["parameters"]:
            up = to_unit(name, plus["parameters"][name]) - default[name]
            down = default[name] - to_unit(name, minus["parameters"][name])
            if 0.02 < default[name] < 0.98 and abs(up) < 0.2:
                symmetric += abs(up - down) < 1e-6
        self.assertGreater(symmetric, 5)

    def test_section_timing_takes_one_member_of_each_pair(self):
        _, blocks = fake_blocks(count=5)
        configs = calibration.variants(blocks, True, seed=3)
        timed = calibration.section_timing_schedule(blocks, configs, True, 3)
        self.assertEqual(len(timed), len(blocks))
        for block in blocks:
            self.assertEqual(len({block["name"] + "_plus", block["name"] + "_minus"} & timed), 1)
        self.assertEqual(timed, calibration.section_timing_schedule(
            list(reversed(blocks)), list(reversed(configs)), True, 3))
        self.assertNotEqual(timed, calibration.section_timing_schedule(blocks, configs, True, 4))
        self.assertEqual(calibration.section_timing_schedule(blocks, configs, False, 3), set())
        singles = calibration.variants(blocks, False, seed=3)
        timed = calibration.section_timing_schedule(blocks, singles, True, 3)
        for size in (7, 8, 9):
            self.assertEqual(sum(name.startswith(f"s{size}_") for name in timed), 3)

    def test_workload_plan_counts_rows(self):
        _, blocks = fake_blocks(per_block=2, count=4)
        configs = calibration.variants(blocks, True, seed=3)
        timed = calibration.section_timing_schedule(blocks, configs, True, 3)
        plan = calibration.calibration_workload_plan(blocks, configs, 2, timed)
        self.assertEqual(plan["distinct_puzzles"], 12)
        self.assertEqual(plan["configuration_pairs"], 6)
        self.assertEqual(plan["puzzle_configuration_evaluations"], 24)
        self.assertEqual(plan["counter_rows_work_tunable"], 12)
        self.assertEqual(plan["counter_rows_work_timing_tunable"], 12)
        self.assertEqual(plan["native_timed_rows"], 48)
        self.assertEqual(plan["native_primer_calls_at_most"], 24)
        self.assertEqual(plan["puzzles_by_size"], {"7": 4, "8": 4, "9": 4})

    def test_journal_rejects_events_outside_the_workload(self):
        _, blocks = fake_blocks()
        configs = calibration.variants(blocks, True, seed=3)
        timed = calibration.section_timing_schedule(blocks, configs, True, 3)
        block, config = blocks[0], configs[0]
        puzzle = block["puzzles"][0]
        kind = "micro" if config["name"] in timed else "work"

        def event(**changes):
            base = {"journal_version": calibration.JOURNAL_VERSION, "database": puzzle["database"],
                    "square": puzzle["square"], "mask": puzzle["mask"], "size": 7,
                    "identity": puzzle["identity"], "configuration": config["name"],
                    "parameters": config["parameters"], "kind": kind, "repeat": 0,
                    "max_solutions": 2, "status": "LIMIT", "solutions": 1,
                    "nodes": 5, "clue_checks": 9, "cells_checked": 20, "worker": 0,
                    "counters": dict.fromkeys(calibration.COUNTER_NAMES, 1)}
            if kind == "micro":
                base["micro_sections"] = []
            base.update(changes)
            return base

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "raw.jsonl"

            def load(*events):
                path.write_text("".join(json.dumps(e) + "\n" for e in events))
                return calibration.load_journal(path, blocks, configs, timed, 2, 2)

            good = event()
            self.assertEqual(list(load(good)), [calibration.journal_key(good)])
            native = event(kind="native", repeat=1, setup_ns=10, solve_ns=20)
            del native["counters"]
            native.pop("micro_sections", None)
            self.assertEqual(len(load(good, native)), 2)
            other = "micro" if kind == "work" else "work"
            for bad, message in (
                    (event(parameters={}), "changed parameters"),
                    (event(max_solutions=1), "max_solutions"),
                    (event(square=99), "block"),
                    (event(kind=other, micro_sections=[]), "unscheduled"),
                    (dict(native, repeat=2), "unscheduled native"),
                    (event(counters={"setup_cell": 1}), "counter schema"),
                    (event(journal_version=1), "journal version"),
                    (event(journal_version=2), "journal version")):
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    load(bad)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load(good, good)

    def test_resume_rejects_an_older_journal_version_by_name(self):
        manifest = calibration.journal_manifest(
            {"library": "x"}, {}, {"journal_version": calibration.JOURNAL_VERSION,
                                   "puzzles_per_size": {"7": 24000, "8": 12000, "9": 6000}})
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder) / "cal.raw.jsonl"
            calibration.bind_journal(raw, manifest, False)
            calibration.bind_journal(raw, manifest, True)
            # A version 2 journal recorded one puzzle count for every size.
            old = dict(manifest, journal_version=2,
                       run_plan=dict(manifest["run_plan"], journal_version=2,
                                     puzzles_per_size=6000))
            raw.with_suffix(".build.json").write_text(json.dumps(old))
            with self.assertRaisesRegex(ValueError, "journal version 2.*version 4 only"):
                calibration.bind_journal(raw, manifest, True)
            # The same version with other options is still a manifest mismatch.
            other = dict(manifest, run_plan=dict(manifest["run_plan"],
                                                 puzzles_per_size={"7": 1}))
            raw.with_suffix(".build.json").write_text(json.dumps(other))
            with self.assertRaisesRegex(ValueError, "manifest mismatch \\(run_plan\\)"):
                calibration.bind_journal(raw, manifest, True)

    def test_split_uses_squares_when_rows_have_them(self):
        rows = [{"size": 8, "identity": f"s:{square}:{mask}", "square_key": f"s:{square}",
                 "configuration": c}
                for square in range(12) for mask in range(3) for c in ("plus", "minus")]
        train, validation = calibration.split(rows, 0.25, 7)
        self.assertEqual(len({r["square_key"] for r in validation}), 3)
        self.assertFalse({r["square_key"] for r in train}
                         & {r["square_key"] for r in validation})
        self.assertEqual(len(validation), 3 * 3 * 2)

    def test_projection_moves_only_the_perturbed_coordinates(self):
        """A frozen or other-size parameter is never sent, so the projection
        keeps it at its default: the parameters sent satisfy every
        constraint against the defaults of the others."""
        from skyscraper_native.param_metadata import (
            FROZEN_PARAMS, PARAM_CONSTRAINTS, from_unit, to_unit)
        names = [row[0] for row in calibration.PARAM_METADATA]
        low, high = "KNOT_0_S9", "KNOT_1_S9"
        self.assertIn(high, FROZEN_PARAMS)
        # Put the frozen side low enough that the perturbed side violates it.
        theta = calibration.default_theta()
        theta[names.index(low)] = to_unit(low, 0.6)
        theta[names.index(high)] = to_unit(high, 0.3)
        defaults = {name: from_unit(name, u) for name, u in zip(names, theta)}
        _, blocks = fake_blocks(sizes=(9,), count=4)
        with patch.object(calibration, "default_theta", return_value=theta):
            configs = calibration.variants(blocks, True, seed=5)
        for config in configs:
            values = {**defaults, **config["parameters"]}
            self.assertIn(low, config["parameters"])
            for a, b, eps in PARAM_CONSTRAINTS:
                self.assertLessEqual(values[a], values[b] + eps + 1e-12,
                                     (config["name"], a, b))

    def test_movable_set_must_be_able_to_satisfy_the_constraints(self):
        from skyscraper_native.param_metadata import InfeasibleConstraints, to_unit
        calibration.require_feasible_sizes((7, 8, 9), True)
        theta = calibration.default_theta()
        names = [row[0] for row in calibration.PARAM_METADATA]
        theta[names.index("KNOT_1_S8")] = to_unit("KNOT_1_S8", 0.02)
        with patch.object(calibration, "default_theta", return_value=theta), \
             patch.object(calibration, "get_active_param_names",
                          return_value={"KNOT_0_S8"}):
            calibration.require_feasible_sizes((8,), False)
            with self.assertRaisesRegex(InfeasibleConstraints,
                                        r"calibration, size 8: .*KNOT_1_S8 \(fixed\)"):
                calibration.require_feasible_sizes((8,), True)
            # main fails before it opens a database.
            with patch.object(calibration, "open_databases",
                              side_effect=AssertionError("opened")), \
                 self.assertRaises(InfeasibleConstraints):
                calibration.main(["--sizes", "8", "--seed", "1"])

    def test_constraint_projection_matches_spsa(self):
        from skyscraper_tools.tuning import spsa_tune
        theta = [0.9 if "KNOT_0" in row[0] else 0.1
                 for row in calibration.PARAM_METADATA]
        if hasattr(spsa_tune, "project_constraints"):
            self.assertEqual(calibration.project_constraints(theta),
                             spsa_tune.project_constraints(theta))



def loadable_model(**extra):
    """A minimal compact model that tuning_work_runtime.load_model accepts."""
    from skyscraper_tools.calibration.work_model_export import FORMAT, FORMAT_VERSION
    return {"format": FORMAT, "format_version": FORMAT_VERSION, "fit": "pooled",
            "counter_schema": calibration.SCHEMA, "usable_for_tuning": True,
            "intercept_seconds": 0.0,
            "seconds_per_count": dict.fromkeys(calibration.COUNTER_NAMES, 0.0),
            "held_out_score_basis": "allocated_model",
            "allocated_validation_status": "evaluated", **extra}


class BudgetDefaultTests(unittest.TestCase):
    def namespace(self, values=None):
        values = values or {}
        return SimpleNamespace(**{f"row_timeout_size{size}": values.get(size)
                                  for size in calibration.DEFAULT_ROW_TIMEOUTS})

    def test_model_budgets_are_the_default_and_options_override_them(self):
        model = {"calibration_row_timeouts_by_size": {"7": 0.5, "9": 3.0}}
        self.assertEqual(calibration.row_timeouts(self.namespace(), model),
                         {**{5: calibration.DEFAULT_ROW_TIMEOUTS[5], 6: calibration.DEFAULT_ROW_TIMEOUTS[6]}, 7: 0.5, 8: calibration.DEFAULT_ROW_TIMEOUTS[8], 9: 3.0})
        self.assertEqual(calibration.row_timeouts(self.namespace({9: 1.25}), model)[9], 1.25)
        # Models exported before the budgets were recorded.
        self.assertEqual(calibration.row_timeouts(self.namespace(), {}),
                         calibration.DEFAULT_ROW_TIMEOUTS)
        self.assertEqual(calibration.row_timeouts(self.namespace()),
                         calibration.DEFAULT_ROW_TIMEOUTS)
        with self.assertRaisesRegex(ValueError, "size-8 row timeout"):
            calibration.row_timeouts(self.namespace({8: 0.0}))

    def test_calibration_parser_keeps_the_documented_defaults(self):
        parser = calibration.build_parser()
        args = parser.parse_args([])
        calibration.check_arguments(parser, args)
        self.assertEqual(args.row_timeouts, calibration.DEFAULT_ROW_TIMEOUTS)
        args = parser.parse_args(["--row-timeout-size8", "0.75"])
        calibration.check_arguments(parser, args)
        self.assertEqual(args.row_timeouts[8], 0.75)

    def test_puzzle_counts_default_per_size_and_options_override_them(self):
        parser = calibration.build_parser()
        args = parser.parse_args([])
        calibration.check_arguments(parser, args)
        self.assertEqual(args.puzzle_counts, calibration.DEFAULT_PUZZLE_COUNTS)
        args = parser.parse_args(["--puzzles-per-size", "40", "--puzzles-size9", "7"])
        calibration.check_arguments(parser, args)
        self.assertEqual(args.puzzle_counts, {5: 40, 6: 40, 7: 40, 8: 40, 9: 7})
        with self.assertRaises(SystemExit):
            calibration.check_arguments(parser, parser.parse_args(["--puzzles-size6", "0"]))

    def test_benchmark_uses_the_reference_model_budgets(self):
        import skyscraper_tools.calibration.benchmark_work_calibration as bench

        class Captured(Exception):
            pass

        def collect(blocks, configurations, arrays, runners, options):
            raise Captured(options["row_timeouts"])

        with tempfile.TemporaryDirectory() as folder:
            recorded = Path(folder) / "recorded.model.json"
            recorded.write_text(json.dumps(loadable_model(
                calibration_sizes=[7],
                calibration_row_timeouts_by_size={"7": 0.25, "8": 0.5, "9": 0.75})))
            old = Path(folder) / "old.model.json"
            old.write_text(json.dumps(loadable_model(calibration_sizes=[7])))
            puzzles = [{"size": 7, "database": "le7", "square": 0, "mask": 0}]
            limits = {}
            for name, model, extra in (("recorded", recorded, []), ("old", old, []),
                                       ("override", recorded, ["--row-timeout-size7", "2.5"])):
                argv = ["--model", str(model), "--seed", "1", "--source", "val",
                        "--data-dir", folder, *extra]
                with patch.object(bench.cal, "open_databases", return_value={}), \
                        patch.object(bench.cal, "close_databases"), \
                        patch.object(bench, "benchmark_puzzles", return_value=(puzzles, {})), \
                        patch.object(bench, "training_overlap",
                                     return_value=({"status": "disjoint"}, set())), \
                        patch.object(bench.cal, "CalibrationRunners"), \
                        patch.object(bench, "collect", side_effect=collect), \
                        patch("sys.stdout"):
                    with self.assertRaises(Captured) as caught:
                        bench.main(argv)
                limits[name] = caught.exception.args[0]
        self.assertEqual(limits["recorded"], {**{5: calibration.DEFAULT_ROW_TIMEOUTS[5], 6: calibration.DEFAULT_ROW_TIMEOUTS[6]}, 7: 0.25, 8: 0.5, 9: 0.75})
        self.assertEqual(limits["old"], calibration.DEFAULT_ROW_TIMEOUTS)
        self.assertEqual(limits["override"], {**{5: calibration.DEFAULT_ROW_TIMEOUTS[5], 6: calibration.DEFAULT_ROW_TIMEOUTS[6]}, 7: 2.5, 8: 0.5, 9: 0.75})


class CounterRefreshExclusionTests(unittest.TestCase):
    """measure_counters drops a puzzle in every configuration once it timed out."""

    class Result:
        def __init__(self, statuses):
            count = len(statuses)
            self.status = statuses
            self.solutions_found = [1] * count
            self.nodes = self.clue_checks = self.cells_checked = self.worker = [0] * count
            self.work = [SimpleNamespace(tolist=lambda: [1] * len(calibration.COUNTER_NAMES))
                         for _ in range(count)]
            self.cancelled = False

    def test_a_timeout_in_one_configuration_drops_every_configuration(self):
        import numpy as np
        from skyscraper_native import Status
        puzzles, blocks = fake_blocks(per_block=3, sizes=(7,), count=3)
        configs = calibration.variants(blocks, True, seed=2)
        plus = configs[0]["parameters"]
        arrays = {7: (np.arange(3 * 28, dtype=np.uint8).reshape(3, 28),
                      np.zeros((3, 49), np.uint8))}
        victim = bytes(arrays[7][0][1])

        class Runner:
            def run(inner, clues, *, givens=None, parameters=None, **options):
                return self.Result([
                    int(Status.TIMEOUT if parameters == plus and bytes(row) == victim
                        else Status.COMPLETE) for row in clues])

        options = {"max_solutions": 2, "row_timeouts": calibration.DEFAULT_ROW_TIMEOUTS}
        rows, exclusions = calibration.measure_counters(
            blocks, configs, arrays, {"work": Runner()}, options)
        self.assertEqual([e["identity"] for e in exclusions], [puzzles[1]["identity"]])
        self.assertEqual(exclusions[0]["configurations"], [configs[0]["name"]])
        self.assertEqual(exclusions[0]["reason"], "counter_timeout")
        self.assertEqual(sorted((r["identity"], r["configuration"]) for r in rows),
                         sorted((p["identity"], c["name"]) for p in (puzzles[0], puzzles[2])
                                for c in configs))


class MachineIdentityTests(unittest.TestCase):
    def test_resume_identity_is_cpu_model_and_count_only(self):
        with patch("platform.node", return_value="host-a"):
            first = calibration.machine_identity()
        with patch("platform.node", return_value="host-b"), \
                patch("platform.release", return_value="9.9.9"), \
                patch("platform.platform", return_value="Linux-9.9.9"):
            second = calibration.machine_identity()
        self.assertEqual(first, second)
        self.assertEqual(set(first), {"cpu_model", "logical_cpus", "architecture", "system"})
        self.assertTrue(first["cpu_model"])
        self.assertEqual(calibration.host_details()["hostname"], __import__("platform").node())


class GracefulFailureTests(unittest.TestCase):
    """Corrupt or non-SQLite databases end with a message, not a traceback."""

    def run_script(self, script, *argv):
        import subprocess
        return subprocess.run([sys.executable, str(Path(calibration.__file__).parent / script),
                               *argv], capture_output=True, text=True, timeout=120)

    def test_entry_points_report_database_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for group in ("le7", "s8", "s9"):
                (folder / f"{group}.sqlite").write_bytes(b"not a database" * 400)
            model = folder / "model.json"
            model.write_text(json.dumps(loadable_model(calibration_sizes=[7])))
            collinearity = folder / "collinearity.json"
            collinearity.write_text("{}")
            runs = {
                "calibrate_work.py": ("Calibration failed", (
                    "--data-dir", str(folder), "--sizes", "7", "--seed", "1",
                    "--output", str(folder / "cal.json"))),
                "benchmark_work_calibration.py": ("Benchmark failed", (
                    "--data-dir", str(folder), "--model", str(model), "--source", "val",
                    "--seed", "1",
                    "--output", str(folder / "bench.json"))),
                "work_micro_probe.py": ("Micro verification failed", (
                    "--data-dir", str(folder), "--sizes", "7", "--model", str(model),
                    "--collinearity", str(collinearity),
                    "--output", str(folder / "micro.json"))),
            }
            for script, (message, argv) in runs.items():
                with self.subTest(script=script):
                    completed = self.run_script(script, *argv)
                    self.assertEqual(completed.returncode, 1, completed.stderr)
                    self.assertNotIn("Traceback", completed.stderr)
                    self.assertIn(message, completed.stderr)
                    self.assertIn("database", completed.stderr)


if __name__ == "__main__":
    unittest.main()
