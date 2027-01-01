"""Clue checks of a line against a reference and a permutation oracle."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import VECTOR_FLAGS, link_harness

ROOT = Path(__file__).resolve().parents[2]


class LineCheckTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc'), 'Requires the solver compiler')
    def test_checks_match_brute_force(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as temporary:
            binary = Path(temporary) / 'line_check_test'
            harness = ROOT / 'tests/c/line_check_harness.c'
            for vectors, flags in VECTOR_FLAGS.items():
                with self.subTest(vectors):
                    compiled = link_harness(harness, binary, flags=flags)
                    self.assertEqual(compiled.returncode, 0, compiled.stderr)
                    result = subprocess.run([str(binary)], capture_output=True,
                                            text=True, timeout=120)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
