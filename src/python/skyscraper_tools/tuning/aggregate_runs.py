#!/usr/bin/env python3
"""Combine independent tuning runs with positive-part James-Stein shrinkage.

Each run (a sweep or SPSA winner file with its JSON sidecar) moves the
parameters of one mode away from a shared start. Displacements are measured in
tuning coordinates u = to_unit(value) (param_metadata.py; log(value) rescaled
for log-scaled parameters), in the unit in which the optimizer's steps, and so
its noise, are roughly equal across coordinates:

  * coordinate sweeps (sidecar optimizer='coordinate_sweep') use units of
    perturb_scale, (u(value) - u(start)) / perturb_scale;
  * SPSA runs that step in perturbation widths (sidecar optimizer='spsa_widths',
    from December 2026) use these units too;
  * older SPSA runs (sidecar without an optimizer key) use range units,
    u(value) - u(start), the normalised theta they stepped in.

Each run is read with the scale and perturb_scale its sidecar records for
each parameter (parameter_metadata). Sidecars from before per-parameter scales
were linear; sidecars without a perturb_scale use the current one. Runs of one mode must agree on both. Frozen parameters (FROZEN_PARAMS) are dropped from the
runs, so they never reach the aggregated winner.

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
objective, parameter set and start values; disjoint modes are merged into one winner file
that apply_winners.py accepts.
"""
import argparse
import json
import math
from pathlib import Path

from skyscraper_native.param_metadata import (PARAM_METADATA, FROZEN_PARAMS, LINEAR, project_onto_constraints,
                            param_scale, to_unit, from_unit)
from skyscraper_tools.tuning.spsa_run_metadata import run_identity
from skyscraper_tools.tuning.winners_file import read_winners

PARAMETERS = {row[0]: row for row in PARAM_METADATA}
SWEEP, SPSA, SPSA_WIDTHS = 'coordinate_sweep', 'spsa', 'spsa_widths'
# A perturbation width is --perturb (0.03 by default) of these units.
UNITS = {SWEEP: 'perturb_scale units', SPSA_WIDTHS: 'perturb_scale units', SPSA: 'range units'}


# Settings of the training loss, in a sidecar and in its config.
OBJECTIVE_KEYS = ('objective_mode', 'max_solutions', 'work_model_sha256', 'sgm_shifts', 'objective')
OBJECTIVE_CONFIG = ('shift_scale', 'work_timeout', 'row_timeout', 'main_node_limit',
                    'timeout_penalty')


def parse_winner_values(path):
    """{name: float} of a winners file (winners_file.read_winners)."""
    return {name: float(value) for name, value in read_winners(path).items()}


def load_run(path):
    path = Path(path)
    sidecar = path.with_suffix('.json')
    if not sidecar.is_file():
        raise ValueError(f'{path}: missing JSON sidecar {sidecar.name}')
    metadata = json.loads(sidecar.read_text())
    if not isinstance(metadata, dict):
        raise ValueError(f'{sidecar}: not the metadata of a run')
    if not metadata.get('complete'):
        raise ValueError(f'{path}: run is not marked complete')
    values = parse_winner_values(path)
    active = [n for n in metadata['active_parameters'] if n in PARAMETERS]
    frozen = sorted(n for n in active if n in FROZEN_PARAMS)
    active = [n for n in active if n not in FROZEN_PARAMS]
    missing = [n for n in active if n not in values]
    if missing:
        raise ValueError(f'{path}: winner lacks active parameters {missing}')
    start = {n: float(metadata['initial_parameters'][n]) for n in active}
    mode = metadata.get('mode') or f"{metadata.get('tune_mode', 'all')}-s{metadata.get('size')}"
    optimizer = metadata.get('optimizer', SPSA)
    if optimizer not in UNITS:
        raise ValueError(f'{path}: unknown optimizer {optimizer!r}')
    return dict(path=str(path), mode=str(mode), seed=metadata.get('seed'),
                identity=run_identity(metadata),
                optimizer=optimizer, objective=recorded_objective(metadata), start=start, values={n: values[n] for n in active},
                scales=recorded_scales(metadata, active),
                perturb_scales=recorded_perturb_scales(metadata, active), frozen=frozen)


def recorded_objective(metadata):
    """The settings that define a run's training loss; None if not recorded."""
    config = metadata.get('config') or {}
    return {**{key: metadata.get(key) for key in OBJECTIVE_KEYS},
            **{key: config.get(key) for key in OBJECTIVE_CONFIG}}


def recorded_scales(metadata, names):
    """Each parameter's tuning scale as the run used it.

    Sidecars list parameter_metadata; entries without a 'scale' predate
    per-parameter scales and were linear. Parameters missing from the sidecar
    use the current PARAM_SCALES.
    """
    recorded = {row['name']: row.get('scale', LINEAR)
                for row in metadata.get('parameter_metadata', [])}
    return {n: recorded.get(n, param_scale(n)) for n in names}


