"""The native solver behind the skyscraper_api contract (skyscraper_native.backend)."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from skyscraper_api import (BackendUnavailableError, BatchBackend, Puzzle, SolveOptions,
                            Status, check_solution)
from skyscraper_native import Solver
from skyscraper_native.backend import NativeBackend
from skyscraper_native.build import build, main as build_main
from native_helpers import LIBRARIES, resizer

ROOT = Path(__file__).resolve().parents[2]


def benchmark(name):
    sets = ROOT / "puzzle_bank/ci"
    rows = [r for r in (sets / f"benchmarkSet{name}.txt").read_text().splitlines() if r.strip()]
    counts = [int(c) for c in (sets / f"_num_solutions_benchmarkSet{name}.txt").read_text().split()]
    return [Puzzle.from_line(row) for row in rows], counts


class NativeBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = NativeBackend(library_dir=LIBRARIES)

    def test_is_a_batch_backend(self):
        self.assertIsInstance(self.backend, BatchBackend)
        self.assertEqual(self.backend.name, "native")
        self.assertEqual(self.backend.max_size, 9)

    def test_counts_and_limits_match_the_stored_counts(self):
        puzzles, counts = [], []
        for name in ("7_python20", "8_python20", "9_minimal20"):
            more, expected = benchmark(name)
            puzzles += more
            counts += expected
        exhaustive = self.backend.solve_many(puzzles, SolveOptions(0))
        limited = self.backend.solve_many(puzzles, SolveOptions(2))
        for puzzle, count, full, two in zip(puzzles, counts, exhaustive, limited):
            self.assertEqual((full.status, full.solution_count), (Status.COMPLETE, count))
            solutions = self.backend.solve(puzzle, SolveOptions(count + 1)).solutions
            self.assertEqual(full.solutions, solutions[-1:])
            self.assertEqual(full.domains, tuple(tuple(sorted(set(v))) for v in zip(*solutions)))
            self.assertIsNone(two.domains)
            self.assertEqual(two.status, Status.LIMIT if count >= 2 else Status.COMPLETE)
            self.assertEqual(len(two.solutions), two.solution_count)
            self.assertEqual(two.solution_count, min(count, 2))
            self.assertTrue(all(check_solution(puzzle, grid) for grid in two.solutions))

    def test_split_batches(self):
        puzzles = benchmark("7_python20")[0]
        expected = self.backend.solve_many(puzzles, SolveOptions(3))
        with mock.patch("skyscraper_native.backend.BATCH_BYTES", 500):  # 3 puzzles
            self.assertEqual(self.backend.solve_many(puzzles, SolveOptions(3)), expected)

    def test_high_limits(self):
        few = benchmark("7_python20")[0][:4]
        many = Puzzle((0,) * 20)  # 161280 solutions
        for limit in (10 ** 6, 10 ** 30):
            with self.subTest(limit=limit):
                *others, result = self.backend.solve_many([*few, many], SolveOptions(limit))
                self.assertEqual((result.status, result.solution_count),
                                 (Status.COMPLETE, 161280))
                self.assertEqual(len(set(result.solutions)), 161280)
                self.assertEqual(others, self.backend.solve_many(few, SolveOptions(1000)))
        limited = self.backend.solve(many, SolveOptions(5000))
        self.assertEqual((limited.status, limited.solutions),
                         (Status.LIMIT, result.solutions[:5000]))
        count = self.backend.solve(many, SolveOptions(10 ** 18, return_solutions=False))
        self.assertEqual((count.status, count.solution_count, count.solutions),
                         (Status.COMPLETE, 161280, ()))

    def test_out_of_memory_is_an_error_of_the_puzzle(self):
        few, many = benchmark("7_python20")[0][0], Puzzle((0,) * 20)
        with mock.patch("skyscraper_native.solver._RAW_REALLOC", resizer(0)[1]):
            failed, solved = self.backend.solve_many([many, few], SolveOptions(10 ** 6))
        self.assertEqual((failed.status, failed.solution_count, failed.solutions),
                         (Status.ERROR, 1024, ()))
        self.assertIn("memory", failed.details["reason"])
        self.assertEqual(solved, self.backend.solve(few, SolveOptions(10 ** 6)))
        with mock.patch("skyscraper_native.solver._raw_malloc", return_value=None):
            result = self.backend.solve(many, SolveOptions(10 ** 6))
        self.assertEqual((result.status, result.solutions), (Status.ERROR, ()))

    def test_an_installation_without_the_sources(self):
        with tempfile.TemporaryDirectory() as empty, \
                mock.patch("skyscraper_native.components.COMPONENTS_FILE", Path(empty) / "none"):
            with self.assertRaisesRegex(BackendUnavailableError, "pip install -e"):
                NativeBackend(library_dir=empty)
            with self.assertRaisesRegex(FileNotFoundError, "pip install -e"):
                build(empty)

        with mock.patch("skyscraper_native.components.COMPONENTS_FILE", Path("none")), \
                contextlib.redirect_stderr(io.StringIO()) as stderr, \
                self.assertRaises(SystemExit) as stop:
            build_main([])
        self.assertEqual(stop.exception.code, 1)
        self.assertIn("pip install -e", stderr.getvalue())

    def test_build_without_the_compiler(self):
        with tempfile.TemporaryDirectory() as empty, \
                contextlib.redirect_stderr(io.StringIO()) as stderr, \
                self.assertRaises(SystemExit) as stop:
            build_main(["--cc", "no-such-compiler", "--output", empty])
        self.assertEqual(stop.exception.code, 1)
        self.assertRegex(stderr.getvalue(), "^Error: .*no-such-compiler")

    @unittest.skipIf(sys.platform == "win32", "Requires SIGINT")
    def test_ctrl_c_stops_a_search(self):
        code = """
