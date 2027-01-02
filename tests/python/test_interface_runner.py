"""InterfaceRunner: multi-process batches on the Python interface.

Needs the interface libraries (python -m skyscraper_native.build); the module
skips when they are not built. Every run is a handful of easy benchmark
puzzles, except the cancellation tests, which stop an endless enumeration.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time
from types import MappingProxyType

import numpy as np
import pytest

from skyscraper_native import Solver, Status
from skyscraper_native.build import ROOT, SUFFIX, VARIANTS
from skyscraper_native.runner import (
    BUILD_COMMAND, DEFAULT_LIBRARY_DIR, InterfaceRunner, LibraryMissingError, RunResult,
    WorkerError, available_cpus, default_chunk_size, read_benchmark_rows)

if not all((DEFAULT_LIBRARY_DIR / (variant + SUFFIX)).is_file() for variant in VARIANTS):
    pytest.skip(f"interface libraries not built; run {BUILD_COMMAND}",
                allow_module_level=True)

from native_helpers import CHANGE, MODEL, load_puzzles  # noqa: E402

TIMEOUT = 60.0
PUZZLES_7 = load_puzzles("benchmarkSet7_easy500.txt", 12)
PUZZLES_9 = load_puzzles("benchmarkSet9_minimal20.txt", 6)
CLUES_7 = [clues for clues, _ in PUZZLES_7]
# Mixed per-row budgets: no limit, tiny node limits, and a generous row timeout.
NODE_LIMITS_7 = [0, 1, 0, 2, 0, 1, 5, 0, 1, 0, 3, 0]
FIELDS = RunResult.DETERMINISTIC_FIELDS


def call_with_timeout(function, seconds=TIMEOUT):
    """Run function in a thread; fail instead of hanging the suite."""
    outcome = {}

    def target():
        try:
            outcome["value"] = function()
        except BaseException as error:  # noqa: BLE001 - re-raised below
            outcome["error"] = error

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(seconds)
    assert not thread.is_alive(), f"call did not return within {seconds}s"
    if "error" in outcome:
        raise outcome["error"]
    return outcome["value"]


def assert_same(left, right):
    for name in FIELDS:
        a, b = getattr(left, name), getattr(right, name)
        assert (a is None) == (b is None), name
        if a is not None:
            np.testing.assert_array_equal(a, b, err_msg=name)


def assert_stopped(runner):
    assert runner.closed
    for process in runner._processes:
        process.join(10)
        assert not process.is_alive()
    with pytest.raises(RuntimeError, match="closed"):
        runner.run(CLUES_7[:1])


@pytest.fixture(scope="module")
def pools():
    runners = {workers: InterfaceRunner("work_tunable", workers=workers)
               for workers in (0, 1, 3)}
    yield runners
    for runner in runners.values():
        runner.close()


def test_close_ends_a_local_run():
    runner = InterfaceRunner("native_fixed", workers=0)
    results = []
    thread = threading.Thread(daemon=True, target=lambda: results.append(
        runner.run([bytes(36)], size=9, max_solutions=0)))
    thread.start()
    # The solver sets the progress to 0 when it starts.
    while (watched := runner._local.state.watched) is None or watched.progress.value != 0:
        assert thread.is_alive()
        time.sleep(0.01)
    time.sleep(0.05)
    runner.close()
    thread.join(30)
    assert not thread.is_alive()
    assert results[0].cancelled and results[0].status[0] == Status.CANCELLED
    assert_stopped(runner)


def test_the_watcher_ends_after_a_close_during_a_batch():
    # It sees the close while the batch still runs, and must be woken again after it.
    runner = InterfaceRunner("native_fixed", workers=0)
    state = runner._local.state
    before = {t for t in threading.enumerate() if t.name == "runner-cancel-watch"}
    finish = threading.Event()
    solve_batch = state.solver.solve_batch

    def slow(*args, **options):
        started.set()
        result = solve_batch(*args, **options)
        assert finish.wait(30)
        return result

    started = threading.Event()
    state.solver.solve_batch = slow
    thread = threading.Thread(daemon=True, target=lambda: runner.run(CLUES_7[:1]))
    thread.start()
    assert started.wait(30)
    runner.close()
    time.sleep(0.2)
    finish.set()
    thread.join(30)
    assert not thread.is_alive()
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and len(alive := [t for t in before if t.is_alive()]) \
            and any(t._target.__self__ is state for t in alive if t._target):
        time.sleep(0.01)
    assert not any(t._target.__self__ is state for t in before if t.is_alive() and t._target)


def test_close_publishes_the_stop_before_the_watcher_may_end():
    runner = InterfaceRunner("native_fixed", workers=0)
    state = runner._local.state
    seen = []

    class State(type(state)):
        def __setattr__(self, name, value):
            if name == "closed":
                seen.append(self.stop.cancelled(1))
            super().__setattr__(name, value)

    state.__class__ = State
    runner.close()
    assert seen == [True]


def test_wide_integer_memoryviews():
    clues = np.array([[3, 2, 1, 2, 2, 3, 2, 1, 2, 2, 1, 4, 2, 3, 3, 1]], np.int64)
    with InterfaceRunner("native_fixed", workers=0) as runner:
        expected = runner.run(clues, size=4)
        assert len(expected) == 1
        for value in (memoryview(clues), memoryview(clues[0]), memoryview(clues[0].astype("u1")),
                      memoryview(clues[0].astype("u1").tobytes()).cast("c")):
            assert_same(runner.run(value, size=4), expected)
        assert_same(runner.run([memoryview(clues[0])]), expected)
        with pytest.raises(ValueError, match="between 0 and 255"):
            runner.run(memoryview(clues + 300), size=4)


def run_mixed(runner, **options):
    return runner.run(CLUES_7, max_solutions=2, grids=True, work=True,
                      main_node_limit=NODE_LIMITS_7, row_timeout=30.0, **options)


def test_results_do_not_depend_on_worker_count(pools):
    reference = run_mixed(pools[0])
    statuses = set(reference.status.tolist())
    assert {Status.TIMEOUT, Status.LIMIT} <= statuses
    assert np.array_equal(reference.timed_out, reference.status == Status.TIMEOUT)
    assert not (reference.timed_out & reference.complete).any()
    assert set(reference.worker.tolist()) == {0}
    for workers, runner in pools.items():
        for chunk_size in (None, 1, 5):
            result = run_mixed(runner, chunk_size=chunk_size)
            assert_same(reference, result)
            assert result.equal_results(reference)
            assert len(result) == len(CLUES_7) and not result.cancelled
            assert set(result.worker.tolist()) <= set(range(max(1, workers)))
    assert result.work_names == pools[3].work_names
    assert result.work.shape == (12, len(result.work_names))
    assert result.grids.shape == (12, 2, 49)


def test_domains(pools):
    direct = Solver("native_fixed").solve_batch(
        b"".join(CLUES_7), size=7, max_solutions=0, domains=True, main_node_limit=200)
    expected = np.frombuffer(direct.domains, np.uint16).reshape(-1, 49)
    assert expected.any()
    for runner in pools.values():
        result = runner.run(CLUES_7, max_solutions=0, domains=True, main_node_limit=200,
                            chunk_size=5)
        assert np.array_equal(result.domains, expected)
        again = runner.run(CLUES_7, max_solutions=0, domains=True, main_node_limit=200)
        assert result.equal_results(again)
        again.domains[0, 0] ^= 1
        assert not result.equal_results(again)
        with pytest.raises(ValueError, match="max_solutions=0"):
            runner.run(CLUES_7, domains=True)
    assert pools[0].run(CLUES_7[:1]).domains is None


def test_matches_direct_solve_batch(pools):
    givens = [g for _, g in PUZZLES_9]
    direct = Solver("native_tunable")
    direct.reset_parameters()
    clues = b"".join(c for c, _ in PUZZLES_9)
    packed = b"".join(g if g is not None else bytes(81) for g in givens)
    expected = direct.solve_batch(clues, size=9, givens=packed, max_solutions=2, grids=True,
                                  main_node_limit=[0, 0, 4, 0, 1, 0])
    with InterfaceRunner("native_tunable", workers=2) as runner:
        result = runner.run([c for c, _ in PUZZLES_9], givens=givens, max_solutions=2,
                            grids=True, main_node_limit=[0, 0, 4, 0, 1, 0], chunk_size=2)
    for row, entry in enumerate(expected.rows):
        assert result.status[row] == entry.status
        assert (result.solutions_found[row], result.nodes[row], result.clue_checks[row],
                result.cells_checked[row], result.stored[row]) == (
                    entry.solutions_found, entry.nodes, entry.clue_checks, entry.cells_checked,
                    entry.stored)
        assert bytes(result.solution_grids(row)) == bytes(expected.solution_grids(row))
    # The in-process runner uses the same library state as this Solver.
    local = pools[0].run(CLUES_7, max_solutions=1, work=True)
    direct_work = Solver("work_tunable").solve_batch(
        b"".join(CLUES_7), size=7, max_solutions=1, work=True)
    assert direct_work.processed == len(CLUES_7)
    assert np.array_equal(local.work.reshape(-1), np.frombuffer(direct_work.work, np.uint64))
    assert np.array_equal(local.nodes, [row.nodes for row in direct_work.rows])


def test_parameters_apply_and_are_cached(pools):
    pool = pools[3]
    defaults = run_mixed(pool)
    before = [stats["parameter_updates"] for stats in pool.worker_stats()]
    changed = run_mixed(pool, parameters=CHANGE)
    assert not np.array_equal(changed.nodes, defaults.nodes)
    assert pool.parameters == {**pool.default_parameters, **CHANGE}
    assert pool.build_info["parameters"] == pool.parameters
    assert_same(changed, run_mixed(pools[0], parameters=CHANGE))
    assert_same(changed, run_mixed(pools[1], parameters=CHANGE))
    after_change = [stats["parameter_updates"] for stats in pool.worker_stats()]
    assert after_change == [count + 1 for count in before]
    # The identical set again: nothing is sent and nothing is reapplied.
    assert_same(changed, run_mixed(pool, parameters=dict(CHANGE)))
    assert [s["parameter_updates"] for s in pool.worker_stats()] == after_change
    # Workers skip an identical update even when one reaches them.
    assert pool._broadcast(("parameters", pool.parameters)) == [False] * 3
    # None restores the library defaults.
    assert_same(defaults, run_mixed(pool))
    assert pool.parameters == pool.default_parameters
    assert_same(defaults, run_mixed(pools[0]))
    # The interface's validation rejects bad values before anything runs and
    # keeps the pool usable.
    chunks = sum(s["chunks"] for s in pool.worker_stats())
    with pytest.raises(ValueError, match="range"):
        pool.run(CLUES_7, parameters={"SEL_FAILURE_WEIGHT_S9": 1e9})
    with pytest.raises(KeyError):
        pool.run(CLUES_7, parameters={"NOT_A_PARAMETER": 1.0})
    with pytest.raises(TypeError):
        pool.run(CLUES_7, parameters={"SEL_FAILURE_WEIGHT_S9": "1"})
    assert sum(s["chunks"] for s in pool.worker_stats()) == chunks
    assert pool.parameters == pool.default_parameters
    assert_same(defaults, run_mixed(pool))


def test_fixed_variant_rejects_parameters():
    for workers in (0, 2):
        with InterfaceRunner("native_fixed", workers=workers) as runner:
            assert not runner.tunable
            with pytest.raises(ValueError, match="fixed parameters"):
                runner.run(CLUES_7, parameters={"SEL_FAILURE_WEIGHT_S9": 0.5})
            with pytest.raises(ValueError, match="work variant"):
                runner.set_work_model(MODEL)
            with pytest.raises(ValueError, match="work variant"):
                runner.run(CLUES_7, work_seconds=1.0)
            with pytest.raises(ValueError, match="unavailable"):
                runner.run(CLUES_7, work=True)
            if workers:
                assert sum(s["chunks"] for s in runner.worker_stats()) == 0
            assert runner.run(CLUES_7, parameters={}).complete.all()


def test_work_model_and_work_seconds(pools):
    with pytest.raises(ValueError, match="set_work_model"):
        pools[3].run(CLUES_7, work_seconds=1.0)
    sha = hashlib.sha256(MODEL.read_bytes()).hexdigest()
    budgets = np.array([1e-9, 100.0] * 6)
    with InterfaceRunner("work_tunable", workers=2, work_model=MODEL) as runner:
        assert runner.work_model_sha256 == sha == runner.build_info["work_model_sha256"]
        result = runner.run(CLUES_7, max_solutions=2, work=True, work_seconds=budgets,
                            chunk_size=3)
        assert result.timed_out.tolist() == [True, False] * 6
        assert result.complete.tolist() == [False, True] * 6
        local = pools[0]
        assert local.set_work_model(MODEL) == sha
        try:
            assert_same(result, local.run(CLUES_7, max_solutions=2, work=True,
                                          work_seconds=budgets))
        finally:
            local.clear_work_model()
        assert local.work_model_sha256 is None
        runner.clear_work_model()
        assert runner.build_info["work_model_sha256"] is None
        with pytest.raises(ValueError, match="set_work_model"):
            runner.run(CLUES_7, work_seconds=budgets)
        runner.set_work_model(MODEL)
        with pytest.raises(ValueError, match="one entry per row"):
            runner.run(CLUES_7, work_seconds=budgets[:5])
        with pytest.raises(ValueError):
            runner.run(CLUES_7, work_seconds=-1.0)
        with pytest.raises(FileNotFoundError):
            runner.set_work_model(MODEL.with_name("missing.model.json"))
        assert runner.run(CLUES_7, work_seconds=budgets).timed_out.sum() == 6


def test_outputs_timing_and_micro():
    with InterfaceRunner("work_timing_tunable", workers=0) as runner:
        result = runner.run(CLUES_7[:3], max_solutions=1, micro=True, timing=True)
        assert result.micro.shape == (3, len(runner.work_names), 4) and result.micro.any()
        assert result.micro_ticks_per_second == runner.micro_ticks_per_second
        assert (result.solve_ns > 0).all() and result.work is None and result.grids is None
        untimed = runner.run(CLUES_7[:3], max_solutions=1)
        assert not untimed.solve_ns.any() and not untimed.setup_ns.any()
        empty = runner.run(np.zeros((0, 28), np.uint8))
        assert len(empty) == 0


@pytest.mark.parametrize("fault, message", [("raise", "Injected fault"), ("exit", "died")])
def test_worker_failure_raises_and_stops_the_pool(fault, message):
    runner = InterfaceRunner("native_fixed", workers=2)
    try:
        runner._inject_fault(fault, worker=1)
        with pytest.raises(WorkerError, match=message):
            call_with_timeout(lambda: runner.run(CLUES_7, chunk_size=1))
        assert_stopped(runner)
    finally:
        runner.close()


def endless_rows(count):
    # Enumerating every 9x9 Latin square never finishes.
    return np.zeros((count, 36), np.uint8)


@pytest.mark.parametrize("workers", [0, 2])
def test_cancel_returns_partial_results(workers):
    with InterfaceRunner("native_fixed", workers=workers) as runner:
        assert not runner.cancel()
        timer = threading.Timer(0.3, runner.cancel)
        timer.start()
        started = time.monotonic()
        try:
            result = call_with_timeout(
                lambda: runner.run(endless_rows(6), max_solutions=0, chunk_size=1))
        finally:
            timer.cancel()
        assert time.monotonic() - started < 20
        assert result.cancelled
        assert set(result.status.tolist()) <= {Status.CANCELLED, Status.UNPROCESSED}
        assert (result.status == Status.CANCELLED).sum() == max(1, workers)
        assert (result.worker[result.status == Status.UNPROCESSED] == -1).all()
        # The runner stays usable and the stop does not leak into the next run.
        again = runner.run(CLUES_7, max_solutions=2)
        assert again.complete.all() and not again.cancelled


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("workers", [0, 2])
def test_row_timeout_stops_only_the_rows_that_run_too_long(workers, variant):
    easy = [(clues, givens or bytes(81)) for clues, givens in PUZZLES_9]
    endless = (bytes(36), bytes(81))
    rows = [easy[0], endless, *easy[1:4], endless, endless, easy[4]]
    slow = np.array([row is endless for row in rows])
    outputs = {"grids": True, "domains": True, "work": variant.startswith("work")}
    with InterfaceRunner(variant, workers=workers) as runner:
        def run(**options):
            return call_with_timeout(lambda: runner.run(
                [clues for clues, _ in rows], givens=[givens for _, givens in rows],
                max_solutions=0, chunk_size=5, **outputs, **options))

        started = time.monotonic()
        result = run(row_timeout=0.2)
        elapsed = time.monotonic() - started
        assert 0.4 <= elapsed < 20
        assert (result.timed_out == slow).all() and not result.cancelled
        assert (result.nodes[slow] > 1000).all()
        # The other rows are as without a timeout, in every output.
        limits = np.where(slow, 3, 0)
        free = run(main_node_limit=limits, row_timeout=np.where(slow, 0, 60.0))
        for name in FIELDS:
            values = getattr(result, name)
            if values is not None:
                assert np.array_equal(values[~slow], getattr(free, name)[~slow]), name


def test_row_timeout_does_not_count_the_preparation_of_a_batch(monkeypatch):
    solve_batch = Solver.solve_batch

    def slow_to_start(self, *args, **options):
        time.sleep(0.3)
        return solve_batch(self, *args, **options)

    with InterfaceRunner("native_fixed", workers=0) as runner:
        monkeypatch.setattr(Solver, "solve_batch", slow_to_start)
        result = call_with_timeout(lambda: runner.run(
            CLUES_7, max_solutions=2, chunk_size=len(CLUES_7), row_timeout=0.1))
        assert result.complete.all()


@pytest.mark.parametrize("workers", [0, 2])
def test_cancel_wins_over_row_timeouts(workers):
    with InterfaceRunner("native_fixed", workers=workers) as runner:
        timer = threading.Timer(0.3, runner.cancel)
        timer.start()
        result = call_with_timeout(lambda: runner.run(
            endless_rows(6), max_solutions=0, chunk_size=2, row_timeout=30.0))
        assert result.cancelled and not result.timed_out.any()
        assert (result.status == Status.CANCELLED).any()


@pytest.mark.skipif(not hasattr(signal, "pthread_kill"), reason="needs pthread_kill")
@pytest.mark.parametrize("workers, fault", [(0, None), (2, None), (2, "hang")])
def test_keyboard_interrupt_cancels_and_terminates(workers, fault):
    runner = InterfaceRunner("native_fixed", workers=workers)
    try:
        if fault:
            runner._inject_fault(fault, worker=0)
        main = threading.main_thread().ident
        timer = threading.Timer(0.5, signal.pthread_kill, (main, signal.SIGINT))
        started = time.monotonic()
        timer.start()
        try:
            with pytest.raises(KeyboardInterrupt):
                runner.run(endless_rows(4), max_solutions=0, chunk_size=1)
        finally:
            timer.cancel()
            timer.join()
        assert time.monotonic() - started < 20
        if not workers:
            # In-process: the search stopped through the token, and the solve
            # thread finished its work before run() raised; nothing to stop.
            # The thread may still be listed for a moment after it signalled
            # its end, so wait for it (briefly) rather than racing it: a solve
            # still running would not end within the timeout.
            for thread in threading.enumerate():
                if thread.name == "solver-call":
                    thread.join(5)
                    assert not thread.is_alive()
            assert runner.run(CLUES_7).complete.all()
            return
        assert_stopped(runner)
        codes = [process.exitcode for process in runner._processes]
        # Stopped through the interface's cancellation unless a worker hangs.
        assert codes == [0, 0] if fault is None else codes[0] != 0
    finally:
        runner.close()


def test_missing_library_and_bad_arguments(tmp_path):
    with pytest.raises(LibraryMissingError, match="python -m skyscraper_native.build"):
        InterfaceRunner("native_fixed", library_dir=tmp_path)
    with pytest.raises(ValueError, match="Unknown solver variant"):
        InterfaceRunner("no_such_variant")
    with InterfaceRunner("native_fixed", workers=0) as runner:
        with pytest.raises(ValueError, match="size"):
            runner.run(b"".join(CLUES_7))
        with pytest.raises(ValueError, match="shape"):
            runner.run(np.zeros((2, 27), np.uint8), size=7)
        with pytest.raises(ValueError, match="0 and 255"):
            runner.run(np.full((1, 28), 300))
        with pytest.raises(ValueError, match="chunk_size"):
            runner.run(CLUES_7, chunk_size=0)
        with pytest.raises(TypeError):
            runner.run(CLUES_7, main_node_limit=[1.5] * 12)
        flat = runner.run(b"".join(CLUES_7), size=7)
        assert_same(flat, runner.run(np.frombuffer(b"".join(CLUES_7), np.uint8).reshape(12, 28)))
    assert runner.closed


def test_pinning_and_helpers():
    allowed = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") \
        else list(range(os.cpu_count() or 1))
    assert available_cpus() == len(allowed)
    pinning = hasattr(os, "sched_setaffinity")
    if pinning:
        # One CPU per worker, never wrapping around: too many workers is an
        # error raised before any process starts.
        with pytest.raises(ValueError, match="pin_cpus needs one CPU per worker"):
            InterfaceRunner("native_fixed", workers=available_cpus() + 1, pin_cpus=True)
    workers = min(2, available_cpus())
    with InterfaceRunner("native_fixed", workers=workers, pin_cpus=True) as runner:
        if pinning:
            assert runner.pinned_cpus == allowed[:workers]
        assert runner.run(CLUES_7, max_solutions=2).complete.all()
    assert default_chunk_size(0, 4) == 1
    assert default_chunk_size(100, 4) == 4
    assert default_chunk_size(10**6, 4) == 64
    clues, givens = read_benchmark_rows(
        ROOT / "puzzle_bank/ci" / "benchmarkSet9_minimal20.txt", 6)
    assert clues.shape == (6, 36) and givens.shape == (6, 81)
    assert np.array_equal(clues, np.stack([np.frombuffer(c, np.uint8) for c, _ in PUZZLES_9]))


def large_chunk_rows(count):
    """count easy 7x7 rows plus all-zero givens: 77 request bytes and, with
    work counters, over 400 reply bytes per row, so 3000-row chunks exceed
    the default socket buffer (about 208 KiB) both ways."""
    clues = np.resize(np.stack([np.frombuffer(c, np.uint8) for c in CLUES_7]), (count, 28))
    return clues, np.zeros((count, 49), np.uint8)


@pytest.mark.parametrize("variant, workers, rows, chunk_size, outputs", [
    ("work_tunable", 2, 12000, 3000, {"work": True}),
    ("work_timing_tunable", 1, 6000, 3000, {"work": True, "micro": True, "grids": True}),
])
def test_large_chunks_do_not_deadlock(pools, variant, workers, rows, chunk_size, outputs):
    # Requests and replies both larger than the pipe buffer: a parent that
    # blocks sending the next chunk while the worker blocks sending its reply
    # would hang here.
    clues, givens = large_chunk_rows(rows)
    with InterfaceRunner(variant, workers=workers) as runner:
        result = call_with_timeout(lambda: runner.run(
            clues, givens=givens, max_solutions=2, chunk_size=chunk_size, **outputs))
        assert result.complete.all() and set(result.worker.tolist()) == set(range(workers))
        # Small chunks after large ones: the pipes are still in step.
        small = call_with_timeout(lambda: runner.run(CLUES_7, max_solutions=2, work=True))
    assert_same(small, pools[3].run(CLUES_7, max_solutions=2, work=True))
    expected = pools[3].run(clues[:24], givens=givens[:24], max_solutions=2, work=True)
    np.testing.assert_array_equal(result.work[:24], expected.work)
    np.testing.assert_array_equal(result.nodes[:24], expected.nodes)


@pytest.mark.parametrize("workers", [0, 2])
def test_bad_inputs_are_rejected_and_keep_the_pool(workers):
    with InterfaceRunner("native_fixed", workers=workers) as runner:
        limit = runner._max_solutions_limit
        # Too large for the scratch size: rejected up front.
        with pytest.raises(ValueError, match="max_solutions"):
            runner.run(CLUES_7, max_solutions=2**62)
        # Passes the parent's check but the worker cannot allocate the
        # scratch: the worker rejects the chunk and stays alive.
        with pytest.raises((OverflowError, MemoryError)):
            call_with_timeout(lambda: runner.run(CLUES_7, max_solutions=limit, chunk_size=2))
        assert not runner.closed
        assert all(process.is_alive() for process in runner._processes)
        # Values that cannot be sent to a worker raise TypeError, nothing else.
        if workers:
            with pytest.raises(TypeError, match="Cannot send"):
                runner._broadcast(("stats", lambda: None))
            assert not runner.closed
        result = runner.run(CLUES_7, max_solutions=2)
        assert result.complete.all() and not result.cancelled


@pytest.mark.parametrize("workers", [0, 1])
def test_no_puzzles(pools, workers):
    for clues in ([], b"", np.zeros((0, 16), np.uint8)):
        assert len(pools[workers].run(clues, size=4).status) == 0


@pytest.mark.skipif(not hasattr(os, "fork"), reason="Requires fork")
@pytest.mark.parametrize("end", ["sys.exit()", "runner.close(); sys.exit()", "runner.close(); os._exit(0)"])
@pytest.mark.parametrize("first", ["", "weakref.finalize(sys, print, end='')"])
def test_a_fork_does_not_stop_the_pool(first, end):
    # An earlier finalizer changes the order of the exit handlers.
    code = f"""
