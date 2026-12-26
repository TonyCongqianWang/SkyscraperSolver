"""compare_profiles: result checks and argument handling, without timing runs."""
import importlib.util
import io
import tempfile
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
        row = SimpleNamespace(setup_ns=1, solve_ns=2, solutions_found=1, nodes=nodes,
                              clue_checks=20, cells_checked=70)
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


class CliProfileTests(unittest.TestCase):
    def test_main_compares_cli_profiles(self):
        rows = [(1, 5, 20, 70)]
        results = {name: {"wall": {"representative": [1.0, 1.0]}, "nodes": {"representative": 5},
                          "signature": {"representative": "x"},
                          "static": dict(text=1, file_bytes=2, functions=3, clones=0,
                                         default_param_reads=0)}
                   for name in ("baseline", "x86-64-v3")}
        with tempfile.TemporaryDirectory() as work_dir, \
                mock.patch.object(compare_profiles, "workloads",
                                  return_value={"representative": (2, [PUZZLE])}), \
                mock.patch.object(compare_profiles, "run", return_value=(1.0, rows)), \
                mock.patch.object(compare_profiles, "measure", return_value=results), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            compare_profiles.main(["--no-build", "--parallel", "1", "--rounds", "1",
                                   "--work-dir", work_dir])
        self.assertIn("| x86-64-v3 | 1.000 (+0.0%) |", stdout.getvalue())


class LibraryBuildNameTests(unittest.TestCase):
    def rejected(self, *specs):
        argv = ["--library-only", "--no-build"]
        for spec in specs:
            argv += ["--library-build", spec]
        # A stand-in workload, so the test does not read the legacy sets.
        loads = {"representative": (2, [PUZZLE])}
        with tempfile.TemporaryDirectory() as work_dir, \
                mock.patch("sys.stderr", new_callable=io.StringIO) as stderr, \
                mock.patch.object(compare_profiles, "workloads", return_value=loads):
            with self.assertRaises(SystemExit):
                compare_profiles.main(argv + ["--work-dir", work_dir])
        return stderr.getvalue()

    def test_names_that_reach_another_directory_are_rejected(self):
        for spec in ("baseline=-O3", "baseline/../lib_baseline=-O3", "../v3=-O3",
                     "a/b=-O3", "=-O3", ".hidden=-O3"):
            with self.subTest(spec=spec):
                self.assertIn("--library-build needs a new NAME", self.rejected(spec))

    def test_repeated_names_are_rejected(self):
        self.assertIn("--library-build needs a new NAME", self.rejected("v3=-O3", "v3=-O2"))

    def test_a_valid_name_gets_its_own_directory(self):
        # --no-build stops at the missing baseline set, after the name checks.
        self.assertIn("no baseline libraries", self.rejected("x86-64-v3=-march=x86-64-v3"))


class SignatureTests(unittest.TestCase):
    def test_parse_and_signature(self):
        output = ("Solutions found: 2\nNodes visited: 5\nClue checks: 20\n"
                  "Cells checked: 70\n--- END_OF_INSTANCE ---\n"
                  "Solutions found: 0\nNodes visited: 3\nClue checks: 4\n"
                  "Cells checked: 9\n--- END_OF_INSTANCE ---\n")
        rows = compare_profiles.parse(output)
        self.assertEqual(rows, [(2, 5, 20, 70), (0, 3, 4, 9)])
        self.assertTrue(compare_profiles.signature(rows).startswith("2:2:8:24:79:"))


if __name__ == "__main__":
    unittest.main()
