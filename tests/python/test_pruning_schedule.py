"""Check the line and value schedules, the step order and the gates."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import MUTABLE, link_harness

ROOT = Path(__file__).resolve().parents[2]


class PruningScheduleTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "Requires the solver compiler")
    def test_schedules_and_step_order(self):
        (ROOT / "scratch").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "scratch") as temporary:
            binary = Path(temporary) / "pruning_schedule_test"
            compiled = link_harness(
                ROOT / "tests/c/pruning_schedule_harness.c", binary, flags=MUTABLE,
                link_flags=["-Wl,--wrap=run_pruning_routine"])
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True,
                                    text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
