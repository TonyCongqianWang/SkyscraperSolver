"""Exercise real C line-order frames and cache lifecycle without a tuning run."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import link_harness

ROOT = Path(__file__).resolve().parents[2]


class CacheScheduleTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc'), 'Requires the solver compiler')
    def test_independent_periods_dirty_scores_and_parent_isolation(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as temporary:
            binary = Path(temporary) / 'cache_schedule_test'
            harness = ROOT / 'python_scripts/tests/c/cache_schedule_harness.c'
            compiled = link_harness(harness, binary)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
