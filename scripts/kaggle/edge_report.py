"""Per sweep winner: moved parameters in grid widths, flagged at the grid edge.

usage: edge_report.py [--perturb FRACTION] GRID_MAX OUT_DIR...

EDGE = chose the largest grid offset; BOUND = landed on a bound or constraint.
A grid width is perturb * perturb_scale in tuning units. --perturb is the
sweep's --perturb; without it each winner's sidecar supplies its own
(config.perturb), and a sidecar without one is an error.
"""
import argparse
import json
import math
import sys

from skyscraper_native.param_metadata import PARAM_METADATA, offset_value, to_unit
from sweep_report import sweep_winners

ROWS = {row[0]: row for row in PARAM_METADATA}


def run_perturb(data, override, path):
    """The perturbation fraction of one sweep run."""
    if override is not None:
        return override
    value = (data.get('config') or {}).get('perturb')
    if value is None:
        raise ValueError(f'{path}: no config.perturb in the sidecar; pass --perturb')
    return float(value)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--perturb', type=float, default=None,
                        help="The sweeps' --perturb (default: each sidecar's config.perturb)")
    parser.add_argument('grid_max', type=float, help='Largest |offset| of the sweep grid')
    parser.add_argument('directories', nargs='+', help='Fetched version directories')
    args = parser.parse_args(argv)
    if args.perturb is not None and args.perturb <= 0:
        parser.error('--perturb must be positive')
    flagged = {}
    for directory in args.directories:
        for path in sweep_winners(directory):
            data = json.loads(path.read_text())
            try:
                perturb = run_perturb(data, args.perturb, path)
            except ValueError as error:
                print(f'error: {error}', file=sys.stderr)
                return 1
            start, end = data['initial_parameters'], data['final_parameters']
            cells = []
            for name in end:
                if end[name] == start[name]:
                    continue
                row = ROWS[name]
                low, high, scale = row[1], row[2], row[5]
                moved = (to_unit(row, end[name]) - to_unit(row, start[name])) / (scale * perturb)
                tag = ''
                if min(abs(end[name] - low), abs(end[name] - high)) <= 1e-9 * max(1, abs(end[name])):
                    tag = 'BOUND'
                elif (abs(abs(moved) - args.grid_max) < 0.01 * args.grid_max
                      # An integer was rounded from the edge to its value.
                      or row[4] is int and end[name] == offset_value(
                          row, start[name], math.copysign(args.grid_max * scale * perturb, moved))):
                    tag = 'EDGE'
                if tag:
                    flagged.setdefault(tag, {}).setdefault(name, 0)
                    flagged[tag][name] += 1
                cells.append(f'{name}:{moved:+.3g}{"!" + tag if tag else ""}')
            print(path.name.split('winners_')[1], ' '.join(cells))
    for tag, names in flagged.items():
        print(f'\n{tag}:', ', '.join(f'{k}×{v}' for k, v in sorted(names.items())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
