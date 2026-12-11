"""Tests for interface section timing and calibration plausibility diagnostics."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import calibrate_work as calibration
from work_section_plausibility import (
    TIMED_SECTIONS, ATOMIC_SECTIONS, micro_sections_from_array,
    summarize_plausibility,
)


class WorkSectionPlausibilityTests(unittest.TestCase):
    def _model(self):
        names = calibration.COUNTER_NAMES
        return {
            "seconds_per_count": {name: (
                2e-6 if name == "cache_pair_copy_call"
                else 3e-7 if name == "cache_pair_copy" else 0.0)
                for name in names},
            "collinearity": {"groups": [
                {"name": name, "members": [name],
                 "aggregation": "sum_raw_counts"}
                for name in names]},
        }

    def test_micro_array_maps_to_timed_sections(self):
        names = calibration.COUNTER_NAMES
        micro = np.zeros((len(names), 4), np.uint64)
        i = names.index("cache_pair_copy_call")
        micro[i] = (128, 2, 5000, 18)
        rows = micro_sections_from_array(micro, names, 1_000_000_000)
        self.assertEqual({r["section"] for r in rows},
                         set(TIMED_SECTIONS) | set(ATOMIC_SECTIONS))
        record = next(r for r in rows if r["section"] == "cache_pair_copy_call")
        self.assertEqual((record["calls"], record["samples"], record["sampled_volume"]),
                         (128, 2, 18))
        self.assertEqual(record["volume_counter"], "cache_pair_copy")
        self.assertAlmostEqual(record["sampled_cpu_seconds"], 5e-6)
        bad = micro.copy()
        bad[i] = (1, 2, 5000, 18)
        with self.assertRaises(ValueError):
            micro_sections_from_array(bad, names, 1_000_000_000)
        bad = micro.copy()
        bad[names.index("assignment")] = (1, 1, 1, 0)
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            micro_sections_from_array(bad, names, 1_000_000_000)
        with self.assertRaises(ValueError):
            micro_sections_from_array(micro[:-1], names, 1_000_000_000)
        with self.assertRaises(ValueError):
            micro_sections_from_array(micro, names, None)

    def test_plausibility_only_compares_matching_sampled_work(self):
        model = self._model()
        rows = []
        for samples, volume in [(1, 8), (3, 9), (5, 24), (9, 60)]:
            expected = 2e-6 * samples + 3e-7 * volume
            rows.append({"micro_sections": [{
                "section": "cache_pair_copy_call",
                "samples": samples,
                "sampled_volume": volume,
                "sampled_cpu_seconds": expected * 1.4,
            }]})
        result = summarize_plausibility(rows, model, calibration.COUNTER_NAMES)
        self.assertAlmostEqual(result["plausibility_score"], 1.0)
        self.assertEqual(result["scored_sections"], 1)
        section = result["sections"]["cache_pair_copy_call"]
        self.assertAlmostEqual(section["pearson_r"], 1.0)
        self.assertAlmostEqual(section["measured_to_model_ratio"], 1.4)
        self.assertEqual(section["total_sampled_packages"], 18)
        self.assertIsNone(result["sections"]["index_copy_call"]["pearson_r"])

    def test_timed_affine_cost_split_is_identifiable_across_sizes(self):
        from work_section_plausibility import timed_affine_fit
        samples = [
            (0.000002 * calls + 0.0000005 * volume, calls, volume)
            for calls, volume in ((20, 140), (80, 640), (100, 900),
                                  (15, 135), (5, 45), (100, 700))
        ]
        result = timed_affine_fit(samples)
        self.assertTrue(result["identifiable"])
        self.assertAlmostEqual(result["sampled_call_seconds"], 2e-6, places=11)
        self.assertAlmostEqual(result["sampled_volume_seconds"], 5e-7, places=11)
        self.assertAlmostEqual(
            result["seconds_per_volume_relative_to_call"], 0.25, places=6)
        ambiguous = timed_affine_fit(
            [(0.00001 * n, n, 8 * n) for n in (2, 3, 4, 5)])
        self.assertFalse(ambiguous["identifiable"])

    def test_zero_coefficients_and_timing_do_not_fake_correlation(self):
        model = self._model()
        model["seconds_per_count"]["cache_pair_copy_call"] = 0.0
        model["seconds_per_count"]["cache_pair_copy"] = 0.0
        rows = [
            {"micro_sections": [{
                "section": "cache_pair_copy_call", "samples": i,
                "sampled_volume": 8 * i, "sampled_cpu_seconds": i * 0.1,
            }]} for i in (1, 2, 3)]
        result = summarize_plausibility(rows, model, calibration.COUNTER_NAMES)
        self.assertIsNone(result["plausibility_score"])
        self.assertIsNone(result["sections"]["cache_pair_copy_call"]["pearson_r"])

    def test_micro_timed_variant_matches_work_counters(self):
        from calibration_fixtures import missing_libraries
        if missing_libraries():
            self.skipTest("interface libraries not built (python python_interface/build.py)")
        from python_scripts.interface_runner import InterfaceRunner, read_benchmark_rows
        clues, givens = read_benchmark_rows(
            calibration.ROOT / "benchmark_sets" / "benchmarkSet8_easy50.txt", 4)
        with InterfaceRunner("work_tunable", workers=0) as plain, \
                InterfaceRunner("work_timing_tunable", workers=0) as timed:
            counted = plain.run(clues, givens=givens, max_solutions=2, work=True)
            micro = timed.run(clues, givens=givens, max_solutions=2, work=True, micro=True)
        self.assertTrue(counted.equal_results(micro))
        for row in range(len(clues)):
            sections = micro_sections_from_array(
                micro.micro[row], calibration.COUNTER_NAMES, micro.micro_ticks_per_second)
            for record in sections:
                self.assertLessEqual(record["samples"], record["calls"])
                self.assertEqual(record["calls"], int(counted.work[
                    row, calibration.COUNTER_NAMES.index(record["section"])]))


if __name__ == "__main__":
    unittest.main()
