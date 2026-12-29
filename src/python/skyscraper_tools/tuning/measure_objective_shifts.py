#!/usr/bin/env python3
"""Measure the SGM shifts and references of the tuning objective.

Runs the library defaults on a train-split sample of every size (5 to 9) of
the tuning databases, once on work_tunable for predicted work and once on
native_tunable for elapsed native time (setup_ns + solve_ns) and nodes, and
reports per size and measure the shift quantile (the 75th percentile by
default, so the harder puzzles of a size weigh more in the loss), the
shifted geometric mean (SGM) at that shift, which becomes the reference, the
median and the maximum. Prints the table of docs/development/spsa-workflow.md
("Objective") and the --max-solutions entries of spsa_metrics.SGM_SHIFTS and
tuning_objective.REFERENCES, rounded to two significant figures.

Predicted work and nodes do not depend on the machine; elapsed times do and
are only indicative. Measure again after the work model is recalibrated.

    python -m skyscraper_tools.tuning.measure_objective_shifts --max-workers 2

Run it with a __main__ guard (as here): the runner's workers use spawn.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from skyscraper_tools.tuning.spsa_metrics import shifted_geo_mean
from skyscraper_tools.tuning.tuning_objective import (DEFAULT_MAX_SOLUTIONS, GROUP_SIZES,
                                                      TIME_NODES, TUNING_MAX_SOLUTIONS, WORK)
from skyscraper_tools.tuning.tuning_work_runtime import (DEFAULT_DATA_DIR, DEFAULT_MODEL,
                                                         TuningEvaluator, database_identity,
                                                         database_path, open_database)

DEFAULT_COUNTS = {5: 10000, 6: 10000, 7: 20000, 8: 20000, 9: 15000}
DEFAULT_QUANTILE = 0.75
MEASURES = ('work', 'elapsed', 'nodes')
# Large enough that no default solve times out; a timeout is an error here.
BUDGET_SECONDS = 10.0
WATCHDOG_SECONDS = 20.0


def round_significant(value, digits=2):
    """value rounded to `digits` significant figures."""
    if value <= 0:
        return float(value)
    return float(f'{value:.{digits - 1}e}')


def summarize(values, quantile):
    """Shift (quantile), SGM at that shift, median and max of one measure."""
    values = np.asarray(values, dtype=np.float64)
    shift = float(np.quantile(values, quantile))
    return {'shift': shift, 'sgm': shifted_geo_mean(values, shift),
            'median': float(np.median(values)), 'max': float(values.max())}


def measure_size(db, size, count, seed, evaluators):
    """{measure: values} of the defaults on count train puzzles of one size."""
    batch = db.materialize(db.sample('train', size, count, np.random.default_rng(seed)))
    values = {}
    for objective, evaluator in evaluators.items():
        evaluation = evaluator.evaluate(batch)
        if evaluation.timeouts:
            raise RuntimeError(f'{evaluation.timeouts} default solve(s) of size {size} timed out '
                               f'({objective}); the measurement needs none')
        if objective == WORK:
            values['work'] = evaluation.seconds
        else:
            values['elapsed'] = evaluation.seconds
            values['nodes'] = evaluation.nodes
    return values


def format_cell(stats, measure, keys):
    def fmt(value):
        if measure == 'nodes':
            # Under 100, integers would hide the two significant figures of
            # the reference SGM.
            return f'{value:,.0f}' if value >= 100 else f'{value:.3g}'
        return f'{value:.3g}'
    return ' / '.join(fmt(stats[measure][key]) for key in keys)


def report(results, quantile, max_solutions=DEFAULT_MAX_SOLUTIONS, log=print):
    label = f'p{round(quantile * 100):d}'
    log(f'| Size | Work {label} / SGM / max (s) | Elapsed {label} / SGM / max (s) '
        f'| Nodes {label} / SGM / max |')
    log('|---|---:|---:|---:|')
    for size, stats in sorted(results.items()):
        cells = ' | '.join(format_cell(stats, m, ('shift', 'sgm', 'max')) for m in MEASURES)
        log(f'| {size} | {cells} |')
    for table, key in (('SGM_SHIFTS', 'shift'), ('REFERENCES', 'sgm')):
        log(f'\n# {table}, -s {max_solutions} entries')
        for size, stats in sorted(results.items()):
            entry = ', '.join(f'"{m}": {round_significant(stats[m][key])!r}' for m in MEASURES)
            log(f'    ({size}, {max_solutions}): {{{entry}}},')


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data-dir', type=Path, default=DEFAULT_DATA_DIR,
                        help='Directory of le7/s8/s9.sqlite (default: puzzle_bank/tuning_data)')
    for size, count in DEFAULT_COUNTS.items():
        parser.add_argument(f'--s{size}-count', type=int, default=count,
                            help=f'Train puzzles of size {size} (default: {count})')
    parser.add_argument('--seed', type=int, default=1, help='Sampling seed (default: 1)')
    parser.add_argument('--quantile', type=float, default=DEFAULT_QUANTILE,
                        help=f'Shift quantile (default: {DEFAULT_QUANTILE:g})')
    parser.add_argument('--max-solutions', type=int, choices=TUNING_MAX_SOLUTIONS,
                        default=DEFAULT_MAX_SOLUTIONS)
    parser.add_argument('--work-model', type=Path, default=DEFAULT_MODEL)
    parser.add_argument('--max-workers', type=int, default=2)
    parser.add_argument('--output', type=Path, default=None,
                        help='Also write the raw statistics as JSON to this path')
    args = parser.parse_args(argv)
    if not 0 < args.quantile < 1:
        parser.error('--quantile must lie strictly between 0 and 1')
    if args.max_workers < 1 or min(getattr(args, f's{s}_count') for s in DEFAULT_COUNTS) < 1:
        parser.error('workers and counts must be positive')
    return args


def main(argv=None):
    args = parse_args(argv)
    options = dict(workers=args.max_workers, max_solutions=args.max_solutions)
    results = {}
    datasets = {}
    with TuningEvaluator(WORK, work_model=args.work_model, work_timeout=BUDGET_SECONDS,
                         work_watchdog=WATCHDOG_SECONDS, **options) as work, \
            TuningEvaluator(TIME_NODES, row_timeout=BUDGET_SECONDS, **options) as native:
        evaluators = {WORK: work, TIME_NODES: native}
        for group, sizes in GROUP_SIZES.items():
            with open_database(database_path(args.data_dir, group)) as db:
                datasets[db.group] = database_identity(db)
                for size in sizes:
                    count = getattr(args, f's{size}_count')
                    values = measure_size(db, size, count, args.seed + size, evaluators)
                    results[size] = {m: summarize(values[m], args.quantile) for m in MEASURES}
                    print(f'size {size}: {count} puzzles measured', file=sys.stderr, flush=True)
        build_info = native.build_info
    report(results, args.quantile, args.max_solutions)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(dict(
            quantile=args.quantile, seed=args.seed, max_solutions=args.max_solutions,
            counts={s: getattr(args, f's{s}_count') for s in DEFAULT_COUNTS},
            datasets=datasets, build_info=build_info, results=results),
            indent=2, default=str) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