import signal, sys, time
from skyscraper_api import Puzzle, SolveOptions
from skyscraper_native.backend import NativeBackend
backend = NativeBackend(library_dir=sys.argv[1])
endless, short = Puzzle((0,) * 36), Puzzle((0,) * 8)
for puzzles, limit in (([endless], 0), ([endless] * 3, 0), ([short, endless], 2 ** 40)):
    signal.setitimer(signal.ITIMER_REAL, 0.5)
    signal.signal(signal.SIGALRM, lambda *_: signal.raise_signal(signal.SIGINT))
    start = time.monotonic()
    try:
        backend.solve_many(puzzles, SolveOptions(limit, return_solutions=False))
    except KeyboardInterrupt:
        assert time.monotonic() - start < 10
    else:
        raise AssertionError("not interrupted")
    assert backend.solve(short, SolveOptions(0)).solution_count == 2
"""
        result = subprocess.run([sys.executable, "-c", code, str(LIBRARIES)], capture_output=True,
                                text=True, timeout=60,
                                env={**os.environ, "PYTHONPATH": str(ROOT / "src/python")})
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipIf(sys.platform == "win32", "Requires SIGINT")
    def test_ctrl_c_at_any_moment(self):
        """Ctrl-C at every line of the function, and once more in stop()."""
        code = """
import signal, sys, threading
from skyscraper_native import interruptible

CODES = {interruptible.run_interruptibly.__code__, interruptible._run.__code__}

def own_handler(*_):
    raise KeyboardInterrupt

def attempt(position, handler=signal.default_int_handler):
    lines, state, stopped = [], [], threading.Event()
    signal.signal(signal.SIGINT, handler)
    def function():
        state.append("started")
        assert stopped.wait(10)
        state.append("ended")
    def stop():
        if handler is not own_handler:
            signal.raise_signal(signal.SIGINT)
        stopped.set()
    def trace(frame, event, arg):
        if frame.f_code not in CODES:
            return None
        if event == "line":
            lines.append(True)
            if len(lines) == position:
                signal.raise_signal(signal.SIGINT)
        return trace
    sys.settrace(trace)
    try:
        interruptible.run_interruptibly(function, stop)
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError(f"not interrupted at line {position}")
    finally:
        sys.settrace(None)
    assert state in ([], ["started", "ended"]), (position, state)
    assert signal.getsignal(signal.SIGINT) is handler
    return state

