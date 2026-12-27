#!/usr/bin/env python3
"""Per-parameter perturbation scales from coordinate-sweep loss curves.

    perturb_scales.py [--delta 0.01] [--clamp 8] SIDECAR.json [SIDECAR.json ...]

Each sweep sidecar holds, for every swept parameter, the loss of every grid
candidate around the value the parameter had when it was swept. For each
curve this finds, on both sides of the selected value, the distance in
tuning coordinates u at which the loss first rises by --delta above the
selected value's loss (linear interpolation between candidates). A side
that never rises that much counts as the distance to the farthest
candidate on it (a lower bound, marked '>'); a side with no candidate (the
value sits on a bound or constraint) is ignored. The parameter's
delta-width D is the geometric mean of its sides, then the geometric mean
over the sidecars that swept it.

SPSA probes a parameter at +-c * perturb_scale in u (c = --perturb, 0.03),
so under a quadratic fit the loss rise of a probe is about
delta * (c * perturb_scale / D)^2 (column 'rise'). The proposed scale puts
the probe at --probe-fraction of D (rise delta * fraction^2 for every
parameter), clamped to [scale / --clamp, scale * --clamp] and to at most
--max-scale. For an integer it is at least the scale whose probe is one unit
away, as rounding could undo a smaller one. A parameter whose curves never rise by --dead above their
minimum anywhere in the sweep range is marked DEAD: it does not affect the
objective at the current values of the others and is a freeze candidate.

--delta, --dead and the printed rises are for a loss with --shift-scale 1. The
loss of a puzzle with time x is log(x + S * shift), so a relative change moves
it (x + S * shift) / (x + shift) times less with --shift-scale S. That is
(1 + S) / 2 for a typical x, which is close to the shift. The losses of each
sidecar are multiplied by this factor for its recorded S. Changes that come
from a few very slow puzzles shrink less, so their rise is overestimated.
"""
import argparse
import collections
import json
import math
import sys
from pathlib import Path


def to_unit(meta, value):
    low, high = meta['min'], meta['max']
    if meta.get('scale') == 'log':
        return math.log(value / low) / math.log(high / low)
    return (value - low) / (high - low)


def side_distance(points, ref_u, ref_loss, delta):
    """(distance, crossed) along points sorted by distance from ref."""
    prev_d, prev_l = 0.0, ref_loss
    for d, loss in points:
        if loss >= ref_loss + delta:
            if loss == prev_l:
                return d, True
            t = (ref_loss + delta - prev_l) / (loss - prev_l)
            return prev_d + max(0.0, min(1.0, t)) * (d - prev_d), True
        prev_d, prev_l = d, loss
    return (points[-1][0] if points else None), False


def curve_width(entry, meta, delta):
    trials = entry['trials']
    ref_u = to_unit(meta, entry['selected'])
    ref = min(trials, key=lambda t: abs(to_unit(meta, t['value']) - ref_u))
    ref_loss = ref['score']
    left, right = [], []
    for t in trials:
        u = to_unit(meta, t['value'])
        if u < ref_u - 1e-12:
            left.append((ref_u - u, t['score']))
        elif u > ref_u + 1e-12:
            right.append((u - ref_u, t['score']))
    sides = []
    for pts in (sorted(left), sorted(right)):
        if pts:
            d, crossed = side_distance(pts, ref_u, ref_loss, delta)
            sides.append((max(d, 1e-6), crossed))
    if not sides:
        return None
    width = math.exp(sum(math.log(d) for d, _ in sides) / len(sides))
    span = max(t['score'] for t in trials) - ref_loss
    return width, all(c for _, c in sides), sides, span


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('sidecars', nargs='+', type=Path)
    parser.add_argument('--delta', type=float, default=0.01)
    parser.add_argument('--clamp', type=float, default=8.0)
    parser.add_argument('--probe-fraction', type=float, default=0.5)
    parser.add_argument('--max-scale', type=float, default=1.0)
    parser.add_argument('--dead', type=float, default=0.002)
    parser.add_argument('--perturb', type=float, default=0.03, help='SPSA c')
    parser.add_argument('--json', type=Path)
    args = parser.parse_args(argv)

    widths = collections.defaultdict(list)
    crossed = collections.defaultdict(list)
    spans = collections.defaultdict(list)
    metas, modes = {}, collections.defaultdict(set)
    for path in args.sidecars:
        data = json.loads(path.read_text())
        if 'history' not in data:  # such as sweep_winners_*_summary.json
            print(f'{path}: not a sweep sidecar, skipped', file=sys.stderr)
            continue
        shift_scale = (data.get('config') or {}).get('shift_scale') or 1.0
        factor = (1 + shift_scale) / 2
        meta = {m['name']: m for m in data['parameter_metadata']}
        for entry in data['history']:
            if isinstance(entry['selected'], dict):  # a family of knots in older runs
                continue
            name = entry['parameter']
            result = curve_width(entry, meta[name], args.delta / factor)
            if result is None:
                continue
            widths[name].append(result[0])
            crossed[name].append(result[1])
            spans[name].append(result[3] * factor)
            metas[name] = meta[name]
            modes[data['mode']].add(name)

    report = {}
    for mode in sorted(modes):
        names = sorted(modes[mode])
        D = {n: math.exp(sum(map(math.log, widths[n])) / len(widths[n])) for n in names}
        ps = {n: metas[n]['perturb_scale'] for n in names}
        print(f'\n## {mode} (delta {args.delta}, probe at {args.probe_fraction} D)')
        print('| parameter | runs | D (u) | max rise | scale | rise now | proposed | ratio |')
        print('|---|---:|---:|---:|---:|---:|---:|---:|')
        rows = []
        for n in names:
            new = args.probe_fraction * D[n] / args.perturb
            new = min(args.max_scale, ps[n] * args.clamp, max(ps[n] / args.clamp, new))
            if metas[n].get('type') == 'int':
                new = max(new, 1 / (args.perturb * (metas[n]['max'] - metas[n]['min'])))
            rise = args.delta * (args.perturb * ps[n] / D[n]) ** 2
            dead = max(spans[n]) < args.dead
            rows.append((dead, new / ps[n], n, new, rise))
        for dead, ratio, n, new, rise in sorted(rows):
            flag = '' if all(crossed[n]) else '>'
            print(f'| {n}{" DEAD" if dead else ""} | {len(widths[n])} | {flag}{D[n]:.4g} | '
                  f'{max(spans[n]):.3g} | {ps[n]:.4g} | {rise:.2e} | {new:.4g} | {ratio:.2f} |')
            report[n] = dict(mode=mode, runs=len(widths[n]), width=D[n], lower_bound=flag == '>',
                             max_rise=max(spans[n]), dead=dead, perturb_scale=ps[n],
                             proposed=new, rise=rise)
    if args.json:
        args.json.write_text(json.dumps(report, indent=1))


if __name__ == '__main__':
    sys.exit(main())
