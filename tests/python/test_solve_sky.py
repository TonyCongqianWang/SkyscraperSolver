"""The reference CLI must only print a count that is certain."""
import contextlib
import os
import signal
import subprocess
import sys
import threading
import time

import pytest

EMPTY_4 = " ".join("0" * 16)
EMPTY_7 = " ".join("0" * 28)
TWO_SOLUTIONS = "1 3 3 0 0 0 0 2 0 0 0 0 0 0 0 0"
NO_SOLUTION = " ".join(["1", "1", *"0" * 14])
COMMAND = [sys.executable, "-m", "skyscraper_reference.solve_sky"]
MODULES = {"z3": "z3", "cpsat": "ortools.sat.python.cp_model"}


@pytest.fixture(params=MODULES)
def backend(request):
    pytest.importorskip(MODULES[request.param])
    return request.param


def solve(backend, *arguments, **options):
    return subprocess.run([*COMMAND, "-b", backend, *arguments], capture_output=True,
                          text=True, timeout=60, **options)


@pytest.mark.skipif(sys.platform == "win32", reason="Requires SIGINT")
def test_interrupted_search_has_no_result(backend):
    # Both libraries catch the signal themselves. The second row must not run.
    with subprocess.Popen([*COMMAND, "-b", backend, "-s", "0", "--stdin"], text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as process:
        watchdog = threading.Timer(60, process.kill)
        watchdog.start()
        try:
            process.stdin.write(f'"{EMPTY_7}"\n"{TWO_SOLUTIONS}"\n')
            process.stdin.flush()
            assert process.stdout.readline() == "--- INSTANCE 1 ---\n"
            time.sleep(3)
            process.send_signal(signal.SIGINT)
            output, errors = process.communicate()
        finally:
            watchdog.cancel()
    assert (process.returncode, output) == (130, "")
    assert errors == "Interrupted: the search is not complete.\n"


@pytest.mark.skipif(sys.platform == "win32", reason="Requires SIGINT")
def test_interrupted_backend_raises(backend):
    code = """
import os, signal, sys, threading, time
from skyscraper_api import Puzzle, SolveOptions
from skyscraper_reference import backends
solver = {"z3": backends.Z3Backend, "cpsat": backends.CpSatBackend}[sys.argv[1]]()
threading.Thread(target=lambda: (time.sleep(2), os.kill(os.getpid(), signal.SIGINT)),
                 daemon=True).start()
try:
    print(solver.solve(Puzzle.parse(" ".join("0" * 28)), SolveOptions(max_solutions=0)))
except KeyboardInterrupt:
    print("interrupted")
"""
    result = subprocess.run([sys.executable, "-c", code, backend], capture_output=True,
                            text=True, timeout=60)
    assert result.stdout == "interrupted\n", result.stderr


def test_z3_search_that_gives_up_has_no_count():
    z3 = pytest.importorskip("z3")
    from skyscraper_reference import solve_sky

    class Undecided:
        reason = "incomplete"

        def check(self):
            return z3.unknown

        def reason_unknown(self):
            return self.reason

    solver = Undecided()
    with pytest.raises(solve_sky.SearchError, match="incomplete"):
        list(solve_sky._z3_solutions(solver, [], 0))
    solver.reason = "canceled"
    with pytest.raises(KeyboardInterrupt):
        list(solve_sky._z3_solutions(solver, [], 0))


@pytest.mark.skipif(sys.platform == "win32", reason="Requires SIGINT")
def test_interrupt_while_an_object_is_deleted():
    # Python ignores exceptions there. Z3's own objects do this at any time.
    z3 = pytest.importorskip("z3")
    from skyscraper_reference.interrupts import interruptible
    from skyscraper_reference.solver_core_z3 import check

    class Interrupting:
        def __del__(self):
            signal.raise_signal(signal.SIGINT)
            time.sleep(0)

    for search in (lambda: check(z3.Solver()), lambda: None):
        with pytest.raises(KeyboardInterrupt), interruptible():
            Interrupting()
            search()
        assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
    with interruptible():
        assert check(z3.Solver()) == z3.sat


@pytest.mark.skipif(sys.platform == "win32", reason="Requires SIGINT")
def test_interrupt_is_neither_replaced_nor_kept():
    from skyscraper_reference.interrupts import interruptible, raise_if_interrupted

    # A library that is being imported turns the interrupt into an ImportError.
    with pytest.raises(KeyboardInterrupt), interruptible():
        signal.raise_signal(signal.SIGINT)
        time.sleep(0)
        raise ImportError("initialization failed")
    raise_if_interrupted()
    with pytest.raises(KeyboardInterrupt), interruptible():
        signal.raise_signal(signal.SIGINT)
        with interruptible():
            pass
        raise_if_interrupted()


@pytest.mark.skipif(sys.platform == "win32", reason="Requires SIGINT")
def test_interrupt_between_searches(backend):
    with subprocess.Popen([*COMMAND, "-b", backend, "--stdin"], text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as process:
        watchdog = threading.Timer(60, process.kill)
        watchdog.start()
        try:
            process.stdin.write(f'"{EMPTY_4}"\n')
            process.stdin.flush()
            while process.stdout.readline() not in ("", "--- END_OF_INSTANCE ---\n"):
                pass
            process.send_signal(signal.SIGINT)
            output, errors = process.communicate()
        finally:
            watchdog.cancel()
    assert (process.returncode, output) == (130, "")
    assert errors == "Interrupted: the search is not complete.\n"


def test_errors_of_the_cpsat_callback_are_raised():
    pytest.importorskip(MODULES["cpsat"])
    from skyscraper_reference import solver_core_cpsat as core
    from skyscraper_reference.parser import parse_puzzle_input

    class Failing(core.SkyscraperSolutionPrinter):
        def on_solution_callback(self):
            raise MemoryError("callback")

    solver, model, grid = core.create_base_solver(parse_puzzle_input([EMPTY_4]))
    with pytest.raises(MemoryError, match="callback"):
        core.solve(solver, model, Failing(grid))


def test_failed_puzzle_does_not_affect_the_next(monkeypatch):
    z3 = pytest.importorskip("z3")
    from skyscraper_reference import solve_sky
    from skyscraper_reference.parser import parse_puzzle_input

    def count(clues):
        return len(list(solve_sky.find_solutions(parse_puzzle_input([clues]), "z3", 5)))

    assert count(TWO_SOLUTIONS) == 2
    with monkeypatch.context() as patch:
        patch.setattr(z3.Solver, "add", lambda *_: (_ for _ in ()).throw(z3.Z3Exception("out of memory")))
        with pytest.raises(z3.Z3Exception):
            count(NO_SOLUTION)
    assert count(NO_SOLUTION) == 0
    assert count(TWO_SOLUTIONS) == 2


@pytest.mark.parametrize("limit, count", [("0", 2), ("1", 1), ("2", 2), ("3", 2), ("25", 2)])
def test_limits(backend, limit, count):
    # One size, as Z3 keeps its solver until the size changes.
    result = solve(backend, "-s", limit, "--stdin",
                   input=f'"{TWO_SOLUTIONS}"\n"{TWO_SOLUTIONS}"\n"{NO_SOLUTION}"\n"{TWO_SOLUTIONS}"\n')
    assert result.returncode == 0, result.stderr
    assert result.stdout.count(f"Total Unique Solutions Found: {count}\n") == 3
    assert result.stdout.count("UNSATISFIABLE") == 1


def test_quotes(backend):
    givens = " ".join(["1", *"0" * 15])
    result = solve(backend, "--stdin", "-p", "string",
                   input=f"'{EMPTY_4}'\n\"{EMPTY_4}\" \"{givens}\"\n")
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout.count(f'"{EMPTY_4}" "') == 2
    # These clues and givens would otherwise be read as the clues of size 8.
    for row in (EMPTY_4, f"{EMPTY_4} {givens}", f'"{EMPTY_4}""{givens}"', f'"{EMPTY_4}" {givens}'):
        result = solve(backend, "--stdin", input=f"{row}\n")
        assert result.returncode == 1
        assert result.stdout == "--- INSTANCE 1 ---\n--- END_OF_INSTANCE ---\n"
        assert "each in quotes" in result.stderr


@pytest.mark.parametrize("arguments, message", [
    (["9 0 0 0 0 0 0 0"], "Clues must be between 0 and 2, got 9"),
    (["0 0 0 0 0 0 0 -1"], "Clues must be between 0 and 2, got -1"),
    (["0 0 0 0 0 0 0 0", "-1 0 0 0"], "Givens must be between 0 and 2, got -1"),
    (["0 0 0 0 0 0 0 0", "0 0 3 0"], "Givens must be between 0 and 2, got 3"),
    (["0 0 0 0", "0", "0"], "Expected the clues and optional givens"),
])
def test_invalid_puzzles(backend, arguments, message):
    alone = solve(backend, "--", *arguments)
    assert (alone.returncode, alone.stdout) == (1, "")
    assert alone.stderr.startswith("Error: ") and message in alone.stderr
    # The other rows are still solved, but the exit status shows the error.
    row = " ".join(f'"{argument}"' for argument in arguments)
    batch = solve(backend, "--stdin", input=f'{row}\n"{TWO_SOLUTIONS}"\n')
    assert batch.returncode == 1
    assert batch.stdout.startswith("--- INSTANCE 1 ---\n--- END_OF_INSTANCE ---\n--- INSTANCE 2 ---\n")
    assert "Total Unique Solutions Found: 1\n" in batch.stdout
    assert batch.stderr.startswith("Error (1): line 1: ") and message in batch.stderr


def test_rows_do_not_open_files(backend, tmp_path):
    path = tmp_path / "puzzle.txt"
    path.write_text(f"{EMPTY_4} {EMPTY_4}\n")
    for result in (solve(backend, str(path)), solve(backend, "--stdin", input=f'"{path}"\n')):
        assert result.returncode == 1
        assert "Invalid integer format in clues" in result.stderr


def test_unbalanced_quotes(backend):
    result = solve(backend, "--stdin", input=f'"{EMPTY_4}\n')
    assert result.returncode == 1
    assert "each in quotes" in result.stderr


@pytest.mark.parametrize("print_format", ["all", "grid", "string"])
def test_count_without_a_limit(backend, print_format):
    result = solve(backend, "-s", "0", "-p", print_format, TWO_SOLUTIONS)
    assert result.returncode == 0, result.stderr
    assert "Total Unique Solutions Found: 2\n" in result.stdout


def test_invalid_options(backend, tmp_path):
    for arguments, message in ((["-s", "-1", EMPTY_4], "-s must not be negative"),
                               (["-o", str(tmp_path / "none" / "out.txt"), EMPTY_4], "Error: ")):
        result = solve(backend, *arguments)
        assert result.returncode and message in result.stderr
        assert "Traceback" not in result.stderr


def test_generator_needs_a_size():
    pytest.importorskip("z3")
    result = subprocess.run([sys.executable, "-m", "skyscraper_reference.generate_sky",
                             "--size", "0"], capture_output=True, text=True, timeout=60)
    assert result.returncode == 2 and "--size must be at least 1" in result.stderr


@pytest.mark.skipif(not os.path.exists("/dev/full"), reason="Requires /dev/full")
def test_a_failed_write_is_one_line(backend):
    with open("/dev/full", "w") as full:
        for arguments in (["-o", "/dev/full"], []):
            result = subprocess.run([*COMMAND, "-b", backend, *arguments, TWO_SOLUTIONS], stdout=full,
                                    stderr=subprocess.PIPE, text=True, timeout=60)
            assert result.returncode == 1
            assert result.stderr == "Error: [Errno 28] No space left on device\n"


@pytest.mark.skipif(sys.platform == "win32", reason="Requires POSIX pipes")
def test_a_closed_pipe_is_silent(backend):
    process = subprocess.Popen([*COMMAND, "-b", backend, "--stdin"], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    process.stdin.write(f'"{EMPTY_4}"\n')
    process.stdin.flush()
    assert process.stdout.readline() == "--- INSTANCE 1 ---\n"
    process.stdout.close()  # as | head -1
    for write in (lambda: process.stdin.write(f'"{EMPTY_4}"\n'), process.stdin.close):
        with contextlib.suppress(BrokenPipeError):  # the solver may have ended
            write()
    assert process.stderr.read() == ""
    process.stderr.close()
    assert process.wait(60) == 1


@pytest.mark.skipif(not os.path.exists("/dev/full"), reason="Requires /dev/full")
def test_the_output_file_does_not_need_stdout(tmp_path):
    pytest.importorskip("z3")
    output = tmp_path / "out.txt"
    with open("/dev/full", "w") as full:
        result = subprocess.run([*COMMAND, "-o", str(output), EMPTY_4], stdout=full,
                                stderr=subprocess.PIPE, text=True, timeout=60)
    assert (result.returncode, result.stderr) == (0, "")
    assert "Total Unique Solutions Found: 1" in output.read_text()
