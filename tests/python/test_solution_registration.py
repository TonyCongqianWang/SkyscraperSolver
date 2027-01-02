"""Check that solutions are stored correctly and once, up to the limit."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import VECTOR_FLAGS, link_harness

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which("gcc"), "Requires the solver compiler")
class SolutionRegistrationTests(unittest.TestCase):
    def run_harness(self, name, flags=()):
        (ROOT / "scratch").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "scratch") as temporary:
            binary = Path(temporary) / name
            compiled = link_harness(ROOT / f"tests/c/{name}.c", binary, flags=flags)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True,
                                    text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_registration_accounting_and_rollback(self):
        self.run_harness("solution_registration_harness")

    def test_stored_grids(self):
        for vectors, flags in VECTOR_FLAGS.items():
            with self.subTest(vectors):
                self.run_harness("solution_grid_harness", flags)


if __name__ == "__main__":
    unittest.main()
