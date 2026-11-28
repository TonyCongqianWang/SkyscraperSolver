"""Strict loader and parser for the instrumented solver's pooled work model."""
import hashlib
import json
import math
import warnings
from pathlib import Path

from calibrate_work import COUNTER_NAMES, SCHEMA
from comparison_measurements import search_status
from work_model_export import FORMAT, FORMAT_VERSION, predict_seconds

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


def parse_record(lines, model, allow_incomplete=False):
    """Require exactly one counter record; incomplete search is opt-in for diagnostics."""
    lines = list(lines)
    status = search_status(lines)
    if status != "ok" and not (allow_incomplete and status == "timeout"):
        raise ValueError("Incomplete search or invalid search status; work prediction rejected")
    records = [line.strip() for line in lines
               if line.strip().startswith("WORK_COUNTERS ")]
    if len(records) != 1:
        raise ValueError("Expected exactly one WORK_COUNTERS record; check instrumented build")
    parts = records[0].split()
    if len(parts) < 5 or parts[:2] != ["WORK_COUNTERS", SCHEMA]:
        raise ValueError("Work output counter schema mismatch")
    parsed = {}
    for field in parts[2:]:
        if field.count("=") != 1:
            raise ValueError("Malformed work counter field")
        name, raw = field.split("=", 1)
        if name in parsed or not raw.isdecimal():
            raise ValueError("Duplicated or non-integer work counter")
        parsed[name] = int(raw)
    if set(parsed) != set(COUNTER_NAMES) | {"nodes", "solutions"}:
        raise ValueError("Incomplete work counter record")
    counters = {name: parsed[name] for name in COUNTER_NAMES}
    seconds = predict_seconds(model, counters)
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Invalid predicted work")
    return seconds, parsed["nodes"], parsed["solutions"]
