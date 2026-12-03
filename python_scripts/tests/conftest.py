"""Allow pytest entrypoints to import repository Python packages.

Every test module belongs to exactly one CI group, selected with `-m`:

- native: C harnesses that link the real solver sources (solver behaviour).
- tuning: work calibration, SPSA tuning and benchmark/verification tooling.
- data:   dataset generation, puzzle bank curation, website assets and the
          independent Python solver backends.

A module missing from GROUPS is a collection error, so a new test cannot
silently drop out of every CI job.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TESTS = Path(__file__).resolve().parent
for path in (ROOT, TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

GROUPS = {
    "native": (
        "test_cache_copy", "test_cache_schedule", "test_cell_distance",
        "test_effective_depth", "test_line_masks", "test_line_order",
        "test_lookahead_depth", "test_lookahead_marking",
        "test_lookahead_sides", "test_lookahead_verification",
        "test_negative_lookahead_guard", "test_robustness",
        "test_root_initialization", "test_search_outcomes",
        "test_speculative_registration", "test_unified_search",
        "test_valid_depth", "test_visibility_dp",
    ),
    "tuning": (
        "test_comparison_timeouts", "test_spsa_reporting",
        "test_spsa_statistics", "test_spsa_workflow", "test_sweep_tune",
        "test_tuning_work", "test_verification_signature",
        "test_work_benchmark_seed", "test_work_calibration",
        "test_work_calibration_evidence", "test_work_micro_verification",
        "test_work_model_export", "test_work_section_plausibility",
    ),
    "data": (
        "test_cpsat_backend", "test_curate_puzzle_bank",
        "test_curation_policy", "test_dataset_generation",
        "test_dataset_sessions", "test_fill_curated",
        "test_fill_curated_retry", "test_python_solver_verification",
        "test_size9_verification", "test_unique_puzzle_bank",
        "test_web_assets", "test_z3_backend",
    ),
}
MODULE_GROUP = {module: group for group, modules in GROUPS.items()
                for module in modules}


def pytest_configure(config):
    for group in GROUPS:
        config.addinivalue_line(
            "markers", f"{group}: test module in the '{group}' CI group")


def pytest_collection_modifyitems(config, items):
    missing = set()
    for item in items:
        module = item.path.stem
        group = MODULE_GROUP.get(module)
        if group is None:
            missing.add(module)
        else:
            item.add_marker(getattr(pytest.mark, group))
    if missing:
        raise pytest.UsageError(
            "Test modules without a CI group in conftest.GROUPS: "
            + ", ".join(sorted(missing)))
