"""Independent solver instances in one process.

The native library keeps no mutable state of its own: each workspace holds
its parameters, work model, counters, budget and stop flag. These tests run
Solvers and workspaces on concurrent threads with different parameters,
sizes, budgets and models and require the serial results, check that a stop
reaches only its own batch, and build a C harness of the same kind with
ThreadSanitizer where the compiler supports it.
"""
import os
import platform
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from skyscraper_native import Cancellation, Solver, Status
from skyscraper_native import components
from skyscraper_native.build import (LIBRARY_DEFINES, ROOT, SUFFIX, VARIANTS,
                                     WORK_MODEL_DEFINES, WORK_MODEL_FLAGS)
from native_helpers import CHANGE, LIBRARIES, MODEL, SCRATCH, load_puzzles

# (clues, givens) of three sizes, interleaved by the jobs.
PUZZLES = [puzzle for name, count in (("benchmarkSet7_python20.txt", 6),
                                      ("benchmarkSet8_python20.txt", 4),
                                      ("benchmarkSet9_minimal20.txt", 3))
           for puzzle in load_puzzles(name, count)]


STOPPED = (Status.CANCELLED, Status.UNPROCESSED)


def rows(result, work=False):
    """Everything a row reports, without timing."""
    entries = [(row.status, row.solutions_found, row.nodes, row.main_nodes, row.stored)
               for row in result.rows]
    grids = [bytes(result.solution_grids(i)) for i in range(len(result.rows))]
    counters = list(result.work) if work else None
    return entries, grids, counters


