import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import aggregate_runs as agg
from param_metadata import PARAM_METADATA, PARAM_CONSTRAINTS

# perturb_scale < 1 so that perturbation widths and range units differ.
ALL_FLOATS = [row for row in PARAM_METADATA
              if row[4] is float and row[2] > row[1] and row[5] < 1.0][:8]
FLOATS, OTHER_FLOATS = ALL_FLOATS[:4], ALL_FLOATS[4:]
NAMES, OTHER_NAMES = [row[0] for row in FLOATS], [row[0] for row in OTHER_FLOATS]
DEFAULTS = {row[0]: row[3] for row in ALL_FLOATS}


def write_run(folder, index, mode, moves, start=None, complete=True,
              optimizer=agg.SWEEP, names=NAMES):
    """Write a winner file whose moves are given in the optimizer's own unit."""
    start = start or {n: DEFAULTS[n] for n in names}
    values = {n: start[n] + moves[i] * agg.width(n, optimizer) for i, n in enumerate(names)}
    path = Path(folder) / f'run_{mode}_{index}.txt'
    path.write_text('HEADER\n' + ''.join(f'#define {n} {v:.17g}\n' for n, v in values.items()))
    metadata = dict(complete=complete, mode=mode, seed=index, active_parameters=names,
                    initial_parameters=start)
    if optimizer == agg.SWEEP:
        metadata['optimizer'] = optimizer  # SPSA sidecars carry no optimizer key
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
        for i, name in enumerate(NAMES):
            expected = agg.project({name: FLOATS[i][3] + [1.0, -1.0, 0.0, 2.0][i] * agg.width(name)})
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
            with self.assertRaisesRegex(ValueError, 'mixes SPSA'):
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


if __name__ == '__main__':
    unittest.main()