import os, sys, weakref
{first}
from skyscraper_native.runner import InterfaceRunner
if __name__ == "__main__":
    runner = InterfaceRunner("native_fixed", workers=2)
    child = os.fork()
    if not child:
        {end}
    assert os.waitpid(child, 0)[1] == 0
    result = runner.run(bytes(32), size=4, max_solutions=1, chunk_size=1)
    assert not result.cancelled and list(result.solutions_found) == [1, 1]
    runner.close()
"""
    result = subprocess.run([sys.executable, "-W", "ignore", "-c", code], capture_output=True,
                            text=True, timeout=60)
    assert (result.returncode, result.stderr) == (0, "")


def test_work_model_is_read_once_and_kept_consistent(tmp_path):
    sha = hashlib.sha256(MODEL.read_bytes()).hexdigest()
    data = json.loads(MODEL.read_text())
    mapping_sha = hashlib.sha256(json.dumps(
        data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    reformatted = tmp_path / "model.json"
    reformatted.write_text(json.dumps(data, indent=4))
    budgets = np.array([1e-9, 100.0] * 6)
    with InterfaceRunner("work_tunable", workers=2) as runner:
        # A path: the digest is that of the file bytes, whatever the layout.
        assert runner.set_work_model(MODEL) == sha
        assert runner.set_work_model(reformatted) == \
            hashlib.sha256(reformatted.read_bytes()).hexdigest()
        # Any mapping, read-only views included, is normalised to JSON data.
        assert runner.set_work_model(MappingProxyType(data)) == mapping_sha
        assert runner.work_model_sha256 == mapping_sha
        # Bad models raise cleanly and keep the pool and the previous model.
        with pytest.raises(ValueError, match="JSON serializable"):
            runner.set_work_model({**data, "extra": object()})
        broken = tmp_path / "broken.json"
        broken.write_text("{not json")
        with pytest.raises(ValueError, match="not valid JSON"):
            runner.set_work_model(broken)
        with pytest.raises(FileNotFoundError):
            runner.set_work_model(tmp_path / "missing.json")
        with pytest.raises(ValueError, match="format"):
            runner.set_work_model({**data, "format": "something else"})
        assert not runner.closed and runner.work_model_sha256 == mapping_sha
        assert runner.run(CLUES_7, work_seconds=budgets).timed_out.sum() == 6
        # Some workers accepting and others rejecting would leave them
        # disagreeing: the pool closes.
        runner._inject_fault("reject", worker=1)
        with pytest.raises(WorkerError, match="disagreed"):
            runner.set_work_model(MODEL)
        assert_stopped(runner)
    with InterfaceRunner("work_tunable", workers=0) as local:
        assert local.set_work_model(MappingProxyType(data)) == mapping_sha
        assert local.set_work_model(MODEL) == sha
        local.clear_work_model()


def first_row_setup_ratio(result):
    """Largest ratio of a worker's first-row setup_ns to the median setup_ns."""
    median = np.median(result.setup_ns)
    return max(result.setup_ns[np.flatnonzero(result.worker == worker)[0]] / median
               for worker in set(result.worker.tolist()))


