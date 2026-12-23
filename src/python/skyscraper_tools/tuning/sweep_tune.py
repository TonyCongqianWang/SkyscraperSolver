#!/usr/bin/env python3
"""One randomized coordinate-sweep pass on fixed training panels.

The panels are drawn once, with the run's seed, from the train split of the
puzzle databases (<data-dir>/<le7|s8|s9>.sqlite) and scored on the Python
interface by one persistent InterfaceRunner. See SPSA_WORKFLOW.md.
"""
import argparse
import contextlib
import math
from pathlib import Path
import random
import sys
from types import SimpleNamespace

import skyscraper_tools.tuning.spsa_tune as spsa
from skyscraper_tools.benchmarking.comparison_statistics import validate_policy
from skyscraper_native.param_metadata import (PARAM_METADATA, PARAM_CONSTRAINTS,
                            MATH_PARAM_GROUPS, STRATEGY_PARAM_NAMES,
                            STRATEGY_PARAM_GROUPS,
                            FROZEN_PARAMS, offset_value, require_tunable)
from skyscraper_tools.tuning.tuning_objective import (TIME_NODES, WORK, DEFAULT_OBJECTIVE, DEFAULT_MAX_SOLUTIONS,
                              GROUPS, MAX_SOLUTIONS_CHOICES, OBJECTIVE_TIME_MEASURE,
                              SIZE_WEIGHTS, SWEEP_TIME_WEIGHTS, SWEEP_SHIFT_SCALE, group_losses,
                              sweep_score)
from skyscraper_tools.tuning.tuning_work_runtime import (DEFAULT_DATA_DIR, DEFAULT_MODEL, DEFAULT_TIMEOUT_PENALTY,
                                 DEFAULT_WORK_WATCHDOG, _available_cpus, database_identity,
                                 database_path, effective_work_budget, generator,
                                 open_database, refs_identity, sample_panel)
from skyscraper_tools.tuning.spsa_run_metadata import build_run_metadata, save_run_metadata

from skyscraper_tools.repository import ROOT

PARAMETERS = {row[0]: row for row in PARAM_METADATA}
MULTIPLIERS = (-4, -2, -1, -0.5, 0, 0.5, 1, 2, 4)
TIME_WEIGHTS = SWEEP_TIME_WEIGHTS
# Fixed panel sizes per size group; le7 spreads its panel 1:2:4 over 5, 6, 7.
PANEL_SIZES = {7: 16384, 8: 8192, 9: 16384}


SWEEP_MODES = ('math7', 'math8', 'math9', 'strategy', *STRATEGY_PARAM_GROUPS)


def mode_names(mode):
    if mode in ('math7', 'math8', 'math9'):
        return MATH_PARAM_GROUPS[mode[-1]]
    if mode == 'strategy':
        return STRATEGY_PARAM_NAMES | MATH_PARAM_GROUPS['all']
    return STRATEGY_PARAM_GROUPS[mode]


def active_parameters(mode):
    """A '+'-joined mode sweeps the union of its groups, without frozen parameters."""
    names = set().union(*(mode_names(m) for m in mode.split('+'))) - FROZEN_PARAMS
    return sorted(n for n in names if PARAMETERS[n][2] > PARAMETERS[n][1])


def mode_sizes(mode):
    """Sizes a mode tunes; every part of a '+'-joined mode must agree."""
    sizes = {(int(m[-1]),) if m.startswith('math') else (8, 9) for m in mode.split('+')}
    if len(sizes) > 1:
        raise ValueError(f'Combined modes must tune the same sizes: {mode}')
    return list(sizes.pop())


def affected_sizes(name, sizes):
    for suffix, size in (('_LE7', 7), ('_S8', 8), ('_S9', 9)):
        if name.endswith(suffix):
            return [s for s in sizes if s == size]
    return list(sizes)


def default_values():
    values = {name: kind(default) for name, _, _, default, kind, _ in PARAM_METADATA}
    if any(values[a] > values[b] + eps for a, b, eps in PARAM_CONSTRAINTS):
        raise ValueError('Initial defaults violate parameter constraints')
    return values


