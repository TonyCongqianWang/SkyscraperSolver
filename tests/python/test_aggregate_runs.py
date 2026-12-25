from contextlib import redirect_stdout
import io
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


import skyscraper_tools.tuning.aggregate_runs as agg
import skyscraper_tools.tuning.apply_winners as apply_winners
from skyscraper_tools.tuning.winners_file import read_winners
from skyscraper_native.param_metadata import (PARAM_METADATA, PARAM_CONSTRAINTS, FROZEN_PARAMS, LINEAR, LOG,
                            param_scale)

# Linear, perturb_scale < 1 so that perturbation widths and range units differ,
# a default away from the bounds (the middle 70 % of the range) so that no test move is clipped
# at a bound, wherever tuning moves the defaults, and no ordering constraint
# (as on the warps) that projection could enforce.
CONSTRAINED = {name for row in PARAM_CONSTRAINTS for name in row[:2]}
ALL_FLOATS = [row for row in PARAM_METADATA
              if row[4] is float and row[2] > row[1] and row[5] < 1.0
              and param_scale(row) == LINEAR and row[0] not in FROZEN_PARAMS
              and row[0] not in CONSTRAINED
              and 0.15 <= (row[3] - row[1]) / (row[2] - row[1]) <= 0.85][:8]
assert len(ALL_FLOATS) == 8, 'not enough tunable linear floats for the aggregate tests'
FLOATS, OTHER_FLOATS = ALL_FLOATS[:4], ALL_FLOATS[4:]
NAMES, OTHER_NAMES = [row[0] for row in FLOATS], [row[0] for row in OTHER_FLOATS]
DEFAULTS = {row[0]: row[3] for row in ALL_FLOATS}


def write_run(folder, index, mode, moves, start=None, complete=True,
              optimizer=agg.SWEEP, names=NAMES, scales=None, perturb_scales=None):
    """Write a winner file whose moves are given in the optimizer's own unit.

    scales and perturb_scales, if given, are recorded in the sidecar's
    parameter_metadata (a None entry is a legacy entry without that key);
    otherwise the sidecar records the current values, as new runs do.
    """
    start = start or {n: agg.PARAMETERS[n][3] for n in names}
    if scales is None and perturb_scales is None:
        scales = {n: param_scale(n) for n in names}
        perturb_scales = {n: agg.PARAMETERS[n][5] for n in names}
    scales = scales or {n: None for n in names}
    perturb_scales = perturb_scales or {n: None for n in names}
    used = {n: s or LINEAR for n, s in scales.items()}  # None: a legacy linear entry
    widths = {n: agg.legacy_perturb_scale(n) if w is None else w
              for n, w in perturb_scales.items()}
    values = {n: agg.displaced(n, start[n], moves[i], optimizer, used[n], widths[n])
              for i, n in enumerate(names)}
    path = Path(folder) / f'run_{mode}_{index}.txt'
    title = (f'SWEEP WINNING PARAMETERS ({mode}; Final)' if optimizer == agg.SWEEP
             else f'SPSA WINNING PARAMETERS FOR SIZE 8 (Final; mode={mode})')
    path.write_text(f'{title}\n' + ''.join(f'#define {n} {v:.17g}\n' for n, v in values.items()))
    metadata = dict(complete=complete, mode=mode, seed=index, active_parameters=names,
                    initial_parameters=start)
    metadata['parameter_metadata'] = [
        dict(name=n, **({} if scales[n] is None else dict(scale=scales[n])),
             **({} if perturb_scales[n] is None else dict(perturb_scale=perturb_scales[n])))
        for n in names]
    if optimizer != agg.SPSA:
        metadata['optimizer'] = optimizer  # range-unit SPSA sidecars carry no optimizer key
    path.with_suffix('.json').write_text(json.dumps(metadata))
    return path


