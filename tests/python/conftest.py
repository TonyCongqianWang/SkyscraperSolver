"""Test groups and the import environment of the Python tests.

pytest imports the packages from src/python and the shared test helpers from
tests/python (pythonpath in pyproject.toml). The same directories are put on
PYTHONPATH for subprocesses the tests start, so they import this checkout
too.

Every test module belongs to exactly one CI group, selected with --group:

- native: C harnesses that link the real solver sources (solver behaviour),
          the shared build component definition and the parameter
          registry with its generated code.
- interface: the native Python interface, the skyscraper_api contract and
          the skyscraper frontend (python-interface CI job, which runs them
          with unittest and needs neither NumPy nor pytest).
- tuning: work calibration, SPSA tuning and benchmark/verification tooling.
- data:   dataset generation, puzzle bank curation, the binary puzzle
          databases (puzzle_data), website assets and the independent Python
          solver backends (also as skyscraper_api backends).

Modules outside the selected group are not imported at all, so a group's
job only needs that group's dependencies (e.g. NumPy only for `data`); a
marker filter (-m) would still import every module first. A test module
missing from GROUPS is a usage error, so it cannot silently drop out of CI.
"""
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TESTS = Path(__file__).resolve().parent
IMPORT_PATHS = (ROOT / "src" / "python", TESTS)

GROUPS = {
    "native": (
        "test_cache_copy", "test_cache_schedule", "test_cell_distance",
        "test_effective_depth", "test_line_masks",
        "test_lookahead_depth", "test_lookahead_marking",
        "test_lookahead_sides", "test_lookahead_verification",
        "test_negative_lookahead_guard", "test_robustness",
        "test_root_initialization", "test_search_outcomes",
        "test_speculative_registration", "test_stdin_mode",
        "test_unified_search",
        "test_valid_depth", "test_line_support",
        "test_build_components", "test_parameter_registry",
    ),
    "interface": (
        "test_interface", "test_budgets", "test_api", "test_backend_registry",
        "test_concurrency",
        "test_native_backend", "test_package_boundaries",
    ),
    "tuning": (
        "test_aggregate_runs",
        "test_interface_runner",
        "test_kaggle_models",
        "test_comparison_reader", "test_numpy_free_modules", "test_comparison_timeouts",
        "test_compare_profiles",
        "test_param_scales", "test_spsa_reporting",
        "test_spsa_statistics", "test_spsa_workflow", "test_sweep_tune",
        "test_tuning_interface", "test_tuning_work", "test_verification_signature",
        "test_work_benchmark_seed", "test_work_calibration",
        "test_work_calibration_interface",
        "test_work_micro_verification",
        "test_work_model_export", "test_work_section_plausibility",
    ),
    "data": (
        "test_cpsat_backend", "test_curate_puzzle_bank",
        "test_curation_policy", "test_dataset_generation",
        "test_dataset_sessions", "test_fill_curated",
        "test_fill_curated_retry", "test_puzzle_data",
        "test_puzzle_data_solver", "test_python_solver_verification",
        "test_reference_backends",
        "test_size9_verification", "test_unique_puzzle_bank",
        "test_web_assets", "test_z3_backend",
    ),
}
MODULE_GROUP = {module: group for group, modules in GROUPS.items()
                for module in modules}


def pytest_addoption(parser):
    parser.addoption(
        "--group", choices=sorted(GROUPS), default=None,
        help="Only collect test modules of this CI group (see conftest.py).")


def pytest_configure(config):
    inherited = os.environ.get("PYTHONPATH")
    os.environ["PYTHONPATH"] = os.pathsep.join(
        [*map(str, IMPORT_PATHS), *([inherited] if inherited else [])])
    missing = sorted(path.stem for path in TESTS.rglob("test_*.py")
                     if path.stem not in MODULE_GROUP)
    if missing:
        raise pytest.UsageError(
            "Test modules without a CI group in conftest.GROUPS: "
            + ", ".join(missing))


def pytest_ignore_collect(collection_path, config):
    group = config.getoption("--group")
    if group is None or collection_path.suffix != ".py":
        return None
    module = collection_path.stem
    if module in MODULE_GROUP and MODULE_GROUP[module] != group:
        return True
    return None
