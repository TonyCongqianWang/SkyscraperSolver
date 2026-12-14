"""Winner files and reports contain only the parameters actually tuned."""
import argparse
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
import skyscraper_tools.tuning.spsa_tune as tuning


class ReportingTests(unittest.TestCase):
    def setUp(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / 'scratch')
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def test_sparse_winners_for_each_mode_and_size(self):
        theta = tuning.project_constraints(tuning.get_default_theta())
        physical = tuning.get_physical_params(theta)
        for size in (7, 8, 9):
            for mode in ('math', 'strategy', 'all'):
                with self.subTest(size=size, mode=mode):
                    active = tuning.get_active_param_names(mode, size)
                    path = self.folder / 'winner.txt'
                    with patch.object(tuning, 'RUN_METADATA', None):
                        tuning.save_winners(path, theta, 'Intermediate', size, active)
                    values = {line.split()[1]: line.split()[2]
                              for line in path.read_text().splitlines() if line.startswith('#define')}
                    self.assertEqual(set(values), active)
                    for name in active:
                        self.assertEqual(values[name], str(physical[name]))

    def test_optimizer_skips_fixed_range_parameters_and_reports_final_swa_change(self):
        # FIXED_RANGE has min == max, so it is not tunable even when requested.
        # (FROZEN_PARAMS never reach run_spsa: see test_swa_tail_keeps_...)
        parameters = [('ACTIVE_FLOAT', 0, 10, 5, float, 1),
                      ('ACTIVE_INT', 0, 10, 5, int, 1),
                      ('FIXED_RANGE', 3, 3, 3, float, 1),
                      ('INACTIVE', 0, 10, 5, float, 1)]
        args = argparse.Namespace(size=8, tune_mode='math', seed=42, log=None,
                                  batch_size=2, iterations=3, alpha=0, gamma=0,
                                  perturb=.03, lr=.01, beta=.9, grad_clip=2.5,
                                  mom_clip=1.5, max_solutions=2)
        metadata = dict(tune_mode='math')
        output = io.StringIO()
        path = self.folder / 'winner.txt'
        evaluations = []
        def loss(theta):
            evaluations.append(theta)
            return theta[0], theta[0], {'rows': 2, 'timeouts': 0, 'limits': 0}
        with patch.object(tuning, 'PARAM_METADATA', parameters), \
             patch.object(tuning, 'project_constraints',
                          side_effect=lambda theta, movable=None: list(theta)), \
             patch.object(tuning, 'get_active_param_names',
                          return_value={'ACTIVE_FLOAT', 'ACTIVE_INT', 'FIXED_RANGE'}), \
             patch.object(tuning, 'resolve_winners_filename', return_value=str(path)), \
             patch.object(tuning, 'build_run_metadata', return_value=metadata) as build, \
             patch.object(tuning, 'RUN_METADATA', None), \
             patch.object(tuning, 'build_loss_evaluator', return_value=loss), \
             patch.object(tuning, 'sample_training_panel', return_value={}), redirect_stdout(output):
            final = tuning.run_spsa(args, None, None, 1).theta
            physical = tuning.get_physical_params(final)
        self.assertEqual(len(evaluations), 2 * args.iterations)
        self.assertEqual(build.call_args.args[3], {'ACTIVE_FLOAT', 'ACTIVE_INT'})
        definitions = {line.split()[1] for line in path.read_text().splitlines() if line.startswith('#define')}
        self.assertEqual(definitions, {'ACTIVE_FLOAT', 'ACTIVE_INT'})
        text = output.getvalue()
        self.assertNotIn('FIXED_RANGE', text)
        self.assertNotIn('INACTIVE', text)
        self.assertIn('Start', text)
        self.assertIn('End', text)
        self.assertIn('Abs. Change', text)
        # The first table reports the actual physical SWA endpoint, including integer rounding.
        rows = [line.split('|') for line in text.splitlines() if line.startswith('ACTIVE_FLOAT')]
        self.assertAlmostEqual(float(rows[0][1]), 5)
        self.assertAlmostEqual(float(rows[0][2]), physical['ACTIVE_FLOAT'], places=8)
        self.assertAlmostEqual(float(rows[0][3]), abs(physical['ACTIVE_FLOAT'] - 5), places=8)
        self.assertAlmostEqual(float(rows[1][-1]), abs(physical['ACTIVE_FLOAT'] - 5), places=8)
        self.assertIn('N/A', rows[1][1])  # One direction still cannot estimate sensitivity.

    def test_swa_tail_keeps_inactive_and_frozen_parameters_out_of_the_candidate(self):
        """After a run with an SWA tail, only active parameters are sent, and
        every other coordinate is bit-identical to the start."""
        from skyscraper_native.param_metadata import FROZEN_PARAMS, PARAM_METADATA
        # strategy pairs active PRUNE_MIN_ENTROPY_*_P25 with frozen *_MAX_ENTROPY_P25.
        args = argparse.Namespace(size=8, tune_mode='strategy', seed=7, log=None,
                                  batch_size=8, iterations=12, alpha=0.0, gamma=0.0,
                                  perturb=0.03, lr=0.05, beta=0.9, grad_clip=2.5,
                                  mom_clip=1.5, max_solutions=2, directions=2)
        start = tuning.get_default_theta()
        names = [row[0] for row in PARAM_METADATA]
        sent = []

        def build(evaluator, panel, group, objective, max_solutions, active_names):
            def loss(theta):
                parameters = tuning.candidate_parameters(theta, active_names)
                sent.append(parameters)
                # A loss that moves every active coordinate, constraint pairs included.
                value = sum((x - 0.3) ** 2 for x in theta)
                return value, value, {'rows': 1, 'timeouts': 0, 'limits': 0}
            return loss

        path = self.folder / 'swa.txt'
        with patch.object(tuning, 'resolve_winners_filename', return_value=str(path)), \
             patch.object(tuning, 'RUN_METADATA', None), \
             patch.object(tuning, 'build_loss_evaluator', side_effect=build), \
             patch.object(tuning, 'sample_training_panel', return_value={}), \
             patch.object(tuning.random, 'random', tuning.random.Random(7).random), \
             redirect_stdout(io.StringIO()) as output:
            result = tuning.run_spsa(args, None, None, 1)
        self.assertIn('Stochastic Weight Average (SWA) over the last 10', output.getvalue())
        active = result.active_names
        self.assertFalse(active & FROZEN_PARAMS)
        moved = [n for n, x, s in zip(names, result.theta, start) if x != s]
        self.assertTrue(moved)
        self.assertTrue(set(moved) <= active)
        for name, value, initial in zip(names, result.theta, start):
            if name not in active:
                self.assertEqual(value.hex(), float(initial).hex(), name)
        candidate = tuning.candidate_parameters(result.theta, active)
        self.assertEqual(set(candidate), active)
        self.assertFalse(set(candidate) & FROZEN_PARAMS)
        self.assertTrue(all(set(parameters) == active for parameters in sent))

    def test_projection_moves_only_movable_coordinates(self):
        from skyscraper_native.param_metadata import PARAM_METADATA, to_unit
        index = {row[0]: i for i, row in enumerate(PARAM_METADATA)}
        low, high = 'PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P50', 'CONSTR_LOCAL_MAX_ENTROPY_P50'
        i, j = index[low], index[high]
        theta = tuning.get_default_theta()
        theta[i] = to_unit(low, 0.9)
        theta[j] = to_unit(high, 0.5)
        both = tuning.project_constraints(theta)
        self.assertNotEqual(both[j], theta[j])
        only_low = tuning.project_constraints(theta, {i})
        self.assertEqual(only_low[j], theta[j])
        self.assertAlmostEqual(tuning.get_physical_params(only_low)[low], 0.55)
        self.assertEqual(tuning.project_constraints(theta, set()), theta)

    def test_projection_clips_out_of_range_constrained_coordinates(self):
        """Out-of-range constrained coordinates whose clipped values already
        hold come back clipped; every other coordinate stays bit-identical."""
        from skyscraper_native.param_metadata import PARAM_METADATA
        index = {row[0]: i for i, row in enumerate(PARAM_METADATA)}
        low, high = 'PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_P50', 'CONSTR_LOCAL_MAX_ENTROPY_P50'
        i, j = index[low], index[high]
        theta = tuning.get_default_theta()
        theta[i], theta[j] = -0.25, 1.5
        for movable, clipped in ((None, {i: 0.0, j: 1.0}), ({i}, {i: 0.0}),
                                 ({i, j}, {i: 0.0, j: 1.0}), (set(), {})):
            with self.subTest(movable=movable):
                projected = tuning.project_constraints(theta, movable)
                for k, (before, after) in enumerate(zip(theta, projected)):
                    self.assertEqual(after.hex(), float(clipped.get(k, before)).hex(),
                                     PARAM_METADATA[k][0])

    def test_tuned_set_must_be_able_to_satisfy_the_constraints(self):
        from skyscraper_native.param_metadata import InfeasibleConstraints, PARAM_METADATA, to_unit
        for size in (7, 8, 9):
            for mode in ('math', 'strategy', 'all'):
                tuning.require_feasible_start(mode, size)
        # Freeze NUM_SET_WARP_1_S8 at its lower bound 0.02: NUM_SET_WARP_0_S8
        # would need to be at most 0.02 - 0.02, below its own bound.
        theta = tuning.get_default_theta()
        fixed = 'NUM_SET_WARP_1_S8'
        theta[[row[0] for row in PARAM_METADATA].index(fixed)] = to_unit(fixed, 0.02)
        with patch.object(tuning, 'get_default_theta', return_value=theta), \
             patch.object(tuning, 'get_active_param_names', return_value={'NUM_SET_WARP_0_S8'}):
            with self.assertRaises(InfeasibleConstraints) as raised:
                tuning.require_feasible_start('all', 8)
            self.assertIn('NUM_SET_WARP_0_S8 <= NUM_SET_WARP_1_S8 (fixed)', str(raised.exception))
            # The CLI fails with that message before it opens the database.
            stderr = io.StringIO()
            with patch.object(tuning, 'open_database', side_effect=AssertionError('opened')), \
                 patch('sys.stderr', stderr), redirect_stdout(io.StringIO()):
                code = tuning.main(['--size', '8', '--iterations', '1', '--seed', '1',
                                    '--no-compare', '--max-workers', '1'])
            self.assertEqual(code, 2)
            self.assertIn('SPSA, size 8', stderr.getvalue())
            self.assertIn('NUM_SET_WARP_1_S8 (fixed)', stderr.getvalue())

    def test_projection_keeps_full_warp_gaps(self):
        """Five pairwise passes left gaps of about .0194 instead of .02."""
        from skyscraper_native.param_metadata import PARAM_METADATA, to_unit
        index = {row[0]: i for i, row in enumerate(PARAM_METADATA)}
        warps = [f'NUM_SET_WARP_{k}_S8' for k in range(3)]
        for start in ((.98, .98, .98), (.5, .4, .41), (.8, .5, .2)):
            with self.subTest(start=start):
                theta = tuning.get_default_theta()
                for name, value in zip(warps, start):
                    theta[index[name]] = to_unit(name, value)
                for movable in (None, {index[name] for name in warps}):
                    values = tuning.get_physical_params(tuning.project_constraints(theta, movable))
                    self.assertTrue(all(.02 <= values[name] <= .98 for name in warps))
                    for low, high in zip(warps, warps[1:]):
                        self.assertGreaterEqual(values[high] - values[low], .02 - 1e-12)

    def test_absolute_change_is_unsigned_and_uses_physical_units(self):
        active = {'WEIGHT_TOTAL_SCALE_S8', 'SEL_POWER_CELL_S8'}
        initial = {'WEIGHT_TOTAL_SCALE_S8': 1400, 'SEL_POWER_CELL_S8': -.52}
        final = {'WEIGHT_TOTAL_SCALE_S8': 1350, 'SEL_POWER_CELL_S8': -.51}
        output = io.StringIO()
        count = len(tuning.PARAM_METADATA)
        with redirect_stdout(output):
            tuning.report_parameter_values(initial, final, active)
            tuning.report_sensitivity_analysis([2.] * count, [4.] * count, 2,
                                              directions=2, active_names=active,
                                              initial_values=initial, final_values=final)
        rows = [line for line in output.getvalue().splitlines() if line.startswith('WEIGHT_TOTAL_SCALE_S8')]
        self.assertEqual(float(rows[0].split('|')[-1]), 50)
        self.assertEqual(float(rows[1].split('|')[-1]), 50)
        self.assertNotIn('WEIGHT_TOTAL_SCALE_S9', output.getvalue())


if __name__ == '__main__':
    unittest.main()
