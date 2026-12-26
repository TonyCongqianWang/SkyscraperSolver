#!/usr/bin/env python3
"""Compare tuned parameters against the defaults on the Python interface.

Both arms run on the same native_tunable library: the baseline with the
compiled-in defaults, the optimized arm with ``parameters=tuned``. Puzzles
come from a puzzle database split (val by default). Each comparison runs
balanced AB/BA rounds with warmup, times every row with timing=True
(setup_ns + solve_ns, elapsed monotonic native time; the workers are pinned to
one CPU each to reduce noise) under the runner's wall-clock row_timeout, charges timeouts ``timeout * penalty`` and
writes every row to a JSONL file.

    python -m skyscraper_tools.benchmarking.compare_performance --size 9 --winners scratch/spsa_winners_s9_0.txt
    python -m skyscraper_tools.benchmarking.compare_performance --database puzzle_bank/tuning_data/le7.sqlite \\
        --split val --count 10000 --winners scratch/sweep_winners_math7_0.txt

Run it with a __main__ guard (as here): the runner's workers use spawn.
"""
import argparse
from contextlib import ExitStack
from collections import Counter
import json
import os
from pathlib import Path
import sys

import numpy as np

from skyscraper_tools.repository import ROOT

ROOT_DIR = str(ROOT)

from skyscraper_tools.benchmarking.comparison_measurements import measure_batch, predict_batch  # noqa: E402
from skyscraper_tools.benchmarking.comparison_statistics import (DEFAULT_TIMEOUT, DEFAULT_TIMEOUT_PENALTY,  # noqa: E402
                                   DEFAULT_WIN_TOLERANCE, charged_seconds,
                                   validate_policy, round_statistics, print_summary)
from skyscraper_native.param_metadata import PARAM_METADATA, FROZEN_PARAMS  # noqa: E402
from skyscraper_tools.tuning.spsa_metrics import get_sgm_shifts, shifted_geo_mean, size_group  # noqa: E402
from skyscraper_tools.tuning.tuning_objective import (DEFAULT_MAX_SOLUTIONS, DEFAULT_VALIDATION_COUNT,  # noqa: E402
                                                      MAX_SOLUTIONS_CHOICES, VALIDATION_SUBSET_SEED)
from skyscraper_tools.tuning.tuning_work_runtime import (DEFAULT_DATA_DIR, DEFAULT_MODEL, _available_cpus,  # noqa: E402
                                 database_identity, database_path, load_model,
                                 model_coefficients, open_database, refs_identity,
                                 sample_panel)
from skyscraper_tools.tuning.winners_file import integer_winner, read_winners  # noqa: E402

DEFAULT_COUNT = DEFAULT_VALIDATION_COUNT       # puzzles per comparison database (spread over its sizes)
DEFAULT_SUBSET_SEED = VALIDATION_SUBSET_SEED   # fixed: every run compares on the same subset
ARMS = ('Baseline', 'Optimized')
PARAMETERS = {row[0]: row for row in PARAM_METADATA}


def load_winners(path, log=print):
    """Physical parameter values from a winners file.

    Lines are ``#define NAME VALUE`` or ``NAME = VALUE`` with optional ``#``
    comments, parsed by winners_file.read_winners as in apply_winners.py; any
    other line and a name set twice are errors. Names must be known
    parameters, and a file without any parameter is an error. Frozen
    parameters keep their defaults, as in apply_winners.py; older files may
    still list them.
    """
    values = {}
    winners = read_winners(path)
    for name, raw in winners.items():
        if name not in PARAMETERS:
            raise ValueError(f'{path}: unknown parameter {name}')
        if name in FROZEN_PARAMS:
            continue
        kind = PARAMETERS[name][4]
        try:
            values[name] = integer_winner(raw) if kind is int else float(raw)
        except ValueError as error:
            raise ValueError(f'{path}: {name}: {error}') from None
    if not winners:
        raise ValueError(f'{path}: no parameters found')
    frozen = sorted(set(winners) & FROZEN_PARAMS)
    if frozen:
        log(f'Warning: keeping frozen parameters at their defaults: {", ".join(frozen)}')
    return values


def _write_rows(records_file, rows, **fields):
    if records_file:
        for row in rows:
            records_file.write(json.dumps(dict(row, **fields)) + '\n')
        records_file.flush()


