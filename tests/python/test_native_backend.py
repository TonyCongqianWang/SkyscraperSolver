"""The native solver behind the skyscraper_api contract (skyscraper_native.backend)."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from skyscraper_api import (BackendError, BackendUnavailableError, BatchBackend, Puzzle,
                            SolveOptions, Status, check_solution)
from skyscraper_native import Solver
from skyscraper_native.backend import NativeBackend
from skyscraper_native.build import build
from native_helpers import LIBRARIES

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

    def test_high_limits_and_split_batches(self):
        few = benchmark("7_python20")[0][:4]
        many = Puzzle((0,) * 16)  # 576 solutions
        with mock.patch.multiple("skyscraper_native.backend", FIRST_LIMIT=4, LIMIT_FACTOR=5,
                                 BATCH_BYTES=1000):
            split = self.backend.solve_many([*few, many], SolveOptions(500))
            huge = self.backend.solve(many, SolveOptions(10 ** 30))
            count = self.backend.solve(many, SolveOptions(10 ** 18, return_solutions=False))
        self.assertEqual(split, self.backend.solve_many([*few, many], SolveOptions(500)))
        self.assertEqual((split[-1].status, len(split[-1].solutions)), (Status.LIMIT, 500))
        self.assertEqual((huge.status, len(set(huge.solutions))), (Status.COMPLETE, 576))
        self.assertEqual((count.status, count.solution_count, count.solutions),
                         (Status.COMPLETE, 576, ()))

    def test_too_many_solutions_for_the_memory(self):
        with mock.patch("skyscraper_native.backend.FIRST_LIMIT", 10 ** 30):
            for limit in (10 ** 15, 10 ** 19):
                with self.subTest(limit=limit), self.assertRaisesRegex(BackendError, "memory"):
                    self.backend.solve(Puzzle((0,) * 16), SolveOptions(limit))

    def test_an_installation_without_the_sources(self):
        with tempfile.TemporaryDirectory() as empty, \
                mock.patch("skyscraper_native.components.COMPONENTS_FILE", Path(empty) / "none"):
            with self.assertRaisesRegex(BackendUnavailableError, "pip install -e"):
                NativeBackend(library_dir=empty)
            with self.assertRaisesRegex(FileNotFoundError, "pip install -e"):
                build(empty)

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