def candidate_values(name, values, perturb, multipliers=MULTIPLIERS):
    """Clip only this coordinate; never move its constraint partner.

    A width is perturb * perturb_scale in tuning coordinates, so log-scaled
    parameters move by constant factors.
    """
    require_tunable([name])
    row = PARAMETERS[name]
    _, low, high, _, kind, scale = row
    width = scale * perturb
    for left, right, eps in PARAM_CONSTRAINTS:
        if name == left:
            high = min(high, values[right] + eps)
        if name == right:
            low = max(low, values[left] - eps)
    if kind is int:
        low, high = math.ceil(low), math.floor(high)
    candidates = {values[name]: [0]}
    for multiplier in multipliers:
        if multiplier == 0:
            continue
        value = min(high, max(low, offset_value(row, values[name], multiplier * width)))
        candidates.setdefault(value, []).append(multiplier)
    return candidates


def sample_panels(databases, sizes, counts, rng):
    """{group: {size: PuzzleBatch}} drawn once from each group's train split.

    rng is a random.Random; each group's draw uses a NumPy Generator seeded
    from it, so the seed fixes every panel.
    """
    panels = {}
    for group in sizes:
        db = databases[group]
        panels[group] = sample_panel(db, 'train', counts[group], generator(rng))
    return panels


def panel_identities(panels):
    return {GROUPS[group]: dict(refs_identity({s: b.refs for s, b in panel.items()}),
                                sizes={s: len(b) for s, b in panel.items()})
            for group, panel in panels.items()}


def comparison_train_refs(panel, limit):
    """The first 10% of every size of a fixed panel, at most limit in all."""
    head = spsa.PanelHead(limit)
    head.add({size: SimpleNamespace(refs=batch.refs[:math.ceil(
        spsa.COMPARISON_TRAIN_FRACTION * len(batch))]) for size, batch in panel.items()})
    return head.refs


def swept_parameters(values, names):
    """The physical overrides of a candidate: the swept names only.

    Every other parameter keeps the library's compiled default (PARAM_METADATA
    defaults can differ from it in the last digits), as in SPSA.
    """
    return {name: values[name] for name in names}


class PanelObjective:
    """values (physical) -> {group: time, nodes, score, rows, timeouts, limits}.

    Only the swept parameters (names) are sent to the library.
    """

    def __init__(self, panels, evaluator, objective=DEFAULT_OBJECTIVE,
                 max_solutions=DEFAULT_MAX_SOLUTIONS, *, names, shift_scale=SWEEP_SHIFT_SCALE):
        unknown = sorted(set(names) - PARAMETERS.keys())
        if unknown:
            raise ValueError(f'Unknown parameters: {unknown}')
        self.panels = panels
        self.evaluator = evaluator
        self.objective = objective
        self.max_solutions = max_solutions
        self.shift_scale = shift_scale
        self.names = sorted(names)
        self.timeouts = 0
        self.rows = 0

    def __call__(self, values, sizes):
        parameters = swept_parameters(values, self.names)
        results = {}
        for group in sizes:
            evaluations = {size: self.evaluator.evaluate(batch, parameters)
                           for size, batch in sorted(self.panels[group].items())}
            time_loss, node_loss, _ = group_losses(
                group, self.max_solutions,
                {size: (e.seconds, e.nodes) for size, e in evaluations.items()},
                OBJECTIVE_TIME_MEASURE[self.objective], self.shift_scale)
            result = dict(time=time_loss, nodes=node_loss,
                          score=sweep_score(group, time_loss, node_loss, self.objective))
            for key in ('rows', 'timeouts', 'limits'):
                result[key] = sum(e.counts()[key] for e in evaluations.values())
            if not all(math.isfinite(x) for x in result.values()):
                raise RuntimeError('Nonfinite training objective')
            self.timeouts += result['timeouts']
            self.rows += result['rows']
            results[group] = result
        return results


def combined_score(results):
    return sum(r['score'] for r in results.values()) / len(results)


def coordinate_sweep(initial, names, sizes, evaluate, rng, perturb,
                     log=print, checkpoint=lambda *_: None, *, multipliers=MULTIPLIERS):
    require_tunable(names)
    values = dict(initial)
    order = list(names)
    rng.shuffle(order)
    results = evaluate(values, sizes)
    initial_results = {s: dict(r) for s, r in results.items()}
    history = []
    checkpoint(values, results, history, order, initial_results)
    for index, name in enumerate(order, 1):
        start = values[name]
        best_value, best_results = start, results
        best_score = combined_score(results)
        grid = candidate_values(name, values, perturb, multipliers)
        candidates = [v for v in grid if v != start]
        rng.shuffle(candidates)
        trials = [dict(value=start, multipliers=grid[start], results=results,
                       score=best_score, cached=True)]
        log(f'Parameter {index}/{len(order)}: {name}; start={start:.15g}; score={best_score:.10g}')
        for value in candidates:
            candidate = dict(values, **{name: value})
            candidate_results = dict(results)
            candidate_results.update(evaluate(candidate, affected_sizes(name, sizes)))
            score = combined_score(candidate_results)
            trials.append(dict(value=value, multipliers=grid[value], results=candidate_results,
                               score=score, cached=False))
            log(f'  candidate={value:.15g} multipliers={grid[value]} score={score:.10g} losses={candidate_results}')
            if score < best_score - 1e-12:
                best_value, best_results, best_score = value, candidate_results, score
        values[name] = best_value
        results = best_results
        history.append(dict(parameter=name, start=start, selected=best_value, trials=trials))
        log(f'  selected={best_value:.15g}; change={best_value - start:+.10g}; score={best_score:.10g}')
        checkpoint(values, results, history, order, initial_results)
    return values, results, history


