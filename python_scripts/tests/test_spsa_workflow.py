"""Regression coverage for SPSA provenance, cohorts and paired validation.

Run: python3 -m unittest discover -s python_scripts/tests -v
"""
import argparse
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch, Mock

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import analyze_spsa_runs as analysis
import compare_performance as comparison
from comparison_measurements import measure_batch
from spsa_metrics import get_sgm_shifts, shifted_geo_mean, mean_log_shifted
from spsa_run_metadata import build_run_metadata, clue_identity, save_run_metadata
import spsa_tune as tuning

from native_build import link_harness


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
        datasets = {f's{size}_train': ['clue'] for size in (7, 8, 9)}
        for size in (7, 8, 9):
            for enumeration_only in (False, True):
                with self.subTest(size=size, enumeration_only=enumeration_only):
                    with patch.object(tuning, 'get_env_for_theta', return_value={}), \
                         patch.object(tuning, 'get_random_symmetry', side_effect=lambda clue: clue), \
                         patch.object(tuning, 'evaluate_subset', return_value=([0.1, 0.5], [100, 900])):
                        evaluator = tuning.build_loss_evaluator(size, datasets, 2, 1, True, enumeration_only)
                        _, _, observed = evaluator([])
                    single = get_sgm_shifts(size, enumeration_only)
                    enum = get_sgm_shifts(size, True)
                    expected = (shifted_geo_mean([0.1, 0.5], single[0]),
                                shifted_geo_mean([100, 900], single[1]),
                                shifted_geo_mean([0.1, 0.5], enum[0]),
                                shifted_geo_mean([100, 900], enum[1]))
                    if size == 9:
                        expected = expected[:2]
                    for actual, target in zip(observed, expected):
                        self.assertAlmostEqual(actual, target)
                    rows = [{'seconds': 0.1, 'nodes': 100}, {'seconds': 0.5, 'nodes': 900}]
                    summary = comparison.summarize(rows, single)
                    self.assertAlmostEqual(summary['sgm_time'], expected[0])
                    self.assertAlmostEqual(summary['sgm_nodes'], expected[1])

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
        with patch.object(tuning, 'get_env_for_theta', return_value={}), \
             patch.object(tuning, 'get_random_symmetry', side_effect=lambda clue: clue), \
             patch.object(tuning, 'evaluate_subset', return_value=([0.1, 0.5], [100, 900])):
            evaluator = tuning.make_loss_evaluator_s9({'s9_train': ['a', 'b']}, 2, 1, True, False)
            loss_time, loss_nodes, stats = evaluator([])
        self.assertAlmostEqual(loss_time, mean_log_shifted([0.1, 0.5], 1.0, 0.1))
        self.assertAlmostEqual(loss_nodes, mean_log_shifted([100, 900], 120000, 20000))
        self.assertAlmostEqual(stats[0], shifted_geo_mean([0.1, 0.5], 1.0))

    def test_training_timeout_charges_par4_in_standalone_and_stdin_modes(self):
        from unittest.mock import MagicMock
        import subprocess
        binary = patch.object(tuning, 'BIN_NATIVE', 'solver')
        binary.start()
        self.addCleanup(binary.stop)
        with patch.object(tuning.subprocess, 'Popen') as popen:
            proc = popen.return_value
            proc.communicate.side_effect = [subprocess.TimeoutExpired('solver', 10), ('', '')]
            elapsed, nodes = tuning.run_solver_instance({}, '-s 1', 'clue')
            self.assertEqual((elapsed, nodes), (40.0, 100000))
        with patch.object(tuning, 'read_with_timeout', return_value=None), \
             patch.object(tuning.subprocess, 'Popen') as popen:
            proc = popen.return_value
            proc.stdin = MagicMock()
            results = tuning._run_opt_group_stdin({}, '-s 1', [(0, 'clue')])
            self.assertEqual(results, [(0, 40.0, 100000)])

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
        key, other = 'WEIGHT_TOTAL_SCALE_S8', 'LOOKAHEAD_ENTROPY_WEIGHT_S8'
        metadata = {'size': 8, 'tune_mode': 'math', 'defaults': {key: 100, other: 0.05},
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
        args = argparse.Namespace(size=8, tune_mode='math', seed=42, log=None, batch_size=None)
        parameters = [('X', 0, 10, 2, int, 0.5)]
        metadata = build_run_metadata(args, {'train': ['a', 'b']}, parameters, {'X'}, 2, {'X': 2})
        self.assertEqual(metadata['seed'], 42)
        self.assertEqual(metadata['defaults'], {'X': 2})
        self.assertEqual(metadata['datasets']['train'], clue_identity(['a', 'b']))
        self.assertNotEqual(clue_identity(['a', 'b']), clue_identity(['b', 'a']))
        self.assertIn('python_scripts/spsa_tune.py', metadata['source_sha256'])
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
        args = argparse.Namespace(seed=42, max_workers=1, log=None, size=8,
                                  iterations=1, no_compare=True)
        with patch.object(tuning, 'parse_args', return_value=args), \
             patch.object(tuning, 'load_datasets', return_value={}), \
             patch.object(tuning, 'native_binary', return_value='solver'), \
             patch.object(tuning, 'run_spsa', side_effect=lambda *args: observed.append(random.random())), \
             redirect_stdout(io.StringIO()):
            tuning.main()
            tuning.main()
        self.assertEqual(observed[0], observed[1])

    def test_optimizer_saves_analyzable_winner_with_original_defaults(self):
        args = argparse.Namespace(size=8, tune_mode='math', seed=42, log=None,
                                  batch_size=2, iterations=1, alpha=0.0, gamma=0.0,
                                  perturb=0.03, lr=0.0001, beta=0.9,
                                  grad_clip=2.5, mom_clip=1.5, stdin=True,
                                  enumeration_only=False)
        path = self.directory / 'integrated.txt'
        with patch.object(tuning, 'resolve_winners_filename', return_value=str(path)), \
             patch.object(tuning, 'build_loss_evaluator', return_value=lambda theta: (1, 1, (0.1, 100, 0.2, 200))), \
             patch.object(tuning, 'RUN_METADATA', None), redirect_stdout(io.StringIO()):
            tuning.run_spsa(args, {'s8_train': ['clue'], 's8_val': ['other']}, 1)
        sidecar = json.loads(path.with_suffix('.json').read_text())
        self.assertTrue(sidecar['complete'])
        self.assertEqual(sidecar['seed'], 42)
        self.assertEqual(sidecar['sgm_shifts']['enumeration'], {'time': 2.0, 'nodes': 100000.0})
        size, mode, _ = analysis.parse_run_file(path)
        self.assertEqual((size, mode), (8, 'math'))
        report = analysis.analyze_files([str(path)])[0]
        self.assertEqual(len(report['parameters']),
                         len(tuning.get_active_param_names('math', 8)))
        self.assertEqual(report['baseline_source'], 'run metadata')

    def test_balanced_order_fixed_workers_and_persistent_records(self):
        def fake_batch(binary, options, clues, env, **kwargs):
            return [{'index': i, 'clue': clue, 'seconds': 1 if binary == 'baseline' else 0.9,
                     'nodes': 100, 'solutions': 1, 'status': 'ok'} for i, clue in enumerate(clues)]
        records = self.directory / 'instances.jsonl'
        with patch.object(comparison, 'measure_batch', side_effect=fake_batch) as measured, \
             redirect_stdout(io.StringIO()):
            reports = comparison.run_comparison(
                [('dataset', '-s 1', ['a', 'b'])], 'baseline', 'optimized',
                size=9, max_workers=2, repeats=2, records_path=str(records))
        self.assertEqual([call.args[0] for call in measured.call_args_list],
                         ['baseline', 'optimized', 'optimized', 'baseline'])
        self.assertTrue(all(call.kwargs['workers'] == 2 for call in measured.call_args_list))
        self.assertTrue(reports[0]['valid'])
        self.assertAlmostEqual(reports[0]['summary']['total_time']['diff_pct'], -10)
        self.assertEqual(reports[0]['sgm_shifts'], (1.0, 120000.0))
        self.assertEqual(len(records.read_text().splitlines()), 8)
        self.assertTrue((self.directory / 'instances_summary.json').exists())

    def test_optional_work_predictions_are_separate_from_native_timing(self):
        from unittest.mock import MagicMock
        from comparison_measurements import parse_output
        from calibrate_work import COUNTER_NAMES
        from work_model_export import FORMAT, FORMAT_VERSION
        model = {
            "format": FORMAT, "format_version": FORMAT_VERSION,
            "fit": "pooled", "counter_schema": "v1",
            "intercept_seconds": 0.001,
            "seconds_per_count": {name: 1e-9 for name in COUNTER_NAMES}}
        counters = " ".join(f"{name}={4 if name == 'assignment' else 0}"
                            for name in COUNTER_NAMES)
        lines = [
            f"WORK_COUNTERS v1 solutions=1 nodes=42 {counters}\n",
            "Solutions found: 1\n", "Nodes visited: 42\n"]
        parsed = parse_output(lines, 0.02, model=model)
        self.assertEqual(parsed["status"], "ok")
        self.assertAlmostEqual(parsed["predicted_seconds"], 0.001000004)
        # A missing summary field violates the shared standalone/stdin
        # output contract, even if WORK_COUNTERS contains that value.
        stdin_lines = [lines[0], lines[2], "--- END_OF_INSTANCE ---\n"]
        stdin_parsed = parse_output(stdin_lines, 0.02, model=model)
        self.assertEqual(stdin_parsed["status"], "error")
        self.assertIn("Missing Solutions found",
                      stdin_parsed["prediction_error"])
        invalid_lines = [lines[0], "Solutions found: 2\n", lines[2]]
        invalid = parse_output(invalid_lines, 0.02, model=model)
        self.assertEqual(invalid["status"], "error")
        self.assertIn("solutions disagree", invalid["prediction_error"])

        def batch(binary, options, clues, env, **kwargs):
            predicted = kwargs.get("model") is not None
            result = []
            for i, clue in enumerate(clues):
                optimized = env.get("EXPERIMENT_ARM") == "optimized"
                value = 0.9 if optimized else 1.0
                item = dict(index=i, clue=clue, status="ok",
                            seconds=value, nodes=42, solutions=1)
                if predicted:
                    item["predicted_seconds"] = 0.008 if optimized else 0.01
                result.append(item)
            return result
        with patch.object(comparison, "measure_batch", side_effect=batch), \
             patch.object(comparison, "default_environment",
                          return_value={"EXPERIMENT_ARM": "baseline"}), \
             redirect_stdout(io.StringIO()):
            report = comparison.evaluate_set(
                ["a", "b"], "-s 1", "sample", "baseline", "optimized",
                tuned_env={"EXPERIMENT_ARM": "optimized"},
                work_model=model, repeats=2, size=9)
        self.assertTrue(report["valid"])
        work = report["work_prediction"]
        self.assertEqual(work["valid_pairs"], 2)
        self.assertLess(work["change_pct"], 0)
        self.assertAlmostEqual(report["summary"]["total_time"]["diff_pct"], -10)

    @unittest.skipUnless(shutil.which("gcc"), "gcc required for actual CLI test")
    def test_stdin_and_standalone_outputs_match_including_solution_grids(self):
        """Both CLI modes must emit byte-identical per-instance stdout.

        A streaming process can solve multiple puzzles in one invocation.
        Its sole output addition is the end-of-instance delimiter.
        """
        clue_path = ROOT / "puzzle_bank/spsa_datasets/size9_val.txt"
        clues = [line.strip().strip('"') for line in
                 clue_path.read_text(encoding="utf-8").splitlines()[:2]]
        n = 7
        empty_constraints = " ".join(["0"] * (4 * n))
        completed_grid = " ".join(
            str((row + col) % n + 1)
            for row in range(n) for col in range(n))
        cases = [
            ("1", [(clues[0],), (clues[1],), (clues[0],)]),
            ("0", [(empty_constraints, completed_grid),
                   (empty_constraints, completed_grid)]),
        ]
        with tempfile.TemporaryDirectory() as directory:
            for instrument in (False, True):
                executable = Path(directory) / (
                    "solver_work" if instrument else "solver_native")
                flags = ["-DWORK_INSTRUMENTED"] if instrument else []
                built = link_harness(ROOT / "src/main.c", executable,
                                     flags=flags)
                self.assertEqual(built.returncode, 0, built.stderr)
                for limit, inputs in cases:
                    with self.subTest(instrument=instrument, limit=limit):
                        outputs = []
                        for tokens in inputs:
                            standalone = subprocess.run(
                                [str(executable), "-s", limit, *tokens],
                                capture_output=True, text=True,
                                check=True, timeout=30)
                            outputs.append(standalone.stdout)
                            self.assertIn("Solutions found: ", standalone.stdout)
                            self.assertIn("Nodes visited: ", standalone.stdout)
                            self.assertIn("Main nodes visited: ", standalone.stdout)
                            self.assertEqual(
                                "WORK_COUNTERS v1" in standalone.stdout,
                                instrument)
                        stdin_input = "".join(
                            " ".join(f'"{token}"' for token in tokens) + "\n"
                            for tokens in inputs)
                        streamed = subprocess.run(
                            [str(executable), "-s", limit, "--stdin"],
                            input=stdin_input, capture_output=True, text=True,
                            check=True, timeout=60)
                        delimiter = "--- END_OF_INSTANCE ---\n"
                        self.assertEqual(streamed.stdout,
                                         delimiter.join(outputs) + delimiter)
                        # Grids are actual rows of solver values, not merely
                        # completion notifications or work counters.
                        self.assertRegex(outputs[0], r"(?m)^[1-9](?: [1-9]){6,8}$")
                        if limit == "0":
                            self.assertIn(
                                "1 2 3 4 5 6 7\n", outputs[0])
                        self.assertEqual(outputs[0], outputs[-1]
                                         if limit == "1" else outputs[1])

    @unittest.skipUnless(shutil.which("gcc"), "gcc required for actual work-output test")
    def test_real_instrumented_stdin_comparison_produces_predictions(self):
        """Compile the real instrumented C solver, not a mocked WORK record.

        Catch mode-dependent CLI/stdin output discrepancies before users
        spend hours tuning and discover all comparisons were discarded.
        """
        from tuning_work_runtime import DEFAULT_MODEL, load_model
        from comparison_measurements import measure_batch
        model, _ = load_model(DEFAULT_MODEL)
        clue_path = ROOT / "puzzle_bank/spsa_datasets/size9_val.txt"
        clue = clue_path.read_text(encoding="utf-8").splitlines()[0].strip('"')
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "real_instrumented_solver"
            built = link_harness(ROOT / "src/main.c", executable,
                                 flags=["-DWORK_INSTRUMENTED"])
            self.assertEqual(built.returncode, 0, built.stderr)
            fields = ("Max solutions", "Solutions found", "Nodes visited",
                      "Main nodes visited", "Pruning runs")
            def field_summary(output):
                return [line for line in output.splitlines()
                        if line.startswith(tuple(label + ": " for label in fields))]
            standalone = subprocess.run(
                [str(executable), "-s", "1", clue],
                capture_output=True, text=True, timeout=20.0, check=True)
            stdin = subprocess.run(
                [str(executable), "-s", "1", "--stdin"], input=f'"{clue}"\n',
                capture_output=True, text=True, timeout=20.0, check=True)
            self.assertEqual(field_summary(standalone.stdout),
                             field_summary(stdin.stdout))
            self.assertEqual(len(field_summary(stdin.stdout)), len(fields))
            self.assertNotIn("--- END_OF_INSTANCE ---", standalone.stdout)
            self.assertIn("--- END_OF_INSTANCE ---", stdin.stdout)
            for use_stdin in (True, False):
                with self.subTest(stdin=use_stdin):
                    rows = measure_batch(
                        str(executable), "-s 1", [clue], {},
                        workers=1, use_stdin=use_stdin, warmup=0,
                        timeout=20.0, model=model)
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0]["status"], "ok", rows[0])
                    self.assertGreater(rows[0]["predicted_seconds"], 0)
                    self.assertIsInstance(rows[0]["solutions"], int)
                    self.assertIsInstance(rows[0]["nodes"], int)
            with redirect_stdout(io.StringIO()):
                reports = comparison.run_comparison(
                    [("size9", "-s 1", [clue])],
                    str(executable), str(executable),
                    max_workers=1, repeats=2, warmup=0, timeout=20.0,
                    size=9, report_work_prediction=True,
                    work_model_path=DEFAULT_MODEL,
                    work_binary=str(executable),
                    records_path=str(self.directory / "real_work.jsonl"))
            self.assertEqual(len(reports), 1)
            self.assertTrue(reports[0]["valid"])
            predicted = reports[0]["work_prediction"]
            self.assertEqual(predicted["valid_pairs"], 1, predicted)
            self.assertEqual(predicted["failures"],
                             {"Baseline": 0, "Optimized": 0})
            self.assertIsNotNone(predicted["shifted_geo_mean_seconds"])

    def test_comparison_infers_compact_and_delimited_clue_sizes(self):

        for clue in ('1' * 28, ' '.join(['1'] * 32), ','.join(['1'] * 36)):
            with self.subTest(clue=clue):
                row = {'index': 0, 'clue': clue, 'seconds': 1, 'nodes': 100,
                       'solutions': None, 'status': 'ok'}
                with patch.object(comparison, 'measure_batch', return_value=[row]):
                    report = comparison.evaluate_set(
                        [clue], '-s 1', 'dataset', 'base', 'opt', log_print=lambda *args: None)
                self.assertIn(report['size'], (7, 8, 9))
                self.assertEqual(report['sgm_shifts'], get_sgm_shifts(report['size']))

    def test_failures_and_solution_mismatches_invalidate_comparison(self):
        for status, solutions in [('error', 1), ('ok', 2)]:
            with self.subTest(status=status, solutions=solutions):
                def fake_batch(binary, *args, **kwargs):
                    return [{'index': 0, 'clue': 'a', 'seconds': 1, 'nodes': 100,
                             'solutions': solutions if binary == 'optimized' else 1,
                             'status': status if binary == 'optimized' else 'ok'}]
                with patch.object(comparison, 'measure_batch', side_effect=fake_batch):
                    report = comparison.evaluate_set(
                        ['a'], '-s 1', 'dataset', 'baseline', 'optimized',
                        size=8, log_print=lambda *args: None)
                self.assertFalse(report['valid'])
                self.assertNotIn('summary', report)

    def fake_solver(self):
        script = self.directory / 'solver'
        script.write_text('''#!/usr/bin/env python3
import sys, time

def solve(clue, stdin):
    if 'timeout' in clue:
        time.sleep(1)
    if 'limited' in clue:
        print('SEARCH_STATUS timeout')
    elif 'complete' in clue:
        print('SEARCH_STATUS complete')
    if 'bad' not in clue:
        print('Nodes visited: 123')
        print('Solutions found: 1')
    if stdin:
        print('--- END_OF_INSTANCE ---')
    sys.stdout.flush()

if '--stdin' in sys.argv:
    for line in sys.stdin:
        solve(line, True)
else:
    solve(sys.argv[-1], False)
''')
        script.chmod(0o755)
        return str(script)

    def test_subprocess_modes_retain_failures_and_restart_stdin_workers(self):
        binary = self.fake_solver()
        for stdin in (True, False):
            with self.subTest(stdin=stdin):
                rows = measure_batch(binary, '-s 1', ['ok', 'bad', 'ok', 'timeout', 'ok'],
                                     None, workers=1, use_stdin=stdin, warmup=0, timeout=0.5)
                self.assertEqual([row['status'] for row in rows], ['ok', 'error', 'ok', 'timeout', 'ok'])
                self.assertEqual([row['index'] for row in rows], list(range(5)))
                self.assertIsNone(rows[3]['nodes'])
                self.assertEqual(rows[-1]['nodes'], 123)

    def test_solver_side_timeout_not_counted_as_success(self):
        binary = self.fake_solver()
        for stdin in (True, False):
            with self.subTest(stdin=stdin):
                rows = measure_batch(binary, '-s 1', ['limited', 'complete'],
                                     None, workers=1, use_stdin=stdin, warmup=0)
                self.assertEqual([row['status'] for row in rows], ['timeout', 'ok'])
                self.assertIsNone(rows[0]['nodes'])
                self.assertIsNone(rows[0]['solutions'])

    def test_baseline_environment_removes_inherited_tuning_overrides(self):
        key = 'WEIGHT_TOTAL_SCALE_S8'
        with patch.dict('os.environ', {key: '999', 'CUSTOM_SPSA_TEST': 'preserve',
                                       'SOLVER_CPU_TIMEOUT': '1', 'SOLVER_MAIN_NODE_LIMIT': '1'}):
            env = comparison.default_environment()
        self.assertNotIn(key, env)
        self.assertNotIn('SOLVER_CPU_TIMEOUT', env)
        self.assertNotIn('SOLVER_MAIN_NODE_LIMIT', env)
        self.assertEqual(env['CUSTOM_SPSA_TEST'], 'preserve')

    def test_standalone_winners_default_to_the_override_build(self):
        winners = self.directory / 'winners.txt'
        winners.write_text('#define WEIGHT_TOTAL_SCALE_S8 123\n')
        cases = [(['--winners', str(winners)], 'override_solver'),
                 (['--winners', str(winners), '--tunable', 'custom'], 'custom'),
                 ([], comparison.BIN_TUNABLE)]
        for extra, expected in cases:
            with self.subTest(extra=extra), \
                 patch.object(sys, 'argv', ['compare', '--size', '7', *extra]), \
                 patch.object(comparison, 'default_validation_tasks',
                              return_value=([('Size 7', '-s 1', ['clue'])], [])), \
                 patch.object(tuning, 'native_binary', return_value='override_solver'), \
                 patch.object(comparison, 'run_comparison', return_value=[]) as run, \
                 patch('os.path.exists', side_effect=lambda path: str(path) == str(winners)), \
                 redirect_stdout(io.StringIO()):
                comparison.main()
            self.assertEqual(run.call_args.args[2], expected)
            tuned_env = run.call_args.args[3]
            self.assertEqual(tuned_env and tuned_env['WEIGHT_TOTAL_SCALE_S8'],
                             '123' if extra else None)

    def test_fetch_preserves_multiple_winners_and_metadata_without_collisions(self):
        api = Mock()
        kaggle = types.ModuleType('kaggle')
        kaggle.api = api
        requests = types.ModuleType('requests')
        requests.RequestException = type('RequestException', (Exception,), {})
        spec = importlib.util.spec_from_file_location('fetch_test', SCRIPTS / 'fetch_kaggle_runs.py')
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'kaggle': kaggle, 'requests': requests}):
            spec.loader.exec_module(module)
        files = [types.SimpleNamespace(file_name=f'scratch/winners_s8_{i}.{ext}', url=f'{i}-{ext}')
                 for i in range(2) for ext in ('txt', 'json')]
        destination = str(self.directory / 'run_{index}.txt')
        with patch.object(module, 'get_latest_version_number', return_value=10), \
             patch.object(module, 'list_version_output_files', return_value=files), \
             patch.object(module, 'download_file') as downloaded, \
             patch.object(sys, 'argv', ['fetch', '--versions', '10', '--dest', destination]), \
             redirect_stdout(io.StringIO()):
            module.main()
        paths = [call.args[1] for call in downloaded.call_args_list]
        self.assertEqual(len(paths), 4)
        self.assertEqual(len(set(paths)), 4)
        self.assertEqual(sum(path.endswith('.json') for path in paths), 2)


if __name__ == '__main__':
    unittest.main()