interruptible._WAIT_SECONDS = 0.01
for handler in (signal.default_int_handler, own_handler):
    states = [attempt(position, handler) for position in range(1, 40)]
    assert [] in states and ["started", "ended"] in states
"""
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                timeout=60, env={**os.environ, "PYTHONPATH": str(ROOT / "src/python")})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_an_interruptible_call_without_a_thread(self):
        from skyscraper_native.interruptible import run_interruptibly
        with mock.patch("threading.Thread.start", side_effect=RuntimeError("can't start")):
            self.assertEqual(run_interruptibly(lambda: 3, None), 3)
        with self.assertRaisesRegex(ValueError, "broken"):
            run_interruptibly(mock.Mock(side_effect=ValueError("broken")), None)

    def test_large_searches_give_the_same_result(self):
        puzzles = benchmark("9_minimal20")[0]
        for options in (SolveOptions(0), SolveOptions(3), SolveOptions(5000)):
            expected = self.backend.solve_many(puzzles, options)
            with mock.patch("skyscraper_native.backend.QUICK_NODES", 1):
                self.assertEqual([self.backend.solve(p, options) for p in puzzles], expected)

    def test_matches_the_solver(self):
        puzzles, _ = benchmark("9_minimal20")
        solver = Solver("native_fixed", library_dir=LIBRARIES)
        clues = bytearray(b"".join(bytes(p.clues) for p in puzzles))
        givens = bytearray(b"".join(bytes(p.givens) for p in puzzles))
        batch = solver.solve_batch(clues, size=9, givens=givens, max_solutions=3, grids=True)
        results = self.backend.solve_many(puzzles, SolveOptions(3))
        for index, (row, result) in enumerate(zip(batch.rows, results)):
            self.assertEqual(result.solution_count, row.solutions_found)
            self.assertEqual(dict(result.details), {
                "nodes": row.nodes, "clue_checks": row.clue_checks,
                "cells_checked": row.cells_checked})
            packed = bytes(batch.solution_grids(index))
            self.assertEqual(b"".join(bytes(g) for g in result.solutions), packed)

    def test_mixed_sizes_keep_input_order(self):
        puzzles = [Puzzle((0,) * 16), Puzzle((0,) * 4), Puzzle((0,) * 8), Puzzle((0,) * 16)]
        results = self.backend.solve_many(puzzles, SolveOptions(0))
        self.assertEqual([r.solution_count for r in results], [576, 1, 2, 576])
        self.assertEqual(self.backend.solve_many([], SolveOptions()), [])

    def test_options_and_statuses(self):
        empty = Puzzle((0,) * 16)
        result = self.backend.solve(empty, SolveOptions(1, return_solutions=False))
        self.assertEqual((result.status, result.solution_count, result.solutions),
                         (Status.LIMIT, 1, ()))
        duplicate_givens = Puzzle((0,) * 16, (1, 1) + (0,) * 14)
        self.assertEqual(self.backend.solve(duplicate_givens).status, Status.INVALID)
        contradiction = Puzzle((4, 4) + (0,) * 14)
        result = self.backend.solve(contradiction, SolveOptions(0))
        self.assertEqual((result.solution_count, result.solutions, result.domains),
                         (0, (), ((),) * 16))
        result = self.backend.solve(empty, SolveOptions(0, return_solutions=False))
        self.assertEqual((result.solution_count, result.solutions, result.domains),
                         (576, (), ((1, 2, 3, 4),) * 16))
        with self.assertRaisesRegex(ValueError, "sizes 1 to 9"):
            self.backend.solve(Puzzle((0,) * 40))

    def test_unbuilt_library_is_unavailable(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaisesRegex(BackendUnavailableError, "skyscraper_native.build"):
                NativeBackend(library_dir=empty)
        with self.assertRaises(ValueError):
            NativeBackend("no_such_variant", library_dir=LIBRARIES)


if __name__ == "__main__":
    unittest.main()
