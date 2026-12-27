"""Portable, self-contained provenance saved beside every SPSA winner."""
import hashlib
import json
from pathlib import Path
import subprocess
import platform
import sqlite3
import sys
from datetime import datetime, timezone

import numpy

from skyscraper_native.param_metadata import FROZEN_PARAMS, param_scale
from skyscraper_tools.tuning.tuning_objective import DEFAULT_BATCH_SIZES

from skyscraper_tools.repository import ROOT as ROOT_DIR


def _json_compatible(value):
    """Make paths portable (relative to the repository when inside it) and
    NumPy values plain, without masking other JSON type errors."""
    if isinstance(value, Path):
        try:
            return value.resolve().relative_to(ROOT_DIR).as_posix()
        except ValueError:
            return str(value)
    if isinstance(value, dict):
        return {key: _json_compatible(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        items = sorted(value) if isinstance(value, (set, frozenset)) else value
        return [_json_compatible(item) for item in items]
    if hasattr(value, 'item') and hasattr(value, 'dtype'):  # NumPy scalar
        return value.item()
    return value


def clue_identity(clues):
    """Hash the ordered dataset actually loaded, independent of its location."""
    content = ''.join(f'{clue}\n' for clue in clues).encode('utf-8')
    return {'count': len(clues), 'sha256': hashlib.sha256(content).hexdigest()}


def build_run_metadata(args, datasets, parameters, active_names, workers,
                       initial_parameters):
    """Provenance of a tuning run.

    datasets maps a name to an identity mapping (e.g. a puzzle database's
    meta identity, see tuning_work_runtime.database_identity) or, for older
    callers, to a list of clue strings that is hashed with clue_identity.
    """
    def git(*arguments):
        try:
            return subprocess.check_output(
                ['git', *arguments], cwd=ROOT_DIR, text=True,
                stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    revision = git('rev-parse', 'HEAD')
    status = git('status', '--porcelain', '--untracked-files=no')
    sources = {}
    for pattern in ('src/c/**/*.c', 'src/c/**/*.h', 'src/c/components.mk', 'include/**/*.h',
                    'src/python/skyscraper_native/*.py', 'src/python/skyscraper_tools/**/*.py',
                    'Makefile'):
        for path in sorted(ROOT_DIR.glob(pattern)):
            sources[path.relative_to(ROOT_DIR).as_posix()] = hashlib.sha256(
                path.read_bytes()).hexdigest()
    return {
        'schema_version': 2,
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'size': args.size,
        'seed': args.seed,
        'revision': revision,
        'tracked_worktree_dirty': bool(status) if status is not None else None,
        'source_sha256': sources,
        'python_version': sys.version,
        'numpy_version': numpy.__version__,
        'sqlite_version': sqlite3.sqlite_version,
        'platform': platform.platform(),
        'config': {key: _json_compatible(value) for key, value in
                   vars(args).items() if key != 'log'},
        'workers': workers,
        'batch_size': args.batch_size if args.batch_size is not None else
                      DEFAULT_BATCH_SIZES.get(args.size),
        'defaults': {row[0]: row[3] for row in parameters},
        'initial_parameters': initial_parameters,
        'active_parameters': sorted(active_names),
        # perturb_scale and scale are read back by aggregate_runs.py, so
        # runs stay comparable after either changes in param_metadata.py.
        'parameter_metadata': [
            {'name': name, 'min': low, 'max': high, 'default': default,
             'type': kind.__name__, 'perturb_scale': scale,
             'scale': param_scale(name)}
            for name, low, high, default, kind, scale in parameters],
        'frozen_parameters': sorted(FROZEN_PARAMS),
        'datasets': {key: dict(value) if isinstance(value, dict) else clue_identity(value)
                     for key, value in sorted(datasets.items())},
    }


def run_identity(metadata):
    """What copies of one run share; None if the sidecar does not record it."""
    created = metadata.get('created_at_utc')
    return None if created is None else (metadata.get('seed'), created)


def reserve_winners_path(folder, stem):
    """The first unused folder/stem_<n>.txt. It is taken by creating its .json
    sidecar at once, so that runs which start at the same time get different files."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    index = 0
    while True:
        path = folder / f'{stem}_{index}.txt'
        index += 1
        if path.exists():
            continue
        try:
            with path.with_suffix('.json').open('x') as sidecar:
                sidecar.write('{"complete": false}\n')
        except FileExistsError:
            continue
        return path


def save_run_metadata(winners_path, metadata, label):
    payload = dict(metadata, label=label, complete=label.startswith('Final'))
    path = Path(winners_path).with_suffix('.json')
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(_json_compatible(payload),
                                   indent=2, sort_keys=True) + '\n')
    temporary.replace(path)
