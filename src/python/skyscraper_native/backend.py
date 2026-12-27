"""The native solver as a skyscraper_api backend (registered as "native").

A thin adapter over Solver: tuning, budgets, work counters, workspaces,
cancellation and the process runner stay on Solver and runner directly.
"""

import threading
from functools import lru_cache
from pathlib import Path

from skyscraper_api import (BackendUnavailableError, SolveOptions, SolveResult,
                            Status as ApiStatus)

from .build import HERE, SUFFIX, build_advice
from .interruptible import run_interruptibly
from .solver import Cancellation, Solver, Status

_STATUS = {
    Status.COMPLETE: ApiStatus.COMPLETE, Status.LIMIT: ApiStatus.LIMIT,
    Status.CANCELLED: ApiStatus.CANCELLED, Status.INVALID: ApiStatus.INVALID,
    Status.ERROR: ApiStatus.ERROR, Status.TIMEOUT: ApiStatus.TIMEOUT,
}


# Up to this limit the puzzles of a size are solved as batches, with room for all
# solutions of BATCH_BYTES at most. Beyond it the room grows with the solutions.
BATCH_LIMIT = 1024
BATCH_BYTES = 64 << 20
# A single puzzle gets this many guesses, about 10 ms, before a helper thread solves
# it, which costs more than most puzzles take.
QUICK_NODES = 10_000
_NO_MEMORY = "not enough memory for the solutions"


@lru_cache(maxsize=None)
def _values(mask):
    """The ascending values of a domain mask; there are at most 512 masks."""
    return tuple(v for v in range(1, mask.bit_length() + 1) if mask >> (v - 1) & 1)


class NativeBackend:
    """Solve with a built native library variant (default native_fixed).

    solve_many solves the puzzles of a size together. The underlying Solver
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
                f"{build_advice()}") from error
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
            step = 1
            if options.max_solutions <= BATCH_LIMIT:
                step = BATCH_BYTES // (size * size * max(options.max_solutions, 1))
            for start in range(0, len(rows), step):
                part = rows[start:start + step]
                for i, result in zip(part, self._batch([puzzles[i] for i in part], size,
                                                       options)):
                    results[i] = result
        return results

    def _batch(self, puzzles, size, options):
        grow = options.max_solutions > BATCH_LIMIT
        try:
            return list(self._solve(puzzles, size, options, grow))
        except MemoryError:
            if not grow:
                raise
            return [SolveResult(ApiStatus.ERROR, 0, (), self.name, {"reason": _NO_MEMORY})]

    def _solve_batch(self, clues, *, size, **options):
        """Solver.solve_batch, which Ctrl-C can stop."""
        if threading.current_thread() is not threading.main_thread():
            return self.solver.solve_batch(clues, size=size, **options)
        if len(clues) == 4 * size:
            batch = self.solver.solve_batch(clues, size=size, main_node_limit=QUICK_NODES,
                                            **options)
            if batch.rows[0].status != Status.TIMEOUT:
                return batch
        token = Cancellation()
        return run_interruptibly(
            lambda: self.solver.solve_batch(clues, size=size, cancellation=token, **options),
            token.request_stop)

    def _solve(self, puzzles, size, options, grow):
        clues = bytearray(b"".join(bytes(p.clues) for p in puzzles))
        givens = bytearray(b"".join(bytes(p.givens) for p in puzzles))
        # Without a limit the solver stores only the last solution.
        keep = options.return_solutions
        batch = self._solve_batch(clues, size=size, givens=givens,
                                  max_solutions=min(options.max_solutions, 2**64 - 1),
                                  grids=keep, grow=grow, domains=options.keeps_domains)
        cells = size * size
        for index, row in enumerate(batch.rows):
            solutions = ()
            details = {"nodes": row.nodes, "clue_checks": row.clue_checks,
                       "cells_checked": row.cells_checked}
            if row.status == Status.OUT_OF_MEMORY:
                details["reason"] = _NO_MEMORY
            elif keep:
                packed = bytes(batch.solution_grids(index))
                solutions = tuple(tuple(packed[k:k + cells])
                                  for k in range(0, len(packed), cells))
            domains = None
            if options.keeps_domains:
                domains = tuple(map(_values, batch.solution_domains(index)))
            yield SolveResult(
                _STATUS.get(Status(row.status), ApiStatus.ERROR), row.solutions_found,
                solutions, self.name, details, domains)
