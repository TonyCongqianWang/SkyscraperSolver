"""Low-level consumers must not need NumPy.

The C build (`make INSTRUMENT=1 WORK_TIMEOUT=1` runs
generate_work_calibration_header.py), the python-interface CI job and the
native pytest group run without NumPy, so the modules they import must stay
standard-library only.
"""
from pathlib import Path
import subprocess
import sys
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[2]

BLOCK_NUMPY = textwrap.dedent("""
    import sys
    class _Blocker:
        def find_spec(self, name, path=None, target=None):
            if name == "numpy" or name.startswith("numpy."):
                raise ImportError("numpy is blocked in this check")
    sys.meta_path.insert(0, _Blocker())
    sys.path.insert(0, {tests!r})
    sys.path.insert(0, {packages!r})
""")


def run_without_numpy(code):
    prelude = BLOCK_NUMPY.format(tests=str(ROOT / "tests" / "python"),
                                 packages=str(ROOT / "src" / "python"))
    return subprocess.run([sys.executable, "-c", prelude + textwrap.dedent(code)],
                          capture_output=True, text=True, cwd=ROOT)


class NumpyFreeModuleTests(unittest.TestCase):
    def test_blocker_blocks_numpy(self):
        result = run_without_numpy("import numpy")
        self.assertNotEqual(result.returncode, 0)

    def test_low_level_modules_import_without_numpy(self):
        result = run_without_numpy("""
            from skyscraper_tools.calibration import work_counters, work_model
            from skyscraper_tools.calibration import generate_work_calibration_header
            from skyscraper_tools.benchmarking import cli_overrides
            from skyscraper_native import param_metadata
            # The low-level native binding and its build need no NumPy.
            import skyscraper_native, skyscraper_native.build, skyscraper_native.components
            assert skyscraper_native.Solver
            model, digest = work_model.load_model()
            assert len(work_counters.COUNTER_NAMES) == 48
            assert "getenv" in cli_overrides.runtime_override_source()
            print("ok", digest[:8])
        """)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_interface_and_native_tests_import_without_numpy(self):
        result = run_without_numpy("""
            import test_interface
            import test_budgets
            import test_effective_depth
        """)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_reexports_and_effective_depth_helpers_agree(self):
        from skyscraper_tools.calibration import calibrate_work
        from skyscraper_tools.tuning import spsa_tune
        from skyscraper_tools.tuning import tuning_work_runtime
        from skyscraper_tools.calibration import work_counters
        from skyscraper_tools.calibration import work_model
        import test_effective_depth as native
        self.assertIs(calibrate_work.COUNTER_NAMES, work_counters.COUNTER_NAMES)
        self.assertIs(tuning_work_runtime.load_model, work_model.load_model)
        self.assertEqual(tuning_work_runtime.DEFAULT_MODEL, work_model.DEFAULT_MODEL)
        theta = native.get_default_theta()
        self.assertEqual(theta, spsa_tune.get_default_theta())
        self.assertEqual(native.get_physical_params(theta), spsa_tune.get_physical_params(theta))


if __name__ == "__main__":
    unittest.main()