class ShrinkageTests(unittest.TestCase):
    def test_identical_runs_are_not_shrunk(self):
        mean, factor, noise, method = agg.shrinkage([[1.0, -2.0, 0.5]] * 3)
        self.assertEqual(method, 'james-stein')
        self.assertEqual(factor, 1.0)
        self.assertEqual(noise, 0.0)
        self.assertEqual(mean, [1.0, -2.0, 0.5])

    def test_pure_noise_is_shrunk_to_start(self):
        rows = [[1, -1, 1, -1], [-1, 1, -1, 1], [1, 1, -1, -1], [-1, -1, 1, 1]]
        _, factor, _, _ = agg.shrinkage(rows)
        self.assertEqual(factor, 0.0)

    def test_consistent_signal_is_mostly_kept(self):
        rows = [[2.0 + d, -2.0 - d, 2.0, -2.0] for d in (-0.2, 0.0, 0.2)]
        _, factor, _, _ = agg.shrinkage(rows)
        self.assertGreater(factor, 0.95)
        self.assertLess(factor, 1.0)

    def test_small_cohorts_use_plain_mean(self):
        self.assertEqual(agg.shrinkage([[1.0, 2.0, 3.0]])[1], 1.0)
        self.assertEqual(agg.shrinkage([[1.0, 2.0], [3.0, 4.0]])[3][:5], 'plain')

    def test_all_zero_moves(self):
        _, factor, _, method = agg.shrinkage([[0.0] * 4] * 3)
        self.assertEqual((factor, method), (0.0, 'all runs kept the start'))


