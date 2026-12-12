"""Helpers shared by the native interface tests (test_interface, test_budgets,
test_interface_runner), kept out of the test modules so that no test module
imports another."""
import os
from pathlib import Path
import re
import shlex

from skyscraper_native import components
from skyscraper_native.build import HERE, ROOT

SCRATCH = ROOT / "scratch"
LIBRARIES = Path(os.environ.get("SKY_TEST_LIBRARIES", HERE / "build"))
CHANGE = {"PERIOD_COEF_SCALE_P00": 12000.0, "PERIOD_COEF_SCALE_P25": 12000.0}


def native_environment():
    env = os.environ.copy()
    for name in ("SOLVER_CPU_TIMEOUT", "SOLVER_WORK_TIMEOUT", "SOLVER_MAIN_NODE_LIMIT"):
        env.pop(name, None)
    return env


def signature(row):
    return row.solutions_found, row.nodes, row.main_nodes


def line_arguments(values):
    return " ".join(map(str, values))


def read_cli(stdout):
    totals = tuple(int(re.search(rf"^{name}: (\d+)$", stdout, re.M)[1])
                   for name in ("Solutions found", "Nodes visited", "Main nodes visited"))
    grid = bytes(int(value) for line in stdout.splitlines()
                 if re.fullmatch(r"\d(?: \d)*", line) for value in line.split())
    counter_line = re.search(r"^WORK_COUNTERS v1 solutions=\d+ nodes=\d+ (.*)$", stdout, re.M)
    counters = dict((name, int(value)) for name, value in
                    (entry.split("=") for entry in counter_line[1].split()))
    return totals, grid, counters

MODEL = ROOT / "calibration" / "work_calibration.model.json"


def load_puzzles(name, count):
    lines = [line for line in (ROOT / "benchmark_sets" / name).read_text().splitlines()
             if line.strip()][:count]
    puzzles = []
    for line in lines:
        parts = [bytes(map(int, part.split())) for part in shlex.split(line)]
        puzzles.append((parts[0], parts[1] if len(parts) > 1 else None))
    return puzzles


def cli_sources():
    """Sources of the native CLI (SKY_CLI_SRCS in src/c/components.mk)."""
    return components.sources("CLI")


def cli_include_flags():
    return components.include_flags("CLI")
