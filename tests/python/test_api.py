"""The dependency-free skyscraper_api contract types."""
import copy
import dataclasses
import json
import pickle
import unittest

from skyscraper_api import (Backend, BatchBackend, Puzzle, PuzzleFormatError,
                            SolveOptions, SolveResult, Status, check_solution)

# A 4x4 puzzle with exactly one solution, and that solution.
UNIQUE_CLUES = "3 2 1 2 2 3 2 1 2 2 1 4 2 3 3 1"
UNIQUE_SOLUTION = (2, 1, 4, 3, 3, 4, 2, 1, 4, 3, 1, 2, 1, 2, 3, 4)


class PuzzleTests(unittest.TestCase):
    def test_parse_and_defaults(self):
        puzzle = Puzzle.parse(UNIQUE_CLUES)
        self.assertEqual(puzzle.size, 4)
        self.assertEqual(len(puzzle.clues), 16)
        self.assertEqual(puzzle.givens, (0,) * 16)
        self.assertEqual(puzzle, Puzzle(list(puzzle.clues)))
        self.assertEqual(hash(puzzle), hash(Puzzle(puzzle.clues, puzzle.givens)))

    def test_benchmark_rows_round_trip(self):
        clues = Puzzle.from_line(' "0 0 0 0" \n')
        self.assertEqual((clues.size, clues.to_line()), (1, '"0 0 0 0"'))
        quoted = Puzzle.from_line('"0 0 0 0 0 0 0 0" "1 0 0 2"')
        self.assertEqual(quoted.givens, (1, 0, 0, 2))
        self.assertEqual(Puzzle.from_line(quoted.to_line()), quoted)
        self.assertEqual(Puzzle.from_line("'0 0 0 0'"), clues)

    def test_rejects_malformed_puzzles(self):
        for clues, givens in [((), None), ((0, 0, 0), None), ((0,) * 8, (0, 0, 0)),
                              ((3,) + (0,) * 7, None), ((0,) * 8, (0, 0, 0, -1)),
                              ((0,) * 8, (0, 0, 0, 3)), ("0 0 0 0", None),
                              ((True, 0, 0, 0), None), ((0.0, 0, 0, 0), None)]:
            with self.subTest(clues=clues, givens=givens), self.assertRaises(PuzzleFormatError):
                Puzzle(clues, givens)
        # Size 4 with givens would look like the 32 clues of size 8 without quotes.
        for text in ['"0 0 x 0"', '"0 0 0"', '"0 0 0 0" "1" "2"', '"0 0 0 0', "0 0 0 0",
                     " ".join("0" * 32), '"0 0 0 0""1"', '"0 0 0 0" 1', '""', "",
                     '"0 0 0 0"\n"0"', '"0 0 0 0"\r\n"0"']:
            with self.subTest(text=text), self.assertRaises(PuzzleFormatError):
                Puzzle.from_line(text)
        self.assertTrue(issubclass(PuzzleFormatError, ValueError))

    def test_size_is_not_capped_by_the_contract(self):
        self.assertEqual(Puzzle((0,) * 48).size, 12)


