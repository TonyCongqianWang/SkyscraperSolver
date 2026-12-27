"""The database benchmark runner (skyscraper_tools.benchmarking.run_benchmark)."""
from pathlib import Path
import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import numpy as np

from native_build import link_harness, source_path
from tuning_data import SKIP_REASON, libraries_built, make_databases
from skyscraper_tools.benchmarking import run_benchmark as rb
from skyscraper_tools.benchmarking.durations import parse_duration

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

    def test_durations(self):
        for text, seconds in (("1h30m", 5400), ("1.5h", 5400), ("1m30s", 90), ("10m", 600),
                              ("01:30:00", 5400), ("2:05", 125), ("2.5", 2.5), ("90S", 90),
                              ("10 m", 600), ("1h 30m", 5400), ("1e3s", 1000), ("-5m", -300)):
            with self.subTest(text=text):
                self.assertEqual(parse_duration(text), seconds)
        for text in ("", "h", "30m1h", "1h30", "soon"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_duration(text)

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

    def run_status(self, *argv):
        """(exit status, stderr) of a run that fails before writing output."""
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            status = rb.main(["-c", str(self.binary), "--print-time-period", "0", *argv])
        return status, stderr.getvalue()

    def plaintext(self, name, lines):
        path = self.dir / name
        path.write_text("\n".join(lines) + "\n")
        return path

    def test_setup_errors_exit_2(self):
        db = ["--db", str(self.dir / "s8.sqlite")]
        empty = self.plaintext("empty.txt", [""])
        existing = self.plaintext("existing.txt", ["x"])
        bare = self.plaintext("bare.txt", ['"0 0 0 0"', "0 0 0 0"])
        for argv, message in ((["--size", "4", *db], "no input holds size [4]"),
                              (["--plaintext-file", str(empty)], "no puzzles to run"),
                              (["--plaintext-file", str(bare)], "bare.txt:2: Expected the clues"),
                              (["-o", str(existing), *db], "already exists")):
            with self.subTest(argv=argv):
                status, stderr = self.run_status(*argv)
                self.assertEqual(status, 2)
                self.assertIn(message, stderr)

    def test_too_many_solutions_for_the_memory(self):
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            for limit in ("1000000000000000", str(2**64 - 1)):
                self.assertEqual(rb.main(["-s", limit, "--limit", "1", "--size", "8",
                                          "--db", str(self.dir / "s8.sqlite")]), 2)
        self.assertEqual(stderr.getvalue().count("Error: not enough memory"), 2)

    def test_a_solver_that_exits_is_shown_once(self):
        path = self.plaintext("exits.txt", ['"0 0 0 0"', '"0 0 0 0 0 0 0 0"'])
        start = rb.CliEngine._start
        for delay in (0, 0.1):  # the solver exits before or after the first write

            def slow_start(engine):
                start(engine)
                time.sleep(delay)

            with self.subTest(delay=delay), \
                    mock.patch.object(rb.CliEngine, "_start", slow_start):
                _, stderr = self.run_status("--plaintext-file", str(path), "-f=--unknown")
                self.assertEqual(stderr.count("Wrong arguments"), 1)

    def test_the_legacy_benchmark(self):
        # More errors than fit in a pipe that nobody reads.
        wrong = self.plaintext("wrong.txt", [f'"0 0 0 {n}"' for n in range(10, 1510)])
        givens = self.plaintext("givens.txt", ['"0 0 0 0" "1"'])
        command = [sys.executable, "-m", "skyscraper_tools.benchmarking.legacy.run_benchmark"]
        result = subprocess.run([*command, str(givens), "-c", str(self.binary)],
                                capture_output=True, text=True, cwd=ROOT, timeout=60)
        self.assertEqual(result.returncode, 1)
        self.assertIn("clues only", result.stderr)
        result = subprocess.run([*command, str(wrong), "-c", str(self.binary),
                                 "--print-time-period", "0"],
                                capture_output=True, text=True, cwd=ROOT, timeout=60)
        self.assertGreater(len(result.stderr), 1 << 16)
        unquoted = self.plaintext("unquoted.txt", ["0 0 0 0"])
        letters = self.plaintext("letters.txt", ['"a b c d"'])
        for path, binary, message in ((unquoted, self.binary, "Error: "),
                                      (letters, self.binary, "Error: "),
                                      (ROOT / "missing.txt", self.binary, "not found"),
                                      (wrong, "/bin/false", "[CRITICAL]")):
            with self.subTest(message=message):
                result = subprocess.run([*command, str(path), "-c", str(binary),
                                         "--print-time-period", "0"],
                                        capture_output=True, text=True, cwd=ROOT, timeout=60)
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_failed_instances_are_listed_and_kept_out_of_the_statistics(self):
        good = (ROOT / "puzzle_bank/ci/benchmarkSet7_python20.txt").read_text().splitlines()[0]
        bad = '"0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0" "1 1 0 0 0 0 0 0 0 0 0 0 0 0 0 0"'
        # 2500 errors write about 90 kB to the solver's stderr: more than a pipe holds.
        path = self.plaintext("bad.txt", [good] + [bad] * 2500)
        results = []
        for engine in self.engines:
            with self.subTest(engine=engine):
                status, _, rows, text = self.run_benchmark("--plaintext-file", str(path),
                                                           engine=engine)
                self.assertEqual(status, 1, text)
                self.assertEqual(len(rows), 2501)
                self.assertIn("none or error: 2500", text)
                self.assertIn("NO SOLUTION OR ERROR: 2500 instances", text)
                self.assertIn("bad.txt:2: " + bad, text)
                # Time and three counts for size 7 and for all sizes; size 4 only failed.
                self.assertEqual(text.count("Max: "), 8)
                self.assertIn("== Size 4: 2500 / 2500 instances ==\nUnique: 0 | more than "
                              "one: 0 | none or error: 2500\nNO SOLUTION", text)
                self.assertTrue(all(row[4:] == ["", "", ""] for row in rows if row[0] == "4"))
                results.append([row[:2] + row[3:] for row in rows])
        self.assertEqual(results[0], results[-1])

    def test_solver_output_leaves_out_the_number_of_the_solver(self):
        path = self.plaintext("numbers.txt", ['"0 0 0 0"', '"0 0 0 0 0 0 0 0" "1 1 0 0"'])
        status, _, _, text = self.run_benchmark("--plaintext-file", str(path),
                                                "--solver-output", "-")
        self.assertEqual(status, 1, text)
        self.assertIn("\nError: Grid violates puzzle rules.\n", text)
        self.assertNotIn("--- INSTANCE", text)

    def test_time_limit_cuts_a_running_instance(self):
        good = (ROOT / "puzzle_bank/ci/benchmarkSet7_python20.txt").read_text().splitlines()[0]
        endless = '"' + " ".join(["0"] * 36) + '"'   # every 9x9 Latin square
        path = self.plaintext("endless.txt", [good, endless, good])
        for engine, extra in [(e, []) for e in self.engines] + [("cli", ["--no-use-stdin"])]:
            with self.subTest(engine=engine, extra=extra):
                start = time.time()
                status, _, rows, text = self.run_benchmark(
                    "--plaintext-file", str(path), "--all-sols", "--time-limit", "1",
                    "--print-time-period", "0.2", *extra, engine=engine)
                self.assertLess(time.time() - start, 10)
                self.assertEqual(status, 0, text)
                # Size 7 (lines 1 and 3) runs before size 9 (line 2).
                self.assertEqual([row[1] for row in rows], ["endless.txt:1", "endless.txt:3"])
                self.assertIn("Time limit reached", text)
                self.assertIn("cut short: endless.txt:2", text)
                self.assertIn("Size 9: 0 / 1 instances", text)
                if engine == "native":   # progress while the batch runs
                    self.assertGreaterEqual(text.count("] size 9: "), 2)

    def test_argument_conflicts(self):
        path = str(self.dir / "x.txt")
        for argv in (["-f", "-s 1"], ["--plaintext-file", path, "--split", "val"],
                     ["-o", path, "--solver-output", path], ["--time-limit", "-5"]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit):
                rb.parse_args(argv)

    def test_sample_caps_at_the_population_and_depends_on_the_seed(self):
        refs = {seed: [r[1] for r in self.run_benchmark(
            "--size", "6", "--split", "train", "--sample", "20", "--seed", str(seed))[2]]
            for seed in (1, 2)}
        self.assertNotEqual(refs[1], refs[2])
        rows = self.run_benchmark("--size", "5", "--split", "train", "--sample", "1000")[2]
        self.assertEqual(len(rows), 10)


if __name__ == "__main__":
    unittest.main()
