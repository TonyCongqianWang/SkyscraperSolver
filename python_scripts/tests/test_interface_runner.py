"""InterfaceRunner: multi-process batches on the Python interface.

Needs the interface libraries (python python_interface/build.py); the module
skips when they are not built. Every run is a handful of easy benchmark
puzzles, except the cancellation tests, which stop an endless enumeration.
"""
import hashlib
import re
import signal
import sys
import threading
import time

import numpy as np
import pytest

from python_interface import Solver, Status
from python_interface.build import SUFFIX, VARIANTS
from python_scripts.interface_runner import (
    BUILD_COMMAND, DEFAULT_LIBRARY_DIR, InterfaceRunner, LibraryMissingError, RunResult,
    WorkerError, default_chunk_size, read_benchmark_rows)

if not all((DEFAULT_LIBRARY_DIR / (variant + SUFFIX)).is_file() for variant in VARIANTS):
    pytest.skip(f"interface libraries not built; run {BUILD_COMMAND}",
                allow_module_level=True)

from python_interface.tests.test_budgets import MODEL, load_puzzles  # noqa: E402
from python_interface.tests.test_interface import CHANGE  # noqa: E402

TIMEOUT = 60.0
PUZZLES_7 = load_puzzles("benchmarkSet7_easy500.txt", 12)
PUZZLES_9 = load_puzzles("benchmarkSet9_minimal20.txt", 6)
CLUES_7 = [clues for clues, _ in PUZZLES_7]
# Mixed per-row budgets: no limit, tiny node limits, and a generous CPU budget.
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


def run_mixed(runner, **options):
    return runner.run(CLUES_7, max_solutions=2, grids=True, work=True,
                      main_node_limit=NODE_LIMITS_7, cpu_seconds=30.0, **options)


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
    assert result.work_names == pools[3].work_names and result.work.shape == (12, 48)
    assert result.grids.shape == (12, 2, 49)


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
        assert (result.solutions_found[row], result.nodes[row], result.main_nodes[row],
                result.stored[row]) == (entry.solutions_found, entry.nodes, entry.main_nodes,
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
        pool.run(CLUES_7, parameters={"PERIOD_COEF_SCALE_P00": 1e9})
    with pytest.raises(KeyError):
        pool.run(CLUES_7, parameters={"NOT_A_PARAMETER": 1.0})
    with pytest.raises(TypeError):
        pool.run(CLUES_7, parameters={"PERIOD_COEF_SCALE_P00": "1"})
    assert sum(s["chunks"] for s in pool.worker_stats()) == chunks
    assert pool.parameters == pool.default_parameters
    assert_same(defaults, run_mixed(pool))


def test_fixed_variant_rejects_parameters():
    for workers in (0, 2):
        with InterfaceRunner("native_fixed", workers=workers) as runner:
            assert not runner.tunable
            with pytest.raises(ValueError, match="fixed parameters"):
                runner.run(CLUES_7, parameters={"PERIOD_COEF_SCALE_P00": 200.0})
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
        assert result.micro.shape == (3, 48, 4) and result.micro.any()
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
            # In-process: the search stopped through the token; nothing to stop.
            assert runner.run(CLUES_7).complete.all()
            return
        assert_stopped(runner)
        codes = [process.exitcode for process in runner._processes]
        # Stopped through the interface's cancellation unless a worker hangs.
        assert codes == [0, 0] if fault is None else codes[0] != 0
    finally:
        runner.close()


def test_missing_library_and_bad_arguments(tmp_path):
    with pytest.raises(LibraryMissingError, match="python python_interface/build.py"):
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
    with InterfaceRunner("native_fixed", workers=2, pin_cpus=True) as runner:
        if hasattr(__import__("os"), "sched_setaffinity"):
            assert all(cpu is not None for cpu in runner.pinned_cpus)
        assert runner.run(CLUES_7, max_solutions=2).complete.all()
    assert default_chunk_size(0, 4) == 1
    assert default_chunk_size(100, 4) == 4
    assert default_chunk_size(10**6, 4) == 64
    clues, givens = read_benchmark_rows(
        DEFAULT_LIBRARY_DIR.parents[1] / "benchmark_sets" / "benchmarkSet9_minimal20.txt", 6)
    assert clues.shape == (6, 36) and givens.shape == (6, 81)
    assert np.array_equal(clues, np.stack([np.frombuffer(c, np.uint8) for c, _ in PUZZLES_9]))


def test_runner_reads_no_environment():
    source = (DEFAULT_LIBRARY_DIR.parents[1] / "python_scripts" / "interface_runner.py").read_text()
    for needle in (r"\benviron\b", r"\bgetenv\b", r"\bputenv\b", r"\bunsetenv\b", "SOLVER_"):
        assert not re.search(needle, source), needle


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
