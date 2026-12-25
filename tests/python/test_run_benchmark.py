"""The database benchmark runner (skyscraper_tools.benchmarking.run_benchmark)."""
from pathlib import Path
import contextlib
import io
import shutil
import tempfile
import unittest

import numpy as np

from native_build import link_harness, source_path
from tuning_data import make_databases
from skyscraper_tools.benchmarking import run_benchmark as rb

ROOT = Path(__file__).resolve().parents[2]


class PuzzleLineTests(unittest.TestCase):
    def test_clues_are_quoted_and_givens_follow_only_when_present(self):
        clues = np.array([1, 2, 0, 3], dtype=np.uint8)
        self.assertEqual(rb.puzzle_line(clues, np.zeros(4, np.uint8)), '"1 2 0 3"')
        self.assertEqual(rb.puzzle_line(clues, np.array([0, 4, 0, 0], np.uint8)),
                         '"1 2 0 3" "0 4 0 0"')

    def test_split_aliases(self):
        self.assertEqual(rb.SPLIT_ALIASES[rb.parse_args(["--split", "training"]).split], "train")
        self.assertEqual(rb.SPLIT_ALIASES[rb.parse_args(["--split", "validation"]).split], "val")
        self.assertEqual(rb.parse_args([]).split, "benchmark")

    def test_exclusive_options(self):
        for argv in (["--limit", "3", "--sample", "3"], ["--all-sols", "-s", "3"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                rb.parse_args(argv)
        self.assertEqual(rb.parse_args([]).max_solutions, 2)


@unittest.skipUnless(shutil.which("gcc"), "Requires the solver compiler")
class RunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "scratch").mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / "scratch")
        cls.dir = Path(cls.tmp.name)
        cls.binary = cls.dir / "solver"
        result = link_harness(source_path("main.c"), cls.binary)
        if result.returncode != 0:
            raise AssertionError(result.stderr)
        make_databases(cls.dir)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_benchmark(self, *argv):
        output = self.dir / f"out{len(list(self.dir.glob('out*')))}.tsv"
        argv = ["-c", str(self.binary), "-o", str(output), "--print-time-period", "0",
                "--db", *(str(self.dir / f"{g}.sqlite") for g in ("le7", "s8", "s9")), *argv]
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            status = rb.main(argv)
        rows = [line.split("\t") for line in output.read_text().splitlines()
                if line and not line.startswith("#")]
        return status, rows[0], rows[1:], stdout.getvalue()

    def test_size_filter_split_and_limit(self):
        for use_stdin in ([], ["--no-use-stdin"]):
            status, header, rows, text = self.run_benchmark(
                "--size", "6", "8", "--split", "train", "--limit", "5", *use_stdin)
            self.assertEqual(status, 0, text)
            self.assertEqual(header[:5], ["size", "square_id", "mask", "seconds", "solutions"])
            self.assertEqual(sorted({row[0] for row in rows}), ["6", "8"])
            self.assertEqual(len(rows), 10)
            self.assertTrue(all(int(row[4]) in (1, 2) for row in rows))
            self.assertIn("All sizes: 10 / 10 instances", text)
            self.assertIn(" -s 2", text.splitlines()[0])
            unique = sum(int(row[4]) == 1 for row in rows)
            self.assertIn(f"Unique: {unique} | more than one: {10 - unique} | none: 0", text)

    def test_all_solutions(self):
        status, _, rows, text = self.run_benchmark("--size", "5", "--split", "train", "--all-sols",
                                                   "--limit", "8")
        self.assertEqual(status, 0, text)
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(int(row[4]) >= 1 for row in rows))
        self.assertNotIn("All sizes", text)

    def test_max_solutions(self):
        status, _, rows, text = self.run_benchmark("--size", "9", "--split", "train",
                                                   "--limit", "10", "--max-solutions", "1")
        self.assertEqual(status, 0, text)
        self.assertIn(" -s 1", text.splitlines()[0])
        self.assertTrue(all(int(row[4]) == 1 for row in rows))

    def test_time_limit_stops_early(self):
        status, _, rows, text = self.run_benchmark("--size", "9", "--split", "train",
                                                   "--time-limit", "0")
        self.assertEqual((status, rows), (0, []))
        self.assertIn("Time limit reached", text)

    def test_sample_is_seeded(self):
        first = self.run_benchmark("--size", "5", "6", "7", "--split", "val", "--sample", "7",
                                   "--seed", "4")[2]
        again = self.run_benchmark("--size", "5", "6", "7", "--split", "val", "--sample", "7",
                                   "--seed", "4")[2]
        self.assertEqual([r[:3] for r in first], [r[:3] for r in again])

    def test_missing_size_is_an_error(self):
        with self.assertRaises(ValueError):
            self.run_benchmark("--size", "4")


if __name__ == "__main__":
    unittest.main()