def recorded_perturb_scales(metadata, names):
    """Each parameter's perturb_scale as the run used it; the current one if not recorded."""
    recorded = {row['name']: row['perturb_scale']
                for row in metadata.get('parameter_metadata', []) if 'perturb_scale' in row}
    return {n: float(recorded[n]) if n in recorded else PARAMETERS[n][5] for n in names}


def width(name, optimizer=SWEEP, perturb_scale=None):
    """Displacement unit in tuning coordinates: perturb_scale for sweeps and
    width-stepping SPSA, 1 for range-unit SPSA.

    perturb_scale is the run's recorded value; None uses the current one.
    """
    if optimizer == SPSA:
        return 1.0
    return PARAMETERS[name][5] if perturb_scale is None else perturb_scale


def displacement(name, start, value, optimizer=SWEEP, scale=None, perturb_scale=None):
    """start -> value in the optimizer's unit, measured in tuning coordinates."""
    return ((to_unit(name, value, scale) - to_unit(name, start, scale))
            / width(name, optimizer, perturb_scale))


def displaced(name, start, move, optimizer=SWEEP, scale=None, perturb_scale=None):
    """Inverse of displacement(): the physical value move units from start."""
    u = to_unit(name, start, scale) + move * width(name, optimizer, perturb_scale)
    return from_unit(name, u, scale, rounded=False)


def cohorts(runs):
    groups = {}
    seen = {}
    for run in runs:
        identity = run.get('identity')
        if identity is not None and identity in seen:
            raise ValueError(f"{run['path']} is a copy of {seen[identity]}; pass each run once")
        seen[identity] = run.get('path')
        groups.setdefault(run['mode'], []).append(run)
    for mode, members in groups.items():
        if any(sorted(run['start']) != sorted(members[0]['start']) for run in members):
            raise ValueError(f'{mode}: runs tune different parameter sets')
        if any(run['start'] != members[0]['start'] for run in members):
            raise ValueError(f'{mode}: runs start from different values; '
                             'aggregate them separately')
        if any(run['optimizer'] != members[0]['optimizer'] for run in members):
            raise ValueError(f'{mode}: mixes optimizers (SPSA in range units or widths, '
                             'coordinate sweeps), whose displacement units differ; '
                             'aggregate them separately')
        differing = sorted(key for key in members[0]['objective']
                           if any(run['objective'][key] != members[0]['objective'][key]
                                  for run in members))
        if differing:
            raise ValueError(f"{mode}: runs tuned with different objectives ({', '.join(differing)}); "
                             'aggregate them separately')
        if any(run['scales'] != members[0]['scales'] for run in members):
            raise ValueError(f'{mode}: runs tuned with different parameter scales; '
                             'aggregate them separately')
        if any(run['perturb_scales'] != members[0]['perturb_scales'] for run in members):
            raise ValueError(f'{mode}: runs tuned with different perturb_scale values; '
                             'aggregate them separately')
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
    """Clip to bounds, round integers and enforce PARAM_CONSTRAINTS.

    The result satisfies every bound and every constraint whose two sides
    are both in values (param_metadata.project_onto_constraints).
    """
    return project_onto_constraints(values)


def aggregate(runs):
    merged, report = {}, []
    for mode, members in cohorts(runs):
        names = sorted(members[0]['start'])
        optimizer = members[0]['optimizer']
        scales = members[0]['scales']
        widths = members[0]['perturb_scales']
        rows = [[displacement(n, run['start'][n], run['values'][n], optimizer, scales[n],
                              widths[n])
                 for n in names] for run in members]
        mean, factor, noise, method = shrinkage(rows)
        start = members[0]['start']
        values = project({n: displaced(n, start[n], factor * m, optimizer, scales[n], widths[n])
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
            frozen_skipped=sorted(set().union(*(r['frozen'] for r in members))),
            parameters={n: dict(scale=scales[n], perturb_scale=widths[n], start=start[n],
                                mean_displacement=mean[i],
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
        if cohort['frozen_skipped']:
            lines.append(f"  frozen, not aggregated: {', '.join(cohort['frozen_skipped'])}")
        for name, row in cohort['parameters'].items():
            sd = '-' if row['run_sd'] is None else f"{row['run_sd']:.2f}"
            moves = ' '.join(f'{x:+.2f}' for x in row['runs'])
            name = name + (' (log)' if row['scale'] != LINEAR else '')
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
    try:
        merged, report = aggregate([load_run(path) for path in args.winners])
    except (OSError, ValueError) as error:
        parser.exit(1, f'Error: {error}\n')
    text = 'JAMES-STEIN AGGREGATED WINNERS\n'
    text += ''.join(f'#define {n} {merged[n]:.17g}\n' for n in sorted(merged))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text)
    args.output.with_suffix('.json').write_text(json.dumps(report, indent=2) + '\n')
    print(format_report(report))
    print(f'Wrote {args.output}')


if __name__ == '__main__':
    main()
