"""Tiny puzzle databases and library checks for the calibration tests."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT, ROOT / "python_scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

CALIBRATION_VARIANTS = ("native_tunable", "work_tunable", "work_timing_tunable")
TINY_COUNTS = {"train": 12, "val": 4, "benchmark": 2}
TINY_MASKS = 4


def missing_libraries():
    """Names of the interface libraries calibration needs that are not built."""
    from python_interface.build import HERE, SUFFIX
    return [variant for variant in CALIBRATION_VARIANTS
            if not (HERE / "build" / (variant + SUFFIX)).is_file()]


def make_tiny_databases(directory, groups=("le7", "s8", "s9"), seed=11):
    """Generate small le7/s8/s9 databases into directory with the package API."""
    from python_scripts.puzzle_data.generate import generate
    directory = Path(directory)
    for group in groups:
        generate(group, directory / f"{group}.sqlite", seed=seed, counts=TINY_COUNTS,
                 masks=TINY_MASKS, created_at="2026-01-01T00:00:00Z",
                 log=lambda *args, **kwargs: None)
    return directory
