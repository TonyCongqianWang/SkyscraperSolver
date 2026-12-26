"""Helpers shared by the native interface tests (test_interface, test_budgets,
test_interface_runner), kept out of the test modules so that no test module
imports another."""
import ctypes
import os
from pathlib import Path
import re
import shlex

from skyscraper_native import components
from skyscraper_native.build import HERE, ROOT
from skyscraper_native.solver import _RAW_REALLOC

SCRATCH = ROOT / "scratch"
LIBRARIES = Path(os.environ.get("SKY_TEST_LIBRARIES", HERE / "build"))
# A runtime change that alters the search on the size-9 interface fixture
# and the size-7 runner puzzles, and keeps both cheap.
CHANGE = {"SEL_FAILURE_WEIGHT_LE7": 1.0, "SEL_FAILURE_WEIGHT_S9": 0.0}


def signature(row):
    return row.solutions_found, row.nodes, row.clue_checks, row.cells_checked


def line_arguments(values):
    return " ".join(map(str, values))


def read_cli(stdout):
    totals = tuple(int(re.search(rf"^{name}: (\d+)$", stdout, re.M)[1])
                   for name in ("Solutions found", "Nodes visited", 
                                "Clue checks", "Cells checked"))
    grid = bytes(int(value) for line in stdout.splitlines()
                 if re.fullmatch(r"\d(?: \d)*", line) for value in line.split())
    counter_line = re.search(r"^WORK_COUNTERS v4 solutions=\d+ nodes=\d+ (.*)$", stdout, re.M)
    counters = dict((name, int(value)) for name, value in
                    (entry.split("=") for entry in counter_line[1].split()))
    return totals, grid, counters

MODEL = ROOT / "calibration" / "work_calibration.model.json"


def load_puzzles(name, count):
    lines = [line for line in (ROOT / "puzzle_bank/ci" / name).read_text().splitlines()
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


_RESIZE = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t)
_KEPT = []  # the callbacks, for as long as their addresses may be used


def resizer(largest):
    """The address of a resize function for the solver that fails above `largest`
    bytes, and the list of the sizes asked for."""
    sizes = []

    @_RESIZE
    def resize(block, size):
        sizes.append(size)
        return _RESIZE(_RAW_REALLOC)(block, size) if size <= largest else None

    _KEPT.append(resize)
    return sizes, ctypes.cast(resize, ctypes.c_void_p).value
