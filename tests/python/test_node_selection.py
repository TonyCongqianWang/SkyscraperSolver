"""The branching choice against its scalar definition, for each kind of vectors."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import VECTOR_FLAGS, link_harness

ROOT = Path(__file__).resolve().parents[2]


class NodeSelectionTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc'), 'Requires the solver compiler')
    def test_choice_matches_definition(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as temporary:
            binary = Path(temporary) / 'node_selection_test'
            harness = ROOT / 'tests/c/node_selection_harness.c'
            for vectors, flags in VECTOR_FLAGS.items():
                with self.subTest(vectors):
                    compiled = link_harness(harness, binary, flags=flags,
                                            link_flags=('-lm',))
                    self.assertEqual(compiled.returncode, 0, compiled.stderr)
                    result = subprocess.run([str(binary)], capture_output=True,
                                            text=True, timeout=60)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
