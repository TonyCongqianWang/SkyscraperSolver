"""Tuning view of the parameter registry (config/parameters.toml).

The data come from param_registry, generated from the registry; change the
registry and run `make generate`, never this module's tables.
"""
import math

from .param_registry import CONSTRAINTS, PARAMETERS

_TYPES = {'int': int, 'double': float}

# PARAM_METADATA maps each SPSA parameter to (name, min_val, max_val, default_val, type, perturb_scale)
# Bounds and defaults are physical values. perturb_scale is a fraction of the
# parameter's range in tuning coordinates (see PARAM_SCALES below). The
# default is the tuning starting point: the registry's tuning_default where
# it records one (only `apply_winners --no-update-tune` does), otherwise the
# compiled default.
PARAM_METADATA = [
    (name, low, high, default if tuning_default is None else tuning_default, _TYPES[kind], perturb)
    for name, _, kind, default, tuning_default, low, high, _, perturb, _, _ in PARAMETERS
]

# The member of t_solver_params (src/c/parameters/params_struct.h) behind
# each parameter, and the value the solver is compiled with.
PARAM_MEMBERS = {row[0]: row[1] for row in PARAMETERS}
COMPILED_DEFAULTS = {row[0]: row[3] for row in PARAMETERS}

# PARAM_CONSTRAINTS defines linear constraints between parameters.
# Format: (param_min_name, param_max_name, eps)
# enforces: physical_value(param_min_name) <= physical_value(param_max_name) + eps
PARAM_CONSTRAINTS = list(CONSTRAINTS)

# PARAM_SCALES declares the tuning scale of a parameter; unlisted parameters
# are linear. Optimizers work in tuning coordinates u in [0, 1]:
#   linear: u = (value - min) / (max - min)
#   log:    u = log(value / min) / log(max / min)
# so a fixed step in u is an additive change for a linear parameter and a
# multiplicative one for a log parameter. Bounds stay physical.
#
# PERIOD_COEF_SCALE_* (issue #110): the tuned values (74..1267) sit at the
# bottom of [2.5, 12500], where a linear step sized for the range overshoots
# the small values. In log coordinates the range is log(5000) ~= 8.52, and
# perturb_scale 0.5 makes one sweep width (--perturb 0.03) 0.03 * 0.5 * 8.52
# ~= 0.128 in log units, a factor of about 1.14 per width: the +-0.5..+-4
# sweep grid spans factors 1.07..1.67, and SPSA's +-c probes are +-14 %.
LINEAR, LOG = 'linear', 'log'
PARAM_SCALES = {row[0]: row[7] for row in PARAMETERS if row[7] != LINEAR}

# FROZEN_PARAMS sit at a natural bound (issue #110): within about one sweep
# step of 0, or of 1.0 where the entropy gate is effectively off, so
# perturbations were clipped and wasted. They keep their current defaults and
# are excluded from every tune mode and sweep; requesting one is an error.
# Frozen is tuning policy only: any value within the bounds stays valid for
# sky_set_parameters and other consumers.
FROZEN_PARAMS = frozenset(row[0] for row in PARAMETERS if row[9])

_ROWS = {row[0]: row for row in PARAM_METADATA}


def _validate_scales():
    for name, scale in PARAM_SCALES.items():
        _, low, high, _, kind, _ = _ROWS[name]
        if scale not in (LINEAR, LOG):
            raise ValueError(f'{name}: unknown scale {scale!r}')
        if scale == LOG and not (kind is float and 0 < low < high):
            raise ValueError(f'{name}: a log scale needs a float with 0 < min < max')
    unknown = FROZEN_PARAMS - _ROWS.keys()
    if unknown:
        raise ValueError(f'Unknown frozen parameters: {sorted(unknown)}')


_validate_scales()


def _row(param):
    """A PARAM_METADATA row, given either the row itself or its name."""
    return _ROWS[param] if isinstance(param, str) else param


def param_scale(param):
    """'linear' or 'log' for a parameter name or PARAM_METADATA row."""
    return PARAM_SCALES.get(param if isinstance(param, str) else param[0], LINEAR)


