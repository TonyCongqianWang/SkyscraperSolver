"""The functions with a scalar and a vector version, and where vectors may be."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from native_build import VECTOR_FLAGS, link_harness

ROOT = Path(__file__).resolve().parents[2]
VECTOR_CODE = re.compile(
    r"_mm\d*_|__m\d+|vector_size|__builtin_shuffle|\w+intrin\.h|arm_neon"
    r"|\bt_(bytes|shorts|ints|longs|words|part)\b|\"(?!vector/vectors\.h\")vector/")


class VectorTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "Requires the solver compiler")
    def test_all_versions_match_the_definition(self):
        (ROOT / "scratch").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "scratch") as temporary:
            binary = Path(temporary) / "vectors_test"
            for vectors, flags in VECTOR_FLAGS.items():
                with self.subTest(vectors):
                    compiled = link_harness(ROOT / "tests/c/vectors_harness.c",
                                            binary, flags=flags)
                    self.assertEqual(compiled.returncode, 0, compiled.stderr)
                    result = subprocess.run([str(binary)], capture_output=True,
                                            text=True, timeout=60)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_vectors_stay_in_their_directory(self):
        directory = ROOT / "src/c/core/vector"
        for path in sorted((ROOT / "src/c").rglob("*.[ch]")):
            # The scalar versions must build without vectors as well.
            if path.parent == directory and not path.name.startswith("scalar_"):
                continue
            with self.subTest(path.name):
                self.assertIsNone(VECTOR_CODE.search(path.read_text()))


if __name__ == "__main__":
    unittest.main()
