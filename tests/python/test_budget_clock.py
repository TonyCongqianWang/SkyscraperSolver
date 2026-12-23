"""The CPU budget on scripted wall and CPU clocks."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import link_harness

ROOT = Path(__file__).resolve().parents[2]


class BudgetClockTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc'), 'Requires the solver compiler')
    def test_budget_on_scripted_clocks(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as temporary:
            binary = Path(temporary) / 'budget_clock_test'
            harness = ROOT / 'tests/c/budget_clock_harness.c'
            compiled = link_harness(harness, binary, link_flags=[
                "-Wl,--wrap=search_timeout_cpu_now",
                "-Wl,--wrap=search_timeout_wall_now"])
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True,
                                    text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
