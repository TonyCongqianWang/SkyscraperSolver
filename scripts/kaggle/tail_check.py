#!/usr/bin/env python3
"""Predicted-work tails of parameter variants on database samples or lvl3.

    tail_check.py [--sizes 9] [--split train] [--count 15000] [--seed 2026]
                  [--lvl3] --variant LABEL SPEC [--variant LABEL SPEC ...]

SPEC is a comma-separated list of winners files and NAME=VALUE overrides
(later ones win); an empty SPEC is the library defaults. Every variant runs
on the same puzzles (sampled once per size with --seed) on work_tunable with
a generous work budget, and the table reports, per size, the work SGM at the
objective's -s 2 shift, quantiles, max and total predicted work, nodes SGM
and max, the count of puzzles above --big-nodes nodes, and timeouts.
--lvl3 adds puzzle_bank/archive/legacy_benchmark_sets/calibrated_single_solution/size9_lvl3.txt; --set FILE
(repeatable) adds another file of one quoted clue line per puzzle, e.g.
size9_lvl2.txt, named by its file stem.
--dump DIR writes per-variant per-row work and nodes as .npz for later diffs.
"""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from skyscraper_tools.repository import ROOT
from skyscraper_tools.tuning.spsa_metrics import SGM_SHIFTS
from skyscraper_tools.tuning.tuning_work_runtime import (DEFAULT_DATA_DIR, TuningEvaluator,
                                                         database_path, open_database)
from skyscraper_tools.tuning.winners_file import read_winners, winner_value
from skyscraper_native.param_metadata import PARAM_METADATA

KINDS = {row[0]: row[4] for row in PARAM_METADATA}
LVL3 = ROOT / 'puzzle_bank/archive/legacy_benchmark_sets' / 'calibrated_single_solution' / 'size9_lvl3.txt'


def parse_spec(spec):
    values = {}
    for token in filter(None, (t.strip() for t in spec.split(','))):
        if '=' in token:
            name, value = token.split('=', 1)
            values[name.strip()] = value.strip()
        else:
            values.update(read_winners(token))
    unknown = sorted(set(values) - KINDS.keys())
    if unknown:
        raise SystemExit(f'error: unknown parameters {unknown}')
    try:
        return {name: winner_value(name, KINDS[name], value) for name, value in values.items()}
    except ValueError as error:
        raise SystemExit(f'error: {error}') from None


def load_clue_file(path):
    rows = [list(map(int, line.strip().strip('"').split()))
            for line in Path(path).read_text().splitlines() if line.strip()]
    clues = np.asarray(rows, dtype=np.int32)
    return SimpleNamespace(size=clues.shape[1] // 4, clues=clues, givens=None, refs=None)


def load_lvl3():
    return load_clue_file(LVL3)


def stats(size, seconds, nodes, timeouts, big):
    shift = SGM_SHIFTS[(size, 2)]['work']
    q = np.quantile(seconds, [0.5, 0.99, 0.999, 0.9999])
    return dict(
        n=int(seconds.size),
        sgm=float(np.exp(np.mean(np.log(seconds + shift))) - shift),
        p50=float(q[0]), p99=float(q[1]), p999=float(q[2]), p9999=float(q[3]),
        max=float(seconds.max()), total=float(seconds.sum()),
        nodes_sgm=float(np.exp(np.mean(np.log(nodes + 1.0))) - 1.0),
        nodes_max=int(nodes.max()), big=int((nodes > big).sum()), timeouts=int(timeouts))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--sizes', default='9', help='comma-separated sizes 5..9')
    parser.add_argument('--split', default='train', choices=('train', 'val', 'benchmark'))
    parser.add_argument('--count', type=int, default=15000, help='per size; 0 = the whole split')
    parser.add_argument('--seed', type=int, default=2026)
    parser.add_argument('--lvl3', action='store_true')
    parser.add_argument('--set', type=Path, action='append', default=[], metavar='FILE')
    parser.add_argument('--variant', nargs=2, action='append', metavar=('LABEL', 'SPEC'),
                        required=True)
    parser.add_argument('--work-timeout', type=float, default=10.0)
    parser.add_argument('--work-watchdog', type=float, default=60.0)
    parser.add_argument('--big-nodes', type=int, default=20000)
    parser.add_argument('--max-workers', type=int, default=4)
    parser.add_argument('--json', type=Path)
    parser.add_argument('--dump', type=Path)
    args = parser.parse_args(argv)

    variants = [(label, parse_spec(spec)) for label, spec in args.variant]
    sets = []
    for size in (int(s) for s in args.sizes.split(',') if s):
        with open_database(database_path(DEFAULT_DATA_DIR, 7 if size <= 7 else size)) as db:
            total = db.puzzle_count(args.split, size)
            count = total if args.count <= 0 else min(args.count, total)
            refs = db.sample(args.split, size, count, np.random.default_rng(args.seed + size))
            sets.append((f'{args.split} s{size}', db.materialize(refs)))
    if args.lvl3:
        sets.append(('lvl3', load_lvl3()))
    for path in args.set:
        sets.append((path.stem, load_clue_file(path)))

    report = {}
    with TuningEvaluator(workers=args.max_workers, work_timeout=args.work_timeout,
                         work_watchdog=args.work_watchdog) as evaluator:
        for name, batch in sets:
            print(f'\n## {name} ({batch.clues.shape[0]} puzzles)', flush=True)
            print('| variant | SGM work (µs) | p50 (µs) | p99 (µs) | p99.9 (µs) | '
                  'p99.99 (µs) | max (µs) | total (s) | '
                  'nodes SGM | nodes max | >big | timeouts |', flush=True)
            print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|', flush=True)
            base = None
            for label, parameters in variants:
                e = evaluator.evaluate(batch, parameters or None)
                s = stats(batch.size, e.seconds, e.nodes, e.timeouts, args.big_nodes)
                report.setdefault(name, {})[label] = s
                if args.dump:
                    args.dump.mkdir(parents=True, exist_ok=True)
                    np.savez_compressed(args.dump / f'{name.replace(" ", "_")}__{label}.npz',
                                        seconds=e.seconds, nodes=e.nodes)
                rel = '' if base is None else f' ({100 * (s["sgm"] / base["sgm"] - 1):+.1f}%)'
                trel = '' if base is None else f' ({100 * (s["total"] / base["total"] - 1):+.1f}%)'
                base = base or s
                print(f'| {label} | {s["sgm"] * 1e6:.3f}{rel} | {s["p50"] * 1e6:.2f} | '
                      f'{s["p99"] * 1e6:.2f} | {s["p999"] * 1e6:.1f} | {s["p9999"] * 1e6:.1f} | '
                      f'{s["max"] * 1e6:.1f} | {s["total"]:.4g}{trel} | '
                      f'{s["nodes_sgm"]:.1f} | {s["nodes_max"]} | {s["big"]} | {s["timeouts"]} |',
                      flush=True)
    if args.json:
        args.json.write_text(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