class OptionsAndResultTests(unittest.TestCase):
    def test_options(self):
        self.assertEqual(SolveOptions(), SolveOptions(1, True))
        self.assertTrue(SolveOptions(2).keeps_solutions)
        self.assertFalse(SolveOptions(0).keeps_solutions)
        self.assertTrue(SolveOptions(0).keeps_last_solution)
        self.assertFalse(SolveOptions(2).keeps_last_solution)
        self.assertFalse(SolveOptions(2, return_solutions=False).keeps_solutions)
        for bad in (-1, True, 1.5):
            with self.subTest(bad=bad), self.assertRaises((TypeError, ValueError)):
                SolveOptions(bad)

    def test_result(self):
        result = SolveResult("complete", 1, [list(UNIQUE_SOLUTION)], "x", {"nodes": 3})
        self.assertIs(result.status, Status.COMPLETE)
        self.assertEqual(result.solutions, (UNIQUE_SOLUTION,))
        self.assertTrue(result.unique and result.exhausted)
        self.assertFalse(SolveResult(Status.LIMIT, 1).exhausted)
        self.assertIsNone(result.domains)
        self.assertEqual(SolveResult(Status.COMPLETE, 2, domains=[[1, 2], [1]]).domains,
                         ((1, 2), (1,)))
        with self.assertRaises(TypeError):
            result.details["nodes"] = 4
        for change in (lambda d: d.update(nodes=4), lambda d: d.pop("nodes"), lambda d: d.clear(),
                       lambda d: d.setdefault("x", 1), lambda d: d.__delitem__("nodes")):
            with self.assertRaises(TypeError):
                change(result.details)
        for copied in (pickle.loads(pickle.dumps(result)), copy.deepcopy(result),
                       SolveResult(**dataclasses.asdict(result))):
            self.assertEqual(copied, result)
            with self.assertRaises(TypeError):
                copied.details["nodes"] = 4
        self.assertEqual(json.dumps(result.details), '{"nodes": 3}')
        with self.assertRaises(ValueError):
            SolveResult(Status.COMPLETE, 0, [UNIQUE_SOLUTION])
        with self.assertRaises(ValueError):
            SolveResult("finished", 0)
        for count in (1.0, True, "1"):
            with self.subTest(count=count), self.assertRaises(TypeError):
                SolveResult(Status.COMPLETE, count)
        self.assertEqual([s.value for s in Status],
                         ["complete", "limit", "timeout", "cancelled", "invalid", "error"])


class CheckSolutionTests(unittest.TestCase):
    def test_accepts_the_solution(self):
        puzzle = Puzzle.parse(UNIQUE_CLUES)
        self.assertTrue(check_solution(puzzle, UNIQUE_SOLUTION))
        self.assertTrue(check_solution(Puzzle((0,) * 16), UNIQUE_SOLUTION))

    def test_rejects_wrong_grids(self):
        puzzle = Puzzle.parse(UNIQUE_CLUES)
        swapped = list(UNIQUE_SOLUTION)
        swapped[0], swapped[1] = swapped[1], swapped[0]
        transposed = tuple(UNIQUE_SOLUTION[c * 4 + r] for r in range(4) for c in range(4))
        givens = list(UNIQUE_SOLUTION)
        givens[0] = 3
        for grid in [swapped, UNIQUE_SOLUTION[:-1], (1,) * 16, transposed]:
            with self.subTest(grid=grid):
                self.assertFalse(check_solution(puzzle, grid))
        self.assertFalse(check_solution(Puzzle((0,) * 16, givens), UNIQUE_SOLUTION))
        # One clue on each side, first right, then off by one.
        for side in range(4):
            clues = [0] * 16
            clues[side * 4] = puzzle.clues[side * 4]
            with self.subTest(side=side):
                self.assertTrue(check_solution(Puzzle(clues), UNIQUE_SOLUTION))
                clues[side * 4] = clues[side * 4] % 4 + 1
                self.assertFalse(check_solution(Puzzle(clues), UNIQUE_SOLUTION))


class ProtocolTests(unittest.TestCase):
    def test_structural_protocols(self):
        class Single:
            name = "single"

            def solve(self, puzzle, options=SolveOptions()):
                return SolveResult(Status.COMPLETE, 0)

        class Batch(Single):
            def solve_many(self, puzzles, options=SolveOptions()):
                return [self.solve(p, options) for p in puzzles]

        self.assertIsInstance(Single(), Backend)
        self.assertNotIsInstance(Single(), BatchBackend)
        self.assertIsInstance(Batch(), BatchBackend)
        self.assertNotIsInstance(object(), Backend)


if __name__ == "__main__":
    unittest.main()
