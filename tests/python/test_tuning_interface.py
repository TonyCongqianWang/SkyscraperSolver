"""SPSA, sweep and the post-tuning comparison on the real Python interface.

Uses tiny generated puzzle databases and workers=0 / workers=1 runners. The
module skips when the interface libraries are not built
(python -m skyscraper_native.build).
"""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
from tuning_data import SKIP_REASON, libraries_built, make_databases  # noqa: E402

if not libraries_built():
    pytest.skip(SKIP_REASON, allow_module_level=True)

from skyscraper_native import Status  # noqa: E402
from skyscraper_native.runner import InterfaceRunner  # noqa: E402
from skyscraper_tools.puzzle_data import PuzzleBatch  # noqa: E402
import skyscraper_tools.benchmarking.compare_performance as comparison  # noqa: E402
import skyscraper_tools.tuning.spsa_tune as tuning  # noqa: E402
import skyscraper_tools.tuning.sweep_tune as sweep  # noqa: E402
from skyscraper_tools.tuning.tuning_objective import TIME_NODES, WORK  # noqa: E402
from skyscraper_tools.tuning.tuning_work_runtime import (DEFAULT_MODEL, BadStatusError, TuningEvaluator,  # noqa: E402
                                 WatchdogError, database_identity, load_model,
                                 open_database, refs_identity)

PARAMETER = 'WEIGHT_TOTAL_SCALE_LE7'
# Its default lies inside its range, so a sweep can step both ways.
SWEPT = 'SEL_POWER_CELL_LE7'


def spsa_args(**overrides):
    values = dict(size=7, tune_mode='math', seed=5, log=None, batch_size=12, iterations=1,
                  alpha=0.0, gamma=0.0, perturb=0.03, lr=0.01, directions=2, objective=WORK, max_solutions=2,
                  comparison_count=2000, compare_train=True)
    values.update(overrides)
    return argparse.Namespace(**values)


class TuningInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        cls.temporary = tempfile.TemporaryDirectory(dir=ROOT / 'scratch')
        cls.data = make_databases(Path(cls.temporary.name) / 'data')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=ROOT / 'scratch')
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def database(self, group='le7'):
        db = open_database(self.data / f'{group}.sqlite')
        self.addCleanup(db.close)
        return db

    def evaluator(self, objective=WORK, workers=0, **options):
        evaluator = TuningEvaluator(objective, workers=workers, **options)
        self.addCleanup(evaluator.close)
        return evaluator

    def run_spsa(self, evaluator, args):
        path = self.folder / f'winner_{len(list(self.folder.iterdir()))}.txt'
        random.seed(args.seed)
        with patch.object(tuning, 'resolve_winners_filename', return_value=str(path)), \
             patch.object(tuning, 'RUN_METADATA', None), redirect_stdout(io.StringIO()):
            db = self.database()
            result = tuning.run_spsa(args, evaluator, db, 1, database_identity(db))
        return result, json.loads(path.with_suffix('.json').read_text())

    # -- SPSA --------------------------------------------------------------

    def test_seeded_spsa_iteration_on_work_tunable_is_deterministic(self):
        args = spsa_args()
        first, metadata = self.run_spsa(self.evaluator(WORK, workers=0), args)
        second, _ = self.run_spsa(self.evaluator(WORK, workers=1), args)
        # Predicted work does not depend on the worker count or timing.
        self.assertEqual(first.theta, second.theta)
        self.assertEqual(refs_identity(first.train_refs), refs_identity(second.train_refs))
        self.assertNotEqual(first.theta, tuning.project_constraints(tuning.get_default_theta()))
        evaluation = metadata['evaluation']
        self.assertEqual(evaluation['variant'], 'work_tunable')
        self.assertEqual(evaluation['max_solutions'], 2)
        self.assertEqual(evaluation['work_model_sha256'], load_model(DEFAULT_MODEL)[1])
        self.assertEqual(evaluation['build_info']['variant'], 'work_tunable')
        self.assertEqual(evaluation['time_budget_seconds']['7'], 0.05)
        self.assertEqual(evaluation['timeout_penalty'], 4.0)
        self.assertEqual(metadata['datasets']['train']['group'], 'le7')
        self.assertEqual(metadata['datasets']['train']['seed'], 11)
        # Two evaluations (+/-) of each of two directions, 6 puzzles each.
        self.assertEqual(metadata['evaluations'][0]['rows'], 24)
        self.assertEqual(metadata['timeouts_total'], metadata['evaluations'][0]['timeouts'])
        # The first 10% of the 12-puzzle panel goes to the comparison.
        self.assertEqual(sum(len(r) for r in first.train_refs.values()), 2)

    def test_seeded_spsa_iteration_on_native_tunable(self):
        args = spsa_args(objective=TIME_NODES, seed=9)
        result, metadata = self.run_spsa(self.evaluator(TIME_NODES, workers=1), args)
        self.assertEqual(metadata['evaluation']['variant'], 'native_tunable')
        self.assertEqual(metadata['evaluation']['time_measure'], 'elapsed_seconds_setup_plus_solve')
        self.assertEqual(metadata['evaluation']['time_budget_clock'], 'wall clock (row_timeout)')
        self.assertIsNone(metadata['evaluation']['work_model_sha256'])
        self.assertEqual(metadata['objective_mode'], TIME_NODES)
        self.assertEqual(len(result.theta), len(tuning.PARAM_METADATA))
        self.assertTrue(all(0.0 <= value <= 1.0 for value in result.theta))

    def test_spsa_main_end_to_end_with_comparison(self):
        log = self.folder / 'spsa.log'
        path = self.folder / 'winners.txt'
        argv = ['--size', '7', '--tune-mode', 'math', '--iterations', '1', '--batch-size', '20',
                '--directions', '2', '--max-workers', '1', '--data-dir', str(self.data),
                '--seed', '17', '--comparison-count', '26', '--log', str(log),
                '--report-work-prediction', '--compare-train']
        with patch.object(tuning, 'resolve_winners_filename', return_value=str(path)), \
             redirect_stdout(io.StringIO()):
            tuning.main(argv)
        metadata = json.loads(path.with_suffix('.json').read_text())
        self.assertTrue(metadata['complete'])
        self.assertEqual(metadata['seed'], 17)
        self.assertEqual(metadata['comparison_status'], 'complete')
        for name in ('train', 'val'):
            reports = json.loads(Path(metadata['comparison_summaries'][name]).read_text())
            self.assertTrue(reports and all(r['valid'] for r in reports))
            for report in reports:
                self.assertEqual(report['max_solutions'], 2)
                self.assertEqual(report['build_info']['variant'], 'native_tunable')
                self.assertEqual(report['dataset']['database']['group'], 'le7')
                self.assertIsNotNone(report['work_prediction'])
        val = json.loads(Path(metadata['comparison_summaries']['val']).read_text())
        self.assertEqual(sorted(r['size'] for r in val), [5, 6, 7])
        self.assertEqual(sum(r['dataset']['refs']['count'] for r in val), 26)
        self.assertIn('Timeouts: ', log.read_text())

    # -- sweep -------------------------------------------------------------

    def test_sweep_candidate_evaluation_on_the_interface(self):
        db = self.database()
        panels = sweep.sample_panels({7: db}, [7], {7: 26}, random.Random(3))
        objective = sweep.PanelObjective(panels, self.evaluator(WORK), WORK, 2, names=[SWEPT])
        values = sweep.default_values()
        start = objective(values, [7])[7]
        self.assertEqual(objective(values, [7])[7], start)  # deterministic
        self.assertEqual(start['rows'], 26)
        final, results, history = sweep.coordinate_sweep(
            values, [SWEPT], [7], objective, random.Random(1), .03,
            log=lambda *_: None, multipliers=(-1, 0, 1))
        self.assertEqual(len(history[0]['trials']), 3)
        self.assertEqual(results[7]['score'], min(t['score'] for t in history[0]['trials']))
        self.assertEqual(objective.rows, 26 * 5)  # two checks, the start and two candidates
        best = min(history[0]['trials'], key=lambda t: t['score'])
        self.assertEqual(final[SWEPT], best['value'])

    # -- budgets and statuses -------------------------------------------------

    def test_work_timeouts_are_charged_budget_times_penalty(self):
        db = self.database('s9')
        batch = db.materialize(db.refs('train', 9, 0, 8))
        evaluator = self.evaluator(WORK, work_timeout=1e-6, timeout_penalty=3.0)
        evaluation = evaluator.evaluate(batch)
        # The model intercept alone exceeds 1e-6 s: every row times out.
        self.assertEqual(evaluation.timeouts, len(batch))
        self.assertTrue(np.allclose(evaluation.seconds, 3e-6))
        self.assertEqual(evaluation.counts(), {'rows': 8, 'timeouts': 8, 'limits': 0})

    def test_node_limit_timeouts_are_charged_in_nodes_time(self):
        db = self.database('s9')
        batch = db.materialize(db.refs('train', 9))
        free = self.evaluator(TIME_NODES).evaluate(batch)
        limited_evaluator = self.evaluator(TIME_NODES, main_node_limit=1, row_timeout=0.5)
        with InterfaceRunner('native_tunable', workers=0) as runner:
            raw = runner.run(batch.clues, givens=batch.givens, max_solutions=2,
                             main_node_limit=1)
        timed_out = raw.status == Status.TIMEOUT
        self.assertTrue(timed_out.any())
        limited = limited_evaluator.evaluate(batch)
        self.assertEqual(limited.timeouts, int(timed_out.sum()))
        self.assertTrue(np.all(limited.seconds[timed_out] == 2.0))
        self.assertTrue(np.all(limited.nodes[timed_out] == 4.0 * raw.nodes[timed_out]))
        self.assertEqual(free.timeouts, 0)
        self.assertEqual(limited.limits + limited.timeouts
                         + int((raw.status == Status.COMPLETE).sum()), len(batch))

    def test_watchdog_aborts_the_work_objective(self):
        db = self.database('s9')
        batch = db.materialize(db.refs('train', 9))
        evaluator = self.evaluator(WORK)
        # Rows stopped far below the work budget, as by the wall-clock watchdog.
        run = evaluator.runner.run
        evaluator.runner.run = lambda *args, **options: run(
            *args, **{**options, 'main_node_limit': 1})
        with self.assertRaisesRegex(WatchdogError, 'watchdog'):
            evaluator.evaluate(batch)

    def test_unscorable_statuses_raise(self):
        db = self.database()
        batch = db.materialize(db.refs('train', 5, 0, 3))
        clues = batch.clues.copy()
        clues[1, 0] = 9  # a clue above the size is INVALID
        broken = PuzzleBatch(size=5, refs=batch.refs, clues=clues, givens=batch.givens,
                             solution=batch.solution, shown_clues=batch.shown_clues,
                             shown_givens=batch.shown_givens)
        with self.assertRaisesRegex(BadStatusError, 'INVALID'):
            self.evaluator(TIME_NODES).evaluate(broken)

    # -- comparison ------------------------------------------------------------

    def test_comparison_round_with_timeouts_and_records(self):
        db = self.database('s9')
        tasks = comparison.database_tasks(db, 'val', 10, 0)
        records = self.folder / 'records.jsonl'
        with InterfaceRunner('native_tunable', workers=0) as runner, redirect_stdout(io.StringIO()):
            run = runner.run  # a node limit stands in for the timeout
            runner.run = lambda *args, **options: run(*args, **{**options, 'main_node_limit': 2})
            reports = comparison.run_comparison(
                runner, tasks, {'WEIGHT_TOTAL_SCALE_S9': 3000.0}, repeats=2, warmup=1,
                timeout=1e-9, timeout_penalty=4.0, records_path=str(records))
        self.assertEqual(len(reports), 1)
        report = reports[0]
        self.assertTrue(report['valid'])
        self.assertEqual((report['timeout'], report['timeout_penalty']), (1e-9, 4.0))
        rows = [json.loads(line) for line in records.read_text().splitlines()]
        self.assertEqual(len(rows), 2 * 2 * 10)
        timeouts = [r for r in rows if r['status'] == 'timeout']
        self.assertTrue(timeouts)
        self.assertTrue(all(r['scored_seconds'] == 4e-9 and r['raw_status'] == 'TIMEOUT'
                            for r in timeouts))
        self.assertEqual(sum(r['status'] == 'timeout' for r in rows if r['arm'] == 'Baseline'
                             and r['repeat'] == 1),
                         report['rounds'][0]['failures']['Baseline']['timeout'])
        self.assertEqual(report['dataset']['subset_seed'], 0)
        self.assertEqual(report['dataset']['database']['group'], 's9')
        summary = json.loads(records.with_name('records_summary.json').read_text())
        self.assertEqual(summary[0]['label'], report['label'])

    def test_post_tuning_comparison_uses_train_head_and_val_subset(self):
        db = self.database()
        args = argparse.Namespace(size=7, seed=1, log=str(self.folder / 'run.log'), max_workers=1,
                                  comparison_count=26, comparison_seed=0, comparison_repeats=2,
                                  comparison_warmup=0, comparison_timeout=10.0,
                                  comparison_timeout_penalty=4.0, comparison_win_tolerance=.1,
                                  max_solutions=2, work_model=DEFAULT_MODEL)
        train_refs = {7: db.refs('train', 7, 0, 3)}
        with redirect_stdout(io.StringIO()):
            paths = tuning.run_post_tuning_comparison(args, db, database_identity(db), train_refs,
                                                      {PARAMETER: 3000.0})
        train = json.loads(Path(paths['train']).read_text())
        val = json.loads(Path(paths['val']).read_text())
        self.assertEqual([r['dataset']['refs']['count'] for r in train], [3])
        self.assertEqual(train[0]['dataset']['split'], 'train')
        self.assertEqual({r['size']: r['dataset']['refs']['count'] for r in val}, {5: 4, 6: 7, 7: 15})
        self.assertTrue((self.folder / 'run_val.log').is_file())
        self.assertTrue(Path(paths['val']).name.startswith('run_val_instances'))
        # Without training refs (no --compare-train) only val is compared.
        args.log = str(self.folder / 'val_only.log')
        with redirect_stdout(io.StringIO()):
            paths = tuning.run_post_tuning_comparison(args, db, database_identity(db), {},
                                                      {PARAMETER: 3000.0})
        self.assertEqual(set(paths), {'val'})

    def test_comparison_cli_on_a_database(self):
        winners = self.folder / 'winners.txt'
        winners.write_text(f'#define {PARAMETER} 3000\n')
        records = self.folder / 'cli.jsonl'
        with redirect_stdout(io.StringIO()):
            status = comparison.main(['--database', str(self.data / 'le7.sqlite'), '--size', '6',
                                      '--count', '6', '--max-workers', '1', '--winners',
                                      str(winners), '--records', str(records), '--warmup', '0'])
        self.assertEqual(status, 0)
        report = json.loads(records.with_name('cli_summary.json').read_text())[0]
        self.assertEqual((report['size'], report['dataset']['refs']['count']), (6, 6))
        self.assertEqual(report['metadata']['tuned_parameters'], {PARAMETER: 3000.0})
        with self.assertRaisesRegex(FileNotFoundError, 'puzzle_data generate'):
            open_database(self.folder / 'missing.sqlite')

    # -- data --------------------------------------------------------------------

    def test_panel_sampling_is_determined_by_the_seed(self):
        db = self.database()
        first = tuning.sample_training_panel(db, 26, random.Random(7))
        again = tuning.sample_training_panel(db, 26, random.Random(7))
        other = tuning.sample_training_panel(db, 26, random.Random(8))
        # Sizes in the 1:2:4 ratio of their loss weights (largest remainder).
        self.assertEqual({s: len(b) for s, b in first.items()}, {5: 4, 6: 7, 7: 15})
        self.assertEqual(refs_identity({s: b.refs for s, b in first.items()}),
                         refs_identity({s: b.refs for s, b in again.items()}))
        self.assertNotEqual(refs_identity({s: b.refs for s, b in first.items()}),
                            refs_identity({s: b.refs for s, b in other.items()}))
        for size, batch in first.items():
            self.assertEqual(batch.size, size)
            self.assertTrue(np.array_equal(batch.clues, again[size].clues))
        head = tuning.PanelHead(4)
        head.add(first)
        head.add(again)  # repeats are not added twice, and the cap holds
        self.assertEqual(head.count, 4)
        identity = database_identity(db)
        self.assertEqual((identity['group'], identity['seed'], identity['format_version']),
                         ('le7', 11, 3))


if __name__ == '__main__':
    unittest.main()
