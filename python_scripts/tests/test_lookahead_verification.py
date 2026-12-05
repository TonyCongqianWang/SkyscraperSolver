"""Check optional verification scheduling through real probe transitions."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native_build import link_harness

ROOT = Path(__file__).resolve().parents[2]


class LookaheadVerificationTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc"), "Requires the solver compiler")
    def test_optional_checks_run_only_at_first_order_boundaries(self):
        (ROOT / "scratch").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "scratch") as temporary:
            binary = Path(temporary) / "lookahead_verification_test"
            harness = ROOT / "python_scripts/tests/c/lookahead_verification_harness.c"
            compiled = link_harness(harness, binary, link_flags=[
                "-Wl,--wrap=process_constraint",
                "-Wl,--wrap=check_active_constr"])
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True,
                                    text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
