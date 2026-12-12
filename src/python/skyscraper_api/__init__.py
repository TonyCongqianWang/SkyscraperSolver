"""Backend-independent contract for Skyscraper solvers.

Standard library only. The frontend (skyscraper) and every backend
(skyscraper_native, skyscraper_reference, third-party distributions) depend
on this package; it depends on none of them.
"""

from .errors import (BackendError, BackendNotFoundError, BackendUnavailableError,
                     DuplicateBackendError)
from .protocols import ENTRY_POINT_GROUP, Backend, BatchBackend
from .types import (Puzzle, PuzzleFormatError, SolveOptions, SolveResult, Status,
                    check_solution)

__all__ = [
    "ENTRY_POINT_GROUP", "Backend", "BackendError", "BackendNotFoundError",
    "BackendUnavailableError", "BatchBackend", "DuplicateBackendError", "Puzzle",
    "PuzzleFormatError", "SolveOptions", "SolveResult", "Status", "check_solution",
]