def to_unit(param, value, scale=None):
    """Physical value -> tuning coordinate in [0, 1] (clipped to the bounds).

    param is a name or a PARAM_METADATA row; scale overrides PARAM_SCALES
    (e.g. the scale recorded in an older run's sidecar).
    """
    _, low, high, _, _, _ = _row(param)
    if not high > low:
        return 0.0
    value = min(high, max(low, value))
    if (scale or param_scale(param)) == LOG:
        return math.log(value / low) / math.log(high / low)
    return (value - low) / (high - low)


def from_unit(param, u, scale=None, rounded=True):
    """Tuning coordinate -> physical value; u is clipped to [0, 1].

    Integer parameters are rounded unless rounded=False; a double clipped to
    a bound written as an integer in parameters.toml is still a float.
    """
    _, low, high, _, kind, _ = _row(param)
    u = min(1.0, max(0.0, u))
    if not high > low or u == 0.0:
        value = low
    elif u == 1.0:
        value = high
    elif (scale or param_scale(param)) == LOG:
        value = min(high, max(low, low * math.exp(u * math.log(high / low))))
    else:
        value = low + u * (high - low)
    if kind is int:
        return int(round(value)) if rounded else value
    return float(value)


def offset_value(param, value, offset, scale=None, rounded=True):
    """Move a physical value by offset tuning coordinates, within the bounds."""
    return from_unit(param, to_unit(param, value, scale) + offset, scale, rounded)


def require_tunable(names):
    """Raise ValueError if any of names is frozen."""
    frozen = sorted(set(names) & FROZEN_PARAMS)
    if frozen:
        raise ValueError('Frozen parameters cannot be tuned: ' + ', '.join(frozen)
                         + ' (frozen in config/parameters.toml)')


# Tune-mode groups, from each parameter's registry group: a strategy
# subgroup ("strategy:<name>"), a math group by board size ("math:all",
# "math:7", ...), or "d3". D3 lookahead is off by default
# (src/c/parameters/lookahead_depth.c); its thresholds and period-matrix
# entries stay out of the strategy groups, to be swept on their own once D3
# is enabled.
STRATEGY_PARAM_GROUPS = {
    "effective-depth": set(),
    "prune-method": set(),
    "prune-line": set(),
    "check-lookahead": set(),
    "check-main": set(),
    "lookahead-continue": set(),
    "main-continue": set(),
    "period-base": set(),
    "period-matrix": set(),
    "prune-priority": set(),
}
MATH_PARAM_GROUPS = {
    "all": set(),
    "7": set(),
    "8": set(),
    "9": set()
}
STRATEGY_PARAM_NAMES = set()
EFFECTIVE_DEPTH_PARAM_NAMES = STRATEGY_PARAM_GROUPS["effective-depth"]
D3_PARAM_NAMES = set()

for _name, *_, _group in PARAMETERS:
    _kind, _, _sub = _group.partition(":")
    if _kind == "strategy":
        STRATEGY_PARAM_GROUPS[_sub].add(_name)
        STRATEGY_PARAM_NAMES.add(_name)
    elif _kind == "math":
        MATH_PARAM_GROUPS[_sub].add(_name)
    else:
        D3_PARAM_NAMES.add(_name)


def get_active_param_names(tune_mode, size, include_frozen=False):
    """Parameters a tune mode tunes for a size, without FROZEN_PARAMS.

    include_frozen=True gives the membership before freezing, e.g. to read
    historical runs that still tuned them.
    """
    active_math = set(MATH_PARAM_GROUPS["all"])
    if str(size) in MATH_PARAM_GROUPS:
        active_math.update(MATH_PARAM_GROUPS[str(size)])

    if tune_mode == "effective-depth":
        names = set(EFFECTIVE_DEPTH_PARAM_NAMES)
    elif tune_mode == "math":
        names = active_math
    elif tune_mode == "strategy":
        names = set(STRATEGY_PARAM_NAMES)
    else:
        names = STRATEGY_PARAM_NAMES.union(active_math)
    return names if include_frozen else names - FROZEN_PARAMS
