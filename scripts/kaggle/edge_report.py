"""Per sweep winner: moved parameters in grid widths, flagged at the grid edge.

usage: edge_report.py GRID_MAX OUT_DIR...
EDGE = chose the largest grid offset; BOUND = landed on a bound or constraint.
"""
import glob, json, sys
from pathlib import Path
from skyscraper_native.param_metadata import PARAM_METADATA, to_unit
ROWS = {row[0]: row for row in PARAM_METADATA}

PERTURB = 0.03
grid_max = float(sys.argv[1])
flagged = {}
for directory in sys.argv[2:]:
    for path in sorted(glob.glob(f'{directory}/*sweep_winners_*.json')):
        data = json.loads(Path(path).read_text())
        start, end = data['initial_parameters'], data['final_parameters']
        cells = []
        for name in end:
            if end[name] == start[name]:
                continue
            row = ROWS[name]
            low, high, scale = row[1], row[2], row[5]
            moved = (to_unit(name, end[name]) - to_unit(name, start[name])) / (scale * PERTURB)
            tag = ''
            if min(abs(end[name] - low), abs(end[name] - high)) <= 1e-9 * max(1, abs(end[name])):
                tag = 'BOUND'
            elif abs(abs(moved) - grid_max) < 0.01 * grid_max:
                tag = 'EDGE'
            if tag:
                flagged.setdefault(tag, {}).setdefault(name, 0)
                flagged[tag][name] += 1
            cells.append(f'{name}:{moved:+.3g}{"!" + tag if tag else ""}')
        print(Path(path).name.split('winners_')[1], ' '.join(cells))
for tag, names in flagged.items():
    print(f'\n{tag}:', ', '.join(f'{k}×{v}' for k, v in sorted(names.items())))
