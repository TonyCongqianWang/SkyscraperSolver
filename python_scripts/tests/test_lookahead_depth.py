"""Check per-method probe depths, the line schedule and its gates."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import link_harness

ROOT = Path(__file__).resolve().parents[2]


class LookaheadDepthTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "Requires the solver compiler")
    def test_depth_matrices_and_probe_sides(self):
        (ROOT / "scratch").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "scratch") as temporary:
            harness = ROOT / "python_scripts/tests/c/lookahead_depth_harness.c"
            for name in ("production", "ci", "marking"):
                with self.subTest(config=name):
                    config = (ROOT / "src/lookahead_depth.c" if name == "production"
                              else ROOT / f"python_scripts/tests/config/lookahead_depth_{name}.c")
                    binary = Path(temporary) / f"depth_test_{name}"
                    defines = ([] if name == "production"
                               else [f"-D{name.upper()}_LOOKAHEAD_DEPTH"])
                    compiled = link_harness(
                        harness, binary, harness_flags=defines,
                        exclude=("main.c", "lookahead_depth.c"),
                        extra_sources=[config],
                        link_flags=["-Wl,--wrap=probe_assumption",
                                    "-Wl,--wrap=probe_exclusion",
                                    "-Wl,--wrap=run_pruning_routine"])
                    self.assertEqual(compiled.returncode, 0, compiled.stderr)
                    result = subprocess.run([str(binary)], capture_output=True,
                                            text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
