#!/usr/bin/env python3
"""Combine independent tuning runs with positive-part James-Stein shrinkage.

Each run (a sweep or SPSA winner file with its JSON sidecar) moves the
parameters of one mode away from a shared start. Displacements are measured in
the unit in which the optimizer's steps, and so its noise, are roughly equal
across coordinates:

  * coordinate sweeps (sidecar optimizer='coordinate_sweep') use perturbation
    widths, (value - start) / ((max - min) * perturb_scale), the sweep grid unit;
  * SPSA runs (sidecar without an optimizer key) use range units,
    (value - start) / (max - min), the normalised theta that SPSA steps in.

The shrunk mean is converted back with the same unit. All runs of one mode must
come from the same optimizer. For one cohort of K runs over p
parameters, the per-parameter mean displacement is shrunk towards zero (no
change) by

    c = max(0, 1 - (p - 2) * S / (K * (nu + 2) * |mean|^2)),

where S is the pooled within-cohort residual sum of squares with
nu = p * (K - 1) degrees of freedom. This is the unknown-variance James-Stein
estimator of the mean displacement under a common per-coordinate noise level.
Cohorts with fewer than three parameters or two runs fall back to the plain
mean (c = 1) and are labelled as such.

Runs are grouped by mode. The runs of one mode must share their optimizer,
parameter set and start values; disjoint modes are merged into one winner file
that apply_winners.py accepts.
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.append(SCRIPT_DIR)

from param_metadata import PARAM_METADATA, PARAM_CONSTRAINTS

PARAMETERS = {row[0]: row for row in PARAM_METADATA}
SWEEP, SPSA = 'coordinate_sweep', 'spsa'
UNITS = {SWEEP: 'perturbation widths', SPSA: 'range units'}


def parse_winner_values(path):
    values = {}
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == '#define' and parts[1] in PARAMETERS:
            values[parts[1]] = float(parts[2])
    return values


def load_run(path):
    path = Path(path)
    sidecar = path.with_suffix('.json')
    if not sidecar.is_file():
        raise ValueError(f'{path}: missing JSON sidecar {sidecar.name}')
    metadata = json.loads(sidecar.read_text())
    if not metadata.get('complete'):
        raise ValueError(f'{path}: run is not marked complete')
    values = parse_winner_values(path)
    active = [n for n in metadata['active_parameters'] if n in PARAMETERS]
    missing = [n for n in active if n not in values]
    if missing:
        raise ValueError(f'{path}: winner lacks active parameters {missing}')
    start = {n: float(metadata['initial_parameters'][n]) for n in active}
    mode = metadata.get('mode') or f"{metadata.get('tune_mode')}-s{metadata.get('size')}"
    optimizer = metadata.get('optimizer', SPSA)
    if optimizer not in UNITS:
        raise ValueError(f'{path}: unknown optimizer {optimizer!r}')
    return dict(path=str(path), mode=str(mode), seed=metadata.get('seed'),
                optimizer=optimizer, start=start, values={n: values[n] for n in active})


def width(name, optimizer=SWEEP):
    """Displacement unit: a perturbation width for sweeps, the range for SPSA."""
    _, low, high, _, _, scale = PARAMETERS[name]
    return (high - low) * (scale if optimizer == SWEEP else 1.0)


def cohorts(runs):
    groups = {}
    for run in runs:
        groups.setdefault(run['mode'], []).append(run)
    for mode, members in groups.items():
        if any(sorted(run['start']) != sorted(members[0]['start']) for run in members):
            raise ValueError(f'{mode}: runs tune different parameter sets')
        if any(run['start'] != members[0]['start'] for run in members):
            raise ValueError(f'{mode}: runs start from different values; '
                             'aggregate them separately')
        if any(run['optimizer'] != members[0]['optimizer'] for run in members):
            raise ValueError(f'{mode}: mixes SPSA and coordinate-sweep runs, whose '
                             'displacement units differ; aggregate them separately')
    return list(groups.items())


def shrinkage(displacements):
    """James-Stein factor and noise estimate for K x p displacement rows."""
    runs, count = len(displacements), len(displacements[0])
    mean = [sum(row[i] for row in displacements) / runs for i in range(count)]
    norm = sum(m * m for m in mean)
    if runs < 2 or count < 3:
        return mean, 1.0, None, 'plain mean (needs >= 2 runs and >= 3 parameters)'
    residual = sum((row[i] - mean[i]) ** 2 for row in displacements for i in range(count))
    dof = count * (runs - 1)
    noise = residual / (dof * runs)  # variance of one mean coordinate
    if norm == 0.0:
        return mean, 0.0, noise, 'all runs kept the start'
    factor = max(0.0, 1.0 - (count - 2) * residual / (runs * (dof + 2) * norm))
    return mean, factor, noise, 'james-stein'


def project(values):
    """Clip to bounds, round integers and enforce paired constraints."""
    for name, value in values.items():
        _, low, high, _, kind, _ = PARAMETERS[name]
        value = min(high, max(low, value))
        values[name] = float(round(value)) if kind is int else value
    for left, right, eps in PARAM_CONSTRAINTS:
        if left in values and right in values and values[left] > values[right] + eps:
            middle = (values[left] + values[right]) / 2
            values[left], values[right] = middle + eps / 2, middle - eps / 2
            for name in (left, right):
                if PARAMETERS[name][4] is int:
                    values[name] = float(math.floor(values[name]) if name == left
                                         else math.ceil(values[name]))
    return values


def aggregate(runs):
    merged, report = {}, []
    for mode, members in cohorts(runs):
        names = sorted(members[0]['start'])
        optimizer = members[0]['optimizer']
        unit = {n: width(n, optimizer) for n in names}
        rows = [[(run['values'][n] - run['start'][n]) / unit[n] for n in names]
                for run in members]
        mean, factor, noise, method = shrinkage(rows)
        start = members[0]['start']
        values = project({n: start[n] + factor * m * unit[n]
                          for n, m in zip(names, mean)})
        overlap = set(values) & set(merged)
        if overlap:
            raise ValueError(f'{mode}: parameters already set by another mode: {sorted(overlap)}')
        merged.update(values)
        spread = [math.sqrt(sum((row[i] - mean[i]) ** 2 for row in rows) / (len(rows) - 1))
                  if len(rows) > 1 else None for i in range(len(names))]
        report.append(dict(
            mode=mode, runs=[r['path'] for r in members], seeds=[r['seed'] for r in members],
            optimizer=optimizer, unit=UNITS[optimizer], method=method, factor=factor, noise_variance=noise,
            parameters={n: dict(start=start[n], mean_displacement=mean[i],
                                run_sd=spread[i], final=values[n],
                                runs=[row[i] for row in rows])
                        for i, n in enumerate(names)}))
    return merged, report


def format_report(report):
    lines = []
    for cohort in report:
        lines.append(f"{cohort['mode']}: {len(cohort['runs'])} {cohort['optimizer']} runs, "
                     f"{cohort['method']}, shrink factor {cohort['factor']:.3f}, "
                     f"displacements in {cohort['unit']}")
        for name, row in cohort['parameters'].items():
            sd = '-' if row['run_sd'] is None else f"{row['run_sd']:.2f}"
            moves = ' '.join(f'{x:+.2f}' for x in row['runs'])
            lines.append(f"  {name:44s} mean {row['mean_displacement']:+.2f} sd {sd:>5s} "
                         f"[{moves}] {row['start']:.10g} -> {row['final']:.10g}")
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('winners', nargs='+', help='Winner .txt files with JSON sidecars')
    parser.add_argument('--output', required=True, type=Path,
                        help='Aggregated winner file; a .json report is written beside it')
    args = parser.parse_args(argv)
    runs = [load_run(path) for path in args.winners]
    merged, report = aggregate(runs)
    text = 'JAMES-STEIN AGGREGATED WINNERS\n'
    text += ''.join(f'#define {n} {merged[n]:.17g}\n' for n in sorted(merged))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text)
    args.output.with_suffix('.json').write_text(json.dumps(report, indent=2) + '\n')
    print(format_report(report))
    print(f'Wrote {args.output}')


if __name__ == '__main__':
    main()
