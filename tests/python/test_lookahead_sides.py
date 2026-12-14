"""Verify real positive/negative lookahead traversals over frozen value sets."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import link_harness

ROOT = Path(__file__).resolve().parents[2]


class LookaheadSideTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc'), 'Requires the solver compiler')
    def test_sides_and_value_sets(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as temporary:
            binary = Path(temporary) / 'lookahead_sides_test'
            harness = ROOT / 'tests/c/lookahead_sides_harness.c'
            compiled = link_harness(harness, binary,
                                    link_flags=['-Wl,--wrap=probe_assumption',
                                                '-Wl,--wrap=probe_exclusion'])
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
