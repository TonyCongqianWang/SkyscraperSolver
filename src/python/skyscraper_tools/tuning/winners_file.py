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
errors, so a typo cannot drop a winner silently. Standard library only.
"""
import math
import re
from pathlib import Path

NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')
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
        if name in values:
            raise ValueError(f'{source}:{number}: {name} is set twice '
                             f'(first on line {lines[name]})')
        values[name], lines[name] = value, number
    return values


def winner_value(name, kind, raw):
    """A winner as its parameter's type (int or float).

    An integer parameter needs a whole number (4 or 4.0): apply_winners.py and
    the comparison must never round the same file to different values.
    """
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError(f'value of {name} is not finite: {raw}')
    if kind is int:
        if not value.is_integer():
            raise ValueError(f'{name} needs a whole number, got {raw}')
        return int(value)
    return value


def read_winners(path):
    """{name: value string} of a winners file; ValueError on a malformed line."""
    return parse_winners_text(Path(path).read_text(), str(path))
