"""Timeouts are censored benchmark outcomes, not correctness failures."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
import numpy as np

import skyscraper_tools.benchmarking.compare_performance as comparison
from skyscraper_tools.benchmarking.comparison_statistics import pair_outcome, validate_policy

TUNED = {'SEL_CANDIDATE_WEIGHT_S8': 0.5}


def row(index, status='ok', seconds=1, nodes=100, solutions=1):
    return dict(index=index, square_id=index, mask_index=0, status=status, seconds=seconds,
                nodes=nodes if status == 'ok' else None,
                solutions=solutions if status == 'ok' else None)


class FakeBatch:
    """What evaluate_set reads from a PuzzleBatch."""

    def __init__(self, count, size=8):
        self.size = size
        self.refs = np.stack([np.arange(count), np.zeros(count, int)], axis=1)

    def __len__(self):
        return len(self.refs)


class FakeRunner:
    workers = 1
    tunable = True
    build_info = {'variant': 'native_tunable'}


def by_arm(base, optimized):
    """measure_batch stand-in: the baseline runs with parameters=None."""
    def measure(runner, batch, parameters=None, **options):
        return [dict(r) for r in (base if parameters is None else optimized)]
    return measure


class TimeoutComparisonTests(unittest.TestCase):
    def evaluate(self, base, optimized):
        with patch.object(comparison, 'measure_batch', side_effect=by_arm(base, optimized)), \
             redirect_stdout(io.StringIO()):
            return comparison.evaluate_set(FakeRunner(), FakeBatch(len(base)), 'dataset',
                                           TUNED, timeout=10)

    def test_timeouts_penalized_and_never_dropped_from_time_metrics(self):
        report = self.evaluate([row(0, seconds=2), row(1, 'timeout'), row(2, 'timeout')],
                               [row(0, seconds=1), row(1, seconds=9), row(2, 'timeout')])
        self.assertTrue(report['valid'])
        self.assertEqual(report['summary']['total_time']['baseline'], 82)
        self.assertEqual(report['summary']['total_time']['optimized'], 50)
        self.assertEqual(report['summary']['total_nodes']['baseline'], 100)
        self.assertEqual(report['counts']['arms']['Baseline']['timeouts']['median'], 2)
        self.assertEqual(report['counts']['arms']['Optimized']['wins']['median'], 2)
        self.assertEqual(report['counts']['both_timeout']['median'], 1)
        self.assertEqual(report['counts']['paired_count']['median'], 1)
        self.assertEqual(report['rounds'][0]['instance_outcomes'][1]['winner'], 'Optimized')

    def test_all_timeouts_still_have_a_valid_time_summary_but_no_node_metrics(self):
        report = self.evaluate([row(0, 'timeout')], [row(0, 'timeout')])
        self.assertTrue(report['valid'])
        self.assertAlmostEqual(report['summary']['sgm_time']['baseline'], 40)
        self.assertIsNone(report['summary']['sgm_nodes']['baseline'])
        self.assertIsNone(report['summary']['total_nodes']['diff_pct'])
        self.assertEqual(report['counts']['arms']['Baseline']['wins']['median'], 0)
        self.assertEqual(report['counts']['arms']['Baseline']['near_best_wins']['median'], 0)

    def test_timing_tolerance_and_solved_vs_timeout_wins(self):
        self.assertEqual(pair_outcome(row(0, seconds=1), row(0, seconds=1.1), .1), 'tie')
        self.assertEqual(pair_outcome(row(0, seconds=1), row(0, seconds=1.11), .1), 'Baseline')
        self.assertEqual(pair_outcome(row(0, 'timeout', seconds=0), row(0, seconds=9), .1), 'Optimized')
        self.assertEqual(pair_outcome(row(0, seconds=9), row(0, 'timeout', seconds=0), .1), 'Baseline')
        report = self.evaluate([row(0, seconds=1)], [row(0, seconds=1.05)])
        for arm in ('Baseline', 'Optimized'):
            self.assertEqual(report['counts']['arms'][arm]['near_best_wins']['median'], 1)
            self.assertEqual(report['counts']['arms'][arm]['wins']['median'], 0)
        self.assertEqual(report['counts']['tie']['median'], 1)

    def test_errors_mismatches_and_misaligned_results_remain_invalid(self):
        for optimized in ([row(0, 'error')], [row(0, solutions=2)],
                          [row(1)], []):
            with self.subTest(optimized=optimized):
                report = self.evaluate([row(0)], optimized)
                self.assertFalse(report['valid'])
                self.assertNotIn('summary', report)

    def test_raw_timeout_records_and_scored_times_are_both_persisted(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'scratch') as temporary:
            path = Path(temporary) / 'records.jsonl'
            timed_out = [row(0, 'timeout', seconds=11)]
            with patch.object(comparison, 'measure_batch', side_effect=by_arm(timed_out, timed_out)), \
                 redirect_stdout(io.StringIO()):
                reports = comparison.run_comparison(FakeRunner(), [('dataset', FakeBatch(1), None)],
                                                   TUNED, records_path=str(path))
            self.assertTrue(reports[0]['valid'])
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(r['status'] == 'timeout' and r['seconds'] == 11
                                and r['scored_seconds'] == 40 and r['timeout'] == 10 for r in rows))
            self.assertEqual(reports[0]['counts']['both_timeout']['median'], 1)

    def test_policy_rejects_invalid_values(self):
        for policy in [(0, 2, .1), (float('nan'), 2, .1), (10, .5, .1),
                       (10, float('inf'), .1), (10, 2, -.1), (10, 2, float('nan'))]:
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                validate_policy(*policy)


if __name__ == '__main__':
    unittest.main()
