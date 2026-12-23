"""Tests for a small executable pooled model, independent of a full run."""
import json
from pathlib import Path
import tempfile
import unittest

from skyscraper_tools.calibration.work_model_export import export_compact_model, make_compact_model
from skyscraper_tools.calibration.work_model_export import export_collinearity, make_collinearity_export
from skyscraper_tools.calibration.work_model_export import load_compact_model, predict_seconds
from skyscraper_tools.calibration.work_model_export import pooled_validation_projection


def sample_report():
    return {
        "provenance": {
            "git_commit": "123abc", "schema": "v4",
            "counter_schema": [
                "node_copy", "constraint_check_call", "constraint_check_cell",
                "selection_call", "selection_cell", "unused",
            ],
            "datasets": [["train.txt", "abc"]],
            "compiler": "gcc fixture",
            "puzzles_per_size": {"7": 3, "8": 3, "9": 3},
            "max_solutions_by_size": {"7": 0, "8": 1, "9": 1},
        },
        "sample_counts": {"train": 9, "validation": 3},
        "fits": {
            "size7": {"status": "fitted",
                      "coefficients": {"intercept_seconds": 100.0}},
            "all": {
                "status": "fitted",
                "coefficients": {
                    "intercept_seconds": 0.2,
                    "seconds_per_count": {
                        "constraint_check_cell+constraint_check_call": 0.01,
                        "selection_call": 0.3,
                    },
                    "ridge_alpha": 0.0001, "contrast_weight": 4.0,
                    "collinearity": {
                        "correlation_threshold": 0.995,
                        "dependency_tolerance": 0.001,
                        "method": "centered_pairwise_pearson_then_pivoted_gram_schmidt",
                        "merge_events": [
                            {"type": "pairwise", "a": "constraint_check_cell",
                             "b": "constraint_check_call", "pearson_r": 0.999}],
                        "correlated_pairs": [
                            {"a": "constraint_check_cell", "b": "constraint_check_call",
                             "pearson_r": 0.999}],
                        "constant_counters": ["unused"],
                        "constant_merged_groups": [],
                        "rank_before": {"effective_rank": 2, "column_count": 3,
                                        "independent": [], "dependent": []},
                        "rank_after": {"effective_rank": 2, "column_count": 2,
                                       "independent": [], "dependent": []},
                        "cost_assumption": "equal per-unit cost within each merged group; provisional",
                        "groups": [
                        {"name": "constraint_check_cell+constraint_check_call",
                         "members": ["constraint_check_cell", "constraint_check_call"],
                         "aggregation": "sum_raw_counts"},
                        {"name": "selection_call", "members": ["selection_call"],
                         "aggregation": "sum_raw_counts"},
                    ]},
                },
                "validation": {
                    "samples": 3, "mae_seconds": 0.002, "r2": 0.98,
                    "clear_ranking_accuracy": 0.9,
                    "clear_ranking_coverage": 0.75,
                    "within_puzzle_r2": 0.85,
                },
            },
        },
        "pooled_unmerging": {
            "method": "post_fit_timing_unmerge_no_regression_refit",
            "all_merged_groups_resolved": True,
            "seconds_per_count": {
                "constraint_check_cell": 0.005,
                "constraint_check_call": 0.015,
                "selection_call": 0.3,
            },
            "groups": [{
                "group": "constraint_check_cell+constraint_check_call",
                "members": ["constraint_check_cell", "constraint_check_call"],
                "merged_seconds_per_count": 0.01,
                "member_cost_ratios": {
                    "constraint_check_cell": 1.0,
                    "constraint_check_call": 3.0,
                },
                "seconds_per_original_count": {
                    "constraint_check_cell": 0.005,
                    "constraint_check_call": 0.015,
                },
                "timing_evidence": [{"source": "controlled_micro", "ratio": 3.0}],
                "max_abs_training_prediction_drift_seconds": 0.001,
            }],
        },
        "pooled_validation_by_size": {
            "size7": {"mae_seconds": 0.002, "r2": 0.98,
                      "clear_ranking_accuracy": 0.9,
                      "clear_ranking_coverage": 0.5,
                      "within_puzzle_r2": 0.8},
        },
    }


