"""Coordinate search, objective weights, frozen parameters and CLI integration."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import random
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
import numpy as np

import skyscraper_tools.tuning.sweep_tune as sweep
from skyscraper_native.param_metadata import (EFFECTIVE_DEPTH_PARAM_NAMES, STRATEGY_PARAM_NAMES,
                            STRATEGY_PARAM_GROUPS, PARAM_CONSTRAINTS, FROZEN_PARAMS,
                            MATH_PARAM_GROUPS, get_active_param_names)
from skyscraper_tools.tuning.spsa_metrics import get_sgm_shifts
from skyscraper_tools.tuning.tuning_objective import REFERENCES, size_losses
from skyscraper_tools.tuning.tuning_work_runtime import open_database
from tuning_data import FakeEvaluator, make_databases


class SweepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        cls.data = tempfile.TemporaryDirectory(dir=ROOT / 'scratch')
        make_databases(cls.data.name)

    @classmethod
    def tearDownClass(cls):
        cls.data.cleanup()

    def databases(self, groups):
        databases = {group: open_database(Path(self.data.name) / f'{name}.sqlite')
                     for group, name in groups.items()}
        for db in databases.values():
            self.addCleanup(db.close)
        return databases

    def test_strategy_subsections_are_disjoint_complete_and_at_most_20(self):
        groups = STRATEGY_PARAM_GROUPS
        expected_counts = {
            'prune-line': 1,
            'check-main': 5,
            'effective-depth': 6,
        }
        self.assertEqual({mode: len(names) for mode, names in groups.items()}, expected_counts)
        self.assertEqual(groups['effective-depth'], EFFECTIVE_DEPTH_PARAM_NAMES)
        seen = set()
        for mode, names in groups.items():
            self.assertFalse(seen & names, mode)
            seen.update(names)
            self.assertEqual(set(sweep.active_parameters(mode)), names - FROZEN_PARAMS)
            self.assertEqual(sweep.mode_sizes(mode), [8, 9])
            self.assertEqual(sweep.parse_args(['--mode', mode]).mode, mode)
            self.assertLessEqual(len(names), 20)
        self.assertEqual(seen, STRATEGY_PARAM_NAMES)
        self.assertEqual(seen - FROZEN_PARAMS, set(sweep.active_parameters('strategy')))

        # Both sides of a constrained threshold pair should be tunable together.
        for lower, upper, _ in PARAM_CONSTRAINTS:
            if lower in seen:
                self.assertEqual([mode for mode, names in groups.items() if lower in names],
                                 [mode for mode, names in groups.items() if upper in names])

    def test_repeated_modes_sweep_the_union_of_groups(self):
        args = sweep.parse_args(['--mode', 'check-main', '--mode', 'prune-line'])
        self.assertEqual(args.mode, 'check-main+prune-line')
        self.assertEqual(set(sweep.active_parameters(args.mode)),
                         (STRATEGY_PARAM_GROUPS['check-main'] | STRATEGY_PARAM_GROUPS['prune-line'])
                         - FROZEN_PARAMS)
        self.assertEqual(sweep.mode_sizes(args.mode), [8, 9])
        self.assertEqual(sweep.parse_args(['--mode', 'math8', '--mode', 'math8']).mode, 'math8')
        # math8 tunes [8] only; strategy groups tune [8, 9], in either order.
        for modes in (['math7', 'check-main'], ['math8', 'check-main'],
                      ['check-main', 'math8'], ['strategy', 'math9'], ['math7', 'math8']):
            with self.subTest(modes=modes), self.assertRaises(SystemExit), \
                 redirect_stderr(io.StringIO()):
                sweep.parse_args([arg for mode in modes for arg in ('--mode', mode)])
        for mode in ('math8+check-main', 'check-main+math8'):
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'same sizes'):
                sweep.mode_sizes(mode)

    def test_group_membership_and_default_panel_sizes(self):
        for size in (7, 8, 9):
            names = set(sweep.active_parameters(f'math{size}'))
            # 12 math parameters per size, minus the frozen ones (issue #110),
            # plus the size dependence of the recalibration: le7 has the
            # weight and threshold polynomials (5), s8 its threshold multiplier.
            self.assertEqual(len(MATH_PARAM_GROUPS[str(size)]), {7: 17, 8: 13, 9: 12}[size])
            self.assertEqual(names, MATH_PARAM_GROUPS[str(size)] - FROZEN_PARAMS)
            self.assertTrue(names)
            suffix = '_LE7' if size == 7 else f'_S{size}'
            self.assertTrue(all(n.endswith(suffix) for n in names))
            self.assertEqual(names, get_active_param_names('math', size))
            self.assertTrue(EFFECTIVE_DEPTH_PARAM_NAMES - FROZEN_PARAMS <= get_active_param_names('strategy', size))
            self.assertEqual(get_active_param_names('all', size),
                             names | get_active_param_names('strategy', size))
        self.assertEqual(set(sweep.active_parameters('effective-depth')), EFFECTIVE_DEPTH_PARAM_NAMES - FROZEN_PARAMS)
        self.assertTrue(EFFECTIVE_DEPTH_PARAM_NAMES - FROZEN_PARAMS <= set(sweep.active_parameters('strategy')))
        args = sweep.parse_args(['--mode', 'math9'])
        self.assertEqual((args.s7_panel, args.s8_panel, args.s9_panel), (16384, 8192, 16384))
        self.assertEqual(args.shift_scale, sweep.SWEEP_SHIFT_SCALE)
        self.assertEqual(args.max_solutions, 2)
        self.assertEqual(sweep.mode_sizes('math7'), [7])
        for mode in ('strategy', 'effective-depth'):
            self.assertEqual(sweep.mode_sizes(mode), [8, 9])
            self.assertFalse(any(n.endswith('_LE7') for n in sweep.active_parameters(mode)))
        self.assertEqual(sweep.affected_sizes('NUM_SET_WARP_0_LE7', [7, 8, 9]), [7])

    def test_fixed_panels_are_seeded_and_sample_without_replacement(self):
        databases = self.databases({8: 's8', 9: 's9'})
        counts = {8: 30, 9: 12}
        a = sweep.sample_panels(databases, [8, 9], counts, random.Random(42))
        b = sweep.sample_panels(databases, [8, 9], counts, random.Random(42))
        c = sweep.sample_panels(databases, [8, 9], counts, random.Random(43))
        for group in (8, 9):
            refs = a[group][group].refs
            self.assertEqual(len(refs), counts[group])
            self.assertTrue(np.array_equal(refs, b[group][group].refs))
            self.assertTrue(np.array_equal(a[group][group].clues, b[group][group].clues))
            self.assertEqual(len({tuple(r) for r in refs}), len(refs))
        self.assertFalse(np.array_equal(a[8][8].refs, c[8][8].refs))
        self.assertEqual(sweep.panel_identities(a), sweep.panel_identities(b))
        with self.assertRaisesRegex(ValueError, 'cannot sample'):
            sweep.sample_panels(databases, [8], {8: 41}, random.Random(1))

    def test_objective_scores_each_group_from_its_size_losses(self):
        values = sweep.default_values()
        panels = sweep.sample_panels(self.databases({8: 's8', 9: 's9'}), [8, 9],
                                     {8: 4, 9: 2}, random.Random(5))
        evaluator = FakeEvaluator(lambda batch, _: (0.003, 600) if batch.size == 8 else (0.02, 2000))
        names = ['WEIGHT_CELL_CONSTR_RATIO_S8', 'EFFECTIVE_DEPTH_C0']
        results = sweep.PanelObjective(panels, evaluator, 'nodes-time', 2, names=names,
                                       shift_scale=1.0)(values, [8, 9])
        t8, n8, _, _ = size_losses(8, 2, [0.003] * 4, [600] * 4, 'elapsed')
        self.assertAlmostEqual(results[8]['time'], t8)
        self.assertAlmostEqual(results[8]['nodes'], n8)
        self.assertAlmostEqual(results[8]['score'], .64 * t8 + .36 * n8)
        t9, n9, _, _ = size_losses(9, 2, [0.02] * 2, [2000] * 2, 'elapsed')
        self.assertAlmostEqual(results[9]['score'], .66 * t9 + .34 * n9)
        self.assertEqual((results[8]['rows'], results[9]['rows']), (4, 2))
        self.assertAlmostEqual(sweep.combined_score(results), (results[8]['score'] + results[9]['score']) / 2)
        # The swept parameters reach the evaluator as physical values.
        self.assertEqual(evaluator.calls[0][2], {n: values[n] for n in names})
        work = sweep.PanelObjective(panels, evaluator, 'work', 2, names=names,
                                    shift_scale=1.0)(values, [8])[8]
        self.assertAlmostEqual(work['score'], size_losses(8, 2, [0.003] * 4, [600] * 4, 'work')[0])
        # The default sweep loss multiplies the shifts by SWEEP_SHIFT_SCALE.
        scaled = sweep.PanelObjective(panels, evaluator, 'work', 2, names=names)(values, [8])[8]
        self.assertAlmostEqual(scaled['score'],
                               size_losses(8, 2, [0.003] * 4, [600] * 4, 'work',
                                           sweep.SWEEP_SHIFT_SCALE)[0])
        self.assertNotAlmostEqual(scaled['score'], work['score'])

    def test_candidates_enforce_pair_constraints_and_deduplicate_integers(self):
        values = sweep.default_values()
        low = 'NUM_SET_WARP_0_S8'
        high = 'NUM_SET_WARP_1_S8'
        for name in (low, high):
            for value in sweep.candidate_values(name, values, 50):
                candidate = dict(values, **{name: value})
                self.assertLessEqual(candidate[low], candidate[high] - .02 + 1e-12)
                self.assertEqual(candidate[high if name == low else low], values[high if name == low else low])
        grid = sweep.candidate_values('CHECK_MIN_ENTROPY_P25', values, 1e-12)
        self.assertEqual(len(grid), 1)
        self.assertEqual(len(next(iter(grid.values()))), 9)

    def test_finer_grid_covers_half_width_probes_and_total_scales_allow_1500(self):
        values = sweep.default_values()
        name = 'WEIGHT_CELL_CONSTR_RATIO_S8'
        _, low, high, _, _, scale = sweep.PARAMETERS[name]
        values[name] = (low + high) / 2
        width = (high - low) * scale * .03
        offsets = sorted((v - values[name]) / width
                         for v in sweep.candidate_values(name, values, .03))
        expected = [-4, -2, -1, -.5, 0, .5, 1, 2, 4]
        self.assertEqual(len(offsets), len(expected))
        for actual, target in zip(offsets, expected):
            self.assertAlmostEqual(actual, target)
        for suffix in ('LE7', 'S8', 'S9'):
            name = f'WEIGHT_TOTAL_SCALE_{suffix}'
            self.assertEqual(sweep.PARAMETERS[name][1], 1500)
            values[name] = 1600
            grid = sweep.candidate_values(name, values, .03)
            self.assertEqual(min(grid), 1500)

    def test_le7_panels_spread_sizes_1_2_4_and_weight_them(self):
        panels = sweep.sample_panels(self.databases({7: 'le7'}), [7], {7: 56}, random.Random(42))
        self.assertEqual({size: len(batch) for size, batch in panels[7].items()},
                         {5: 8, 6: 16, 7: 32})
        times = {5: .001, 6: .002, 7: .004}
        evaluator = FakeEvaluator(lambda batch, _: (times[batch.size], 100 * batch.size))
        result = sweep.PanelObjective(panels, evaluator, 'nodes-time', 2, names=[],
                                      shift_scale=1.0)(sweep.default_values(), [7])[7]
        time_loss = sum(w * size_losses(s, 2, [times[s]], [100 * s], 'elapsed')[0]
                        for s, w in ((5, 1 / 7), (6, 2 / 7), (7, 4 / 7)))
        self.assertAlmostEqual(result['time'], time_loss)
        self.assertAlmostEqual(result['score'], .7 * time_loss + .3 * result['nodes'])
        self.assertEqual(sorted(call[0] for call in evaluator.calls), [5, 6, 7])
        self.assertGreater(REFERENCES[(7, 2)]['elapsed'], 0)
        self.assertNotEqual(get_sgm_shifts(5, 2, 'elapsed'),
                            get_sgm_shifts(7, 2, 'elapsed'))  # per size

    def test_only_swept_parameters_override_the_library_defaults(self):
        """Unswept parameters are not sent, so they keep the compiled C values,
        which can differ from the PARAM_METADATA defaults in the last digits."""
        panels = sweep.sample_panels(self.databases({8: 's8'}), [8], {8: 2}, random.Random(1))
        evaluator = FakeEvaluator()
        names = sweep.active_parameters('check-main')
        values = sweep.default_values()
        objective = sweep.PanelObjective(panels, evaluator, 'work', 2, names=names)
        sweep.coordinate_sweep(values, names[:2], [8], objective, random.Random(2), .03,
                               log=lambda *_: None)
        self.assertTrue(evaluator.calls)
        for _, _, parameters in evaluator.calls:
            self.assertEqual(set(parameters), set(names))
            self.assertFalse(set(parameters) & FROZEN_PARAMS)
        with self.assertRaisesRegex(ValueError, 'Unknown parameters'):
            sweep.PanelObjective(panels, evaluator, names=['NOT_A_PARAMETER'])

    def test_math7_main_loads_only_le7_and_dispatches_its_comparison(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as folder:
            path = Path(folder) / 'le7_winner.txt'
            for skip, train in ((True, False), (False, False), (False, True)):
                argv = ['--mode', 'math7', '--nodes-time', '--seed', '42', '--s7-panel', '26',
                        '--data-dir', self.data.name]
                if skip:
                    argv.append('--no-compare')
                if train:
                    argv.append('--compare-train')
                evaluator = FakeEvaluator()
                with patch.object(sweep, 'output_path', return_value=path), \
                     patch.object(sweep, 'active_parameters', return_value=['WEIGHT_CELL_CONSTR_RATIO_LE7']), \
                     patch.object(sweep.spsa, 'open_evaluator', return_value=evaluator), \
                     patch.object(sweep, 'open_database', wraps=open_database) as opened, \
                     patch.object(sweep.spsa, 'run_post_tuning_comparison',
                                  return_value={'train': 't', 'val': 'v'}) as compare, \
                     redirect_stdout(io.StringIO()):
                    sweep.main(argv)
                self.assertEqual([Path(c.args[0]).name for c in opened.call_args_list], ['le7.sqlite'])
                self.assertEqual(sorted({call[0] for call in evaluator.calls}), [5, 6, 7])
                metadata = json.loads(path.with_suffix('.json').read_text())
                self.assertTrue(metadata['complete'])
                self.assertEqual(metadata['sizes'], [7])
                self.assertEqual(metadata['max_solutions'], 2)
                self.assertEqual(set(metadata['panels']), {'le7'})
                self.assertEqual(metadata['panels']['le7']['sizes'], {'5': 4, '6': 7, '7': 15})
                self.assertEqual(set(metadata['datasets']), {'le7'})
                self.assertEqual(metadata['datasets']['le7']['seed'], 11)
                self.assertEqual(len(metadata['datasets']['le7']['sha256']), 64)
                self.assertEqual(metadata['timeouts_total'], 0)
                self.assertEqual(compare.call_count, 0 if skip else 1)
                if not skip:
                    comparison_args, db, identity, train_refs, tuned = compare.call_args.args
                    self.assertEqual(comparison_args.size, 7)
                    self.assertEqual(db.group, 'le7')
                    # Val only by default; --compare-train adds the first 10% of
                    # each size of the fixed panel.
                    self.assertEqual({s: len(r) for s, r in train_refs.items()},
                                     {5: 1, 6: 1, 7: 2} if train else {})
                    self.assertEqual(set(tuned), {'WEIGHT_CELL_CONSTR_RATIO_LE7'})
                    self.assertEqual(metadata['comparison_summaries'], {'le7': {'train': 't', 'val': 'v'}})

    def test_sequential_updates_cache_no_move_and_preserve_frozen_parameters(self):
        values = sweep.default_values()
        names = ['WEIGHT_CELL_CONSTR_RATIO_S9', 'WEIGHT_TOTAL_SCALE_S9']
        targets = {}
        for name in names:
            _, low, high, _, _, scale = sweep.PARAMETERS[name]
            # Exercise all eight probes independently of tuned defaults near bounds.
            values[name] = (low + high) / 2
            targets[name] = values[name] + 2 * .03 * scale * (high - low)
        calls = []
        def objective(candidate, sizes):
            calls.append(dict(candidate))
            score = sum(((candidate[n] - targets[n]) / max(1, abs(targets[n]))) ** 2 for n in names)
            return {9: dict(score=score)}
        final, results, history = sweep.coordinate_sweep(values, names, [9], objective,
                    random.Random(3), .03, log=lambda *_: None)
        self.assertEqual(len(calls), 1 + 8 * len(names))
        for name in names:
            self.assertAlmostEqual(final[name], targets[name])
        self.assertTrue(all(final[n] == v for n, v in values.items() if n not in names))
        self.assertLess(results[9]['score'], 1e-20)
        second = history[1]
        earlier = history[0]
        self.assertTrue(all(call[earlier['parameter']] == earlier['selected'] for call in calls[9:]))
        self.assertTrue(second['trials'][0]['cached'])

    def test_candidate_evaluates_only_affected_size_and_ties_keep_start(self):
        values = sweep.default_values()
        calls = []
        def objective(candidate, sizes):
            calls.append(sizes)
            return {s: dict(score=float(s)) for s in sizes}
        final, _, _ = sweep.coordinate_sweep(values, ['WEIGHT_CELL_CONSTR_RATIO_S8'],
                [8, 9], objective, random.Random(1), .03, log=lambda *_: None)
        self.assertEqual(calls[0], [8, 9])
        self.assertTrue(all(s == [8] for s in calls[1:]))
        self.assertEqual(final, values)

    def test_families_move_all_depth_knots_by_one_factor(self):
        names = [n for n in sweep.active_parameters('check-main')] + ['EFFECTIVE_DEPTH_C0']
        groups = sweep.coordinates(names, families=True)
        self.assertEqual(set(groups), {'CHECK_MIN_ENTROPY_P*', 'EFFECTIVE_DEPTH_C0'})
        self.assertEqual(sweep.coordinates(names), {name: [name] for name in names})
        knots = groups['CHECK_MIN_ENTROPY_P*']
        values = sweep.default_values()
        def objective(candidate, sizes):
            return {9: dict(score=abs(candidate[knots[0]] / values[knots[0]] - .5))}
        final, _, history = sweep.coordinate_sweep(
            values, knots, [9], objective, random.Random(1), .03, log=lambda *_: None,
            families=True, factors=(.5, .8, 1.25))
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['parameter'], 'CHECK_MIN_ENTROPY_P*')
        self.assertEqual(history[0]['selected'], {n: round(values[n] / 2) for n in knots})
        self.assertEqual({n: final[n] for n in knots}, history[0]['selected'])
        self.assertTrue(all(isinstance(final[n], int) for n in knots))

    def test_factors_respect_bounds_and_constraints(self):
        values = sweep.default_values()
        low, high = 'NUM_SET_WARP_0_S8', 'NUM_SET_WARP_1_S8'
        grid = sweep.candidate_factors(low, values, (.1, 1.0, 100.0))
        self.assertIn(values[low], grid)
        self.assertGreaterEqual(min(grid), sweep.PARAMETERS[low][1])
        self.assertLessEqual(max(grid), values[high] - .02 + 1e-12)

    def test_confirmation_rejects_changes_the_second_panel_does_not_support(self):
        name = 'WEIGHT_TOTAL_SCALE_S9'
        values = dict(sweep.default_values(), WEIGHT_TOTAL_SCALE_S9=8000.0)
        lower = lambda candidate, _: {9: dict(score=candidate[name])}
        higher = lambda candidate, _: {9: dict(score=-candidate[name])}
        for confirm, kept in ((lower, False), (higher, True)):
            final, results, history = sweep.coordinate_sweep(
                values, [name], [9], lower, random.Random(1), .03, log=lambda *_: None,
                confirm=confirm)
            self.assertEqual(final[name] == values[name], kept)
            self.assertEqual(results[9]['score'], final[name])
            self.assertIn('confirmation', history[0])

    def test_factor_arguments_are_checked(self):
        args = sweep.parse_args(['--mode', 'math8', '--factors', '4,0.5,1', '--families', '--confirm'])
        self.assertEqual(args.factors, (.5, 1.0, 4.0))
        self.assertTrue(args.families and args.confirm)
        for bad in ('1', '0,2', 'x', 'inf'):
            with self.subTest(bad=bad), self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                sweep.parse_args(['--mode', 'math8', '--factors', bad])

    def test_main_exports_sparse_complete_winner_and_comparison_dispatch(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as folder:
            path = Path(folder) / 'winner.txt'
            for skip in (True, False):
                argv = ['--mode', 'strategy', '--nodes-time', '--seed', '3', '--s8-panel', '2',
                        '--s9-panel', '2', '--data-dir', self.data.name]
                if skip:
                    argv.append('--no-compare')
                name = 'EFFECTIVE_DEPTH_C0'
                with patch.object(sweep, 'output_path', return_value=path), \
                     patch.object(sweep, 'active_parameters', return_value=[name]), \
                     patch.object(sweep.spsa, 'open_evaluator', return_value=FakeEvaluator()), \
                     patch.object(sweep.spsa, 'run_post_tuning_comparison', return_value={}) as compare, \
                     redirect_stdout(io.StringIO()):
                    sweep.main(argv)
                metadata = json.loads(path.with_suffix('.json').read_text())
                self.assertTrue(metadata['complete'])
                self.assertEqual(metadata['comparison_status'], 'skipped' if skip else 'complete')
                self.assertEqual(metadata['active_parameters'], [name])
                self.assertEqual(len(metadata['history']), 1)
                self.assertEqual(metadata['parameter_order'], [name])
                self.assertEqual(metadata['evaluated_rows'], 4 * (1 + len(metadata['history'][0]['trials']) - 1))
                self.assertEqual([line.split()[1] for line in path.read_text().splitlines() if line.startswith('#define')], [name])
                self.assertEqual(compare.call_count, 0 if skip else 2)
                if not skip:
                    self.assertEqual([c.args[0].size for c in compare.call_args_list], [8, 9])
                    self.assertNotEqual(compare.call_args_list[0].args[0].log, compare.call_args_list[1].args[0].log)

    def test_wrapper_dispatch_help_and_misplaced_sweep_do_not_compile(self):
        result = subprocess.run(['bash', 'setup_and_tune.sh', '--sweep', '--help'], cwd=ROOT,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('math8', result.stdout)
        self.assertIn('prune-line', result.stdout)
        self.assertNotIn('Compiling', result.stdout)
        result = subprocess.run(['bash', 'setup_and_tune.sh', '--size', '8', '--sweep'], cwd=ROOT,
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('Compiling', result.stdout)

    def test_wrapper_runs_from_any_directory(self):
        script = str(ROOT / 'setup_and_tune.sh')
        with tempfile.TemporaryDirectory() as elsewhere:
            result = subprocess.run(['bash', script, '--sweep', '--help'], cwd=elsewhere,
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('math8', result.stdout)
            # Arguments are validated by the tuner before any build.
            result = subprocess.run(['bash', script, '--size', '8', '--directions', '4097'],
                                    cwd=elsewhere, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('batch size', result.stderr)
            self.assertNotIn('Building', result.stdout)


if __name__ == '__main__':
    unittest.main()
