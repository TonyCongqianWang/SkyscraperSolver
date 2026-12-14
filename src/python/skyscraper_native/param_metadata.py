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


def _violated(values, low, high, eps):
    return values[low] > values[high] + eps


def _move(values, name, target, up):
    """Move values[name] towards target within its bounds; integers round outwards."""
    _, low, high, _, kind, _ = _ROWS[name]
    if kind is int:
        target = math.ceil(target) if up else math.floor(target)
    target = min(high, max(low, target))
    if (target > values[name]) if up else (target < values[name]):
        values[name] = float(target)
        return True
    return False


def _sweep(values, rows, up):
    """Raise the high sides (up) or lower the low sides of violated constraints.

    Bellman-Ford style: repeats until no constraint moves, at most once per
    constraint and a few times more for floating-point rounding.
    """
    for _ in range(len(rows) + 4):
        moved = False
        for low, high, eps, move_low, move_high in rows:
            if not _violated(values, low, high, eps):
                continue
            if up and move_high:
                target = values[low] - eps
                if values[low] > target + eps:
                    target = math.nextafter(target, math.inf)
                moved |= _move(values, high, target, True)
            elif not up and move_low:
                target = values[high] + eps
                if target > values[high] + eps:
                    target = math.nextafter(target, -math.inf)
                moved |= _move(values, low, target, False)
        if not moved:
            return


def project_onto_constraints(values, movable=None, cycles=2000, tol=1e-13):
    """Project physical values onto their bounds and PARAM_CONSTRAINTS.

    values maps parameter names to physical values; it is updated in place
    and returned. Constraints with a side missing from values are ignored.
    movable (a set of names), if given, restricts the projection to those
    parameters: a constraint with one movable side moves only that side, one
    with neither is left alone, so inactive and frozen parameters never move.

    Dykstra's algorithm over the bounds and the constraint half-spaces gives
    the nearest feasible point; a violated pair with both sides movable is
    moved halfway each, as by a single pairwise projection. It converges
    only in the limit, so a final sweep raises the high side, then lowers the
    low side, of every constraint still violated until all hold exactly.
    Raises ValueError if the movable parameters cannot satisfy them.
    """
    movable = set(values) if movable is None else set(movable) & set(values)
    for name in movable:
        _, low, high, _, kind, _ = _ROWS[name]
        value = min(high, max(low, values[name]))
        values[name] = float(round(value)) if kind is int else value
    rows = [(low, high, eps, low in movable, high in movable)
            for low, high, eps in PARAM_CONSTRAINTS
            if low in values and high in values and (low in movable or high in movable)]
    names = sorted({name for row in rows for name in row[:2]} & movable)
    box = {name: 0.0 for name in names}
    increments = [0.0] * len(rows)
    for _ in range(cycles if rows else 0):
        change = 0.0
        for name in names:
            _, low, high, _, _, _ = _ROWS[name]
            shifted = values[name] + box[name]
            clipped = min(high, max(low, shifted))
            box[name] = shifted - clipped
            change += abs(clipped - values[name])
            values[name] = clipped
        for k, (low, high, eps, move_low, move_high) in enumerate(rows):
            share = 1.0 / (move_low + move_high)
            shifted_low = values[low] + (increments[k] if move_low else 0.0)
            shifted_high = values[high] - (increments[k] if move_high else 0.0)
            excess = max(0.0, (shifted_low - shifted_high - eps) * share)
            new_low = shifted_low - excess if move_low else values[low]
            new_high = shifted_high + excess if move_high else values[high]
            increments[k] = excess
            change += abs(new_low - values[low]) + abs(new_high - values[high])
            values[low], values[high] = new_low, new_high
        if change < tol:
            break
    for name in names:
        _, low, high, _, kind, _ = _ROWS[name]
        value = min(high, max(low, values[name]))
        values[name] = float(round(value)) if kind is int else value
    _sweep(values, rows, True)
    _sweep(values, rows, False)
    broken = [(low, high) for low, high, eps, *_ in rows if _violated(values, low, high, eps)]
    if broken:
        raise InfeasibleConstraints(broken, movable)
    return values