class CompactExportTests(unittest.TestCase):
    def test_export_uses_timing_allocated_coefficients(self):
        report = sample_report()
        model = make_compact_model(
            report, "calibration.json", "2026-11-22T12:00:00+00:00")
        self.assertEqual(model["fit"], "pooled")
        self.assertEqual(model["counter_schema"], "v4")
        self.assertEqual(model["created_at_utc"], "2026-11-22T12:00:00+00:00")
        self.assertEqual(model["dropped_counters"],
                         ["node_copy", "selection_cell", "unused"])
        counters = {
            "node_copy": 2, "constraint_check_call": 3,
            "constraint_check_cell": 20, "selection_call": 2,
            "selection_cell": 70, "unused": 17,
        }
        self.assertAlmostEqual(
            predict_seconds(model, counters),
            0.2 + 0.005 * 20 + 0.015 * 3 + 0.3 * 2)
        self.assertLess(len(json.dumps(model)), 3000)
        self.assertEqual(model["held_out_score"]["clear_ranking_accuracy"], 0.9)
        self.assertEqual(model["held_out_score_basis"], "pooled_merged_regression")
        self.assertEqual(model["allocated_validation_status"], "not_evaluated")
        self.assertEqual(model["hyperparameters"]["contrast_weight"], 4.0)

    def test_budgets_and_repeats_are_recorded_for_refresh_and_benchmark(self):
        report = sample_report()
        self.assertNotIn("calibration_row_timeouts_by_size", make_compact_model(report))
        report["provenance"].update({"row_timeouts_by_size": {"7": 0.5, "9": 2.0},
                                     "native_repeats": 3})
        model = make_compact_model(report)
        self.assertEqual(model["calibration_row_timeouts_by_size"], {"7": 0.5, "9": 2.0})
        self.assertEqual(model["calibration_native_repeats"], 3)

    def test_unequal_puzzle_counts_are_recorded_per_size(self):
        self.assertEqual(make_compact_model(sample_report())["calibration_puzzles_per_size"], 3)
        report = sample_report()
        report["provenance"]["puzzles_per_size"] = {"7": 8, "8": 2, "9": 1}
        self.assertEqual(make_compact_model(report)["calibration_puzzles_per_size"],
                         {"7": 8, "8": 2, "9": 1})

    def test_evaluated_allocation_uses_its_own_score(self):
        report = sample_report()
        report["pooled_unmerging"]["held_out_validation"] = {
            "samples": 3, "clear_ranking_accuracy": 0.8}
        model = make_compact_model(report)
        self.assertEqual(model["held_out_score_basis"], "allocated_model")
        self.assertEqual(model["allocated_validation_status"], "evaluated")
        self.assertEqual(model["held_out_score"]["clear_ranking_accuracy"], 0.8)

    def test_pooled_collinearity_export_for_microbenchmarks(self):
        report = sample_report()
        timestamp = "2026-11-22T12:00:00+00:00"
        artifact = make_collinearity_export(report, "detailed.json", timestamp)
        self.assertEqual(artifact["fit"], "pooled")
        self.assertEqual(artifact["counter_schema"], "v4")
        self.assertEqual(artifact["created_at_utc"], timestamp)
        self.assertEqual(len(artifact["merged_groups"]), 1)
        self.assertEqual(artifact["merged_groups"][0]["members"],
                         ["constraint_check_cell", "constraint_check_call"])
        self.assertEqual(artifact["merged_groups"][0][
            "seconds_per_merged_count"], 0.01)
        self.assertEqual(artifact["correlated_pairs"][0]["pearson_r"], 0.999)
        self.assertEqual(artifact["merge_events"][0]["type"], "pairwise")
        self.assertEqual(artifact["rank_before"]["effective_rank"], 2)
        self.assertEqual(artifact["constant_counters"], ["unused"])
        self.assertNotIn("size7", artifact)
        self.assertNotIn("samples", artifact)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "collinearity.json"
            export_collinearity(report, path, "detailed.json", timestamp)
            self.assertEqual(json.loads(path.read_text()), artifact)
            self.assertTrue(path.read_text().endswith("\n"))

    def test_v1_requires_measured_allocation_and_preserves_model(self):
        report = sample_report()
        report.pop("pooled_unmerging")
        with self.assertRaisesRegex(ValueError, "requires measured"):
            make_compact_model(report)
        report["pooled_unmerging"] = {
            "method": "post_fit_timing_unmerge_no_regression_refit",
            "all_merged_groups_resolved": True,
            "seconds_per_count": {
                "constraint_check_cell": 0.005,
                "constraint_check_call": 0.015,
                "selection_call": 0.3,
            },
            "groups": [{
                "group": "constraint_check_cell+constraint_check_call",
                "members": ["constraint_check_cell", "constraint_check_call"],
                "merged_seconds_per_count": 0.01,
                "member_cost_ratios": {
                    "constraint_check_cell": 1.0,
                    "constraint_check_call": 3.0,
                },
                "seconds_per_original_count": {
                    "constraint_check_cell": 0.005,
                    "constraint_check_call": 0.015,
                },
                "timing_evidence": [{
                    "source": "controlled_micro", "ratio": 3.0,
                }],
                "max_abs_training_prediction_drift_seconds": 0.001,
            }],
        }
        model = make_compact_model(report)
        self.assertEqual(model["counter_schema"], "v4")
        self.assertEqual(model["seconds_per_count"]["constraint_check_cell"], 0.005)
        self.assertEqual(model["seconds_per_count"]["constraint_check_call"], 0.015)
        self.assertEqual(model["merged_group_coefficients"][
            "constraint_check_cell+constraint_check_call"], 0.01)
        collinearity = make_collinearity_export(report)
        group = collinearity["merged_groups"][0]
        self.assertEqual(group["allocated_member_seconds_per_count"][
            "constraint_check_call"], 0.015)
        self.assertEqual(group["timing_evidence"][0]["source"],
                         "controlled_micro")

    def test_incomplete_allocation_saves_diagnostics_without_fake_weights(self):
        report = sample_report()
        allocation = report["pooled_unmerging"]
        allocation["all_merged_groups_resolved"] = False
        allocation["seconds_per_count"]["constraint_check_cell"] = None
        allocation["seconds_per_count"]["constraint_check_call"] = None
        allocation["unresolved_groups"] = [{
            "group": "constraint_check_cell+constraint_check_call",
            "members": ["constraint_check_cell", "constraint_check_call"],
            "missing_or_unstable_counters": ["constraint_check_call"],
            "reason": "unstable micro timing",
        }]
        allocation["groups"][0] = {
            "group": "constraint_check_cell+constraint_check_call",
            "status": "unresolved",
            "members": ["constraint_check_cell", "constraint_check_call"],
            "reason": "unstable micro timing",
            "missing_or_unstable_counters": ["constraint_check_call"],
            "merged_seconds_per_count": 0.01,
            "member_cost_ratios": None,
            "seconds_per_original_count": None,
            "timing_evidence": [],
            "max_abs_training_prediction_drift_seconds": None,
        }
        report["warnings"] = ["Unresolved group: unstable micro timing"]
        allocation["held_out_validation"] = None
        allocation["held_out_validation_by_size"] = {}
        model = make_compact_model(report)
        self.assertEqual(model["held_out_score_basis"],
                         "pooled_merged_regression")
        self.assertEqual(model["held_out_score"]["mae_seconds"], 0.002)
        self.assertEqual(model["held_out_score_by_size"]["size7"][
            "mae_seconds"], 0.002)
        self.assertFalse(model["usable_for_tuning"])
        self.assertEqual(model["status"], "incomplete")
        self.assertIsNone(model["seconds_per_count"]["constraint_check_cell"])
        self.assertEqual(model["seconds_per_count"]["selection_call"], 0.3)
        with self.assertRaisesRegex(ValueError, "Unresolved calibration"):
            predict_seconds(model, {
                name: 0 for name in report["provenance"]["counter_schema"]})
        collinearity = make_collinearity_export(report)
        self.assertEqual(collinearity["merged_groups"][0]["status"], "unresolved")
        self.assertEqual(collinearity["merged_groups"][0]["reason"],
                         "unstable micro timing")
        projected = pooled_validation_projection(report)
        self.assertEqual(projected["seconds_per_count"]["constraint_check_cell"], 0.01)
        self.assertEqual(projected["seconds_per_count"]["constraint_check_call"],
                         0.01)
        self.assertTrue(projected["diagnostic_projection"])
        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "model.json"
            col_path = Path(directory) / "collinearity.json"
            export_compact_model(report, model_path)
            export_collinearity(report, col_path)
            self.assertIsNone(json.loads(model_path.read_text())[
                "seconds_per_count"]["constraint_check_cell"])
            self.assertFalse(json.loads(col_path.read_text())[
                "usable_for_tuning"])

    def test_persist_and_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.json"
            export_compact_model(sample_report(), path,
                                 "detailed.json", "2026-11-22T12:00:00+00:00")
            model = load_compact_model(path)
            self.assertEqual(model["source_calibration_file"], "detailed.json")
            self.assertEqual(set(model["seconds_per_count"]),
                             set(sample_report()["provenance"]["counter_schema"]))

    def test_rejects_unknown_or_duplicate_group_members(self):
        report = sample_report()
        report["fits"]["all"]["coefficients"]["collinearity"]["groups"][0][
            "members"].append("unknown")
        with self.assertRaises(ValueError):
            make_compact_model(report)

    def test_runtime_rejects_mismatched_counter_schema(self):
        model = make_compact_model(sample_report())
        with self.assertRaises(ValueError):
            predict_seconds(model, {"node_copy": 1})


if __name__ == "__main__":
    unittest.main()
