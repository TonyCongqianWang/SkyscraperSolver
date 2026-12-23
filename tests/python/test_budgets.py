"""Per-row search budgets, the work model, build identity and environment isolation."""
import ast
import ctypes as C
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

from skyscraper_native import Budget, OutputBuffers, Solver, Status
from skyscraper_native.build import HERE, ROOT, VARIANTS
from skyscraper_native.solver import Row, _aligned_buffer, _Batch, _Buffer, _pointer
from native_helpers import (
    LIBRARIES, MODEL, SCRATCH, cli_include_flags, cli_sources, line_arguments, load_puzzles,
    native_environment, read_cli)

WORK_VARIANTS = ("work_tunable", "work_timing_tunable")
NODE_LIMITS = (1, 3, 10, 60)
WORK_SECONDS = (0.00001, 0.0002, 0.0004, 0.0006, 0.001, 0.1)
SOLUTION_LIMITS = (0, 1, 2)


PUZZLES = {7: load_puzzles("benchmarkSet7_easy500.txt", 2),
           8: load_puzzles("benchmarkSet8_easy50.txt", 2),
           9: load_puzzles("benchmarkSet9_minimal20.txt", 3)}


def stdin_line(clues, givens):
    line = f'"{line_arguments(clues)}"'
    return line + (f' "{line_arguments(givens)}"' if givens is not None else "")


def cli_status(output, limit, solutions):
    status = re.search(r"^SEARCH_STATUS (\w+)$", output, re.M)[1]
    if status == "timeout":
        return Status.TIMEOUT
    return Status.LIMIT if limit and solutions == limit else Status.COMPLETE


def summary(result, row):
    entry = result.rows[row]
    return (Status(entry.status), entry.solutions_found, entry.nodes, entry.main_nodes,
            bytes(result.solution_grids(row)))


class BudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(exist_ok=True)
        setup = tempfile.TemporaryDirectory(dir=SCRATCH, prefix="budget_test_")
        cls.addClassCleanup(setup.cleanup)
        directory = Path(setup.name)
        compiler = shlex.split(os.environ.get("CC", "gcc"))
        sources = [str(path) for path in cli_sources()]
        includes = cli_include_flags()
        # The repository's own model loader and header generator build the
        # reference, as `make INSTRUMENT=1 WORK_TIMEOUT=1` does.
        # Standard-library modules only: this job does not install NumPy.
        from skyscraper_tools.calibration.generate_work_calibration_header import write_header
        from skyscraper_tools.calibration.work_model import load_model
        model, cls.model_sha = load_model(MODEL)
        write_header(model, cls.model_sha, directory / "work_calibration_coefficients.h")
        cls.cli = directory / "cli"
        cls.work_cli = directory / "work_cli"
        subprocess.run([*compiler, "-O2", "-flto", "-DWORK_INSTRUMENTED", *includes,
                        *sources, "-o", str(cls.cli)], check=True)
        subprocess.run([*compiler, "-O2", "-flto", "-DWORK_INSTRUMENTED", "-DWORK_TIMEOUT",
                        "-ffp-contract=off", "-I", str(directory), *includes,
                        *sources, "-o", str(cls.work_cli)], check=True)
        reported = subprocess.check_output([str(cls.work_cli), "--work-model-sha256"],
                                           text=True).strip()
        assert reported == cls.model_sha

    def solver(self, variant="native_fixed"):
        return Solver(variant, library_dir=LIBRARIES)

    def model_solver(self, variant="work_tunable"):
        solver = self.solver(variant)
        solver.set_work_model(MODEL)
        self.addCleanup(solver.clear_work_model)
        return solver

    def cli_rows(self, binary, puzzles, limit, budget):
        env = native_environment()
        env.update(budget)
        process = subprocess.run([str(binary), "--stdin", "-s", str(limit)],
                                 input="\n".join(stdin_line(*p) for p in puzzles) + "\n",
                                 capture_output=True, text=True, env=env, timeout=60,
                                 check=True)
        outputs = process.stdout.split("--- END_OF_INSTANCE ---\n")[:len(puzzles)]
        rows = []
        for output in outputs:
            totals, grid, counters = read_cli(output)
            rows.append(((cli_status(output, limit, totals[0]), *totals, grid), counters))
        return rows

    def assert_cli_parity(self, solver, binary, budget_name, values, env_name):
        work = bool(solver.work_names)
        for size, puzzles in PUZZLES.items():
            clues = b"".join(c for c, _ in puzzles)
            givens = (b"".join(g if g is not None else bytes(size * size) for _, g in puzzles)
                      if any(g is not None for _, g in puzzles) else None)
            for limit in SOLUTION_LIMITS:
                for value in values:
                    with self.subTest(size=size, s=limit, **{budget_name: value}):
                        expected = self.cli_rows(binary, puzzles, limit, {env_name: str(value)})
                        result = solver.solve_batch(clues, size=size, givens=givens,
                                                    max_solutions=limit, grids=True,
                                                    work=work, **{budget_name: value})
                        self.assertEqual(result.processed, len(puzzles))
                        for row, (wanted, counters) in enumerate(expected):
                            self.assertEqual(summary(result, row), wanted)
                            if work:
                                width = len(solver.work_names)
                                self.assertEqual(list(result.work[row * width:(row + 1) * width]),
                                                 [counters[n] for n in solver.work_names])
        return True

    def test_node_limit_parity_with_cli(self):
        for variant in ("native_fixed", "work_tunable"):
            with self.subTest(variant=variant):
                self.assert_cli_parity(self.solver(variant), self.cli, "main_node_limit",
                                       NODE_LIMITS, "SOLVER_MAIN_NODE_LIMIT")

    def test_work_limit_parity_with_work_timeout_cli(self):
        for variant in WORK_VARIANTS:
            with self.subTest(variant=variant):
                solver = self.model_solver(variant)
                self.assertEqual(solver.work_model_sha256, self.model_sha)
                self.assert_cli_parity(solver, self.work_cli, "work_seconds",
                                       WORK_SECONDS, "SOLVER_WORK_TIMEOUT")

    def test_work_budget_statuses_cover_timeout_and_completion(self):
        solver = self.model_solver()
        clues, givens = PUZZLES[8][0]
        statuses = {Status(solver.solve(clues, givens=givens, work_seconds=x).rows[0].status)
                    for x in WORK_SECONDS}
        self.assertEqual(statuses, {Status.TIMEOUT, Status.LIMIT})

    def test_cpu_budget(self):
        solver = self.solver()
        hard = solver.solve(bytes(36), max_solutions=0, cpu_seconds=1e-4, grids=False)
        self.assertEqual(hard.rows[0].status, Status.TIMEOUT)
        self.assertGreater(hard.rows[0].main_nodes, 0)
        for size, puzzles in PUZZLES.items():
            for clues, givens in puzzles:
                plain = solver.solve(clues, givens=givens, max_solutions=2)
                huge = solver.solve(clues, givens=givens, max_solutions=2, cpu_seconds=1e6,
                                    main_node_limit=2**64 - 1)
                self.assertEqual(summary(huge, 0), summary(plain, 0))

    def test_combined_budgets_first_expiry_wins(self):
        solver = self.model_solver()
        clues, givens = PUZZLES[9][2]
        nodes = solver.solve(clues, givens=givens, main_node_limit=3, work=True)
        both = solver.solve(clues, givens=givens, main_node_limit=3, work_seconds=0.1,
                            cpu_seconds=1e6, work=True)
        self.assertEqual(summary(both, 0), summary(nodes, 0))
        self.assertEqual(list(both.work), list(nodes.work))
        # A work budget of a few nodes, and a node limit well past where it
        # stops, whatever the defaults.
        work = solver.solve(clues, givens=givens, work_seconds=0.00001)
        self.assertEqual(work.rows[0].status, Status.TIMEOUT)
        limit = 10 * work.rows[0].main_nodes
        both = solver.solve(clues, givens=givens, work_seconds=0.00001, main_node_limit=limit)
        self.assertEqual(summary(both, 0), summary(work, 0))

    def test_budgets_do_not_leak_between_rows_or_batches(self):
        solver = self.model_solver()
        puzzles = PUZZLES[9] + PUZZLES[9][:2]
        clues = b"".join(c for c, _ in puzzles)
        givens = b"".join(g if g is not None else bytes(81) for _, g in puzzles)
        node = [3, 0, 0, 10, 0]
        cpu = [0.0, 0.0, 0.0, 0.0, 1e6]
        work = [0.0, 0.00001, 0.0, 0.0, 0.0058]
        batch = solver.solve_batch(clues, size=9, givens=givens, max_solutions=2, grids=True,
                                   work=True, main_node_limit=node, cpu_seconds=cpu,
                                   work_seconds=work)
        width = len(solver.work_names)
        statuses = set()
        for row, (c, g) in enumerate(puzzles):
            alone = solver.solve(c, givens=g, max_solutions=2, work=True,
                                 main_node_limit=node[row], cpu_seconds=cpu[row],
                                 work_seconds=work[row])
            self.assertEqual(summary(batch, row), summary(alone, 0))
            self.assertEqual(list(batch.work[row * width:(row + 1) * width]), list(alone.work))
            statuses.add(Status(alone.rows[0].status))
        self.assertIn(Status.TIMEOUT, statuses)
        self.assertTrue(statuses - {Status.TIMEOUT})
        plain = solver.solve_batch(clues, size=9, givens=givens, max_solutions=2, grids=True)
        for row, (c, g) in enumerate(puzzles):
            self.assertEqual(summary(plain, row),
                             summary(solver.solve(c, givens=g, max_solutions=2), 0))
            self.assertNotEqual(plain.rows[row].status, Status.TIMEOUT)

    def test_budget_inputs_accept_arrays_and_scalars(self):
        from array import array
        solver = self.solver()
        clues = PUZZLES[8][0][0] * 3
        expected = [summary(solver.solve(PUZZLES[8][0][0], main_node_limit=n), 0)
                    for n in (2, 5, 0)]
        for limits in ([2, 5, 0], (2, 5, 0), array("Q", [2, 5, 0]), array("b", [2, 5, 0]),
                       memoryview(array("q", [2, 5, 0]))):
            result = solver.solve_batch(clues, size=8, grids=True, main_node_limit=limits)
            self.assertEqual([summary(result, i) for i in range(3)], expected)
        for seconds in (array("d", [1e6] * 3), array("f", [1e6] * 3), 1e6, 0, [0, 1e6, 0.0]):
            result = solver.solve_batch(clues, size=8, grids=True, cpu_seconds=seconds)
            self.assertEqual([summary(result, i)[1:] for i in range(3)],
                             [summary(solver.solve(PUZZLES[8][0][0]), 0)[1:]] * 3)

    def test_invalid_budgets_reject_the_whole_call(self):
        solver = self.solver()
        model = self.model_solver()
        sentinel = bytes([197]) * (2 * C.sizeof(Row))
        cases = [
            {"main_node_limit": -1}, {"main_node_limit": 2**64}, {"main_node_limit": 1.0},
            {"main_node_limit": True}, {"main_node_limit": [1, -1]},
            {"main_node_limit": [1]}, {"main_node_limit": [1, 2, 3]},
            {"main_node_limit": "1"}, {"main_node_limit": memoryview(bytes(16)).cast("d")},
            {"cpu_seconds": -0.5}, {"cpu_seconds": float("nan")},
            {"cpu_seconds": float("inf")}, {"cpu_seconds": [0.1, float("nan")]},
            {"cpu_seconds": memoryview(bytes(2))}, {"cpu_seconds": False},
            {"cpu_seconds": memoryview(bytes(32)).cast("d", (2, 2))},
            {"work_seconds": -1.0}, {"work_seconds": [0.1, float("-inf")]},
        ]
        for case in cases:
            for target in (solver, model):
                if "work_seconds" in case and target is solver:
                    continue
                with self.subTest(case=case, variant=target is model):
                    out = OutputBuffers(results=bytearray(sentinel))
                    with self.assertRaises((TypeError, ValueError)):
                        target.solve_batch(bytes(16), size=2, out=out, **case)
                    self.assertEqual(bytes(out.results), sentinel)

    def test_work_seconds_requires_model_and_work_variant(self):
        for variant in ("native_fixed", "native_tunable"):
            solver = self.solver(variant)
            with self.assertRaises(ValueError):
                solver.solve(bytes(8), work_seconds=0.1)
            with self.assertRaises(ValueError):
                solver.solve(bytes(8), work_seconds=0)
            with self.assertRaises(ValueError):
                solver.set_work_model(MODEL)
            self.assertEqual(solver._library.dll.sky_clear_work_model(
                solver.make_workspace()._address), -1)
        solver = self.solver("work_tunable")
        solver.clear_work_model()
        with self.assertRaises(ValueError):
            solver.solve(bytes(8), work_seconds=0.1)
        with self.assertRaises(ValueError):
            solver.solve(bytes(8), work_seconds=[0.0])

    def test_c_abi_rejects_invalid_budget_rows_without_writing(self):
        for variant in ("native_fixed", "work_tunable"):
            solver = self.solver(variant)
            if solver.work_names:
                solver.clear_work_model()
            dll = solver._library.dll
            ws = solver.make_workspace(1)
            results = _aligned_buffer(2 * C.sizeof(Row), C.alignment(Row))
            clues = memoryview(bytearray(16))
            processed = C.c_size_t(42)
            for bad in (Budget(0, float("nan"), 0), Budget(0, -1.0, 0), Budget(0, 0, 0.5),
                        Budget(0, 0, float("inf"))):
                with self.subTest(variant=variant, budget=(bad.cpu_seconds, bad.work_seconds)):
                    table = (Budget * 2)(Budget(3, 0, 0), bad)
                    batch = _Batch(2, 2, 0, 1, _pointer(ws._workspace), _pointer(ws._scratch),
                                   _pointer(clues), _Buffer(), _pointer(results), _Buffer(),
                                   _Buffer(), _Buffer(), _pointer(memoryview(table).cast("B")))
                    self.assertEqual(dll.sky_solve_batch(C.byref(batch), C.byref(processed)), -1)
                    self.assertEqual(processed.value, 42)
                    self.assertEqual(bytes(results), bytes(len(results)))
            short = (Budget * 1)()
            batch = _Batch(2, 2, 0, 1, _pointer(ws._workspace), _pointer(ws._scratch),
                           _pointer(clues), _Buffer(), _pointer(results), _Buffer(),
                           _Buffer(), _Buffer(), _pointer(memoryview(short).cast("B")))
            self.assertEqual(dll.sky_solve_batch(C.byref(batch), C.byref(processed)), -1)

    def test_work_model_loading(self):
        solver = self.solver("work_tunable")
        self.addCleanup(solver.clear_work_model)
        clues, givens = PUZZLES[9][1]
        self.assertEqual(solver.set_work_model(MODEL), self.model_sha)
        from_path = solver.solve(clues, givens=givens, work_seconds=0.005)
        data = json.loads(MODEL.read_text())
        digest = solver.set_work_model(data)
        self.assertNotEqual(digest, self.model_sha)
        self.assertEqual(solver.work_model_sha256, digest)
        self.assertEqual(summary(solver.solve(clues, givens=givens, work_seconds=0.005), 0),
                         summary(from_path, 0))
        bad_models = []
        for change in ({"format": "other"}, {"counter_schema": "v0"},
                       {"usable_for_tuning": False}, {"intercept_seconds": -1.0},
                       {"intercept_seconds": True}):
            bad_models.append({**data, **change})
        coefficients = dict(data["seconds_per_count"])
        coefficients.pop(next(iter(coefficients)))
        bad_models.append({**data, "seconds_per_count": coefficients})
        coefficients = {**data["seconds_per_count"], "setup_cell": float("nan")}
        bad_models.append({**data, "seconds_per_count": coefficients})
        coefficients = {**data["seconds_per_count"], "setup_cell": "1"}
        bad_models.append({**data, "seconds_per_count": coefficients})
        for bad in bad_models:
            with self.assertRaises(ValueError):
                solver.set_work_model(bad)
            self.assertEqual(solver.work_model_sha256, digest)
        with self.assertRaises(TypeError):
            solver.set_work_model(42)
        dll = solver._library.dll
        workspace = solver._workspace._address
        vector = (C.c_double * 44)(*([1e-9] * 44))
        self.assertEqual(dll.sky_set_work_model(workspace, vector, 43, 0.0), -1)
        self.assertEqual(dll.sky_set_work_model(workspace, vector, 44, float("nan")), -1)
        vector[3] = -1.0
        self.assertEqual(dll.sky_set_work_model(workspace, vector, 44, 0.0), -1)
        self.assertEqual(dll.sky_set_work_model(None, vector, 44, 0.0), -1)
        # A rejected call keeps the previous model.
        self.assertEqual(summary(solver.solve(clues, givens=givens, work_seconds=0.005), 0),
                         summary(from_path, 0))
        # Models are per Solver, like parameters, also on a shared workspace.
        for other in (self.solver("work_tunable"), self.solver("work_timing_tunable")):
            self.assertIsNone(other.work_model_sha256)
            with self.assertRaises(ValueError):
                other.solve(clues, givens=givens, work_seconds=0.005)
        same = self.solver("work_tunable")
        shared = solver.make_workspace()
        self.assertEqual(summary(solver.solve(clues, givens=givens, work_seconds=0.005,
                                              workspace=shared), 0), summary(from_path, 0))
        same.solve(clues, givens=givens, workspace=shared)
        with self.assertRaises(ValueError):
            same.solve(clues, givens=givens, work_seconds=0.005, workspace=shared)
        self.assertEqual(summary(solver.solve(clues, givens=givens, work_seconds=0.005,
                                              workspace=shared), 0), summary(from_path, 0))

    def test_build_info(self):
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True).stdout.strip()
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                solver = self.solver(variant)
                info = solver.build_info()
                self.assertEqual(info["variant"], variant)
                self.assertEqual(info["abi"], 4)
                self.assertEqual(info["abi"], solver._library.dll.sky_abi_version())
                self.assertTrue(info["compiler"])
                self.assertNotEqual(info["compiler"], "unknown")
                if commit:
                    self.assertRegex(info["commit"], rf"^{commit}(-dirty-[0-9a-f]{{12}})?$")
                self.assertEqual(info["native"].split(";")[0], f"variant={variant}")
                self.assertEqual(info["work"], variant in WORK_VARIANTS)
                self.assertEqual(info["parameters"], solver.get_parameters())
                self.assertIsNone(info["work_model_sha256"])
        solver = self.model_solver()
        self.addCleanup(solver.reset_parameters)
        solver.set_parameters({"CP_PERIOD_COEF_SCALE_P00": 12000.0})
        info = solver.build_info()
        self.assertEqual(info["work_model_sha256"], self.model_sha)
        self.assertEqual(info["parameters"]["CP_PERIOD_COEF_SCALE_P00"], 12000.0)


