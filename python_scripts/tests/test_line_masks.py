"""Differential tests of line-digit position mask propagation (#79)."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class LineMaskTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc'), 'Requires the solver compiler')
    def test_propagation_matches_scalar_reference(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as temporary:
            binary = Path(temporary) / 'line_masks_test'
            sources = sorted(str(path) for path in (ROOT / 'src').glob('*.c')
                             if path.name != 'main.c')
            harness = ROOT / 'python_scripts/tests/c/line_masks_harness.c'
            for extra in ([], ['-funsigned-char']):
                with self.subTest(flags=extra):
                    command = ['gcc', '-Wall', '-Wextra', '-Werror', '-O2',
                               '-flto', *extra, '-I', str(ROOT / 'src'),
                               str(harness), *sources, '-o', str(binary)]
                    compiled = subprocess.run(command, capture_output=True,
                                              text=True)
                    self.assertEqual(compiled.returncode, 0, compiled.stderr)
                    result = subprocess.run([str(binary)], capture_output=True,
                                            text=True, timeout=120)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