def work_prediction_report(work, batch, tuned_parameters, label, log_print, records_file,
                           max_solutions, timeout, shifts):
    """Predicted work of both arms on the same rows (reported, never scored)."""
    runner, model = work
    rows = {arm: predict_batch(runner, model, batch,
                               None if arm == 'Baseline' else tuned_parameters,
                               max_solutions=max_solutions, timeout=timeout)
            for arm in ARMS}
    for arm in ARMS:
        _write_rows(records_file, rows[arm], dataset=label, size=batch.size,
                    max_solutions=max_solutions, arm=arm, measurement='work_prediction')
    pairs = [(a, b) for a, b in zip(rows['Baseline'], rows['Optimized'])
             if 'predicted_seconds' in a and 'predicted_seconds' in b]
    report = {
        'valid_pairs': len(pairs), 'total_puzzles': len(batch),
        'failures': {arm: dict(Counter(r['status'] for r in rows[arm] if r['status'] != 'ok'))
                     for arm in ARMS},
        'model_source': 'pooled work model',
        'shifted_geo_mean_seconds': None, 'change_pct': None,
    }
    if pairs:
        base = shifted_geo_mean([a['predicted_seconds'] for a, _ in pairs], shifts[0])
        tuned = shifted_geo_mean([b['predicted_seconds'] for _, b in pairs], shifts[0])
        report['shifted_geo_mean_seconds'] = {'Baseline': base, 'Optimized': tuned}
        report['change_pct'] = (tuned / base - 1.0) * 100 if base > 0 else None
        change = report['change_pct']
        log_print(f"Predicted work (work model, not measured time): Baseline={base:.8g}s, "
                  f"Optimized={tuned:.8g}s, change="
                  f"{'n/a' if change is None else f'{change:+.3f}%'}; "
                  f"pairs={len(pairs)}/{len(batch)}; failures={report['failures']}")
    else:
        log_print(f"Predicted work: no valid pairs; failures={report['failures']}")
    return report


def evaluate_set(runner, batch, label, tuned_parameters=None, log_print=print, repeats=2,
                 warmup=1, timeout=DEFAULT_TIMEOUT, max_solutions=DEFAULT_MAX_SOLUTIONS,
                 records_file=None, timeout_penalty=DEFAULT_TIMEOUT_PENALTY,
                 win_tolerance=DEFAULT_WIN_TOLERANCE, work=None, dataset=None):
    """Compare defaults with tuned_parameters on one PuzzleBatch in AB/BA rounds."""
    validate_policy(timeout, timeout_penalty, win_tolerance)
    if repeats < 1 or repeats % 2:
        raise ValueError('repeats must be a positive even number for AB/BA balance')
    shifts = get_sgm_shifts(batch.size, max_solutions, 'elapsed')
    log_print(f"\nEvaluating {label} ({len(batch)} puzzles, size {batch.size}, "
              f"max_solutions={max_solutions})...")
    log_print(f"SGM shifts: time={shifts[0]:g}s, nodes={shifts[1]:g}; "
              f"workers={runner.workers}, repeats={repeats}, warmup={warmup}")
    log_print(f"Time: elapsed native setup + solve; wall-clock timeout={timeout:g}s; "
              f"timeouts charged {timeout_penalty:g} × limit "
              f"({timeout * timeout_penalty:g}s); win tolerance={win_tolerance:.0%}")
    parameters = {'Baseline': None, 'Optimized': tuned_parameters or None}
    work_report = None
    if work is not None:
        work_report = work_prediction_report(work, batch, tuned_parameters, label, log_print,
                                             records_file, max_solutions, timeout, shifts)
    rounds = []
    valid = True
    for repeat in range(repeats):
        order = list(ARMS) if repeat % 2 == 0 else list(reversed(ARMS))
        measured = {}
        for position, arm in enumerate(order):
            measured[arm] = measure_batch(runner, batch, parameters[arm],
                                          max_solutions=max_solutions, timeout=timeout,
                                          warmup=warmup)
            for row in measured[arm]:
                row['scored_seconds'] = charged_seconds(row, timeout, timeout_penalty)
            _write_rows(records_file, measured[arm], dataset=label, size=batch.size,
                        max_solutions=max_solutions, repeat=repeat + 1, arm=arm,
                        order=position + 1, measurement='native', timeout=timeout,
                        timeout_penalty=timeout_penalty)
        stats = round_statistics(measured, shifts, timeout, timeout_penalty, win_tolerance)
        aligned = all(len(rows) == len(batch) and
                      all(row['index'] == i for i, row in enumerate(rows))
                      for rows in measured.values())
        round_valid = aligned and not stats['solution_mismatches'] and all(
            row['status'] in ('ok', 'timeout') for rows in measured.values() for row in rows)
        valid = valid and round_valid
        stats['solved'] = {arm: sum(row['status'] == 'ok' for row in rows)
                           for arm, rows in measured.items()}
        log_print(f"Repeat {repeat + 1} ({'/'.join(order)}): paired solved "
                  f"{stats['paired_count']}/{len(batch)}, failures={stats['failures']}, "
                  f"solution mismatches={stats['solution_mismatches']} "
                  f"(counts available: {stats['solution_count_pairs']})")
        rounds.append(dict(stats, repeat=repeat + 1, order=order, valid=round_valid))
    base = {'label': label, 'size': batch.size, 'max_solutions': max_solutions,
            'dataset': dataset or refs_identity({batch.size: batch.refs}),
            'rounds': rounds, 'work_prediction': work_report}
    if not valid:
        log_print('INVALID comparison: solver errors, misaligned results or mismatched solution '
                  'counts. Performance summary withheld; inspect per-instance records.')
        return dict(base, valid=False)
    summary, counts = print_summary(rounds, log_print, timeout_penalty, win_tolerance)
    return dict(base, valid=True, sgm_shifts=shifts, workers=runner.workers, warmup=warmup,
                summary=summary, timeout=timeout, timeout_penalty=timeout_penalty,
                win_tolerance=win_tolerance, counts=counts)