class EnvironmentIsolationTests(unittest.TestCase):
    def test_interface_python_reads_no_environment(self):
        names = {"environ", "environb", "getenv", "getenvb", "putenv", "unsetenv"}
        sources = sorted(HERE.glob("*.py"))
        self.assertIn(HERE / "build.py", sources)
        for path in sources:
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertIsNone(re.search(r"os\.environ|os\.getenv|environ\[", text))
                for node in ast.walk(ast.parse(text)):
                    if isinstance(node, ast.Attribute):
                        self.assertNotIn(node.attr, names)
                    elif isinstance(node, ast.Name):
                        self.assertNotIn(node.id, names)
                    elif isinstance(node, ast.ImportFrom):
                        self.assertFalse(names & {alias.name for alias in node.names})

    def test_build_has_explicit_compiler_options(self):
        from skyscraper_native import build
        import inspect
        parameters = inspect.signature(build.build).parameters
        self.assertEqual(parameters["cc"].default, "gcc")
        self.assertEqual(tuple(parameters["cflags"].default), ())
        help_text = subprocess.run([sys.executable, "-m", "skyscraper_native.build", "--help"],
                                   capture_output=True, text=True, check=True).stdout
        self.assertIn("--cc", help_text)
        self.assertIn("--cflags", help_text)


if __name__ == "__main__":
    unittest.main()
