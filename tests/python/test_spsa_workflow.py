"""Regression coverage for SPSA provenance, cohorts and paired validation.

Run: python3 -m pytest tests/python/test_spsa_workflow.py
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import types
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[2]
TUNING = ROOT / 'src' / 'python' / 'skyscraper_tools' / 'tuning'

import numpy as np

import skyscraper_tools.tuning.analyze_spsa_runs as analysis
import skyscraper_tools.benchmarking.compare_performance as comparison
from skyscraper_tools.benchmarking.comparison_statistics import summarize
from skyscraper_tools.tuning.spsa_metrics import get_sgm_shifts, shifted_geo_mean, mean_log_shifted
from skyscraper_tools.tuning.spsa_run_metadata import (build_run_metadata, clue_identity,
                                                       reserve_winners_path, save_run_metadata)
import skyscraper_tools.tuning.spsa_tune as tuning
from skyscraper_tools.tuning.tuning_objective import TIME_NODES
from skyscraper_tools.tuning.tuning_work_runtime import Evaluation
from sample_parameters import REGISTRY, setUpModule, tearDownModule  # noqa: E402,F401


class FakeEvaluator:
    """Fixed per-row seconds and nodes, whatever the parameters."""

    def __init__(self, seconds, nodes):
        self.seconds, self.nodes = seconds, nodes

    def evaluate(self, batch, parameters=None):
        return Evaluation(size=batch.size, seconds=np.array(self.seconds, float),
                          nodes=np.array(self.nodes, float), timeouts=0, limits=0, budget=1.0)


class FakeBatch:
    def __init__(self, count, size=8):
        self.size = size
        self.refs = np.stack([np.arange(count), np.zeros(count, int)], axis=1)

    def __len__(self):
        return len(self.refs)


class FakeRunner:
    workers = 2
    tunable = True
    build_info = {'variant': 'native_tunable'}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(dir=ROOT / 'scratch')
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)

    def winner(self, name, values, metadata=None):
        path = self.directory / name
        path.write_text('SPSA WINNING PARAMETERS FOR SIZE 8 (Final SWA; mode=math)\n' +
                        ''.join(f'#define {key} {value}\n' for key, value in values.items()))
        if metadata is not None:
            path.with_suffix('.json').write_text(json.dumps(metadata))
        return str(path)

    def test_training_and_validation_use_identical_shifts_for_every_mode(self):
        theta = tuning.project_constraints(tuning.get_default_theta())
        for size in (5, 6, 7, 8, 9):
            for max_solutions in (1, 2):
                with self.subTest(size=size, max_solutions=max_solutions):
                    group = min(9, max(7, size))
                    loss = tuning.build_loss_evaluator(
                        FakeEvaluator([0.1, 0.5], [100, 900]), {size: FakeBatch(2, size)},
                        group, TIME_NODES, max_solutions)
                    _, _, info = loss(theta)
                    observed = info['per_size'][size]
                    shifts = get_sgm_shifts(size, max_solutions, 'elapsed')
                    self.assertAlmostEqual(observed['sgm_time'], shifted_geo_mean([0.1, 0.5], shifts[0]))
                    self.assertAlmostEqual(observed['sgm_nodes'], shifted_geo_mean([100, 900], shifts[1]))
                    rows = [{'seconds': 0.1, 'nodes': 100}, {'seconds': 0.5, 'nodes': 900}]
                    summary = summarize(rows, shifts)
                    self.assertAlmostEqual(summary['sgm_time'], observed['sgm_time'])
                    self.assertAlmostEqual(summary['sgm_nodes'], observed['sgm_nodes'])

    def test_mean_log_loss_additive_and_reference_centered(self):
        import math
        values = [0.1, 0.5, 2.0, 3.0]
        shift, reference = 0.2, 1.0
        full = mean_log_shifted(values, shift, reference)
        halves = (mean_log_shifted(values[:2], shift, reference) +
                  mean_log_shifted(values[2:], shift, reference)) / 2
        self.assertAlmostEqual(full, halves)
        self.assertAlmostEqual(mean_log_shifted([reference], shift, reference), 0.0)
        self.assertAlmostEqual(full, math.log(shifted_geo_mean(values, shift) + shift) -
                               math.log(reference + shift))

    def test_training_evaluator_uses_mean_log_for_time_and_nodes(self):
        theta = tuning.project_constraints(tuning.get_default_theta())
        loss = tuning.build_loss_evaluator(FakeEvaluator([0.1, 0.5], [100, 900]),
                                           {9: FakeBatch(2, 9)}, 9, TIME_NODES, 2,
                                           shift_scale=1.0)
        loss_time, loss_nodes, info = loss(theta)
        from skyscraper_tools.tuning.tuning_objective import REFERENCES
        time_shift, node_shift = get_sgm_shifts(9, 2, 'elapsed')
        self.assertAlmostEqual(loss_time, mean_log_shifted([0.1, 0.5], time_shift,
                                                           REFERENCES[(9, 2)]['elapsed']))
        self.assertAlmostEqual(loss_nodes, mean_log_shifted([100, 900], node_shift,
                                                            REFERENCES[(9, 2)]['nodes']))
        self.assertEqual((info['rows'], info['timeouts']), (2, 0))

    def test_signal_thresholds_ignore_percent_shift_and_small_absolute_spread(self):
        strong = analysis.parameter_statistics([0.0494, 0.0495, 0.0496], 0.05)
        self.assertEqual(strong['signal'], 'STRONG SIGNAL')
        self.assertLess(abs(strong['shift_pct']), 2)
        noisy = analysis.parameter_statistics([0.1, 0.99, 2.0], 1.0)
        self.assertEqual(noisy['signal'], 'FLAT / NOISE')
        tiny = analysis.parameter_statistics([1e-8, 2e-8, 3e-8], 1e-7)
        self.assertGreater(tiny['s_ratio'], 2)
        self.assertEqual(analysis.parameter_statistics([4.0], 1.0)['signal'], 'INSUFFICIENT RUNS')

    def test_cohorts_preserve_historical_baselines_and_missing_sample_counts(self):
        key, other = 'WEIGHT_S8', 'UNKNOWN_WEIGHT_S8'
        metadata = {'size': 8, 'defaults': {key: 100, other: 0.05},
                    'active_parameters': [key, other], 'complete': True, 'seed': 1}
        one = self.winner('one.txt', {key: 110, other: 0.04}, metadata)
        two = self.winner('two.txt', {key: 112}, dict(metadata, seed=2))
        reports = analysis.analyze_files([one, two])
        self.assertEqual(len(reports), 1)
        self.assertEqual(reports[0]['parameters'][key]['baseline'], 100)
        self.assertEqual(reports[0]['parameters'][key]['n'], 2)
        self.assertEqual(reports[0]['parameters'][other]['n'], 1)
        three = self.winner('three.txt', {key: 113}, dict(metadata, defaults={key: 110}))
        four = self.winner('four.txt', {key: 114}, dict(metadata, tune_mode='strategy'))
        five = self.winner('five.txt', {key: 115}, dict(metadata, datasets={'train': {'sha256': 'different'}}))
        self.assertEqual(len(analysis.analyze_files([one, two, three, four, five])), 4)

    def test_provenance_round_trip_contains_seed_revision_defaults_and_dataset(self):
        args = argparse.Namespace(size=8, seed=42, log=None, batch_size=None)
        parameters = [('X', 0, 10, 2, int, 0.5)]
        metadata = build_run_metadata(args, {'train': ['a', 'b']}, parameters, {'X'}, 2, {'X': 2})
        self.assertEqual(metadata['seed'], 42)
        self.assertEqual(metadata['defaults'], {'X': 2})
        self.assertEqual(metadata['datasets']['train'], clue_identity(['a', 'b']))
        self.assertNotEqual(clue_identity(['a', 'b']), clue_identity(['b', 'a']))
        self.assertIn('src/python/skyscraper_tools/tuning/spsa_tune.py', metadata['source_sha256'])
        self.assertTrue(metadata['revision'])
        path = self.directory / 'winner.txt'
        save_run_metadata(path, metadata, 'Started')
        self.assertFalse(json.loads(path.with_suffix('.json').read_text())['complete'])
        save_run_metadata(path, metadata, 'Final SWA')
        self.assertTrue(json.loads(path.with_suffix('.json').read_text())['complete'])
        self.assertFalse(list(self.directory.glob('*.tmp')))

    def test_hadamard_directions_are_exactly_orthogonal(self):
        random.seed(17)
        for count in (2, 4, 8):
            vectors = tuning.make_perturbation_directions(list(range(8)), 10, count)
            self.assertEqual(len(vectors), count)
            for vector in vectors:
                self.assertEqual(vector[8:], [0.0, 0.0])
                self.assertTrue(all(abs(x) == 1 for x in vector[:8]))
            for i in range(count):
                for j in range(i):
                    self.assertEqual(sum(a * b for a, b in zip(vectors[i], vectors[j])), 0)

    def test_non_power_of_two_directions_use_random_fallback(self):
        random.seed(19)
        vectors = tuning.make_perturbation_directions([0, 2, 3], 5, 4)
        self.assertEqual(len(vectors), 4)
        for vector in vectors:
            self.assertEqual((vector[1], vector[4]), (0.0, 0.0))
            self.assertTrue(all(abs(vector[i]) == 1 for i in (0, 2, 3)))

    def test_single_direction_preserves_legacy_random_sequence(self):
        random.seed(23)
        expected = [random.choice([-1.0, 1.0]) for _ in range(7)]
        random.seed(23)
        self.assertEqual(tuning.make_perturbation_directions([1, 3], 7, 1), [expected])

    def test_sensitivity_unavailable_for_one_direction_and_inactive_params(self):
        output = io.StringIO()
        with patch.object(tuning, 'log_print', side_effect=lambda msg: print(msg, file=output)):
            tuning.report_sensitivity_analysis(
                [1.0] * len(tuning.PARAM_METADATA), [2.0] * len(tuning.PARAM_METADATA),
                2, directions=1)
        self.assertIn('N/A', output.getvalue())
        self.assertNotIn('0.500000', output.getvalue())

    def test_seed_controls_optimizer_randomness(self):
        observed = []

        class Database:
            group = 's8'

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        class Evaluator(Database):
            def describe(self):
                return {'variant': 'work_tunable', 'time_budget_seconds': 1.0}

            def budget(self, size):
                return 1.0

        def run(*args):
            observed.append(random.random())
            return tuning.SpsaResult(theta=[], train_refs={}, winners='w', active_names=set())

        argv = ['--size', '8', '--iterations', '1', '--seed', '42', '--no-compare',
                '--max-workers', '1']
        with patch.object(tuning, 'open_database', return_value=Database()), \
             patch.object(tuning, 'database_identity',
                          return_value={'path': 's8.sqlite', 'group': 's8', 'seed': 1,
                                        'sha256': '0' * 64}), \
             patch.object(tuning, 'open_evaluator', return_value=Evaluator()), \
             patch.object(tuning, 'run_spsa', side_effect=run), \
             redirect_stdout(io.StringIO()):
            tuning.main(argv)
            tuning.main(argv)
        self.assertEqual(observed[0], observed[1])

    def test_optimizer_saves_analyzable_winner_with_original_defaults(self):
        args = argparse.Namespace(size=8, seed=42, log=None,
                                  batch_size=2, iterations=1, alpha=0.0, gamma=0.0,
                                  perturb=0.03, lr=0.0001, max_solutions=2)
        path = self.directory / 'integrated.txt'
        counts = {'rows': 2, 'timeouts': 1, 'limits': 2}
        with patch.object(tuning, 'resolve_winners_filename', return_value=str(path)), \
             patch.object(tuning, 'sample_training_panel', return_value={}), \
             patch.object(tuning, 'build_loss_evaluator', return_value=lambda theta: (1, 1, counts)), \
             patch.object(tuning, 'RUN_METADATA', None), redirect_stdout(io.StringIO()):
            tuning.run_spsa(args, None, None, 1)
        sidecar = json.loads(path.with_suffix('.json').read_text())
        self.assertTrue(sidecar['complete'])
        self.assertEqual(sidecar['seed'], 42)
        self.assertEqual(sidecar['max_solutions'], 2)
        self.assertEqual(sidecar['sgm_shifts']['8'], dict(zip(('time', 'nodes'),
                                                              get_sgm_shifts(8, 2, 'work'))))
        # Every timeout is counted: one per evaluation, two evaluations per iteration.
        # The constant fake loss has no gradient: the scale sits at its floor.
        evaluation, = sidecar['evaluations']
        self.assertAlmostEqual(evaluation.pop('grad_scale'), 1e-5)
        self.assertEqual(evaluation, {'iteration': 1, 'rows': 4, 'timeouts': 2, 'limits': 4})
        self.assertEqual(sidecar['timeouts_total'], 2)
        size, mode, _ = analysis.parse_run_file(path)
        self.assertEqual((size, mode), (8, 'all'))
        report = analysis.analyze_files([str(path)])[0]
        self.assertEqual(len(report['parameters']),
                         len(tuning.get_active_param_names(8)))
        self.assertEqual(report['baseline_source'], 'run metadata')

    def test_balanced_order_fixed_workers_and_persistent_records(self):
        tuned = {'WEIGHT_S8': 1500.0}

        def fake_batch(runner, batch, parameters=None, **kwargs):
            return [{'index': i, 'square_id': i, 'mask_index': 0,
                     'seconds': 1 if parameters is None else 0.9,
                     'nodes': 100, 'solutions': 1, 'status': 'ok'} for i in range(len(batch))]
        records = self.directory / 'instances.jsonl'
        with patch.object(comparison, 'measure_batch', side_effect=fake_batch) as measured, \
             redirect_stdout(io.StringIO()):
            reports = comparison.run_comparison(
                FakeRunner(), [('dataset', FakeBatch(2, 9), None)], tuned, repeats=2,
                records_path=str(records), max_solutions=2)
        self.assertEqual([call.args[2] for call in measured.call_args_list],
                         [None, tuned, tuned, None])
        self.assertTrue(all(call.kwargs['max_solutions'] == 2 for call in measured.call_args_list))
        self.assertTrue(reports[0]['valid'])
        self.assertAlmostEqual(reports[0]['summary']['total_time']['diff_pct'], -10)
        self.assertEqual(reports[0]['sgm_shifts'], get_sgm_shifts(9, 2, 'elapsed'))
        self.assertEqual(reports[0]['workers'], 2)
        rows = [json.loads(line) for line in records.read_text().splitlines()]
        self.assertEqual(len(rows), 8)
        self.assertEqual({row['arm'] for row in rows}, {'Baseline', 'Optimized'})
        self.assertTrue((self.directory / 'instances_summary.json').exists())

    def test_failures_and_solution_mismatches_invalidate_comparison(self):
        for status, solutions in [('error', 1), ('ok', 2)]:
            with self.subTest(status=status, solutions=solutions):
                def fake_batch(runner, batch, parameters=None, **kwargs):
                    tuned = parameters is not None
                    return [{'index': 0, 'square_id': 0, 'mask_index': 0, 'seconds': 1,
                             'nodes': 100, 'solutions': solutions if tuned else 1,
                             'status': status if tuned else 'ok'}]
                with patch.object(comparison, 'measure_batch', side_effect=fake_batch):
                    report = comparison.evaluate_set(
                        FakeRunner(), FakeBatch(1), 'dataset', {'WEIGHT_S8': 1.0},
                        log_print=lambda *args: None)
                self.assertFalse(report['valid'])
                self.assertNotIn('summary', report)

    def test_winners_file_loads_typed_values_and_skips_frozen(self):
        from skyscraper_native.param_metadata import FROZEN_PARAMS
        frozen = sorted(FROZEN_PARAMS)[0]
        path = self.winner('w.txt', {'WEIGHT_S8': 1234.5,
                                     'COUNT_A': 140000.0, frozen: 0.5})
        output = io.StringIO()
        values = comparison.load_winners(path, log=lambda message: print(message, file=output))
        self.assertEqual(values, {'WEIGHT_S8': 1234.5, 'COUNT_A': 140000})
        self.assertIsInstance(values['COUNT_A'], int)
        self.assertIn(frozen, output.getvalue())
        bad = self.winner('bad.txt', {'NOT_A_PARAMETER': 1})
        with self.assertRaisesRegex(ValueError, 'NOT_A_PARAMETER'):
            comparison.load_winners(bad)

    def test_winners_file_accepts_assignments_and_rejects_empty_files(self):
        path = self.directory / 'assign.txt'
        path.write_text('# selected\nWEIGHT_S8 = 1234.5\n')
        self.assertEqual(comparison.load_winners(path), {'WEIGHT_S8': 1234.5})
        empty = self.directory / 'empty.txt'
        empty.write_text('# nothing selected\n')
        with self.assertRaisesRegex(ValueError, 'no parameters'):
            comparison.load_winners(empty)

    def test_winners_file_strips_trailing_comments(self):
        """A trailing comment no longer drops a NAME = VALUE line."""
        path = self.directory / 'commented.txt'
        path.write_text('WEIGHT_LE7 = 16  # sweep winner\n'
                        'WEIGHT_S9 = 1500\n'
                        '#define WEIGHT_S8 1234.5 # spsa\n')
        self.assertEqual(comparison.load_winners(path), {
            'WEIGHT_LE7': 16, 'WEIGHT_S9': 1500,
            'WEIGHT_S8': 1234.5})

    def test_winners_file_reads_the_tuners_own_files(self):
        from skyscraper_tools.tuning.winners_file import parse_winners_text
        text = ('SPSA WINNING PARAMETERS FOR SIZE 8 (Final SWA; mode=math)\n'
                '==============================================\n'
                '#define WEIGHT_S8 1234.5\n\n'
                'SWEEP WINNING PARAMETERS (math8; Final)\n'
                '# a comment\n'
                '  #define WEIGHT_S9   1500  \n'
                'JAMES-STEIN AGGREGATED WINNERS\n'
                '#define WEIGHT_LE7 3000\n'
                'SPSA WINNING GENERALIZED HYPERPARAMETERS (SWA)\n'
                '#define POWER_S8 0.5\n')
        self.assertEqual(parse_winners_text(text), {'WEIGHT_S8': '1234.5',
                                                    'WEIGHT_S9': '1500',
                                                    'WEIGHT_LE7': '3000',
                                                    'POWER_S8': '0.5'})

    def test_winners_file_rejects_other_lines_and_duplicates(self):
        from skyscraper_tools.tuning.winners_file import parse_winners_text
        for text, message in (
                ('WEIGHT_S8 1234.5\n', r'w\.txt:1: expected'),
                ('#define WEIGHT_S8\n', 'expected "#define NAME VALUE"'),
                ('#define WEIGHT_S8 1 2\n', 'expected "#define NAME VALUE"'),
                ('WEIGHT_S8 = 1 2\n', 'expected "NAME = VALUE"'),
                ('WEIGHT_S8 =\n', 'expected "NAME = VALUE"'),
                ('WEIGHT_S8 = fast\n', 'not a number'),
                ('1BAD = 3\n', 'invalid parameter name'),
                ('WEIGHT_S8 = 1\n#define WEIGHT_S8 2\n',
                 r'w\.txt:2: WEIGHT_S8 is set twice \(first on line 1\)')):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, message):
                parse_winners_text(text, 'w.txt')
        bad = self.directory / 'bad_line.txt'
        bad.write_text('WEIGHT_S8 = 1\nselected by hand\n')
        with self.assertRaisesRegex(ValueError, 'bad_line.txt:2'):
            comparison.load_winners(bad)

    def test_integer_winners_must_be_whole_numbers(self):
        # Rounding here and truncating in apply_winners used two different sets.
        from skyscraper_tools.parameters import RegistryError
        from skyscraper_tools.tuning.apply_winners import apply
        name = next(row[0] for row in comparison.PARAMETERS.values()
                    if row[4] is int and row[0] not in comparison.FROZEN_PARAMS)
        default = comparison.PARAMETERS[name][3]
        text = REGISTRY.read_text()
        path = self.winner('whole.txt', {name: f'{default}.0'})
        self.assertEqual(comparison.load_winners(path), {name: default})
        self.assertEqual(apply(text, {name: f'{default}.0'})[1], [(name, default, str(default))])
        for bad in (f'{default}.9', 'nan', 'inf'):
            path = self.winner('bad.txt', {name: bad})
            with self.subTest(value=bad):
                with self.assertRaisesRegex(ValueError, name):
                    comparison.load_winners(path)
                with self.assertRaisesRegex(RegistryError, name):
                    apply(text, {name: bad})

    def test_apply_winners_uses_the_same_parser(self):
        import skyscraper_tools.tuning.apply_winners as apply_winners
        path = self.directory / 'apply.txt'
        path.write_text('WEIGHT_LE7 = 16  # sweep winner\n'
                        '#define WEIGHT_S9 1500\n')
        self.assertEqual(apply_winners.parse_winners(str(path)),
                         {'WEIGHT_LE7': '16', 'WEIGHT_S9': '1500'})
        path.write_text('WEIGHT_LE7 = 16\nWEIGHT_LE7 = 17\n')
        with patch('sys.stderr', io.StringIO()) as stderr, self.assertRaises(SystemExit) as exit_:
            apply_winners.parse_winners(str(path))
        self.assertEqual(exit_.exception.code, 1)
        self.assertIn('set twice', stderr.getvalue())

    def test_comparison_cli_needs_a_database_or_size(self):
        with redirect_stdout(io.StringIO()), patch('sys.stderr', io.StringIO()), \
                self.assertRaises(SystemExit):
            comparison.parse_args([])
        args = comparison.parse_args(['--size', '6', '--data-dir', str(self.directory)])
        self.assertEqual(args.database, self.directory / 'le7.sqlite')
        self.assertEqual((args.split, args.max_solutions, args.seed, args.count),
                         ('val', 2, 271828, 10000))
        args = comparison.parse_args(['--database', 'x.sqlite', '--split', 'benchmark',
                                      '--max-solutions', '0'])
        self.assertEqual((args.database, args.size, args.split, args.max_solutions),
                         (Path('x.sqlite'), None, 'benchmark', 0))

    @staticmethod
    def fetch_module():
        kaggle = types.ModuleType('kaggle')
        kaggle.api = Mock()
        requests = types.ModuleType('requests')
        requests.RequestException = type('RequestException', (Exception,), {})
        spec = importlib.util.spec_from_file_location('fetch_test', TUNING / 'fetch_kaggle_runs.py')
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'kaggle': kaggle, 'requests': requests}):
            spec.loader.exec_module(module)
        return module

    def test_fetch_retries_and_reports_unreadable_versions(self):
        # Skipping a version whose request fails would silently change the sample.
        module = self.fetch_module()
        source = json.dumps({'cells': [{'source': 'sh setup_and_tune.sh --size 9'}]})
        attempts = {}

        def select(failures, count):
            """main() with versions 1 to 10; failures: {version: failed attempts}."""
            attempts.clear()

            def get_kernel(request):
                version = int(request.version_label[1:])
                attempts[version] = attempts.get(version, 0) + 1
                if attempts[version] <= failures.get(version, 0):
                    raise module.requests.RequestException('429')
                return types.SimpleNamespace(metadata=None, blob=types.SimpleNamespace(source=source))

            get_kernel.__annotations__['request'] = types.SimpleNamespace
            client = types.SimpleNamespace(
                kernels=types.SimpleNamespace(kernels_api_client=types.SimpleNamespace(
                    get_kernel=get_kernel)))
            module.api.build_kaggle_client.return_value.__enter__ = lambda _: client
            module.api.build_kaggle_client.return_value.__exit__ = lambda *_: False
            listed = []
            with patch.object(module, 'get_latest_version_number', return_value=10), \
                 patch.object(module.time, 'sleep'), \
                 patch.object(module, 'list_version_output_files',
                              side_effect=lambda _o, _s, version: listed.append(version) or []), \
                 patch.object(sys, 'argv', ['fetch', '--kernel', 'a/b', '--size', '9',
                                            '--count', str(count), '--workers', '1']), \
                 patch('sys.stderr', io.StringIO()) as stderr, redirect_stdout(io.StringIO()):
                try:
                    module.main()
                except SystemExit as stop:
                    self.assertEqual(stop.code, 1)
            return listed, stderr.getvalue()

        self.assertEqual(select({9: 2}, 3), ([8, 9, 10], ''))
        listed, stderr = select({9: 99, 5: 99}, 3)
        self.assertEqual((listed, attempts[9]), ([], 5))
        self.assertIn('cannot read v9 (RequestException: 429)', stderr)
        self.assertNotIn('v5', stderr)  # Older than the selected runs.

    def test_fetch_preserves_multiple_winners_and_metadata_without_collisions(self):
        api = Mock()
        kaggle = types.ModuleType('kaggle')
        kaggle.api = api
        requests = types.ModuleType('requests')
        requests.RequestException = type('RequestException', (Exception,), {})
        spec = importlib.util.spec_from_file_location('fetch_test', TUNING / 'fetch_kaggle_runs.py')
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'kaggle': kaggle, 'requests': requests}):
            spec.loader.exec_module(module)
        files = [types.SimpleNamespace(file_name=f'scratch/winners_s8_{i}.{ext}', url=f'{i}-{ext}')
                 for i in range(2) for ext in ('txt', 'json')]
        destination = str(self.directory / 'run_{index}.txt')
        with patch.object(module, 'get_latest_version_number', return_value=10), \
             patch.object(module, 'list_version_output_files', return_value=files) as listed, \
             patch.object(module, 'download_file') as downloaded, \
             patch.object(sys, 'argv', ['fetch', '--versions', '10', '--dest', destination]), \
             patch.dict('os.environ', {'KAGGLE_KERNEL': 'owner/test-kernel'}), \
             redirect_stdout(io.StringIO()):
            module.main()
        paths = [call.args[1] for call in downloaded.call_args_list]
        self.assertEqual(len(paths), 4)
        self.assertEqual(len(set(paths)), 4)
        self.assertEqual(sum(path.endswith('.json') for path in paths), 2)
        # The kernel came from KAGGLE_KERNEL.
        self.assertEqual(listed.call_args.args[:2], ('owner', 'test-kernel'))

    def test_fetch_finds_every_size_of_a_notebook(self):
        module = self.fetch_module()
        source = json.dumps({'cells': [{'source': [
            'bash setup_and_tune.sh \\\n', '  --size 8 --seed 1\n', 'python3 -m x.spsa_tune --size=9\n',
            'python3 -m x.sweep_tune --mode math7 --mode math9 --seed 2']}]})
        response = types.SimpleNamespace(metadata=None, blob=types.SimpleNamespace(source=source))
        with patch.object(module, 'get_version', return_value=response):
            _, ok, _, commands, sizes = module.inspect_version('a', 'b', 1)
        self.assertEqual((ok, sizes), (True, {7, 8, 9}))
        self.assertEqual(commands.count(';'), 2)
        self.assertEqual(module.file_sizes('scratch/spsa_winners_s8_0.txt'), {8})
        self.assertEqual(module.file_sizes('sweep_winners_math7+math9_10.txt'), {7, 9})
        self.assertEqual(module.file_sizes('x_s1170_val.log'), set())
        # Only the files of the size asked for are fetched; a failed download is an error.
        files = [types.SimpleNamespace(file_name=f'{name}_0.txt', url=name)
                 for name in ('spsa_winners_s8', 'spsa_winners_s9', 'sweep_winners_math7+math9')]
        for failure, status in ((None, None), (OSError('broken'), 1)):
            with self.subTest(status=status), \
                 patch.object(module, 'get_latest_version_number', return_value=1), \
                 patch.object(module, 'get_version', return_value=response), \
                 patch.object(module, 'list_version_output_files', return_value=files), \
                 patch.object(module, 'download_file', side_effect=failure) as downloaded, \
                 patch.object(sys, 'argv', ['fetch', '--kernel', 'a/b', '--size', '9']), \
                 patch('sys.stderr', io.StringIO()), redirect_stdout(io.StringIO()):
                if status is None:
                    module.main()
                    self.assertEqual([call.args[0] for call in downloaded.call_args_list],
                                     ['spsa_winners_s9', 'sweep_winners_math7+math9'])
                else:
                    with self.assertRaises(SystemExit) as stop:
                        module.main()
                    self.assertEqual(stop.exception.code, status)

    def test_runs_that_start_together_get_different_files(self):
        with ThreadPoolExecutor(8) as pool:
            paths = list(pool.map(lambda _: reserve_winners_path(self.directory, 'run'), range(40)))
        self.assertEqual(len(set(paths)), 40)
        (self.directory / 'old_0.txt').touch()
        (self.directory / 'old_1.json').touch()
        self.assertEqual(reserve_winners_path(self.directory, 'old').name, 'old_2.txt')

    def test_fetch_needs_an_owner_and_slug_kernel(self):
        api = Mock()
        kaggle = types.ModuleType('kaggle')
        kaggle.api = api
        requests = types.ModuleType('requests')
        requests.RequestException = type('RequestException', (Exception,), {})
        spec = importlib.util.spec_from_file_location('fetch_test', TUNING / 'fetch_kaggle_runs.py')
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'kaggle': kaggle, 'requests': requests}):
            spec.loader.exec_module(module)
        self.assertEqual(module.parse_kernel_arg('owner/slug'), ('owner', 'slug'))
        for bad in ('slug', 'owner/', '/slug', 'a/b/c', None):
            with self.subTest(kernel=bad), self.assertRaises(ValueError):
                module.parse_kernel_arg(bad)
        environment = {k: v for k, v in os.environ.items() if k != 'KAGGLE_KERNEL'}
        for argv, message in ((['fetch', '--versions', '10'], 'KAGGLE_KERNEL'),
                              (['fetch', '--kernel', 'slug', '--versions', '10'], 'OWNER/SLUG')):
            stderr = io.StringIO()
            with self.subTest(argv=argv), patch.object(sys, 'argv', argv), \
                 patch.dict('os.environ', environment, clear=True), \
                 patch('sys.stderr', stderr), self.assertRaises(SystemExit):
                module.main()
            self.assertIn(message, stderr.getvalue())
        # Nothing reached Kaggle without a kernel.
        api.authenticate.assert_not_called()

    def test_kaggle_notebook_runs_commands_through_a_shell(self):
        # The README's Kaggle shim prefixes commands with PYTHONPATH=...; a
        # bare `timeout N VAR=... prog` would exit 127.
        spec = importlib.util.spec_from_file_location(
            'make_notebook_test', ROOT / 'scripts' / 'kaggle' / 'make_notebook.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        commands = ['GREETING=hi sh -c \'echo "$GREETING there"\'',
                    'echo one && echo two', 'exit 3']
        module.main(['--kernel', 'owner/test-kernel', str(self.directory), 'abc123',
                     'label', *commands])
        notebook = json.loads((self.directory / 'test-kernel.ipynb').read_text())
        setup, _, run = (''.join(cell['source']) for cell in notebook['cells'])
        # The setup cell without its clone and chdir (sh and imports only).
        namespace = {}
        exec('\n'.join(line for line in setup.splitlines()
                       if not line.startswith(('sh(', 'os.chdir('))), namespace)
        output = io.StringIO()
        with redirect_stdout(output):
            exec(run, namespace)
        lines = [line.split('] ', 1)[-1] for line in output.getvalue().splitlines()]
        self.assertIn('hi there', lines)
        self.assertLess(lines.index('one'), lines.index('two'))
        self.assertEqual(sum(line.startswith('=== OK') for line in lines), 2)
        self.assertIn('FAILED 3 exit 3', lines)


if __name__ == '__main__':
    unittest.main()