def run_comparison(runner, tasks, tuned_parameters=None, title='SOLVER PERFORMANCE COMPARISON',
                   log_path=None, repeats=2, warmup=1, timeout=DEFAULT_TIMEOUT,
                   max_solutions=DEFAULT_MAX_SOLUTIONS, records_path=None,
                   timeout_penalty=DEFAULT_TIMEOUT_PENALTY, win_tolerance=DEFAULT_WIN_TOLERANCE,
                   work=None, metadata=None):
    """Compare every (label, PuzzleBatch, dataset identity) task; keep every row.

    runner is a native_tunable InterfaceRunner. work is None or (work runner
    with its model set, (intercept, coefficients)) for predicted-work reports.
    Writes the per-row JSONL records and a ``*_summary.json`` with the reports.
    """
    validate_policy(timeout, timeout_penalty, win_tolerance)
    if warmup < 0:
        raise ValueError('warmup must be nonnegative')
    if repeats < 1 or repeats % 2:
        raise ValueError('repeats must be positive and even')
    if not runner.tunable:
        raise ValueError('Comparisons need a tunable library variant (native_tunable)')
    if records_path is None:
        records_path = (os.path.splitext(log_path)[0] + '_instances.jsonl'
                        if log_path else os.path.join(ROOT_DIR, 'scratch', 'comparison_instances.jsonl'))
    summary_path = os.path.splitext(records_path)[0] + '_summary.json'
    with ExitStack() as stack:
        log_file = None
        if log_path:
            os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
            log_file = stack.enter_context(open(log_path, 'w'))
        os.makedirs(os.path.dirname(os.path.abspath(records_path)), exist_ok=True)
        records_file = stack.enter_context(open(records_path, 'w'))

        def log_print(*args, **kwargs):
            print(*args, **kwargs)
            if log_file:
                print(*args, **kwargs, file=log_file)
                log_file.flush()

        log_print('=' * 70)
        log_print(f'   {title}   '.center(70))
        reports = []
        for label, batch, dataset in tasks:
            if len(batch):
                report = evaluate_set(runner, batch, label, tuned_parameters, log_print,
                                      repeats, warmup, timeout, max_solutions, records_file,
                                      timeout_penalty, win_tolerance, work=work, dataset=dataset)
                report['build_info'] = {k: v for k, v in runner.build_info.items()
                                        if k != 'parameters'}
                if metadata:
                    report['metadata'] = metadata
                reports.append(report)
        with open(summary_path, 'w') as summary_file:
            json.dump(reports, summary_file, indent=2, default=_json_default)
            summary_file.write('\n')
        log_print(f'Per-instance records: {records_path}')
        log_print(f'Comparison summaries: {summary_path}')
        log_print('=' * 70)
        return reports


def _json_default(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f'not JSON serializable: {type(value).__name__}')


def database_tasks(db, split, count, seed, size=None, label=None, identity=None):
    """(label, batch, dataset identity) per size: count puzzles drawn from split.

    Without size, count is spread over the database's sizes by their loss
    weights (tuning_work_runtime.size_shares).
    The subset depends only on the database, split, count and seed.
    """
    rng = np.random.default_rng(seed)
    panel = sample_panel(db, split, count, rng, None if size is None else [size])
    identity = identity or database_identity(db)
    prefix = label or f'{db.group} {split}'
    return [(f'{prefix} size {n}', batch,
             dict(database=identity, split=split, subset_seed=seed,
                  refs=refs_identity({n: batch.refs})))
            for n, batch in panel.items()]


