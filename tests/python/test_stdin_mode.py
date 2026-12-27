"""Batch (--stdin) instances must not see state left by earlier instances.

stdin mode reuses one solver state for every instance and does not clear
the order cache slots between them, so each instance's output must equal
a fresh process solving the same puzzle alone.
"""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

from skyscraper_api import Puzzle
from native_build import link_harness, source_path

ROOT = Path(__file__).resolve().parents[2]
SETS = ROOT / "puzzle_bank/ci"
END = "--- END_OF_INSTANCE ---"


def start(number):
    return f"--- INSTANCE {number} ---\n"


def first_lines(path, count):
    with open(path) as handle:
        return [line.strip() for line, _ in zip(handle, range(count))]


@unittest.skipUnless(shutil.which("gcc"), "Requires the solver compiler")
class StdinModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "scratch").mkdir(exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / "scratch")
        cls.binary = Path(cls.tmp.name) / "solver"
        result = link_harness(source_path("main.c"), cls.binary)
        if result.returncode != 0:
            raise AssertionError(result.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def solve_alone(self, options, line):
        result = subprocess.run(
            [str(self.binary), *options, *shlex.split(line)],
            capture_output=True, text=True, timeout=60)
        return result.stdout

    def test_batch_matches_separate_processes(self):
        # Mixed sizes and givens, a malformed line, then the same puzzles in
        # reverse so every instance follows a different predecessor.
        puzzles = (
            first_lines(SETS / "stdin_mixed.txt", 5)
            + first_lines(SETS / "benchmarkSet9_minimal20.txt", 2)
            + ['"1 3 3 0 0 0 0 2 0 0 0 0 0 0 0 0"', '"1 2 x"']
            + first_lines(SETS / "stdin_mixed.txt", 7)[5:]
            + first_lines(SETS / "benchmarkSet7_python20.txt", 2))
        self.check_batch(puzzles, (["-s", "1"], ["-s", "2"]))

    def test_batch_matches_separate_processes_without_a_limit(self):
        # Puzzles with few solutions; the domains must not carry over.
        puzzles = (
            first_lines(SETS / "benchmarkSet9_minimal20.txt", 3)
            + ['"1 3 3 0 0 0 0 2 0 0 0 0 0 0 0 0"', '"1 1 0 0 0 0 0 0"', '"1 2 x"']
            + first_lines(SETS / "benchmarkSet7_python20.txt", 3))
        self.check_batch(puzzles, (["-s", "0"],))

    def test_each_result_arrives_before_the_next_puzzle(self):
        # Callers that send one puzzle and wait must not hang on the buffer.
        puzzles = first_lines(SETS / "benchmarkSet7_python20.txt", 3)
        with subprocess.Popen([str(self.binary), "-s", "2", "--stdin"],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True) as process:
            watchdog = threading.Timer(60, process.kill)
            watchdog.start()
            try:
                for number, line in enumerate(puzzles, 1):
                    process.stdin.write(line + "\n")
                    process.stdin.flush()
                    block = ""
                    while not block.endswith(END + "\n"):
                        text = process.stdout.readline()
                        self.assertTrue(text, "no result before the next puzzle")
                        block += text
                    block = block.removesuffix(END + "\n")
                    self.assertEqual(block, start(number) + self.solve_alone(["-s", "2"], line))
            finally:
                watchdog.cancel()
                process.stdin.close()

    def test_errors_name_the_puzzle(self):
        # Blank lines do not count, invalid ones do. In a merged stream each
        # error stands between the markers of its puzzle.
        result = subprocess.run([str(self.binary), "--stdin"],
                                input='"0 0 0 0"\n\n \t\n"1 2 x"\n"0 0 0 0 0 0 0 0" "1 1 0 0"\n"0 0 0 0"\n',
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
        solved = self.solve_alone([], '"0 0 0 0"')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "".join(
            f"{start(number)}{text}{END}\n" for number, text in enumerate((
                solved, "Error (2): Wrong puzzle constraints format.\n",
                "Error (3): Grid violates puzzle rules.\n", solved), 1)))

    def test_missing_closing_quote(self):
        # These clues and givens of size 4 must not be read as the clues of size 8.
        clues, givens = " ".join("0" * 16), " ".join("1" + "0" * 15)
        rows = [f'"{clues} {givens}', f'"{clues}', f'"{clues}" "{givens}', f'"{clues}" "{givens}"']
        for options in ([], ["-s", "2"]):
            with self.subTest(options=options):
                result = subprocess.run([str(self.binary), *options, "--stdin"], input="\n".join(rows),
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, "".join(
                    f"Error ({number}): A closing quote is missing.\n" for number in (1, 2, 3)))
                self.assertEqual(result.stdout, "".join(f"{start(n)}{END}\n" for n in (1, 2, 3))
                                 + start(4) + self.solve_alone(options, rows[3]) + END + "\n")

    def test_rows_of_the_python_frontend(self):
        puzzles = [Puzzle((0,) * 4 * size, givens) for size in (1, 4, 9)
                   for givens in (None, (1,) + (0,) * (size * size - 1))]
        result = subprocess.run([str(self.binary), "--stdin"],
                                input="".join(puzzle.to_line() + "\n" for puzzle in puzzles),
                                capture_output=True, text=True, timeout=60)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(result.stdout.count("Solutions found: 1\n"), len(puzzles))

    @unittest.skipIf(sys.platform == "win32", "A directory cannot be opened")
    def test_input_that_cannot_be_read(self):
        directory = os.open(ROOT, os.O_RDONLY)
        try:
            result = subprocess.run([str(self.binary), "--stdin"], stdin=directory,
                                    capture_output=True, text=True, timeout=60)
        finally:
            os.close(directory)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, "", "Error: The input could not be read.\n"))

    def test_windows_line_endings(self):
        lines = first_lines(SETS / "stdin_mixed.txt", 3)
        outputs = [subprocess.run([str(self.binary), "--stdin"], input=text.encode(),
                                  capture_output=True, timeout=60)
                   for text in ("\n".join(lines) + "\n", "\r\n".join(lines) + "\r\n\r\n")]
        self.assertEqual((outputs[1].returncode, outputs[1].stderr), (0, b""))
        self.assertEqual(outputs[0].stdout, outputs[1].stdout)

    def run_cli(self, *arguments, text=""):
        return subprocess.run([str(self.binary), *arguments], input=text, capture_output=True,
                              text=True, timeout=60)

    def test_options(self):
        line = '"0 0 0 0 0 0 0 0"\n'
        both = self.run_cli("--stdin", "-s", "0", text=line)
        self.assertIn("Solutions found: 2", both.stdout)
        self.assertEqual(self.run_cli("-s", "0", "--stdin", text=line).stdout, both.stdout)
        for arguments in (["--stdin", "-s"], ["-s", "--stdin"], ["--stdin", "-S", "0"],
                          ["--stdin", "-s=0"], ["--stdin", "-s", "0", "-s", "1"],
                          ["--stdin", "0 0 0 0"], ["--stdin", "--stdin"], ["-s", "0", "x", "--stdin"],
                          ["--stdin", "-s", "x"], ["--stdin", "-s", ""], ["--help"], ["-s", "0", "--help"],
                          ["0 0 0 0", "-s", "--stdin"], []):
            with self.subTest(arguments=arguments):
                result = self.run_cli(*arguments, text=line)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                if "x" not in arguments and "" not in arguments:
                    self.assertIn("Usage:", result.stderr)
                self.assertRegex(result.stderr, r"^Error: (Wrong arguments\. Usage:\n|"
                                                r"The number of solutions \(-s\))")

    def test_lines_that_cannot_be_a_puzzle(self):
        good = '"0 0 0 0 0 0 0 0"'
        solved = self.solve_alone([], good)
        most = good + " " * (4095 - len(good))
        for bad in (good + "\0", "\0" + good, "\0", "\0" * 5000, most + " ", "x" * 20000):
            with self.subTest(start=bad[:20], length=len(bad)):
                result = self.run_cli("--stdin", text=f"{bad}\n{most}\n{bad}")
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, f"{start(1)}{END}\n{start(2)}{solved}{END}\n"
                                                f"{start(3)}{END}\n")
                self.assertEqual(result.stderr, "".join(
                    f"Error ({n}): The line is too long or has a NUL byte.\n" for n in (1, 3)))

    def test_errors_name_the_solution_limit(self):
        clues = "4 3 2 1 1 2 2 2 4 3 2 1 1 2 2 2"
        for limit, message in (("abc", "(-s) must be"), ("-1", "(-s) must be"), ("", "(-s) must be"),
                               ("18446744073709551616", "(-s) must be")):
            with self.subTest(limit=limit):
                result = subprocess.run([str(self.binary), "-s", limit, clues],
                                        capture_output=True, text=True, timeout=60)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)

    def test_high_limits_only_need_memory_for_the_solutions(self):
        result = subprocess.run([str(self.binary), "-s", "18446744073709551615", " ".join("0" * 20)],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        summary, *grids = result.stdout.split("Cells checked: ")[1].split("\n", 1)[1].split("\n\n")
        self.assertIn("Solutions found: 161280", result.stdout)
        self.assertEqual(len({summary, *grids}), 161280)

    @unittest.skipUnless(sys.platform == "linux", "Requires RLIMIT_AS")
    def test_too_many_solutions_for_the_memory(self):
        def limit_memory():
            resource.setrlimit(resource.RLIMIT_AS, (64 << 20, 64 << 20))

        import resource
        empty = " ".join("0" * 36)
        line = first_lines(SETS / "benchmarkSet9_minimal20.txt", 1)[0]
        alone = subprocess.run([str(self.binary), "-s", "100000000", empty], capture_output=True,
                               text=True, timeout=60, preexec_fn=limit_memory)
        self.assertEqual((alone.returncode, alone.stdout), (1, ""))
        self.assertIn("Not enough memory", alone.stderr)
        # The next puzzle is solved as usual.
        batch = subprocess.run([str(self.binary), "-s", "100000000", "--stdin"],
                               input=f'"{empty}"\n{line}\n', capture_output=True, text=True,
                               timeout=60, preexec_fn=limit_memory)
        self.assertEqual((batch.returncode, batch.stderr),
                         (1, alone.stderr.replace("Error:", "Error (1):")))
        self.assertEqual(batch.stdout, f"{start(1)}{END}\n{start(2)}"
                                       f"{self.solve_alone(['-s', '100000000'], line)}{END}\n")

    @unittest.skipUnless(Path("/dev/full").exists(), "Requires /dev/full")
    def test_output_that_cannot_be_written(self):
        line = first_lines(SETS / "stdin_mixed.txt", 1)[0]
        for arguments, text in ((shlex.split(line), ""), (["--stdin"], line + "\n")):
            with self.subTest(arguments=arguments), open("/dev/full", "w") as full:
                result = subprocess.run([str(self.binary), *arguments], input=text, stdout=full,
                                        stderr=subprocess.PIPE, text=True, timeout=60)
                self.assertEqual(result.returncode, 1)
                self.assertIn("could not be written", result.stderr)

    def check_batch(self, puzzles, option_sets):
        batch = puzzles + puzzles[::-1]
        for options in option_sets:
            with self.subTest(options=options):
                result = subprocess.run(
                    [str(self.binary), *options, "--stdin"],
                    input="\n".join(batch) + "\n", capture_output=True,
                    text=True, timeout=120)
                # The malformed line failed.
                self.assertEqual(result.returncode, 1, result.stderr)
                blocks = result.stdout.split(END + "\n")
                self.assertEqual(blocks[-1], "")
                self.assertEqual(len(blocks) - 1, len(batch))
                for number, (line, block) in enumerate(zip(batch, blocks), 1):
                    # Nothing for the malformed line.
                    self.assertEqual(block, start(number) + self.solve_alone(options, line), line)


if __name__ == "__main__":
    unittest.main()