@pytest.mark.parametrize("workers", [0, 2])
def test_parameter_change_warms_up_before_timed_rows(workers):
    # A parameter change invalidates the size tables; without the
    # warm-up the first timed row on each worker pays for rebuilding them
    # (about 10 to 20 times the usual setup_ns).
    clues = [c for c in CLUES_7 for _ in range(2)]
    with InterfaceRunner("native_tunable", workers=workers) as runner:
        runner.run(clues, timing=True, chunk_size=6)  # first solves in a fresh process
        ratios = []
        for repetition in range(5):
            result = runner.run(clues, timing=True, chunk_size=6,
                                parameters=CHANGE if repetition % 2 == 0 else None)
            assert (result.setup_ns > 0).all()
            ratios.append(first_row_setup_ratio(result))
        assert np.median(ratios) < 5, ratios
        if not workers:
            return
        stats = runner.worker_stats()
        warmups = [s["warmups"] for s in stats]
        assert warmups == [6, 6]  # at load, then after each of the 5 changes
        # The last set was CHANGE: running it again needs no warm-up, and
        # untimed runs never warm up.
        runner.run(clues, timing=True, chunk_size=6, parameters=CHANGE)
        assert [s["warmups"] for s in runner.worker_stats()] == [6, 6]
        runner.run(clues, chunk_size=6)  # defaults again, untimed
        runner.run(clues, timing=True, chunk_size=6)  # tables built by the untimed run
        assert [s["warmups"] for s in runner.worker_stats()] == [6, 6]
        # A new size rebuilds the tables too.
        runner.run([c for c, _ in PUZZLES_9], givens=[g for _, g in PUZZLES_9],
                   timing=True, chunk_size=3)
        assert [s["warmups"] for s in runner.worker_stats()] == [7, 7]


def test_work_model_change_warms_up_micro_rows():
    with InterfaceRunner("work_timing_tunable", workers=1) as runner:
        runner.run(CLUES_7, micro=True)
        before = runner.worker_stats()[0]["warmups"]
        runner.set_work_model(MODEL)
        result = runner.run(CLUES_7, micro=True, work=True)
        assert runner.worker_stats()[0]["warmups"] == before + 1
        assert result.micro.any()


def test_runner_reads_no_environment():
    source = Path(sys.modules[InterfaceRunner.__module__].__file__).read_text()
    for needle in (r"\benviron\b", r"\bgetenv\b", r"\bputenv\b", r"\bunsetenv\b", "SOLVER_"):
        assert not re.search(needle, source), needle


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