def open_work_prediction(stack, workers, model_path):
    from skyscraper_native.runner import InterfaceRunner
    model, _ = load_model(model_path)
    runner = stack.enter_context(InterfaceRunner('work_tunable', workers=workers))
    runner.set_work_model(model_path)
    return runner, model_coefficients(model, runner.work_names)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--database', type=Path, default=None,
                        help='Puzzle database (default: <data-dir>/<group of --size>.sqlite)')
    parser.add_argument('--data-dir', type=Path, default=DEFAULT_DATA_DIR,
                        help='Directory of le7/s8/s9.sqlite (default: puzzle_bank/tuning_data)')
    parser.add_argument('-s', '--size', type=int, choices=range(5, 10), default=None,
                        help='Puzzle size; default: every size in the database')
    parser.add_argument('--split', choices=('train', 'val', 'benchmark'), default='val')
    parser.add_argument('--count', type=int, default=DEFAULT_COUNT,
                        help=f'Puzzles to compare, spread over sizes (default: {DEFAULT_COUNT})')
    parser.add_argument('--seed', type=int, default=DEFAULT_SUBSET_SEED,
                        help=f'Subset seed (default: {DEFAULT_SUBSET_SEED}, the same subset every run)')
    parser.add_argument('-w', '--winners', default=None,
                        help='Winners file (#define NAME VALUE or NAME = VALUE lines); '
                             'default: compare defaults with themselves')
    parser.add_argument('--max-solutions', type=int, choices=MAX_SOLUTIONS_CHOICES,
                        default=DEFAULT_MAX_SOLUTIONS, help='Solution limit (default: 2)')
    parser.add_argument('-l', '--log', default=None, help='Write the comparison tables to this file')
    parser.add_argument('--max-workers', type=int, default=4)
    parser.add_argument('--repeats', type=int, default=2, help='Even number of balanced AB/BA rounds')
    parser.add_argument('--warmup', type=int, default=1,
                        help='Unmeasured rows per worker before each measured batch')
    parser.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT,
                        help='Per-puzzle wall-clock limit in seconds; times are elapsed '
                             f'native time (default: {DEFAULT_TIMEOUT:g})')
    parser.add_argument('--timeout-penalty', type=float, default=DEFAULT_TIMEOUT_PENALTY,
                        help='Timeout runtime multiplier (default: 4, PAR-4)')
    parser.add_argument('--win-tolerance', type=float, default=DEFAULT_WIN_TOLERANCE,
                        help='Relative timing tie/near-best tolerance (default: 0.10)')
    parser.add_argument('--records', default=None, help='Per-instance JSONL output path')
    parser.add_argument('--report-work-prediction', action='store_true',
                        help='Also report predicted work (work_tunable) on the same puzzles')
    parser.add_argument('--work-model', type=Path, default=DEFAULT_MODEL,
                        help='Pooled work calibration')
    parser.add_argument('--no-pin-cpus', dest='pin_cpus', action='store_false',
                        help='Do not pin each worker to one CPU')
    args = parser.parse_args(argv)
    if args.max_workers < 1 or args.repeats < 2 or args.repeats % 2 or args.warmup < 0 \
            or args.count < 1:
        parser.error('workers and count must be positive, repeats positive and even, '
                     'warmup nonnegative')
    try:
        validate_policy(args.timeout, args.timeout_penalty, args.win_tolerance)
    except ValueError as error:
        parser.error(str(error))
    if args.database is None:
        if args.size is None:
            parser.error('give --database or --size')
        args.database = database_path(args.data_dir, size_group(args.size))
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        return _main_impl(args)
    except (FileNotFoundError, ValueError) as error:
        print(f'{Path(__file__).name}: error: {error}', file=sys.stderr)
        return 2


def _main_impl(args):
    from skyscraper_native.runner import InterfaceRunner
    tuned = None
    if args.winners:
        print(f'Loading tuned parameters from: {args.winners}')
        try:
            tuned = load_winners(args.winners)
        except (OSError, ValueError) as error:
            print(f'Error: {error}', file=sys.stderr)
            return 2
    workers = min(args.max_workers, _available_cpus())
    with ExitStack() as stack:
        db = stack.enter_context(open_database(args.database))
        if args.size is not None and args.size not in db.sizes:
            print(f'Error: {args.database} has no size {args.size} puzzles', file=sys.stderr)
            return 2
        tasks = database_tasks(db, args.split, args.count, args.seed, args.size)
        runner = stack.enter_context(InterfaceRunner(
            'native_tunable', workers=workers, pin_cpus=args.pin_cpus))
        work = (open_work_prediction(stack, workers, args.work_model)
                if args.report_work_prediction else None)
        reports = run_comparison(
            runner, tasks, tuned, log_path=args.log, repeats=args.repeats, warmup=args.warmup,
            timeout=args.timeout, max_solutions=args.max_solutions, records_path=args.records,
            timeout_penalty=args.timeout_penalty, win_tolerance=args.win_tolerance, work=work,
            metadata=dict(winners=args.winners, tuned_parameters=tuned, group=db.group,
                          split=args.split, count=args.count, subset_seed=args.seed))
    return 1 if any(not report['valid'] for report in reports) else 0


if __name__ == '__main__':
    sys.exit(main())