class InfeasibleConstraints(ValueError):
    """The movable parameters cannot satisfy their bounds and constraints.

    broken lists the (low, high) constraints still violated, movable the
    names the projection was allowed to move.
    """

    def __init__(self, broken, movable, message=None):
        super().__init__(message or f'Bounds and constraints cannot all hold: {broken}')
        self.broken = list(broken)
        self.movable = frozenset(movable)


def project_theta(theta, movable=None):
    """project_onto_constraints for tuning coordinates aligned with PARAM_METADATA.

    movable is a set of indices. Only the constrained coordinates are
    converted and projected; every other coordinate is returned unchanged.
    A movable coordinate whose physical value moved is converted back; one
    outside [0, 1] whose clipped value already holds is clipped; the others
    are returned bit-identical, without a round trip through to_unit.
    """
    index = {row[0]: i for i, row in enumerate(PARAM_METADATA)}
    names = {name for row in PARAM_CONSTRAINTS for name in row[:2] if name in index}
    values = {name: from_unit(name, theta[index[name]], rounded=False) for name in names}
    start = dict(values)
    allowed = names if movable is None else {
        name for name in names if index[name] in movable}
    projected = list(theta)
    for name, value in project_onto_constraints(values, allowed).items():
        if value != start[name]:
            projected[index[name]] = to_unit(name, value)
        elif name in allowed:
            projected[index[name]] = min(1.0, max(0.0, projected[index[name]]))
    return projected


def require_feasible(theta, movable=None, context='run'):
    """Fail early, with the fixed sides named, if project_theta(theta, movable)
    cannot hold every bound and constraint.

    Whether it can depends only on the coordinates that never move, so one
    check before a run covers every projection of the run.
    """
    try:
        project_theta(theta, movable)
    except InfeasibleConstraints as error:
        pairs = ', '.join(
            f'{low}{"" if low in error.movable else " (fixed)"} <= '
            f'{high}{"" if high in error.movable else " (fixed)"}'
            for low, high in error.broken)
        raise InfeasibleConstraints(error.broken, error.movable, (
            f'{context}: the movable parameters cannot satisfy {pairs} with the '
            'fixed values; move a fixed side into the tuned set or change its '
            'value')) from None


def require_tunable(names):
    """Raise ValueError if any of names is frozen."""
    frozen = sorted(set(names) & FROZEN_PARAMS)
    if frozen:
        raise ValueError('Frozen parameters cannot be tuned: ' + ', '.join(frozen)
                         + ' (frozen in config/parameters.toml)')


# Tune-mode groups, from each parameter's registry group: a strategy
# subgroup ("strategy:<name>") or a math group by board size ("math:all",
# "math:7", ...).
STRATEGY_PARAM_GROUPS = {
    "effective-depth": set(),
    "prune-method": set(),
    "prune-line": set(),
    "check-lookahead": set(),
    "check-main": set(),
    "lookahead-continue": set(),
    "main-continue": set(),
    "period-base": set(),
    "lookahead-schedule": set(),
}
MATH_PARAM_GROUPS = {
    "all": set(),
    "7": set(),
    "8": set(),
    "9": set()
}
STRATEGY_PARAM_NAMES = set()
EFFECTIVE_DEPTH_PARAM_NAMES = STRATEGY_PARAM_GROUPS["effective-depth"]

for _name, *_, _group in PARAMETERS:
    _kind, _, _sub = _group.partition(":")
    if _kind == "strategy":
        STRATEGY_PARAM_GROUPS[_sub].add(_name)
        STRATEGY_PARAM_NAMES.add(_name)
    else:
        MATH_PARAM_GROUPS[_sub].add(_name)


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
