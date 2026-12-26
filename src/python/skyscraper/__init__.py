"""Backend-agnostic Skyscraper solver frontend.

Pass a backend instance, or a registered backend name that is resolved
lazily through the skyscraper.backends entry points::

    import skyscraper

    puzzle = skyscraper.Puzzle.parse("3 2 1 2  2 3 2 1  2 2 1 4  2 3 3 1")
    result = skyscraper.solve(puzzle, backend="native", max_solutions=2)

A name builds a new backend on every call; to reuse one, call
get_backend once and pass the instance.
"""

from skyscraper_api import (Backend, BackendError, BackendNotFoundError,
                            BackendUnavailableError, BatchBackend,
                            DuplicateBackendError, Puzzle, PuzzleFormatError,
                            SolveOptions, SolveResult, Status, check_solution)

from .registry import BackendInfo, backend_names, describe_backends, load_backend

__all__ = [
    "Backend", "BackendError", "BackendInfo", "BackendNotFoundError",
    "BackendUnavailableError", "BatchBackend", "DuplicateBackendError", "Puzzle",
    "PuzzleFormatError", "SolveOptions", "SolveResult", "Status", "backend_names",
    "check_solution", "describe_backends", "get_backend", "load_backend", "solve",
    "solve_many",
]


def get_backend(backend, **options):
    """Return backend itself when it is an instance, else load it by name."""
    if isinstance(backend, str):
        return load_backend(backend, **options)
    if options:
        raise TypeError("Backend options apply only to a backend given by name")
    if not isinstance(backend, Backend):
        raise TypeError("backend must be a registered name or a Backend instance")
    return backend


def _puzzle(value):
    if isinstance(value, Puzzle):
        return value
    if isinstance(value, str):
        return Puzzle.from_line(value)
    raise TypeError("A puzzle must be a Puzzle or a benchmark-row string")


def _checked(result):
    if not isinstance(result, SolveResult):
        raise BackendError("Backend returned something other than a SolveResult")
    return result


def solve(puzzle, *, backend, max_solutions=1, return_solutions=True):
    """Solve one puzzle: a Puzzle or a benchmark row such as '"0 0 0 0"'."""
    options = SolveOptions(max_solutions, return_solutions)
    return _checked(get_backend(backend).solve(_puzzle(puzzle), options))


def solve_many(puzzles, *, backend, max_solutions=1, return_solutions=True):
    """Solve puzzles in order, in one batch when the backend supports it."""
    options = SolveOptions(max_solutions, return_solutions)
    if isinstance(puzzles, str):
        raise TypeError("puzzles must be a list of puzzles or benchmark rows, not one string")
    items = [_puzzle(p) for p in puzzles]
    instance = get_backend(backend)
    if isinstance(instance, BatchBackend):
        results = list(instance.solve_many(items, options))
        if len(results) != len(items):
            raise BackendError("Backend returned a different number of results")
    else:
        results = [instance.solve(p, options) for p in items]
    return [_checked(r) for r in results]
