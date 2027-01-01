"""The branching choice against its scalar definition, for each kind of vectors."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import link_harness

ROOT = Path(__file__).resolve().parents[2]


def has_avx2():
    try:
        return ' avx2 ' in Path('/proc/cpuinfo').read_text()
    except OSError:
        return False


class NodeSelectionTests(unittest.TestCase):
    def check_harness(self, *flags):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as temporary:
            binary = Path(temporary) / 'node_selection_test'
            harness = ROOT / 'tests/c/node_selection_harness.c'
            compiled = link_harness(harness, binary, flags=flags,
                                    link_flags=('-lm',))
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True,
                                    text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('gcc'), 'Requires the solver compiler')
    def test_choice_matches_definition(self):
        self.check_harness()

    @unittest.skipUnless(shutil.which('gcc'), 'Requires the solver compiler')
    def test_choice_without_sse2(self):
        """byte_vectors_any.h, which x86-64 builds do not use."""
        self.check_harness('-U__SSE2__')

    @unittest.skipUnless(shutil.which('gcc') and has_avx2(), 'Requires AVX2')
    def test_choice_with_avx2(self):
        self.check_harness('-march=x86-64-v3')


if __name__ == '__main__':
    unittest.main()