class ConcurrencyTests(unittest.TestCase):
    def solver(self, variant):
        return Solver(variant, library_dir=LIBRARIES)

    def configured(self, kind):
        """A work_tunable Solver whose configuration depends on kind."""
        solver = self.solver("work_tunable")
        if kind % 2:
            solver.set_parameters(CHANGE)
        if kind % 3 == 1:
            solver.set_work_model(MODEL)
        return solver

    def job(self, solver, kind, workspace=None):
        """Solve PUZZLES one at a time in a kind-specific rotation and budget."""
        results = []
        for k in range(len(PUZZLES)):
            clues, givens = PUZZLES[(3 * kind + k) % len(PUZZLES)]
            options = {}
            if kind % 3 == 1:
                options["work_seconds"] = 0.0005
            elif kind % 3 == 2:
                options["main_node_limit"] = 3 + kind
            work = bool(solver.work_names)
            result = solver.solve(clues, givens=givens, max_solutions=2, work=work,
                                  workspace=workspace, **options)
            results.append(rows(result, work=work))
        return results

    def run_threads(self, targets):
        errors = []

        def wrap(target):
            try:
                target()
            except BaseException as error:  # reported below
                errors.append(error)
        threads = [threading.Thread(target=wrap, args=(target,)) for target in targets]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if errors:
            raise errors[0]

    def test_threads_match_serial_results(self):
        self.assertEqual(len({len(clues) for clues, _ in PUZZLES}), 3)
        kinds = range(6)
        expected = [self.job(self.configured(kind), kind) for kind in kinds]
        solvers = [self.configured(kind) for kind in kinds]
        actual = [None] * len(solvers)

        def target(index):
            def run():
                actual[index] = [self.job(solvers[index], kinds[index]) for _ in range(2)]
            return run
        self.run_threads([target(i) for i in range(len(solvers))])
        for index, kind in enumerate(kinds):
            self.assertEqual(actual[index], [expected[kind]] * 2, f"job {kind}")

    def test_one_workspace_reused_across_solvers_sizes_and_configurations(self):
        # Two Solvers with different configurations take turns on one
        # workspace; each turn must reproduce the Solver's own results.
        first, second = self.configured(1), self.configured(2)
        reference = (self.job(first, 1), self.job(second, 2))
        shared = first.make_workspace(2)
        for _ in range(2):
            self.assertEqual(self.job(first, 1, shared), reference[0])
            self.assertEqual(self.job(second, 2, shared), reference[1])

    def test_concurrent_batches_on_one_workspace_wait_for_each_other(self):
        solver = self.configured(0)
        expected = self.job(solver, 0)
        shared = solver.make_workspace(2)
        results = [None] * 4

        def target(index):
            def run():
                results[index] = self.job(solver, 0, shared)
            return run
        self.run_threads([target(i) for i in range(len(results))])
        self.assertEqual(results, [expected] * len(results))

    def test_stop_reaches_only_its_own_batch(self):
        victim, other = self.solver("native_tunable"), self.solver("native_tunable")
        expected = self.job(other, 0)
        # Warm the victim's size-9 workspace, then enumerate the empty board,
        # which cannot finish before the stop.
        victim.solve(bytes(36))
        token = Cancellation()
        outcome = {}

        def enumerate_board():
            outcome["victim"] = victim.solve(bytes(36), max_solutions=0, cancellation=token)

        def stop_soon():
            threading.Event().wait(0.1)
            token.request_stop()

        def solve_other():
            outcome["other"] = self.job(other, 0)
        self.run_threads([enumerate_board, solve_other, stop_soon])
        # A stop that lands before the first row leaves it unprocessed.
        self.assertIn(outcome["victim"].rows[0].status, STOPPED)
        self.assertEqual(outcome["other"], expected)
        # Solver.request_stop stops this Solver's batches only.
        token = Cancellation()
        started = threading.Event()

        def long_run():
            started.set()
            outcome["victim"] = victim.solve(bytes(36), max_solutions=0, cancellation=token)

        thread = threading.Thread(target=long_run)
        thread.start()
        started.wait()
        try:
            self.assertFalse(other.request_stop())
            for _ in range(500):
                if victim.request_stop():
                    break
                threading.Event().wait(0.01)
        finally:
            token.request_stop()
            thread.join()
        self.assertIn(outcome["victim"].rows[0].status, STOPPED)
        self.assertEqual(self.job(other, 0), expected)

    def test_stale_stop_does_not_reach_a_later_batch_on_the_workspace(self):
        # Solver A snapshots its running batch on a workspace; that batch
        # ends and Solver B starts one there before A's request arrives.
        a, b = self.solver("native_tunable"), self.solver("native_tunable")
        workspace = b.make_workspace(max_solutions=0)
        token = Cancellation()
        outcome = {}

        def long_run():
            outcome["b"] = b.solve_batch(bytes(36), size=9, max_solutions=0,
                                         workspace=workspace, cancellation=token)

        thread = threading.Thread(target=long_run)
        thread.start()
        try:
            for _ in range(500):
                with b._lock:
                    if workspace in b._running and workspace._active is not None:
                        break
                threading.Event().wait(0.01)
            with a._lock:
                a._running[workspace] = object()  # A's finished batch
            self.assertFalse(a.request_stop())
            with a._lock:
                del a._running[workspace]
            self.assertTrue(b.request_stop())
        finally:
            token.request_stop()
            thread.join()
        self.assertIn(outcome["b"].rows[0].status, STOPPED)

    def test_concurrent_partial_parameter_updates_merge(self):
        solver = self.solver("native_tunable")
        dll = solver._library.dll
        original = dll.sky_check_parameters
        # Hold the first validation until a second one arrives (or 0.5 s
        # pass): without per-Solver serialization both calls validate the
        # same old vector and the later one drops the other's override.
        barrier = threading.Barrier(2, timeout=0.5)

        def check(vector, count):
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass
            return original(vector, count)

        updates = ({"SEL_PERIOD_SCALE_LE7": 1.5}, {"SEL_PERIOD_SCALE_S8": 2.5})
        dll.sky_check_parameters = check
        try:
            self.run_threads([lambda u=u: solver.set_parameters(u) for u in updates])
        finally:
            dll.sky_check_parameters = original
        parameters = solver.get_parameters()
        self.assertEqual(parameters["SEL_PERIOD_SCALE_LE7"], 1.5)
        self.assertEqual(parameters["SEL_PERIOD_SCALE_S8"], 2.5)

    def test_build_info_reports_one_configuration(self):
        solver = self.solver("work_tunable")
        defaults = solver.get_parameters()
        original = solver._parameters
        updated = []

        def update_midway(values):
            # Another thread changes the parameters and the model while
            # build_info is between reading the two.
            if not updated:
                updated.append(True)
                solver.set_parameters(CHANGE)
                solver.set_work_model(MODEL)
            return original(values)

        solver._parameters = update_midway
        try:
            info = solver.build_info()
        finally:
            del solver._parameters
        self.assertTrue(updated)
        self.assertEqual(info["parameters"], defaults)
        self.assertIsNone(info["work_model_sha256"])
        info = solver.build_info()
        self.assertNotEqual(info["parameters"], defaults)
        self.assertEqual(info["work_model_sha256"], solver.work_model_sha256)

    @unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("objdump"),
                         "ELF objdump required")
    def test_libraries_hold_no_writable_solver_objects(self):
        # Every mutable object of the solver lives in the caller's workspace.
        # Writable sections may hold only the C runtime's own objects.
        runtime = {"completed.0", "__dso_handle", "__TMC_END__"}
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                table = subprocess.check_output(
                    ["objdump", "-t", str(LIBRARIES / (variant + SUFFIX))], text=True)
                objects = []
                for line in table.splitlines():
                    fields = line.split()
                    if len(fields) >= 6 and "O" in fields[1:-3]:
                        section, name = fields[-3], fields[-1]
                        if section in (".data", ".bss", ".tdata", ".tbss") \
                                and name not in runtime:
                            objects.append((section, name))
                self.assertEqual(objects, [])

    def test_c_harness_under_thread_sanitizer(self):
        compiler = shlex.split(os.environ.get("CC", "gcc"))
        SCRATCH.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=SCRATCH, prefix="concurrency_") as directory:
            directory = Path(directory)
            probe = directory / "probe.c"
            probe.write_text("int main(void) { return 0; }\n")
            sanitize = ["-fsanitize=thread"]
            # ThreadSanitizer aborts ("unexpected memory mapping") when the
            # kernel's address randomization (high mmap_rnd_bits, Linux 6.x and
            # later) places the binary outside the layout it supports; on such
            # kernels most launches fail at random. Run without randomization.
            launch = ([shutil.which("setarch"), platform.machine(), "-R"]
                      if shutil.which("setarch") else [])
            if subprocess.run([*compiler, *sanitize, str(probe), "-o", str(directory / "probe")],
                              capture_output=True).returncode != 0 or subprocess.run(
                    [*launch, str(directory / "probe")], capture_output=True).returncode != 0:
                sanitize = []
            cases = directory / "cases.txt"
            cases.write_text("".join(
                f"{len(clues) // 4} {' '.join(map(str, clues))} "
                f"{' '.join(map(str, givens or bytes(len(clues) ** 2 // 16)))}\n"
                for clues, givens in PUZZLES))
            defines = (*VARIANTS["work_tunable"], *LIBRARY_DEFINES, *WORK_MODEL_DEFINES)
            sources = [*components.sources("LIBRARY"), *components.sources("NATIVE_API"),
                       *components.sources("PYTHON_ADAPTER")]
            binary = directory / "harness"
            include = [flag for path in components.include_dirs() for flag in ("-I", str(path))]
            build = subprocess.run(
                [*compiler, "-std=gnu11", "-O1", "-g", "-pthread", "-Wall", "-Wextra", "-Werror",
                 *sanitize, *WORK_MODEL_FLAGS, *include, *(f"-D{name}" for name in defines),
                 '-DSKY_VARIANT="concurrency"', '-DSKY_GIT_COMMIT="test"',
                 str(ROOT / "tests" / "c" / "concurrency_harness.c"), *map(str, sources),
                 "-o", str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            env = dict(os.environ, TSAN_OPTIONS="halt_on_error=1 second_deadlock_stop=1")
            result = subprocess.run([*launch, str(binary), str(cases)], capture_output=True,
                                    text=True, env=env, timeout=600)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("concurrency checks passed", result.stdout)
            if not sanitize:
                self.skipTest("ThreadSanitizer unavailable; the harness ran without it")


if __name__ == "__main__":
    unittest.main()
