"""The database benchmark runner (skyscraper_tools.benchmarking.run_benchmark)."""
from pathlib import Path
import contextlib
import io
import shutil
import tempfile
import unittest

import numpy as np

from native_build import link_harness, source_path
from tuning_data import SKIP_REASON, libraries_built, make_databases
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

    def test_engine_choice(self):
        self.assertEqual(rb.parse_args([]).engine, "native")
        self.assertEqual(rb.parse_args(["-c", "x"]).engine, "cli")
        self.assertEqual(rb.parse_args(["--no-use-stdin"]).engine, "cli")
        for argv in (["--engine", "native", "-f", "-x"], ["--db", "a", "--plaintext-file", "b"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                rb.parse_args(argv)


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
        cls.engines = ["cli"] + (["native"] if libraries_built() else [])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_benchmark(self, *argv, engine="cli"):
        output = self.dir / f"out{len(list(self.dir.glob('out*')))}.tsv"
        engine_args = ["-c", str(self.binary)] if engine == "cli" else ["--engine", "native"]
        source = [] if "--plaintext-file" in argv else [
            "--db", *(str(self.dir / f"{g}.sqlite") for g in ("le7", "s8", "s9"))]
        argv = [*engine_args, "-o", str(output), "--print-time-period", "0", *source, *argv]
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            status = rb.main(argv)
        rows = [line.split("\t") for line in output.read_text().splitlines()
                if line and not line.startswith("#")]
        return status, rows[0], rows[1:], stdout.getvalue()

    def test_size_filter_split_and_limit(self):
        for engine, extra in [(e, []) for e in self.engines] + [("cli", ["--no-use-stdin"])]:
            with self.subTest(engine=engine, extra=extra):
                status, header, rows, text = self.run_benchmark(
                    "--size", "6", "8", "--split", "train", "--limit", "5", *extra, engine=engine)
                self.assertEqual(status, 0, text)
                self.assertEqual(header[:4], ["size", "ref", "seconds", "solutions"])
                self.assertEqual(sorted({row[0] for row in rows}), ["6", "8"])
                self.assertEqual(len(rows), 10)
                self.assertTrue(all(int(row[3]) in (1, 2) for row in rows))
                self.assertIn("All sizes: 10 / 10 instances", text)
                self.assertIn("-s 2", text.splitlines()[0])
                unique = sum(int(row[3]) == 1 for row in rows)
                self.assertIn(f"Unique: {unique} | more than one: {10 - unique} | "
                              "none or error: 0", text)

    def test_engines_agree(self):
        if "native" not in self.engines:
            self.skipTest(SKIP_REASON)
        runs = [self.run_benchmark("--size", "7", "9", "--split", "val", "--limit", "15",
                                   engine=engine)[2] for engine in ("cli", "native")]
        # ref, solutions and every search count; only the times differ.
        strip = [[row[:2] + row[3:] for row in rows] for rows in runs]
        self.assertEqual(strip[0], strip[1])

    def test_solver_output_matches_between_engines(self):
        if "native" not in self.engines:
            self.skipTest(SKIP_REASON)
        for limit in (["-s", "1"], ["-s", "2"], ["--all-sols"]):
            with self.subTest(limit=limit):
                texts = []
                for engine in ("cli", "native"):
                    path = self.dir / f"solver_{engine}_{limit[-1]}.txt"
                    status = self.run_benchmark("--size", "6", "7", "--split", "train",
                                                "--limit", "12", "--solver-output", str(path),
                                                *limit, engine=engine)[0]
                    self.assertEqual(status, 0)
                    texts.append([line for line in path.read_text().splitlines()
                                  if not line.startswith("Elapsed: ")])
                self.assertEqual(texts[0], texts[1])
                self.assertEqual(sum(line.startswith("Instance: ") for line in texts[0]), 24)
                self.assertEqual(any(line == "Domains:" for line in texts[0]),
                                 limit == ["--all-sols"])

    def test_solver_output_to_stdout(self):
        text = self.run_benchmark("--size", "8", "--limit", "2", "--solver-output", "-")[3]
        self.assertEqual(text.count("Instance: "), 2)
        self.assertEqual(text.count("Solutions found: "), 2)

    def test_all_solutions(self):
        for engine in self.engines:
            with self.subTest(engine=engine):
                status, _, rows, text = self.run_benchmark(
                    "--size", "5", "--split", "train", "--all-sols", "--limit", "8", engine=engine)
                self.assertEqual(status, 0, text)
                self.assertEqual(len(rows), 8)
                self.assertTrue(all(int(row[3]) >= 1 for row in rows))
                self.assertNotIn("All sizes", text)

    def test_max_solutions(self):
        for engine in self.engines:
            with self.subTest(engine=engine):
                status, _, rows, text = self.run_benchmark(
                    "--size", "9", "--split", "train", "--limit", "10", "--max-solutions", "1",
                    engine=engine)
                self.assertEqual(status, 0, text)
                self.assertIn("-s 1", text.splitlines()[0])
                self.assertTrue(all(int(row[3]) == 1 for row in rows))
                self.assertIn("Solved: 10 | none or error: 0", text)
                self.assertNotIn("Unique", text)

    def test_plaintext_files(self):
        sets = ROOT / "puzzle_bank" / "ci"
        lines = (sets / "benchmarkSet9_minimal20.txt").read_text().splitlines()[:4]
        lines += [""] + (sets / "benchmarkSet7_python20.txt").read_text().splitlines()[:3]
        path = self.dir / "mixed.txt"
        path.write_text("\n".join(lines) + "\n")
        counts = (sets / "_num_solutions_benchmarkSet9_minimal20.txt").read_text().split()[:4]
        counts += (sets / "_num_solutions_benchmarkSet7_python20.txt").read_text().split()[:3]
        for engine in self.engines:
            with self.subTest(engine=engine):
                status, _, rows, text = self.run_benchmark("--plaintext-file", str(path), "--all-sols",
                                                           engine=engine)
                self.assertEqual(status, 0, text)
                self.assertEqual([row[1] for row in rows],
                                 [f"mixed.txt:{n}" for n in (6, 7, 8, 1, 2, 3, 4)])
                self.assertEqual([row[3] for row in rows], counts[4:] + counts[:4])
                status, _, rows, _ = self.run_benchmark("--plaintext-file", str(path), "--size", "9",
                                                        "--limit", "2", engine=engine)
                self.assertEqual([row[1] for row in rows], ["mixed.txt:1", "mixed.txt:2"])

    def test_time_limit_stops_early(self):
        for engine in self.engines:
            with self.subTest(engine=engine):
                status, _, rows, text = self.run_benchmark(
                    "--size", "9", "--split", "train", "--time-limit", "0", engine=engine)
                self.assertEqual((status, rows), (0, []))
                self.assertIn("Time limit reached", text)

    def test_sample_is_seeded(self):
        first = self.run_benchmark("--size", "5", "6", "7", "--split", "val", "--sample", "7",
                                   "--seed", "4")[2]
        again = self.run_benchmark("--size", "5", "6", "7", "--split", "val", "--sample", "7",
                                   "--seed", "4")[2]
        self.assertEqual([r[:2] for r in first], [r[:2] for r in again])

    def test_missing_size_is_an_error(self):
        with self.assertRaises(ValueError):
            self.run_benchmark("--size", "4")


if __name__ == "__main__":
    unittest.main()
