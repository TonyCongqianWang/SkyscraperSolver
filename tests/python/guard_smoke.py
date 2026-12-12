"""Run guarded entry points in a subprocess with clock fault injection.

Allocator absence is checked statically on the real libraries; see
allocator_guard.c for why the allocator wraps cannot fire at runtime.
"""
import ctypes as C
from pathlib import Path
import shlex
import sys

from skyscraper_native import Cancellation, Solver, Status
from skyscraper_native.build import VARIANTS
from skyscraper_native.solver import _pointer

ROOT = Path(__file__).resolve().parents[2]


def main(directory):
    for variant in VARIANTS:
        solver = Solver(variant, library_dir=directory)
        workspace = solver.make_workspace(2)
        assert solver.solve(bytes(8), workspace=workspace).rows[0].status == Status.LIMIT
        batch = solver.solve_batch(bytes(8) + bytes([3]) + bytes(7), size=2,
                                   max_solutions=2, workspace=workspace, grids=True)
        assert [row.status for row in batch.rows] == [Status.LIMIT, Status.INVALID]
        assert batch.rows[0].stored == 2
        all_solutions = solver.solve(bytes(8), workspace=workspace, max_solutions=0)
        assert (all_solutions.rows[0].solutions_found, all_solutions.rows[0].stored) == (2, 1)
        cancellation = Cancellation()
        cancellation.request_stop()
        assert solver.solve(bytes(8), cancellation=cancellation).processed == 0
        dll = solver._library.dll
        dll.guard_mode.argtypes = [C.c_int, C.c_void_p]
        storage = _pointer(workspace._workspace)
        dll.guard_mode.restype = None
        dll.guard_at_stop.argtypes = []
        dll.guard_at_stop.restype = C.c_ulonglong
        # The third wall clock read is after the first row's search and
        # before the next row is started.
        dll.guard_mode(3, storage.data)
        two_rows = solver.solve_batch(bytes(16), size=2, timing=True, max_solutions=0,
                                      workspace=workspace)
        assert [row.status for row in two_rows.rows] == [Status.COMPLETE, Status.UNPROCESSED]
        assert two_rows.processed == 1
        dll.guard_mode(-3, storage.data)
        assert solver.solve(bytes(8), timing=True).rows[0].status == Status.ERROR
        # CPU budgets read the thread clock; a failure is an ERROR row.
        dll.guard_mode(-4, storage.data)
        failed = solver.solve_batch(bytes(72), size=9, max_solutions=0, cpu_seconds=[1.0, 0.0],
                                    main_node_limit=[0, 2], workspace=workspace)
        assert [row.status for row in failed.rows] == [Status.ERROR, Status.TIMEOUT]
        # A stop that races a budget trip at the same checkpoint is CANCELLED,
        # and the batch starts no further rows.
        dll.guard_mode(-5, storage.data)
        raced = solver.solve_batch(bytes(72), size=9, max_solutions=0, cpu_seconds=1.0,
                                   workspace=workspace)
        assert raced.processed == 1, raced.processed
        assert [row.status for row in raced.rows] == [Status.CANCELLED, Status.UNPROCESSED]
        dll.guard_mode(0, storage.data)
        timed = solver.solve(bytes(36), max_solutions=0, main_node_limit=2, workspace=workspace)
        assert timed.rows[0].status == Status.TIMEOUT
        if variant == "work_timing_tunable":
            dll.guard_mode(-2, storage.data)
            assert solver.solve(bytes(36), micro=True, workspace=workspace).rows[0].status == Status.ERROR
            # Signal during an instrumented nested probe. The work done after
            # the signal must reach the next existing outer DFS checkpoint.
            dll.guard_mode(-1, storage.data)
            hard = solver.solve(bytes(36), max_solutions=0, micro=True, work=True,
                                workspace=workspace)
            assert hard.rows[0].status == Status.CANCELLED
            assert dll.guard_at_stop() < hard.work[solver.work_names.index("assignment")]
            # The stop also wins over a node budget that the same checkpoint
            # would trip.
            dll.guard_mode(-1, storage.data)
            raced = solver.solve(bytes(36), max_solutions=0, main_node_limit=2,
                                 workspace=workspace)
            assert raced.rows[0].status == Status.CANCELLED
        if variant.startswith("work"):
            check_late_stop(solver, workspace, dll, storage)
        assert solver.solve(bytes(8)).rows[0].status == Status.LIMIT


def check_late_stop(solver, workspace, dll, storage):
    """A stop after the search finished must not turn a final-check TIMEOUT
    into CANCELLED. With the default model, this puzzle's search completes
    within its 0.00099 s work budget at every checkpoint, and only the final
    work check reports TIMEOUT. The puzzle is the 18th of the set: the search
    must end just past the budget, so a change to the search (for example how
    givens count toward effective depth) can require another one."""
    line = [l for l in (ROOT / "benchmark_sets" / "benchmarkSet9_minimal20.txt")
            .read_text().splitlines() if l.strip()][17]
    parts = [bytes(map(int, p.split())) for p in shlex.split(line)]
    solver.set_work_model(ROOT / "calibration" / "work_calibration.model.json")
    kwargs = dict(givens=parts[1] if len(parts) > 1 else None, workspace=workspace,
                  timing=True, work_seconds=0.00099)
    assert solver.solve(parts[0], **kwargs).rows[0].status == Status.TIMEOUT
    # The third wall clock read follows the row's search.
    dll.guard_mode(3, storage.data)
    late = solver.solve(parts[0], **kwargs)
    assert late.rows[0].status == Status.TIMEOUT, Status(late.rows[0].status).name
    dll.guard_mode(0, storage.data)
    solver.clear_work_model()


if __name__ == "__main__":
    main(sys.argv[1])
