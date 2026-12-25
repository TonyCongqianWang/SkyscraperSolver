"""The native solver as a skyscraper_api backend (registered as "native").

A thin adapter over Solver: tuning, budgets, work counters, workspaces,
cancellation and the process runner stay on Solver and runner directly.
"""

from functools import lru_cache
from pathlib import Path

from skyscraper_api import (BackendUnavailableError, SolveOptions, SolveResult,
                            Status as ApiStatus)

from .build import HERE, SUFFIX
from .solver import Solver, Status

_STATUS = {
    Status.COMPLETE: ApiStatus.COMPLETE, Status.LIMIT: ApiStatus.LIMIT,
    Status.CANCELLED: ApiStatus.CANCELLED, Status.INVALID: ApiStatus.INVALID,
    Status.ERROR: ApiStatus.ERROR, Status.TIMEOUT: ApiStatus.TIMEOUT,
}


@lru_cache(maxsize=None)
def _values(mask):
    """The ascending values of a domain mask; there are at most 512 masks."""
    return tuple(v for v in range(1, mask.bit_length() + 1) if mask >> (v - 1) & 1)


class NativeBackend:
    """Solve with a built native library variant (default native_fixed).

    solve_many runs one native batch per puzzle size. The underlying Solver
    is available as the solver attribute.
    """

    name = "native"

    def __init__(self, variant="native_fixed", *, library_dir=None):
        directory = Path(HERE / "build" if library_dir is None else library_dir)
        try:
            self.solver = Solver(variant, library_dir=directory)
        except FileNotFoundError as error:
            raise BackendUnavailableError(
                f"The {variant} library is not built ({directory / (variant + SUFFIX)}); "
                f"run `python -m skyscraper_native.build`") from error
        except (OSError, RuntimeError) as error:
            raise BackendUnavailableError(
                f"The {variant} library cannot be loaded: {error}") from error

    @property
    def max_size(self):
        return self.solver._library.max_size

    def solve(self, puzzle, options=SolveOptions()):
        return self.solve_many([puzzle], options)[0]

    def solve_many(self, puzzles, options=SolveOptions()):
        puzzles = list(puzzles)
        for puzzle in puzzles:
            if puzzle.size > self.max_size:
                raise ValueError(f"The native backend supports sizes 1 to {self.max_size}, "
                                 f"not {puzzle.size}")
        results = [None] * len(puzzles)
        for size in sorted({p.size for p in puzzles}):
            rows = [i for i, p in enumerate(puzzles) if p.size == size]
            for i, result in zip(rows, self._batch([puzzles[i] for i in rows], size, options)):
                results[i] = result
        return results

    def _batch(self, puzzles, size, options):
        clues = bytearray(b"".join(bytes(p.clues) for p in puzzles))
        givens = bytearray(b"".join(bytes(p.givens) for p in puzzles))
        # Without a limit the solver stores only the last solution.
        keep = options.return_solutions
        batch = self.solver.solve_batch(clues, size=size, givens=givens,
                                        max_solutions=options.max_solutions, grids=keep,
                                        domains=options.keeps_domains)
        cells = size * size
        for index, row in enumerate(batch.rows):
            solutions = ()
            if keep:
                packed = bytes(batch.solution_grids(index))
                solutions = tuple(tuple(packed[k:k + cells])
                                  for k in range(0, len(packed), cells))
            domains = None
            if options.keeps_domains:
                domains = tuple(map(_values, batch.solution_domains(index)))
            yield SolveResult(
                _STATUS.get(Status(row.status), ApiStatus.ERROR), row.solutions_found,
                solutions, self.name, {"nodes": row.nodes, "clue_checks": row.clue_checks,
                                       "cells_checked": row.cells_checked}, domains)
