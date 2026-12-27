"""Backend discovery through the skyscraper.backends entry points.

Fake distributions (a .dist-info directory and a module on sys.path) stand in
for third-party packages: the frontend finds them without any change.
"""
import contextlib
from importlib import invalidate_caches, metadata
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

import skyscraper
from skyscraper import (BackendError, BackendNotFoundError, BackendUnavailableError,
                        DuplicateBackendError, Puzzle, SolveOptions, SolveResult, Status)

ROOT = Path(__file__).resolve().parents[2]
REGISTERED = {
    "native": "skyscraper_native.backend:NativeBackend",
    "z3": "skyscraper_reference.backends:Z3Backend",
    "cpsat": "skyscraper_reference.backends:CpSatBackend",
}
FAKE_MODULE = """
from skyscraper_api import BackendUnavailableError, SolveOptions, SolveResult, Status

class Good:
    name = "fake-good"
    def __init__(self, count=1):
        self.count = count
    def solve(self, puzzle, options=SolveOptions()):
        domains = [(1, 2)] * len(puzzle.givens) if options.keeps_domains else None
        return SolveResult(Status.COMPLETE, self.count, (), self.name, domains=domains)

class NoSolution(Good):
    def __init__(self):
        super().__init__(0)

class Batch(Good):
    calls = 0
    def solve_many(self, puzzles, options=SolveOptions()):
        Batch.calls += 1
        return [SolveResult(Status.LIMIT, options.max_solutions) for _ in puzzles]

class Failed(Good):
    def solve(self, puzzle, options=SolveOptions()):
        return SolveResult(Status.ERROR, 0, (), self.name, {"reason": "it broke"})

class NoMemory(Good):
    def solve(self, puzzle, options=SolveOptions()):
        raise MemoryError

class Short(Good):
    def solve_many(self, puzzles, options=SolveOptions()):
        return []

class Unavailable:
    def __init__(self):
        raise BackendUnavailableError("needs the frobnicator")

def not_a_backend():
    return object()
"""
FIRST = """
fake-good = fake_backends_mod:Good
fake-batch = fake_backends_mod:Batch
fake-none = fake_backends_mod:NoSolution
fake-short = fake_backends_mod:Short
fake-failed = fake_backends_mod:Failed
fake-memory = fake_backends_mod:NoMemory
fake-missing = fake_missing_mod:Backend
fake-unavailable = fake_backends_mod:Unavailable
fake-object = fake_backends_mod:not_a_backend
fake-dup = fake_backends_mod:Good
fake-same = fake_backends_mod:Good
"""
SECOND = """
fake-dup = fake_backends_mod:Batch
fake-same = fake_backends_mod:Good
"""


def _distribution(directory, name, entries):
    info = directory / f"{name}-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n")
    (info / "entry_points.txt").write_text("[skyscraper.backends]" + entries)


def _fake_tree(test_class):
    """Write the fake modules and distributions; removed after the class."""
    temporary = tempfile.TemporaryDirectory()
    test_class.addClassCleanup(temporary.cleanup)
    path = Path(temporary.name)
    (path / "fake_backends_mod.py").write_text(textwrap.dedent(FAKE_MODULE))
    (path / "fake_missing_mod.py").write_text("import fake_dependency_not_installed\n")
    _distribution(path, "fake_one", FIRST)
    _distribution(path, "fake_two", SECOND)
    return path


class FakeDistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = _fake_tree(cls)
        sys.path.insert(0, str(cls.path))
        invalidate_caches()
        cls.addClassCleanup(cls._remove)

    @classmethod
    def _remove(cls):
        sys.path.remove(str(cls.path))
        for module in ("fake_backends_mod", "fake_missing_mod"):
            sys.modules.pop(module, None)
        invalidate_caches()

    def test_names_are_listed_without_importing(self):
        sys.modules.pop("fake_backends_mod", None)
        names = skyscraper.backend_names()
        self.assertTrue({"fake-good", "fake-missing", "fake-dup"} <= set(names))
        self.assertEqual(list(names), sorted(names))
        skyscraper.describe_backends(check=False)
        self.assertNotIn("fake_backends_mod", sys.modules)
        backend = skyscraper.get_backend("fake-good", count=3)
        self.assertIn("fake_backends_mod", sys.modules)
        self.assertEqual(skyscraper.solve('"0 0 0 0"', backend=backend).solution_count, 3)

    def test_registered_but_unusable(self):
        with self.assertRaisesRegex(BackendUnavailableError, "fake_dependency_not_installed"):
            skyscraper.load_backend("fake-missing")
        with self.assertRaisesRegex(BackendUnavailableError, "frobnicator"):
            skyscraper.load_backend("fake-unavailable")
        with self.assertRaisesRegex(BackendError, "did not create a Backend"):
            skyscraper.load_backend("fake-object")
        infos = {info.name: info for info in skyscraper.describe_backends()}
        self.assertTrue(infos["fake-good"].usable)
        self.assertEqual(infos["fake-good"].distributions, ("fake_one",))
        for name in ("fake-missing", "fake-unavailable", "fake-object", "fake-dup"):
            self.assertFalse(infos[name].usable, name)
            self.assertTrue(infos[name].reason, name)
        self.assertIsNone(skyscraper.describe_backends(check=False)[0].usable)

    def test_duplicates(self):
        with self.assertRaisesRegex(DuplicateBackendError, "fake_one.*fake_two|fake_two.*fake_one"):
            skyscraper.load_backend("fake-dup")
        # Identical targets from two distributions are one backend.
        self.assertEqual(skyscraper.load_backend("fake-same").name, "fake-good")
        info = {i.name: i for i in skyscraper.describe_backends(check=False)}["fake-same"]
        self.assertEqual(info.distributions, ("fake_one", "fake_two"))

    def test_unknown_name(self):
        with self.assertRaises(BackendNotFoundError) as caught:
            skyscraper.solve('"0 0 0 0"', backend="no-such-backend")
        self.assertIsInstance(caught.exception, LookupError)

    def test_batch_capability_and_result_checks(self):
        puzzles = [Puzzle((0,) * 4), '"0 0 0 0 0 0 0 0"']
        before = sys.modules["fake_backends_mod"].Batch.calls if "fake_backends_mod" in sys.modules else 0
        results = skyscraper.solve_many(puzzles, backend="fake-batch", max_solutions=5)
        self.assertEqual([r.status for r in results], [Status.LIMIT] * 2)
        self.assertEqual(sys.modules["fake_backends_mod"].Batch.calls, before + 1)
        self.assertEqual(len(skyscraper.solve_many(puzzles, backend="fake-good")), 2)
        with self.assertRaisesRegex(BackendError, "number of results"):
            skyscraper.solve_many(puzzles, backend="fake-short")
        with self.assertRaisesRegex(TypeError, "list of puzzles"):
            skyscraper.solve_many('"0 0 0 0"', backend="fake-good")


class InjectionTests(unittest.TestCase):
    def test_instances_are_used_directly(self):
        class Echo:
            name = "echo"

            def solve(self, puzzle, options=SolveOptions()):
                return SolveResult(Status.COMPLETE, puzzle.size)

        echo = Echo()
        self.assertIs(skyscraper.get_backend(echo), echo)
        self.assertEqual(skyscraper.solve('"0 0 0 0 0 0 0 0"', backend=echo).solution_count, 2)
        with self.assertRaises(TypeError):
            skyscraper.get_backend(echo, variant="x")
        with self.assertRaises(TypeError):
            skyscraper.get_backend(object())
        with self.assertRaises(TypeError):
            skyscraper.solve(b"0 0 0 0", backend=echo)

    def test_result_type_is_checked(self):
        class Wrong:
            name = "wrong"

            def solve(self, puzzle, options=SolveOptions()):
                return {"count": 1}

        with self.assertRaises(BackendError):
            skyscraper.solve('"0 0 0 0"', backend=Wrong())


def _run(args, extra_path=None, input=None):
    paths = [str(ROOT / "src" / "python"), *([str(extra_path)] if extra_path else []),
             *filter(None, [os.environ.get("PYTHONPATH")])]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(paths))
    return subprocess.run([sys.executable, *args], capture_output=True, text=True,
                          env=env, cwd=ROOT, timeout=60, input=input)


class RepositoryRegistrationTests(unittest.TestCase):
    def test_pyproject_registers_the_backends(self):
        try:
            import tomllib
        except ImportError:
            self.skipTest("tomllib needs Python 3.11")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        self.assertEqual(project["entry-points"]["skyscraper.backends"], REGISTERED)
        self.assertEqual(project["dependencies"], [])

    def test_installed_distribution_registers_the_backends(self):
        try:
            distribution = metadata.distribution("skyscraper-solver")
        except metadata.PackageNotFoundError:
            self.skipTest("the repository is not installed (pip install -e .)")
        entries = {e.name: e.value for e in distribution.entry_points
                   if e.group == "skyscraper.backends"}
        self.assertEqual(entries, REGISTERED)

    def test_frontend_imports_no_backend(self):
        result = _run(["-c", textwrap.dedent("""
            import sys, skyscraper
            skyscraper.backend_names()
            skyscraper.describe_backends(check=False)
            loaded = {"skyscraper_native", "skyscraper_reference", "skyscraper_tools",
                      "z3", "ortools", "numpy"} & {m.split(".")[0] for m in sys.modules}
            assert not loaded, loaded
        """)])
        self.assertEqual(result.returncode, 0, result.stderr)


class CommandLineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = _fake_tree(cls)

    def test_list(self):
        result = _run(["-m", "skyscraper", "--list"], self.path)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = {line.split("\t")[0]: line.split("\t") for line in result.stdout.splitlines()}
        self.assertEqual(lines["fake-good"][1], "usable")
        self.assertEqual(lines["fake-missing"][1], "unusable")
        self.assertIn("fake_dependency_not_installed", lines["fake-missing"][3])

    def test_stdin(self):
        command = ["-m", "skyscraper", "-b", "fake-good", "--stdin"]
        result = _run(command, self.path, input='"0 0 0 0"\n\n"0 0 0 0" "1"\n')
        self.assertEqual((result.returncode, result.stdout), (0, "complete 1\n" * 2), result.stderr)
        result = _run(command, self.path, input='"0 0 0 0"\n\n0 0 0 0\n')
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("Error: line 3: Expected the clues and optional givens, each in quotes",
                      result.stderr)

    def test_solve(self):
        result = _run(["-m", "skyscraper", "-b", "fake-good", "0 0 0 0"], self.path)
        self.assertEqual((result.returncode, result.stdout), (0, "complete 1\n"), result.stderr)
        result = _run(["-m", "skyscraper", "-b", "fake-good", "-s", "0", "0 0 0 0 0 0 0 0"], self.path)
        self.assertEqual((result.returncode, result.stdout),
                         (0, "complete 1\ndomains 1,2 1,2 1,2 1,2\n"), result.stderr)
        result = _run(["-m", "skyscraper", "-b", "fake-none", "-s", "0", "0 0 0 0"], self.path)
        self.assertEqual((result.returncode, result.stdout), (0, "complete 0\n"), result.stderr)
        result = _run(["-m", "skyscraper", "-b", "fake-missing", "0 0 0 0"], self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not usable", result.stderr)
        result = _run(["-m", "skyscraper", "-b", "fake-good", "0 0 0"], self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("multiple of 4", result.stderr)

    def test_failures(self):
        result = _run(["-m", "skyscraper", "-b", "fake-failed", "0 0 0 0"], self.path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("error", result.stdout)
        result = _run(["-m", "skyscraper", "-b", "fake-memory", "0 0 0 0"], self.path)
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertRegex(result.stderr, "^Error: .*memory")
        self.assertNotIn("Traceback", result.stderr)

    @unittest.skipUnless(Path("/dev/full").exists(), "Requires /dev/full")
    def test_output_that_cannot_be_written(self):
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / "src/python"), str(self.path)]))
        env.pop("PYTHONUNBUFFERED", None)  # it hides errors at the exit
        command = [sys.executable, "-m", "skyscraper", "-b", "fake-good", "0 0 0 0"]
        read, write = os.pipe()
        os.close(read)  # as after | head
        for output, message in ((os.open("/dev/full", os.O_WRONLY), "No space left"), (write, "")):
            with self.subTest(message=message):
                result = subprocess.run(command, stdout=output, stderr=subprocess.PIPE, text=True,
                                        env=env, cwd=ROOT, timeout=60)
                os.close(output)
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stderr.count("\n"), 1 if message else 0, result.stderr)

    @unittest.skipIf(sys.platform == "win32", "Requires a POSIX shell")
    def test_closed_output(self):
        result = subprocess.run(["sh", "-c", 'exec "$@" >&-', "sh", sys.executable, "-m", "skyscraper",
                                 "-b", "fake-good", "0 0 0 0"], stderr=subprocess.PIPE, text=True,
                                env=dict(os.environ, PYTHONPATH=os.pathsep.join(
                                    [str(ROOT / "src/python"), str(self.path)])), timeout=60)
        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_ctrl_c_is_one_line(self):
        from skyscraper import __main__ as cli
        with mock.patch.object(cli, "solve_many", side_effect=KeyboardInterrupt), \
                mock.patch.object(cli, "get_backend"), \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(cli.main(["-b", "fake-good", "0 0 0 0"], io.StringIO()), 130)
        self.assertEqual(stderr.getvalue(), "Interrupted: the search is not complete.\n")


if __name__ == "__main__":
    unittest.main()
