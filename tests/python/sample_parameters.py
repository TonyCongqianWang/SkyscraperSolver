"""The sample registry (sample_parameters.toml) in place of the solver's own.

A test module of the tuning tools installs it for all of its tests:

    from sample_parameters import setUpModule, tearDownModule  # noqa: F401

The tables of param_metadata and those derived from them are swapped in
place, so every module that imported them sees the sample. PARAM_METADATA and
the other tables below are the sample's, for constants of the test module.
"""
from pathlib import Path

import skyscraper_native.param_metadata as meta
from skyscraper_tools.benchmarking import compare_performance
from skyscraper_tools.parameters import load
from skyscraper_tools.tuning import aggregate_runs, analyze_spsa_runs, sweep_tune

REGISTRY = Path(__file__).with_suffix(".toml")
_DATA = load(REGISTRY)
_KINDS = {"int": int, "double": float}

PARAM_METADATA = [(e["name"], e["min"], e["max"], e["default"], _KINDS[e["type"]], e["perturb"])
                  for e in _DATA["parameter"]]
ROWS = {row[0]: row for row in PARAM_METADATA}
COMPILED_DEFAULTS = {row[0]: row[3] for row in PARAM_METADATA}
PARAM_MEMBERS = {e["name"]: e["member"] for e in _DATA["parameter"]}
PARAM_CONSTRAINTS = [(c["low"], c["high"], c["eps"]) for c in _DATA["constraint"]]
PARAM_SCALES = {e["name"]: e["scale"] for e in _DATA["parameter"] if e["scale"] != meta.LINEAR}
FROZEN_PARAMS = {e["name"] for e in _DATA["parameter"] if e["frozen"]}
PARAM_GROUPS = {group: {e["name"] for e in _DATA["parameter"] if e["group"] == group}
                for group in meta.PARAM_GROUPS}

_TABLES = (
    (meta.PARAM_METADATA, PARAM_METADATA), (meta._ROWS, ROWS),
    (meta.COMPILED_DEFAULTS, COMPILED_DEFAULTS), (meta.PARAM_MEMBERS, PARAM_MEMBERS),
    (meta.PARAM_CONSTRAINTS, PARAM_CONSTRAINTS), (meta.PARAM_SCALES, PARAM_SCALES),
    (meta.FROZEN_PARAMS, FROZEN_PARAMS), (meta.PARAM_GROUPS, PARAM_GROUPS),
    (sweep_tune.PARAMETERS, ROWS), (aggregate_runs.PARAMETERS, ROWS),
    (compare_performance.PARAMETERS, ROWS),
    (analyze_spsa_runs.DEFAULTS, COMPILED_DEFAULTS))
_saved = []


def _fill(table, content):
    table.clear()
    (table.extend if isinstance(table, list) else table.update)(content)


def setUpModule():
    _saved[:] = [table.copy() for table, _ in _TABLES]
    for table, sample in _TABLES:
        _fill(table, sample)


def tearDownModule():
    for (table, _), content in zip(_TABLES, _saved):
        _fill(table, content)
