import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import aggregate_runs as agg
from param_metadata import PARAM_METADATA, PARAM_CONSTRAINTS

FLOATS = [row for row in PARAM_METADATA if row[4] is float and row[2] > row[1]][:4]
NAMES = [row[0] for row in FLOATS]


def write_run(folder, index, mode, moves, start=None, complete=True):
    start = start or {row[0]: row[3] for row in FLOATS}
    values = {n: start[n] + moves[i] * agg.width(n) for i, n in enumerate(NAMES)}
    path = Path(folder) / f'run_{mode}_{index}.txt'
    path.write_text('HEADER\n' + ''.join(f'#define {n} {v:.17g}\n' for n, v in values.items()))
    path.with_suffix('.json').write_text(json.dumps(dict(
        complete=complete, mode=mode, seed=index, active_parameters=NAMES,
        initial_parameters=start)))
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

    def test_projection_respects_bounds_and_pairs(self):
        left, right, eps = PARAM_CONSTRAINTS[0]
        low, high = agg.PARAMETERS[left][1], agg.PARAMETERS[right][2]
        values = agg.project({left: high, right: low, NAMES[0]: 1e30})
        self.assertLessEqual(values[left], values[right] + eps + 1e-9)
        self.assertEqual(values[NAMES[0]], FLOATS[0][2])


if __name__ == '__main__':
    unittest.main()
