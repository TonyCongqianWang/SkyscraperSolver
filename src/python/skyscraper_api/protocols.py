"""The backend protocol and its optional capabilities."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from .types import Puzzle, SolveOptions, SolveResult

ENTRY_POINT_GROUP = "skyscraper.backends"
"""Packaging entry-point group for backends.

Each entry point names a backend; its object is a callable (usually the
backend class) that takes keyword options and returns a Backend. Loading it
may raise BackendUnavailableError when an optional dependency or a native
library is missing.
"""


@runtime_checkable
class Backend(Protocol):
    """A solver the frontend can drive.

    name is the backend's registered name. solve returns one SolveResult and
    raises ValueError for a puzzle the backend cannot take at all (for
    example an unsupported size).
    """

    name: str

    def solve(self, puzzle: Puzzle, options: SolveOptions = SolveOptions()) -> SolveResult:
        ...


@runtime_checkable
class BatchBackend(Backend, Protocol):
    """Optional capability: solve several puzzles in one call, more cheaply
    than one solve per puzzle. Results are in input order."""

    def solve_many(self, puzzles: Sequence[Puzzle],
                   options: SolveOptions = SolveOptions()) -> list[SolveResult]:
        ...
