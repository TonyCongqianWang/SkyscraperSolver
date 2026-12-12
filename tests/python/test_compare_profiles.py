"""compare_profiles: result checks and argument handling, without timing runs."""
import importlib.util
from types import SimpleNamespace
import unittest
from unittest import mock

from skyscraper_tools.benchmarking import compare_profiles

PUZZLE = '"' + " ".join(["1"] * 28) + '"'  # one 7x7 clue line


class FakeSolver:
    """solve_batch returns fixed rows; drift=True changes the nodes after the first call."""

    def __init__(self, variant, *, library_dir, drift=False):
        self.calls = 0
        self.drift = drift

    def solve_batch(self, clues, *, size, max_solutions, timing):
        self.calls += 1
        nodes = 10 + (self.calls > 1 and self.drift)
        row = SimpleNamespace(setup_ns=1, solve_ns=2, solutions_found=1, nodes=nodes)
        return SimpleNamespace(rows=[row] * len(clues))


@unittest.skipUnless(importlib.util.find_spec("numpy"), "library timing needs NumPy")
class LibraryTimingTests(unittest.TestCase):
    def timing(self, drift, rounds):
        loads = {"representative": (2, [PUZZLE])}
        factory = lambda variant, *, library_dir: FakeSolver(  # noqa: E731
            variant, library_dir=library_dir, drift=drift and variant == "native_tunable")
        with mock.patch("skyscraper_native.solver.Solver", factory):
            return compare_profiles.library_timing({"baseline": None}, loads, rounds)

    def test_stable_results_are_reported(self):
        timings = self.timing(drift=False, rounds=3)
        signatures = {key: entry["representative"]["signature"] for key, entry in timings.items()}
        self.assertEqual(len(set(signatures.values())), 1)

    def test_results_that_change_between_rounds_fail(self):
        # Before, each round overwrote the signature, so a mismatch in an
        # early round was reported as the final round's result.
        with self.assertRaisesRegex(RuntimeError, "native_tunable changed its results"):
            self.timing(drift=True, rounds=2)


class SignatureTests(unittest.TestCase):
    def test_parse_and_signature(self):
        output = ("Solutions found: 2\nNodes visited: 5\n--- END_OF_INSTANCE ---\n"
                  "Solutions found: 0\nNodes visited: 3\n--- END_OF_INSTANCE ---\n")
        rows = compare_profiles.parse(output)
        self.assertEqual(rows, [(2, 5), (0, 3)])
        self.assertTrue(compare_profiles.signature(rows).startswith("2:2:8:"))


if __name__ == "__main__":
    unittest.main()
