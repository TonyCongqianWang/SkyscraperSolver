"""Check that the archived benchmark results refer to the exact model bytes."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
ARCHIVED_NOV28 = "calibration/work_calibration.nov28.model.json"


class CalibrationEvidenceTests(unittest.TestCase):
    def test_benchmarked_model_hashes(self):
        evidence = json.loads((ROOT / "calibration/evidence/work_calibration.validation.json").read_text())
        self.assertFalse(evidence["refreshed_model_benchmarked"])
        for path, score in evidence["scores"].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(),
                             score["sha256"])

    def test_final_benchmark_hashes_and_promoted_coefficients(self):
        evidence = json.loads((ROOT / "calibration/evidence/work_calibration.final-validation.json").read_text())
        default = "calibration/work_calibration.model.json"
        snapshot = ROOT / evidence["benchmarked_default_snapshot"]
        for path, score in evidence["scores"].items():
            artifact = snapshot if path == default else ROOT / path
            self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(),
                             score["sha256"])
        # The November 28 default was replaced on December 4; its bytes
        # are archived at ARCHIVED_NOV28 and still carry this benchmark.
        before = json.loads(snapshot.read_text())
        active = json.loads((ROOT / ARCHIVED_NOV28).read_text())
        for key in ("seconds_per_count", "intercept_seconds", "merged_group_coefficients"):
            self.assertEqual(before[key], active[key])
        self.assertEqual(active["allocated_validation_status"], "evaluated")
        self.assertEqual(active["held_out_score_basis"], "allocated_model")
        self.assertEqual(active["held_out_score"], evidence["scores"][default]["nontraining"])
        self.assertEqual(active["allocated_validation_input_sha256"],
                         evidence["scores"][default]["sha256"])
        self.assertEqual(evidence["scores"][default]["training_overlap"]["training_puzzles"], 0)

    def test_december_default_matches_recorded_calibration(self):
        evidence = json.loads((ROOT / "calibration/evidence/work_calibration.2026-12-04.json").read_text())
        model_path = ROOT / evidence["model_path"]
        self.assertEqual(hashlib.sha256(model_path.read_bytes()).hexdigest(),
                         evidence["model_file_sha256"])
        self.assertEqual(hashlib.sha256((ROOT / evidence["replaced_default_path"]).read_bytes()).hexdigest(),
                         evidence["replaced_default_sha256"])
        model = json.loads(model_path.read_text())
        self.assertEqual(model["source_git_commit"], evidence["source_git_commit"])
        self.assertTrue(model["usable_for_tuning"])
        self.assertEqual(model["allocated_validation_status"], "evaluated")
        for name in evidence["collinearity"]["constant_counters"]:
            self.assertEqual(model["seconds_per_count"][name], 0.0)
