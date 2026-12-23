"""Read winners files: the parameter values a tuning run selected.

The one parser of apply_winners.py, the comparison
(compare_performance.py), aggregate_runs.py and analyze_spsa_runs.py. A
line is one of:

- ``#define NAME VALUE`` (what spsa_tune.py and sweep_tune.py write),
- ``NAME = VALUE``,
- a comment (``#`` up to the end of the line; a trailing comment after a
  value is allowed) or blank,
- the title lines the tuning tools write above the values
  (``SPSA WINNING PARAMETERS ...`` from spsa_tune.py, ``SWEEP WINNING
  PARAMETERS ...`` from sweep_tune.py, ``JAMES-STEIN AGGREGATED WINNERS``
  from aggregate_runs.py, ``SPSA WINNING GENERALIZED HYPERPARAMETERS ...``
  from older SPSA runs, and a rule of ``=``).

Any other line, a value that is not a number and a name set twice are
errors, so a typo cannot drop a winner silently. Names in use before the
December 2026 rename (RENAMED_PARAMS) are read as the current ones. Standard
library only.
"""
import re
from pathlib import Path

NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')
_KNOTS = ('P00', 'P1_64', 'P25', 'P50', 'P100')
# Former family name -> current one (docs/pruning-schedule.md#parameter-names).
_RENAMED_FAMILIES = {
    'PRUNE_MIN_ENTROPY_CONSTR': 'CP_MIN_ENTROPY',
    'PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE': 'CP_LINE_MIN_ENTROPY',
    'CONSTR_LOCAL_MAX_ENTROPY': 'CP_LINE_MAX_ENTROPY',
    'PERIOD_COEF_SCALE': 'CP_PERIOD_COEF_SCALE',
    'PRUNE_MIN_ENTROPY_D1': 'LA_MIN_ENTROPY',
    'PRUNE_MIN_ENTROPY_MAIN_PROP_GRID': 'CHECK_MIN_ENTROPY',
    'PRUNE_MIN_ENTROPY_MAIN_PROP_LINE': 'CHECK_LINE_MIN_ENTROPY',
    'MAIN_CONSTR_LOCAL_MAX_ENTROPY': 'CHECK_LINE_MAX_ENTROPY',
    'PRUNE_MIN_ENTROPY_MAIN_PROP_CONT': 'CHECK_CONT_MIN_ENTROPY',
}
RENAMED_PARAMS = {f'{old}_{knot}': f'{new}_{knot}'
                  for old, new in _RENAMED_FAMILIES.items() for knot in _KNOTS}


def current_name(name):
    """The current name of a parameter, given its current or former name."""
    return RENAMED_PARAMS.get(name, name)


def current_metadata(metadata):
    """A run sidecar with former parameter names replaced by current ones."""
    renamed = dict(metadata)
    for key in ('active_parameters',):
        if isinstance(renamed.get(key), list):
            renamed[key] = [current_name(n) for n in renamed[key]]
    for key in ('initial_parameters', 'defaults'):
        if isinstance(renamed.get(key), dict):
            renamed[key] = {current_name(n): v for n, v in renamed[key].items()}
    if isinstance(renamed.get('parameter_metadata'), list):
        renamed['parameter_metadata'] = [
            {**row, 'name': current_name(row['name'])} if isinstance(row, dict) and 'name' in row else row
            for row in renamed['parameter_metadata']]
    return renamed


TITLES = ('SPSA WINNING PARAMETERS', 'SWEEP WINNING PARAMETERS',
          'JAMES-STEIN AGGREGATED WINNERS',
          'SPSA WINNING GENERALIZED HYPERPARAMETERS')


def _strip_comment(text):
    return text.split('#', 1)[0].strip()


def _entry(line):
    """(name, value) of a value line, None for a comment, blank or title line.

    Raises ValueError (without location) for anything else.
    """
    stripped = line.strip()
    define = re.match(r'#define\s+(.*)\Z', stripped)
    if define:
        parts = _strip_comment(define[1]).split()
        if len(parts) != 2:
            raise ValueError('expected "#define NAME VALUE"')
        name, value = parts
    else:
        code = _strip_comment(stripped)
        if not code or code.startswith(TITLES) or set(code) == {'='}:
            return None
        if '=' not in code:
            raise ValueError('expected "#define NAME VALUE" or "NAME = VALUE"')
        name, value = (part.strip() for part in code.split('=', 1))
        if not value or len(value.split()) != 1:
            raise ValueError('expected "NAME = VALUE"')
    if not NAME.match(name):
        raise ValueError(f'invalid parameter name {name!r}')
    try:
        float(value)
    except ValueError:
        raise ValueError(f'value of {name} is not a number: {value!r}') from None
    return name, value


def parse_winners_text(text, source='<winners>'):
    """{name: value string} of a winners file's text, in file order."""
    values, lines = {}, {}
    for number, line in enumerate(text.splitlines(), 1):
        try:
            entry = _entry(line)
        except ValueError as error:
            raise ValueError(f'{source}:{number}: {error}: {line.strip()!r}') from None
        if entry is None:
            continue
        name, value = entry
        name = current_name(name)
        if name in values:
            raise ValueError(f'{source}:{number}: {name} is set twice '
                             f'(first on line {lines[name]})')
        values[name], lines[name] = value, number
    return values


def read_winners(path):
    """{name: value string} of a winners file; ValueError on a malformed line."""
    return parse_winners_text(Path(path).read_text(), str(path))