def output_path(mode):
    folder = ROOT / 'scratch'
    folder.mkdir(exist_ok=True)
    index = 0
    while True:
        path = folder / f'sweep_winners_{mode}_{index}.txt'
        if not path.exists() and not path.with_suffix('.json').exists():
            return path
        index += 1


def save_checkpoint(path, values, names, metadata, label):
    text = f'SWEEP WINNING PARAMETERS ({metadata["mode"]}; {label})\n'
    text += ''.join(f'#define {n} {values[n]:.17g}\n' for n in sorted(names))
    temporary = path.with_suffix('.txt.tmp')
    temporary.write_text(text)
    temporary.replace(path)
    save_run_metadata(path, metadata, label)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=SWEEP_MODES, required=True, action='append',
                        help='Repeat to sweep the union of several groups in one pass')
    parser.add_argument('--nodes-time', action='store_const', dest='objective',
                        const=TIME_NODES, help='Tune with elapsed native time (setup + solve, '
                                               'pinned workers) + search nodes instead of '
                                               'predicted work')
    parser.set_defaults(objective=DEFAULT_OBJECTIVE)
    parser.add_argument('--max-solutions', type=int, choices=MAX_SOLUTIONS_CHOICES,
                        default=DEFAULT_MAX_SOLUTIONS,
                        help='Solutions to search for per puzzle (default: 2, prove uniqueness)')
    parser.add_argument('--data-dir', type=Path, default=DEFAULT_DATA_DIR,
                        help='Directory with le7/s8/s9.sqlite (default: puzzle_bank/tuning_data)')
    parser.add_argument('--work-model', type=Path, default=DEFAULT_MODEL,
                        help='Pooled v1 work model used by default')
    parser.add_argument('--work-timeout', type=spsa.positive_float, default=None,
                        help='Predicted-work budget per puzzle in seconds (default: per size group)')
    parser.add_argument('--work-watchdog', type=spsa.positive_float, default=DEFAULT_WORK_WATCHDOG,
                        help='Wall-clock watchdog per puzzle for the work objective; a trip '
                             f'aborts the sweep without scoring (default: {DEFAULT_WORK_WATCHDOG:g}s)')
    parser.add_argument('--row-timeout', type=spsa.positive_float, default=None,
                        help='Wall-clock timeout per puzzle for --nodes-time (default: per size group)')
    parser.add_argument('--main-node-limit', type=int, default=None,
                        help='Optional main-node budget per puzzle (default: off)')
    parser.add_argument('--timeout-penalty', type=float, default=DEFAULT_TIMEOUT_PENALTY,
                        help=f'Timeout charge multiplier (default: {DEFAULT_TIMEOUT_PENALTY:g})')
    parser.add_argument('--no-compare', action='store_true')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--log', help='Progress log; defaults beside the unique winner file')
    parser.add_argument('--max-workers', type=int, default=4)
    parser.add_argument('--perturb', type=float, default=0.03,
                        help='Normal perturbation fraction (default: 0.03)')
    parser.add_argument('--sweep-grid', metavar='MULTIPLIERS',
                        help='Comma-separated offsets in perturbation widths '
                             '(default: -4,-2,-1,-0.5,0,0.5,1,2,4). '
                             'Use --sweep-grid=... for negative offsets; zero is automatic.')
    parser.add_argument('--shift-scale', type=float, default=SWEEP_SHIFT_SCALE,
                        help='Multiplier of the SGM shifts in the training loss; larger values '
                             'weigh outliers like an arithmetic mean '
                             f'(default: {SWEEP_SHIFT_SCALE:g}; see docs/spsa-workflow.md)')
    parser.add_argument('--s7-panel', type=int, default=PANEL_SIZES[7],
                        help=f'le7 panel size, spread 1:2:4 over sizes 5-7 (default: {PANEL_SIZES[7]})')
    parser.add_argument('--s8-panel', type=int, default=PANEL_SIZES[8],
                        help=f'Size 8 panel size (default: {PANEL_SIZES[8]})')
    parser.add_argument('--s9-panel', type=int, default=PANEL_SIZES[9],
                        help=f'Size 9 panel size (default: {PANEL_SIZES[9]})')
    parser.add_argument('--comparison-count', type=int, default=spsa.DEFAULT_COMPARISON_COUNT,
                        help='Val puzzles per size group in the post-sweep comparison '
                             f'(default: {spsa.DEFAULT_COMPARISON_COUNT})')
    parser.add_argument('--comparison-seed', type=int, default=spsa.DEFAULT_COMPARISON_SEED,
                        help=f'Seed of the val comparison subset (default: {spsa.DEFAULT_COMPARISON_SEED}); '
                             'must differ from --seed')
    parser.add_argument('--compare-train', action='store_true',
                        help='Also compare on the first 10%% of each training panel (default: val only)')
    parser.add_argument('--comparison-repeats', type=int, default=2)
    parser.add_argument('--comparison-warmup', type=int, default=1)
    parser.add_argument('--comparison-timeout', type=float, default=10.0)
    parser.add_argument('--comparison-timeout-penalty', type=float, default=4.0)
    parser.add_argument('--comparison-win-tolerance', type=float, default=0.10)
    parser.add_argument('--report-work-prediction', action='store_true',
                        help='Also report predicted work in the post-sweep comparisons')
    args = parser.parse_args(argv)
    args.mode = '+'.join(dict.fromkeys(args.mode))
    try:
        sizes = mode_sizes(args.mode)
    except ValueError as error:
        parser.error(str(error))
    if args.sweep_grid is None:
        args.sweep_grid = MULTIPLIERS
    else:
        try:
            offsets = [float(value) for value in args.sweep_grid.split(',')]
        except ValueError:
            parser.error('--sweep-grid requires a comma-separated list of numbers')
        if not all(math.isfinite(value) for value in offsets):
            parser.error('--sweep-grid offsets must be finite')
        if not any(offsets):
            parser.error('--sweep-grid requires at least one nonzero offset')
        args.sweep_grid = tuple(sorted({0.0, *offsets}))
    if min(args.max_workers, args.s7_panel, args.s8_panel, args.s9_panel,
           args.comparison_count) < 1:
        parser.error('Workers, panel sizes and the comparison count must be positive')
    if not args.shift_scale > 0:
        parser.error('--shift-scale must be positive')
    budget = effective_work_budget(args.work_timeout, sizes)
    if args.objective == WORK and args.work_watchdog <= budget:
        parser.error(f'--work-watchdog ({args.work_watchdog:g}s) must exceed the work budget '
                     f'({budget:g}s per puzzle)')
    if not math.isfinite(args.timeout_penalty) or args.timeout_penalty < 1:
        parser.error('timeout penalty must be finite and at least 1')
    if args.main_node_limit is not None and args.main_node_limit < 0:
        parser.error('main node limit must be non-negative')
    if not math.isfinite(args.perturb) or args.perturb <= 0:
        parser.error('Perturbation fraction must be finite and positive')
    try:
        validate_policy(args.comparison_timeout, args.comparison_timeout_penalty,
                        args.comparison_win_tolerance)
    except ValueError as error:
        parser.error(str(error))
    if args.comparison_repeats < 2 or args.comparison_repeats % 2 or args.comparison_warmup < 0:
        parser.error('Comparison repeats must be positive and even; warmup nonnegative')
    if args.seed is None:
        args.seed = spsa.training_seed(args.comparison_seed)
    elif args.seed == args.comparison_seed:
        parser.error(f'--seed must differ from the comparison seed ({args.comparison_seed})')
    return args


