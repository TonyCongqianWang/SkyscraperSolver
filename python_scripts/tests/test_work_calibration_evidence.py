"""Check that the archived benchmark results refer to the exact model bytes."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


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
        before = json.loads(snapshot.read_text())
        active = json.loads((ROOT / default).read_text())
        for key in ("seconds_per_count", "intercept_seconds", "merged_group_coefficients"):
            self.assertEqual(before[key], active[key])
        self.assertEqual(active["allocated_validation_status"], "evaluated")
        self.assertEqual(active["held_out_score_basis"], "allocated_model")
        self.assertEqual(active["held_out_score"], evidence["scores"][default]["nontraining"])
        self.assertEqual(active["allocated_validation_input_sha256"],
                         evidence["scores"][default]["sha256"])
        self.assertEqual(evidence["scores"][default]["training_overlap"]["training_puzzles"], 0)
