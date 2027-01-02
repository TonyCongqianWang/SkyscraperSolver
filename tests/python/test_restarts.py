"""Restarts and the rule for hard puzzles change the order of the search, never
its result."""
import unittest

from native_helpers import LIBRARIES
from skyscraper_native import Solver
from test_native_backend import benchmark

EARLY = {"SEARCH_RESTART_DEAD_ENDS": 1}
NEVER = {"SEARCH_RESTART_DEAD_ENDS": 1000000}


class RestartTests(unittest.TestCase):
    def solve(self, puzzles, parameters, limit):
        solver = Solver("native_tunable", library_dir=LIBRARIES)
        solver.set_parameters(parameters)
        batch = solver.solve_batch(
            bytearray(b"".join(bytes(p.clues) for p in puzzles)), size=puzzles[0].size,
            givens=bytearray(b"".join(bytes(p.givens) for p in puzzles)),
            max_solutions=limit, grids=True)
        solutions = []
        for index, row in enumerate(batch.rows):
            packed = bytes(batch.solution_grids(index))
            cells = puzzles[0].size ** 2
            grids = [packed[i:i + cells] for i in range(0, len(packed), cells)]
            self.assertEqual(len(grids), row.solutions_found)
            self.assertEqual(len(set(grids)), len(grids), "a solution was found twice")
            solutions.append(set(grids))
        return solutions, [row.nodes for row in batch.rows]

    def test_domains_are_the_union_of_all_solutions(self):
        for name in ("7_python20", "8_python20", "9_minimal20"):
            puzzles, _ = benchmark(name)
            size = puzzles[0].size
            clues = b"".join(bytes(p.clues) for p in puzzles)
            givens = b"".join(bytes(p.givens) for p in puzzles)
            for parameters in (EARLY, NEVER):
                with self.subTest(name, parameters=parameters):
                    solutions, _ = self.solve(puzzles, parameters, 5000)
                    solver = Solver("native_tunable", library_dir=LIBRARIES)
                    solver.set_parameters(parameters)
                    batch = solver.solve_batch(clues, size=size, givens=givens,
                                               max_solutions=0, domains=True)
                    for row, grids in enumerate(solutions):
                        self.assertLess(len(grids), 5000)
                        self.assertEqual(batch.rows[row].solutions_found, len(grids))
                        wanted = [sum({1 << (grid[cell] - 1) for grid in grids})
                                  for cell in range(size * size)]
                        self.assertEqual(list(batch.solution_domains(row)), wanted)

    def test_same_solutions_with_early_restarts(self):
        for name in ("7_python20", "8_python20", "9_minimal20"):
            puzzles, _ = benchmark(name)
            impossible = []
            for puzzle in puzzles:
                clues = list(puzzle.clues)
                place = next(i for i, clue in enumerate(clues) if clue)
                clues[place] = clues[place] % 4 + 1
                impossible.append(type(puzzle)(tuple(clues), puzzle.givens))
            with self.subTest(name):
                rows = puzzles + impossible
                early, early_nodes = self.solve(rows, EARLY, 5000)
                never, never_nodes = self.solve(rows, NEVER, 5000)
                # A search that stops at the limit may find other solutions.
                self.assertEqual([len(grids) for grids in early],
                                 [len(grids) for grids in never])
                complete = [pair for pair in zip(early, never) if len(pair[0]) < 5000]
                self.assertGreater(len(complete), len(puzzles))
                for few, many in complete:
                    self.assertEqual(few, many)
                self.assertNotEqual(early_nodes, never_nodes)
                self.assertIn(set(), early)


if __name__ == "__main__":
    unittest.main()
