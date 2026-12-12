"""The Z3 and CP-SAT reference solvers behind the skyscraper_api contract.

Each backend is skipped when its solver package is not installed.
"""
from pathlib import Path

import pytest

from skyscraper_api import BackendUnavailableError, Puzzle, SolveOptions, Status, check_solution

ROOT = Path(__file__).resolve().parents[2]
BACKENDS = {"z3": "z3", "cpsat": "ortools"}


def _backend(name):
    from skyscraper_reference.backends import CpSatBackend, Z3Backend
    pytest.importorskip(BACKENDS[name])
    return {"z3": Z3Backend, "cpsat": CpSatBackend}[name]()


@pytest.fixture(params=sorted(BACKENDS), scope="module")
def backend(request):
    return _backend(request.param)


def test_empty_four_by_four(backend):
    empty = Puzzle((0,) * 16)
    result = backend.solve(empty, SolveOptions(0))
    assert (result.status, result.solution_count, result.solutions) == (Status.COMPLETE, 576, ())
    limited = backend.solve(empty, SolveOptions(3))
    assert (limited.status, limited.solution_count) == (Status.LIMIT, 3)
    assert len(set(limited.solutions)) == 3
    assert all(check_solution(empty, grid) for grid in limited.solutions)
    assert backend.solve(empty, SolveOptions(3, return_solutions=False)).solutions == ()


def test_unique_and_contradictory(backend):
    unique = Puzzle.parse("3 2 1 2 2 3 2 1 2 2 1 4 2 3 3 1")
    result = backend.solve(unique, SolveOptions(2))
    assert (result.status, result.solution_count) == (Status.COMPLETE, 1)
    assert result.solutions == ((2, 1, 4, 3, 3, 4, 2, 1, 4, 3, 1, 2, 1, 2, 3, 4),)
    assert result.backend == backend.name
    for puzzle in (Puzzle((4, 4) + (0,) * 14), Puzzle((0,) * 16, (1, 1) + (0,) * 14)):
        assert backend.solve(puzzle, SolveOptions(0)).solution_count == 0


def test_benchmark_counts(backend):
    sets = ROOT / "benchmark_sets"
    rows = (sets / "benchmarkSet7_python20.txt").read_text().splitlines()[:5]
    counts = (sets / "_num_solutions_benchmarkSet7_python20.txt").read_text().split()[:5]
    for row, count in zip(rows, counts):
        puzzle = Puzzle.from_line(row)
        result = backend.solve(puzzle, SolveOptions(0))
        assert (result.status, result.solution_count) == (Status.COMPLETE, int(count))


def test_missing_dependency_is_reported(monkeypatch):
    import builtins
    from skyscraper_reference.backends import CpSatBackend, Z3Backend
    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name.split(".")[0] in ("z3", "ortools"):
            raise ImportError(f"No module named {name!r}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    for factory in (Z3Backend, CpSatBackend):
        with pytest.raises(BackendUnavailableError, match=r"\[reference\]"):
            factory()
