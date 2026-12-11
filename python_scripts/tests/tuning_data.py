"""Tiny puzzle databases and stand-ins for the tuning tests.

make_databases(directory) writes le7/s8/s9.sqlite with a handful of squares
through the puzzle_data generator (about two seconds, no Numba needed).
"""
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT, ROOT / 'python_scripts'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from python_interface.build import SUFFIX, VARIANTS  # noqa: E402
from python_scripts.interface_runner import BUILD_COMMAND, DEFAULT_LIBRARY_DIR  # noqa: E402
from tuning_work_runtime import Evaluation  # noqa: E402

COUNTS = {'le7': {'train': 26, 'val': 26, 'benchmark': 1},
          's8': {'train': 4, 'val': 2, 'benchmark': 1},
          's9': {'train': 4, 'val': 2, 'benchmark': 1}}
MASKS = 10


def libraries_built():
    return all((DEFAULT_LIBRARY_DIR / (variant + SUFFIX)).is_file() for variant in VARIANTS)


SKIP_REASON = f'interface libraries not built; run {BUILD_COMMAND}'


def make_databases(directory, groups=('le7', 's8', 's9')):
    from python_scripts.puzzle_data import generate as gen
    directory = Path(directory)
    for group in groups:
        gen.generate(group, directory / f'{group}.sqlite', seed=11, counts=COUNTS[group],
                     masks=MASKS, burn_in=400, gap=60, chain_length=20,
                     created_at='2026-01-01T00:00:00Z', log=lambda message: None)
    return directory


class FakeEvaluator:
    """TuningEvaluator stand-in: seconds/nodes from a function of the batch."""

    def __init__(self, score=lambda batch, parameters: (0.01, 500.0)):
        self.score = score
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def evaluate(self, batch, parameters=None):
        self.calls.append((batch.size, len(batch), parameters))
        seconds, nodes = self.score(batch, parameters)
        return Evaluation(size=batch.size, seconds=np.full(len(batch), float(seconds)),
                          nodes=np.full(len(batch), float(nodes)), timeouts=0, limits=0,
                          budget=1.0)

    def budget(self, size):
        return 1.0

    def describe(self):
        return {'variant': 'fake', 'time_budget_seconds': 1.0, 'work_model_sha256': None,
                'work_model_source': None, 'build_info': {'variant': 'fake'}}