class AggregateTests(unittest.TestCase):
    def test_files_round_trip_with_report(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = [write_run(folder, i, 'prune-line', [1.0, -1.0, 0.0, 2.0]) for i in range(3)]
            output = Path(folder) / 'out.txt'
            agg.main([*map(str, paths), '--output', str(output)])
            values = agg.parse_winner_values(output)
            report = json.loads(output.with_suffix('.json').read_text())
            # The aggregated file, title line included, is a valid winners
            # file for apply_winners.py and the comparison.
            shared = read_winners(output)
            self.assertEqual(apply_winners.parse_winners(str(output)), shared)
        self.assertEqual({name: float(value) for name, value in shared.items()}, values)
        for i, name in enumerate(NAMES):
            low, high, scale = FLOATS[i][1], FLOATS[i][2], FLOATS[i][5]
            move = [1.0, -1.0, 0.0, 2.0][i]
            expected = agg.project({name: FLOATS[i][3] + move * scale * (high - low)})
            self.assertAlmostEqual(values[name], expected[name])
        self.assertEqual(report[0]['factor'], 1.0)

    def test_incomplete_run_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_run(folder, 0, 'm', [0, 0, 0, 0], complete=False)
            with self.assertRaises(ValueError):
                agg.load_run(path)

    def test_mode_with_two_starts_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            other = {row[0]: row[1] for row in FLOATS}
            runs = [agg.load_run(write_run(folder, 0, 'm', [0, 0, 0, 0])),
                    agg.load_run(write_run(folder, 1, 'm', [0, 0, 0, 0], start=other))]
            with self.assertRaises(ValueError):
                agg.aggregate(runs)

    def test_mode_with_two_parameter_sets_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            runs = [agg.load_run(write_run(folder, 0, 'm', [0, 0, 0, 0])),
                    agg.load_run(write_run(folder, 1, 'm', [0, 0, 0], names=NAMES[:3]))]
            with self.assertRaisesRegex(ValueError, 'different parameter sets'):
                agg.aggregate(runs)

    def test_mode_mixing_optimizers_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            runs = [agg.load_run(write_run(folder, 0, 'm', [0, 0, 0, 0])),
                    agg.load_run(write_run(folder, 1, 'm', [0, 0, 0, 0], optimizer=agg.SPSA))]
            with self.assertRaisesRegex(ValueError, 'mixes optimizers'):
                agg.aggregate(runs)

    def test_width_stepping_spsa_moves_in_perturbation_widths(self):
        name = NAMES[0]
        start = agg.PARAMETERS[name][3]
        self.assertEqual(agg.width(name, agg.SPSA), 1.0)
        self.assertEqual(agg.width(name, agg.SPSA_WIDTHS, 0.2), 0.2)
        value = agg.displaced(name, start, 0.25, agg.SPSA_WIDTHS, perturb_scale=0.2)
        self.assertAlmostEqual(agg.displacement(name, start, value, agg.SPSA_WIDTHS,
                                                perturb_scale=0.2), 0.25)
        self.assertAlmostEqual(agg.displacement(name, start, value, agg.SPSA), 0.05)
        with tempfile.TemporaryDirectory() as folder:
            runs = [agg.load_run(write_run(folder, 0, 'm', [0, 0, 0, 0], optimizer=agg.SPSA_WIDTHS)),
                    agg.load_run(write_run(folder, 1, 'm', [0, 0, 0, 0], optimizer=agg.SPSA))]
            with self.assertRaisesRegex(ValueError, 'mixes optimizers'):
                agg.aggregate(runs)

    def test_unknown_optimizer_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_run(folder, 0, 'm', [0, 0, 0, 0])
            sidecar = path.with_suffix('.json')
            sidecar.write_text(sidecar.read_text().replace('coordinate_sweep', 'other'))
            with self.assertRaisesRegex(ValueError, 'unknown optimizer'):
                agg.load_run(path)

    def test_optimizer_is_read_from_the_sidecar(self):
        with tempfile.TemporaryDirectory() as folder:
            sweep = agg.load_run(write_run(folder, 0, 'a', [0, 0, 0, 0]))
            spsa = agg.load_run(write_run(folder, 1, 'b', [0, 0, 0, 0], optimizer=agg.SPSA))
        self.assertEqual((sweep['optimizer'], spsa['optimizer']), (agg.SWEEP, agg.SPSA))

    def test_units_follow_the_optimizer(self):
        """Moves are read and written back per range (SPSA) or per perturbation width (sweep)."""
        moves = [[0.02, -0.01, 0.0, 0.03], [0.01, -0.03, 0.01, 0.02], [0.03, -0.02, -0.01, 0.04]]
        with tempfile.TemporaryDirectory() as folder:
            runs = [agg.load_run(write_run(folder, i, 'spsa', row, optimizer=agg.SPSA))
                    for i, row in enumerate(moves)]
            runs += [agg.load_run(write_run(folder, 10 + i, 'sweep', row, names=OTHER_NAMES))
                     for i, row in enumerate(moves)]
        merged, report = agg.aggregate(runs)
        by_mode = {cohort['mode']: cohort for cohort in report}
        mean = [sum(col) / len(moves) for col in zip(*moves)]
        _, factor, _, _ = agg.shrinkage(moves)
        self.assertGreater(factor, 0.0)
        for mode, optimizer, rows in (('spsa', agg.SPSA, FLOATS), ('sweep', agg.SWEEP, OTHER_FLOATS)):
            cohort = by_mode[mode]
            self.assertEqual((cohort['optimizer'], cohort['unit']), (optimizer, agg.UNITS[optimizer]))
            self.assertAlmostEqual(cohort['factor'], factor)
            expected = {}
            for i, (name, low, high, default, _, scale) in enumerate(rows):
                self.assertAlmostEqual(cohort['parameters'][name]['mean_displacement'], mean[i])
                step = (high - low) * (scale if optimizer == agg.SWEEP else 1.0)
                expected[name] = default + factor * mean[i] * step
            for name, value in agg.project(expected).items():
                self.assertAlmostEqual(merged[name], value)

    def test_projection_respects_bounds_and_pairs(self):
        left, right, eps = PARAM_CONSTRAINTS[0]
        low, high = agg.PARAMETERS[left][1], agg.PARAMETERS[right][2]
        values = agg.project({left: high, right: low, NAMES[0]: 1e30})
        self.assertLessEqual(values[left], values[right] + eps + 1e-9)
        self.assertEqual(values[NAMES[0]], FLOATS[0][2])

    def assert_feasible(self, values):
        for name, value in values.items():
            _, low, high, _, _, _ = agg.PARAMETERS[name]
            self.assertTrue(low <= value <= high, (name, value))
        for left, right, eps in PARAM_CONSTRAINTS:
            if left in values and right in values:
                self.assertLessEqual(values[left], values[right] + eps, (left, right, values))

    def test_projection_keeps_warp_chains_ordered_within_bounds(self):
        warps = [f'DEPTH_WARP_{k}_S9' for k in range(3)]
        cases = (
            # One pairwise pass gave (.44, .425, .445): not monotone.
            ((.5, .4, .41), (.5 - .25 / 3, .5 - .25 / 3 + .02, .5 - .25 / 3 + .04)),
            # Clipping first, then raising _2 gave .99, above the bound .98.
            ((.3, .98, .98), (.3, .96, .98)),
            ((.98, .98, .98), (.94, .96, .98)),
            ((0.0, 0.0, 1.5), (.02, .04, .98)),
            ((.8, .5, .2), (.48, .5, .52)),
        )
        for start, expected in cases:
            with self.subTest(start=start):
                values = agg.project(dict(zip(warps, start)))
                self.assert_feasible(values)
                for name, value in zip(warps, expected):
                    self.assertAlmostEqual(values[name], value, places=9)

    def test_projection_satisfies_every_constraint(self):
        rng = random.Random(124)
        names = sorted(CONSTRAINED)
        for _ in range(50):
            values = {}
            for name in names:
                _, low, high, _, _, _ = agg.PARAMETERS[name]
                values[name] = rng.uniform(low - .2 * (high - low), high + .2 * (high - low))
            self.assert_feasible(agg.project(values))

    def test_projection_keeps_feasible_values(self):
        values = {name: agg.PARAMETERS[name][3] for name in CONSTRAINED}
        self.assertEqual(agg.project(dict(values)), values)


# The period coefficients: log-scaled, and the only parameters whose legacy
# sidecars recorded another perturb_scale (the MIN_ENTROPY_SCALE_* threshold
# multipliers are log-scaled too, but have no history).
LOG_ROWS = [row for row in PARAM_METADATA
            if param_scale(row) == LOG and row[0].startswith('CP_PERIOD_COEF_SCALE_')
            and row[0] not in FROZEN_PARAMS]


class LogScaleTests(unittest.TestCase):
    """Log parameters are aggregated in log units: widths are constant factors."""

    def test_log_parameters_aggregate_multiplicatively(self):
        names = [row[0] for row in LOG_ROWS]
        self.assertGreaterEqual(len(names), 2)
        # Units are perturb_scale (sweeps) or the whole range (SPSA) in tuning
        # coordinates, so keep the moves small enough to stay inside the bounds.
        moves = [[x / 50 for x in row[:len(names)]] for row in
                 ([1.0, -2.0, 0.5, 4.0, -1.0], [1.2, -1.8, 0.4, 3.9, -1.1],
                  [0.8, -2.2, 0.6, 4.1, -0.9])]
        for optimizer in (agg.SWEEP, agg.SPSA):
            with self.subTest(optimizer=optimizer), tempfile.TemporaryDirectory() as folder:
                runs = [agg.load_run(write_run(folder, i, 'period', row, names=names,
                                               optimizer=optimizer))
                        for i, row in enumerate(moves)]
                merged, report = agg.aggregate(runs)
                cohort = report[0]
                mean = [sum(col) / len(moves) for col in zip(*moves)]
                for i, (name, low, high, default, _, scale) in enumerate(LOG_ROWS):
                    row = cohort['parameters'][name]
                    self.assertEqual(row['scale'], LOG)
                    self.assertAlmostEqual(row['mean_displacement'], mean[i])
                    # Independent formula: a unit is a factor of (max/min)**width.
                    unit = scale if optimizer == agg.SWEEP else 1.0
                    factor = (high / low) ** (cohort['factor'] * mean[i] * unit)
                    self.assertAlmostEqual(merged[name] / default, factor)
                    for k, run in enumerate(runs):
                        ratio = run['values'][name] / run['start'][name]
                        self.assertAlmostEqual(ratio, (high / low) ** (moves[k][i] * unit))

    def test_same_move_is_the_same_factor_at_any_start(self):
        name, low, high, _, _, scale = LOG_ROWS[0]
        for start in (10.0, 100.0, 1000.0):
            value = agg.displaced(name, start, 0.1)
            self.assertAlmostEqual(value / start, (high / low) ** (0.1 * scale))
            self.assertAlmostEqual(agg.displacement(name, start, value), 0.1)

    def test_sidecars_without_scales_were_linear(self):
        names = [row[0] for row in LOG_ROWS]
        legacy = {n: None for n in names}  # parameter_metadata entries without 'scale'
        # Pre-#110 sidecars recorded perturb_scale (0.285 for these) but no 'scale'.
        widths = {n: agg.LEGACY_PERIOD_COEF_PERTURB_SCALE for n in names}
        moves = [[0.005] * len(names), [0.01] * len(names), [0.015] * len(names)]
        with tempfile.TemporaryDirectory() as folder:
            runs = [agg.load_run(write_run(folder, i, 'old', row, names=names, scales=legacy,
                                           perturb_scales=widths))
                    for i, row in enumerate(moves)]
        self.assertEqual(set(runs[0]['scales'].values()), {LINEAR})
        merged, report = agg.aggregate(runs)
        for name, low, high, default, _, _ in LOG_ROWS:
            scale = agg.LEGACY_PERIOD_COEF_PERTURB_SCALE
            run = runs[0]
            self.assertAlmostEqual(run['values'][name] - run['start'][name],
                                   0.005 * scale * (high - low))
            self.assertEqual(report[0]['parameters'][name]['scale'], LINEAR)
            self.assertAlmostEqual(merged[name],
                                   default + report[0]['factor'] * 0.01 * scale * (high - low))

    def test_mode_mixing_scales_is_rejected(self):
        names = [row[0] for row in LOG_ROWS]
        with tempfile.TemporaryDirectory() as folder:
            runs = [agg.load_run(write_run(folder, 0, 'm', [0] * len(names), names=names)),
                    agg.load_run(write_run(folder, 1, 'm', [0] * len(names), names=names,
                                           scales={n: LINEAR for n in names}))]
        with self.assertRaisesRegex(ValueError, 'different parameter scales'):
            agg.aggregate(runs)


class PerturbScaleTests(unittest.TestCase):
    """Sweep widths use the perturb_scale each run recorded (issue #110 changed
    CP_PERIOD_COEF_SCALE_* from 0.285 to 0.5)."""

    def test_recorded_perturb_scale_is_the_sweep_width(self):
        names = NAMES[:3]
        widths = {n: 0.1 for n in names}
        with tempfile.TemporaryDirectory() as folder:
            runs = [agg.load_run(write_run(folder, i, 'w', [1.0, 2.0, -1.0], names=names,
                                           scales={n: LINEAR for n in names},
                                           perturb_scales=widths))
                    for i in range(2)]
        self.assertEqual(runs[0]['perturb_scales'], widths)
        merged, report = agg.aggregate(runs)
        for i, name in enumerate(names):
            low, high = agg.PARAMETERS[name][1:3]
            move = [1.0, 2.0, -1.0][i]
            self.assertAlmostEqual(report[0]['parameters'][name]['mean_displacement'], move)
            self.assertEqual(report[0]['parameters'][name]['perturb_scale'], 0.1)
            self.assertAlmostEqual(runs[0]['values'][name] - runs[0]['start'][name],
                                   move * 0.1 * (high - low))

    def test_sidecars_without_perturb_scale_use_the_old_period_coefficient_width(self):
        period = [row[0] for row in LOG_ROWS]
        names = period + NAMES[:1]
        metadata = {'parameter_metadata': [dict(name=n, scale=param_scale(n)) for n in names]}
        widths = agg.recorded_perturb_scales(metadata, names)
        self.assertTrue(all(widths[n] == 0.285 for n in period))
        self.assertEqual(widths[NAMES[0]], agg.PARAMETERS[NAMES[0]][5])
        # The fallback is the old width, not the current one.
        self.assertTrue(all(agg.PARAMETERS[n][5] != 0.285 for n in period))
        # A sidecar with no parameter_metadata at all falls back the same way.
        self.assertEqual(agg.recorded_perturb_scales({}, names), widths)
        # A recorded value wins.
        metadata['parameter_metadata'][0]['perturb_scale'] = 0.5
        self.assertEqual(agg.recorded_perturb_scales(metadata, names)[period[0]], 0.5)

    def test_mode_mixing_perturb_scales_is_rejected(self):
        names = [row[0] for row in LOG_ROWS]
        scales = {n: LOG for n in names}
        with tempfile.TemporaryDirectory() as folder:
            runs = [agg.load_run(write_run(folder, 0, 'm', [0] * len(names), names=names,
                                           scales=scales,
                                           perturb_scales={n: 0.5 for n in names})),
                    agg.load_run(write_run(folder, 1, 'm', [0] * len(names), names=names,
                                           scales=scales,
                                           perturb_scales={n: None for n in names}))]
        with self.assertRaisesRegex(ValueError, 'different perturb_scale'):
            agg.aggregate(runs)


class FrozenTests(unittest.TestCase):
    def test_frozen_parameters_are_dropped_from_old_runs(self):
        frozen = sorted(FROZEN_PARAMS)[0]
        names = NAMES + [frozen]
        with tempfile.TemporaryDirectory() as folder:
            paths = [write_run(folder, i, 'old', [1.0, -1.0, 0.0, 2.0, 0.5], names=names)
                     for i in range(3)]
            output = Path(folder) / 'out.txt'
            with redirect_stdout(io.StringIO()) as printed:
                agg.main([*map(str, paths), '--output', str(output)])
            values = agg.parse_winner_values(output)
            report = json.loads(output.with_suffix('.json').read_text())
        self.assertNotIn(frozen, values)
        self.assertEqual(set(values), set(NAMES))
        self.assertEqual(report[0]['frozen_skipped'], [frozen])
        self.assertIn(f'frozen, not aggregated: {frozen}', printed.getvalue())


class SharedParserTests(unittest.TestCase):
    def test_tuner_outputs_parse_alike_in_every_reader(self):
        # aggregate_runs and analyze_spsa_runs read winners with
        # winners_file, like apply_winners.py and the comparison.
        import skyscraper_tools.tuning.analyze_spsa_runs as analysis
        import skyscraper_tools.tuning.spsa_tune as spsa
        import skyscraper_tools.tuning.sweep_tune as sweep
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            theta = spsa.project_constraints(spsa.get_default_theta())
            spsa_path = folder / 'spsa_winners_s8_0.txt'
            with patch.object(spsa, 'RUN_METADATA', {'tune_mode': 'math'}), \
                 patch.object(spsa, 'save_run_metadata'):
                spsa.save_winners(spsa_path, theta, 'Final', 8,
                                  spsa.get_active_param_names('math', 8))
            sweep_path = folder / 'sweep_winners_prune-line_0.txt'
            with patch.object(sweep, 'save_run_metadata'):
                sweep.save_checkpoint(sweep_path, DEFAULTS, NAMES, {'mode': 'prune-line'}, 'Final')
            runs = [write_run(folder, i, 'prune-line', [1.0, -1.0, 0.0, 2.0], optimizer=optimizer)
                    for i, optimizer in enumerate((agg.SWEEP, agg.SWEEP, agg.SPSA))]
            aggregated = folder / 'out.txt'
            with redirect_stdout(io.StringIO()):
                agg.main([*map(str, runs[:2]), '--output', str(aggregated)])
            for path in (spsa_path, sweep_path, aggregated, *runs):
                with self.subTest(path=path.name):
                    shared = {n: float(v) for n, v in read_winners(path).items()}
                    self.assertTrue(shared)
                    self.assertEqual(agg.parse_winner_values(path), shared)
                    self.assertEqual(analysis.parse_run_file(str(path))[2], shared)
            self.assertEqual(analysis.parse_run_file(str(spsa_path))[:2], (8, 'math'))
            # A line the shared parser rejects fails both readers.
            broken = folder / 'broken.txt'
            broken.write_text(sweep_path.read_text() + f'{NAMES[0]} 1.5\n')
            with self.assertRaisesRegex(ValueError, 'broken.txt:'):
                agg.parse_winner_values(broken)
            with self.assertRaisesRegex(ValueError, 'broken.txt:'):
                analysis.parse_run_file(str(broken))


if __name__ == '__main__':
    unittest.main()
