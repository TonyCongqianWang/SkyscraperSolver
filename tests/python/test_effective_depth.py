"""Bounded evaluation, routing, migration, and SPSA integration checks."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from native_build import INCLUDES, MUTABLE, source_path
from skyscraper_native.param_metadata import (COMPILED_DEFAULTS, FROZEN_PARAMS, PARAM_CONSTRAINTS, PARAM_MEMBERS,
                                              PARAM_METADATA, from_unit, get_active_param_names,
                                              to_unit)

ROOT = Path(__file__).resolve().parents[2]


# The native group runs without NumPy, so these mirror spsa_tune's theta
# helpers with param_metadata alone (same to_unit/from_unit round trip).
def get_default_theta():
    return [to_unit(row, row[3]) for row in PARAM_METADATA]


def get_physical_params(theta):
    return {row[0]: from_unit(row, value) for row, value in zip(PARAM_METADATA, theta)}


def get_env_for_theta(theta):
    """Legacy CLI override mapping {name: str(value)} of a theta.

    Tuning passes parameters to the interface directly; this only checks the
    physical values against the CLI's parameter override names.
    """
    return {name: str(value) for name, value in get_physical_params(theta).items()}


class EffectiveDepthTests(unittest.TestCase):
    def test_production_evaluation_and_routing(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as directory:
            binary = Path(directory) / 'checks'
            sources = [
                'params_math_getters', 'params_math_getters_lookahead', 'params_size_poly',
                'params_effective_depth', 'params_defaults', 'params_config',
                'params_depth_arrays', 'params_depth_cubic', 'params_depth_bounds',
                'params_depth_schedules', 'entropy', 'entropy_weights', 'math_log', 'bit_ops',
                'pruning_configs', 'lookahead_depth', 'prune_strat_routing',
            ]
            subprocess.run(['gcc', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=undefined', '-fno-sanitize-recover=all',
                            *MUTABLE, *INCLUDES, str(ROOT / 'tests' / 'c' / 'effective_depth_checks.c'),
                            *[str(source_path(f'{s}.c')) for s in sources],
                            '-o', str(binary)], check=True, text=True)
            result = subprocess.run([str(binary)], check=True, capture_output=True, text=True)
            self.assertIn('checks passed', result.stdout)

    def test_joint_tuning_and_export(self):
        struct = (ROOT / 'src' / 'c' / 'parameters' / 'params_struct.h').read_text()
        self.assertEqual(len(PARAM_METADATA), len({p[0] for p in PARAM_METADATA}))
        theta = get_default_theta()
        physical = get_physical_params(theta)
        env = get_env_for_theta(theta)
        model_names = {p[0] for p in PARAM_METADATA if p[0].startswith(
            ('DEPTH_WARP', 'NUM_SET_WARP', 'EFFECTIVE_DEPTH'))}
        self.assertEqual(len(model_names), 24)
        for size, suffix in [(7, 'LE7'), (8, 'S8'), (9, 'S9')]:
            active = get_active_param_names('all', size)
            expected = {n for n in model_names if n.endswith(suffix) or n.startswith('EFFECTIVE_DEPTH')}
            expected -= FROZEN_PARAMS
            self.assertTrue(expected <= active)
            self.assertIn('LA_MIN_ENTROPY_P00', active)
        # Every warp is kept strictly increasing: _0 < _1 < _2, gaps >= 0.02.
        warp_rows = [row for row in PARAM_CONSTRAINTS if 'WARP' in row[0]]
        self.assertEqual({eps for _, _, eps in warp_rows}, {-0.02})
        self.assertEqual({(low, high) for low, high, _ in warp_rows}, {(f'{w}_{a}_{g}', f'{w}_{a + 1}_{g}')
                                      for w in ('DEPTH_WARP', 'NUM_SET_WARP')
                                      for g in ('LE7', 'S8', 'S9') for a in (0, 1)})
        self.assertFalse(any('UNSET_BIAS' in name for name in PARAM_MEMBERS))
        self.assertFalse(any(name.startswith('ROOT_') for name in PARAM_MEMBERS))
        schedule_names = {name for name in physical
                          if name.endswith(('_P00', '_P1_64', '_P25', '_P50', '_P100'))}
        # 9 threshold and period schedules, propagation's line period
        # (CP_LINE_PERIOD_COEF_SCALE) and the lookahead's period schedule
        # (LA_PERIOD_COEF_SCALE).
        self.assertEqual(len(schedule_names), 11 * 5)
        grid_thresholds = {name for name in physical
                           if name.startswith('CHECK_MIN_ENTROPY_')}
        kinds = {row[0]: row[4] for row in PARAM_METADATA}
        for name in model_names | schedule_names | grid_thresholds:
            kind = 'int' if kinds[name] is int else 'double'
            self.assertRegex(struct, rf'\b{kind}\s+{PARAM_MEMBERS[name]};')
            self.assertAlmostEqual(COMPILED_DEFAULTS[name], physical[name])
            self.assertAlmostEqual(float(env[name]), physical[name])
        for name, low, high, default, kind, scale in PARAM_METADATA:
            if name in grid_thresholds:
                self.assertGreater(high, 1000000)  # No permanent reachability cap.
            if name.startswith(('DEPTH_WARP', 'NUM_SET_WARP')):
                self.assertEqual((low, high), (.02, .98))
                # Base step .0054; the loss-curve scales widen it at most 4x.
                self.assertTrue(.0054 - 1e-9 <= .03 * scale * (high - low) <= 4 * .0054 + 1e-9)
            if name.startswith('EFFECTIVE_DEPTH'):
                self.assertLess(low, 0)
                self.assertGreater(high, 1)
                # Base step .012; the loss-curve scales widen it at most 2x.
                self.assertTrue(.012 - 1e-9 <= .03 * scale * (high - low) <= 2 * .012 + 1e-9)


if __name__ == '__main__':
    unittest.main()
