"""Strict loader for the pooled work model (calibration/work_calibration.model.json).

Standard library only: the C build (generate_work_calibration_header.py for
`make INSTRUMENT=1 WORK_TIMEOUT=1`) and the interface tests use it without
NumPy. tuning_work_runtime re-exports load_model and DEFAULT_MODEL.
"""
import hashlib
import json
import math
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from work_counters import COUNTER_NAMES, SCHEMA  # noqa: E402
from work_model_export import FORMAT, FORMAT_VERSION  # noqa: E402

DEFAULT_MODEL = (Path(__file__).resolve().parents[1] / "calibration"
                 / "work_calibration.model.json")


def load_model(path=DEFAULT_MODEL):
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(
            f"Current 48-counter work model missing at {source}. "
            "Generate a candidate with python3 python_scripts/calibrate_work.py, then promote it explicitly.")
    payload = source.read_bytes()
    model = json.loads(payload)
    if (model.get("format") != FORMAT
            or model.get("format_version") != FORMAT_VERSION
            or model.get("fit") != "pooled"
            or model.get("counter_schema") != SCHEMA):
        raise ValueError("Unsupported pooled work calibration format or counter schema")
    if model.get("usable_for_tuning") is False:
        raise ValueError("Unresolved work calibration: incomplete model cannot be used "
                         "for tuning; inspect calibration warnings")
    coeffs = model.get("seconds_per_count", {})
    if set(coeffs) != set(COUNTER_NAMES):
        raise ValueError("Work counter names do not match model schema")
    for value in [model.get("intercept_seconds"), *coeffs.values()]:
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("Invalid work model coefficient")
    if model.get("provisional_allocation"):
        warnings.warn("Provisional work calibration: allocated ranking accuracy is unverified", RuntimeWarning, stacklevel=2)
    elif (model.get("allocated_validation_status") == "not_evaluated"
          or ("held_out_score_basis" in model
              and model["held_out_score_basis"] != "allocated_model"
              and model.get("allocated_validation_status") != "evaluated")):
        warnings.warn("Work calibration allocation has not been evaluated against native held-out timings; "
                      "historical regression scores do not validate the current coefficients",
                      RuntimeWarning, stacklevel=2)
    return model, hashlib.sha256(payload).hexdigest()