def _main_impl(argv=None, library_dir=None):
    args = parse_args(argv)
    sizes = mode_sizes(args.mode)
    workers = min(args.max_workers, _available_cpus())
    rng = random.Random(args.seed)
    names = active_parameters(args.mode)
    values = default_values()
    counts = {7: args.s7_panel, 8: args.s8_panel, 9: args.s9_panel}
    with contextlib.ExitStack() as stack:
        databases = {group: stack.enter_context(open_database(database_path(args.data_dir, group)))
                     for group in sizes}
        identities = {group: database_identity(db) for group, db in databases.items()}
        panels = sample_panels(databases, sizes, counts, rng)
        path = output_path(args.mode)
        if args.log is None:
            args.log = str(path.with_suffix('.log'))
        log_path = Path(args.log)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with spsa.open_evaluator(args, workers, library_dir, groups=sizes) as evaluator:
            description = evaluator.describe()
            metadata_args = SimpleNamespace(
                **{name: str(value) if isinstance(value, Path) else value
                   for name, value in vars(args).items()},
                size=sizes[0], tune_mode=args.mode, batch_size=None)
            datasets = {GROUPS[group]: dict(identity, split='train')
                        for group, identity in identities.items()}
            metadata = build_run_metadata(metadata_args, datasets, PARAM_METADATA, names, workers, values)
            metadata.update(
                optimizer='coordinate_sweep', mode=args.mode,
                size=sizes[0] if len(sizes) == 1 else None, sizes=sizes,
                batch_size=None, panels=panel_identities(panels), multipliers=args.sweep_grid,
                objective_mode=args.objective, max_solutions=args.max_solutions,
                evaluation=description, build_info=description['build_info'],
                work_model_sha256=description['work_model_sha256'],
                objective=dict(kind=args.objective, max_solutions=args.max_solutions,
                               work_model_sha256=description['work_model_sha256'],
                               time_weights=TIME_WEIGHTS,
                               group_weights={s: 1 / len(sizes) for s in sizes},
                               size_weights={s: SIZE_WEIGHTS[s] for s in sizes},
                               **{f'group_{s}': spsa.objective_metadata(s, args.objective,
                                                                        args.max_solutions,
                                                                        args.shift_scale)
                                  for s in sizes}),
                timeouts_total=0, evaluated_rows=0,
                comparison_status='skipped' if args.no_compare else 'pending')
            objective = PanelObjective(panels, evaluator, args.objective, args.max_solutions,
                                       names=names, shift_scale=args.shift_scale)
            with log_path.open('w') as handle:
                def log(message):
                    print(message, flush=True)
                    print(message, file=handle, flush=True)

                def checkpoint(current, results, history, order, initial_results):
                    metadata.update(results=results, history=history, parameter_order=order,
                                    initial_results=initial_results, final_parameters=current,
                                    timeouts_total=objective.timeouts, evaluated_rows=objective.rows)
                    save_checkpoint(path, current, names, metadata, f'Coordinate {len(history)}/{len(order)}')

                log(f'Sweep seed: {args.seed}; mode: {args.mode}; parameters: {len(names)}')
                log(f'Sweep winners: {path}; log: {log_path}')
                log(f'Objective: {args.objective} on {description["variant"]}, max_solutions='
                    f'{args.max_solutions}, budget {description["time_budget_seconds"]}, '
                    f'penalty {args.timeout_penalty:g}')
                log(f'Fixed panels: {panel_identities(panels)}')
                save_checkpoint(path, values, names, metadata, 'Started')
                final, results, history = coordinate_sweep(values, names, sizes, objective, rng,
                                                          args.perturb, log, checkpoint,
                                                          multipliers=args.sweep_grid)
                metadata.update(timeouts_total=objective.timeouts, evaluated_rows=objective.rows)
                save_checkpoint(path, final, names, metadata, 'Final')
                log(f'Sweep complete: score={combined_score(results):.10g}; winners={path}; '
                    f'timeouts {objective.timeouts} of {objective.rows} scored rows')
        if not args.no_compare:
            tuned = {name: final[name] for name in names}
            summaries = {}
            try:
                for group in sizes:
                    comparison_args = SimpleNamespace(**vars(args), size=group)
                    if len(sizes) > 1:
                        comparison_args.log = str(log_path.with_name(
                            f'{log_path.stem}_s{group}{log_path.suffix}'))
                    train_refs = (comparison_train_refs(panels[group], args.comparison_count)
                                  if args.compare_train else {})
                    summaries[GROUPS[group]] = spsa.run_post_tuning_comparison(
                        comparison_args, databases[group], identities[group], train_refs, tuned)
            except Exception:
                metadata['comparison_status'] = 'failed'
                save_checkpoint(path, final, names, metadata, 'Final')
                raise
            metadata.update(comparison_status='complete', comparison_summaries=summaries)
            save_checkpoint(path, final, names, metadata, 'Final')
    return path


def main(argv=None):
    try:
        return _main_impl(argv)
    except (FileNotFoundError, ValueError) as error:
        print(f'{Path(__file__).name}: error: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    status = main()
    sys.exit(status if isinstance(status, int) else 0)
