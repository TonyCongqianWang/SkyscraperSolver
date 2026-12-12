"""The canonical parameter registry (config/parameters.toml) and its checks.

Standard library only (tomllib: Python 3.11+). Generation lives in
skyscraper_tools.parameters.generate; normal C builds never run it.
"""
from pathlib import Path
import re
import tomllib

from skyscraper_tools.repository import ROOT

REGISTRY = ROOT / "config" / "parameters.toml"
TYPES = ("int", "double")
SCALES = ("linear", "log")
STRATEGY_GROUPS = ("effective-depth", "prune-method", "prune-line", "check-lookahead",
                   "check-main", "lookahead-continue", "main-continue", "period-base",
                   "period-matrix", "prune-priority")
GROUPS = (tuple(f"strategy:{g}" for g in STRATEGY_GROUPS)
          + ("math:all", "math:7", "math:8", "math:9", "d3"))
_KEYS = {"name", "member", "type", "default", "tuning_default", "min", "max", "scale",
         "perturb", "frozen", "group"}
_REQUIRED = {"name", "member", "type", "default", "min", "max", "perturb", "group"}


class RegistryError(ValueError):
    pass


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RegistryError(f"{what} must be a number")
    return value


def validate(data):
    """Check a parsed registry and return it with defaults filled in."""
    if data.get("schema") != 1:
        raise RegistryError("Unsupported registry schema")
    parameters = data.get("parameter")
    if not parameters:
        raise RegistryError("No parameters")
    names, members = set(), set()
    for entry in parameters:
        name = entry.get("name", "?")
        unknown, missing = set(entry) - _KEYS, _REQUIRED - set(entry)
        if unknown or missing:
            raise RegistryError(f"{name}: unknown keys {sorted(unknown)}, "
                                f"missing keys {sorted(missing)}")
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name) or name in names:
            raise RegistryError(f"{name}: invalid or duplicate name")
        member = entry["member"]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", member) or member in members:
            raise RegistryError(f"{name}: invalid or duplicate member {member!r}")
        names.add(name)
        members.add(member)
        if entry["type"] not in TYPES:
            raise RegistryError(f"{name}: type must be one of {TYPES}")
        low, high = (_number(entry[k], f"{name}.{k}") for k in ("min", "max"))
        if not low <= high:
            raise RegistryError(f"{name}: min > max")
        for key in ("default", "tuning_default"):
            if key in entry:
                value = _number(entry[key], f"{name}.{key}")
                if entry["type"] == "int" and not isinstance(value, int):
                    raise RegistryError(f"{name}.{key} must be an integer")
                if not low <= value <= high:
                    raise RegistryError(f"{name}.{key} is outside [min, max]")
        entry.setdefault("scale", "linear")
        entry.setdefault("frozen", False)
        if entry["scale"] not in SCALES:
            raise RegistryError(f"{name}: scale must be one of {SCALES}")
        if entry["scale"] == "log" and not (entry["type"] == "double" and 0 < low < high):
            raise RegistryError(f"{name}: a log scale needs a double with 0 < min < max")
        if not isinstance(entry["frozen"], bool):
            raise RegistryError(f"{name}: frozen must be true or false")
        _number(entry["perturb"], f"{name}.perturb")
        if entry["group"] not in GROUPS:
            raise RegistryError(f"{name}: group must be one of {GROUPS}")
    for constraint in data.get("constraint", []):
        if set(constraint) != {"low", "high", "eps"}:
            raise RegistryError(f"Constraint needs low, high and eps: {constraint}")
        if not {constraint["low"], constraint["high"]} <= names:
            raise RegistryError(f"Constraint names an unknown parameter: {constraint}")
        _number(constraint["eps"], "constraint eps")
    data.setdefault("constraint", [])
    return data


def load(path=REGISTRY):
    with open(path, "rb") as source:
        return validate(tomllib.load(source))


def _entry_span(lines, name):
    """Line range [start, end) of the [[parameter]] entry called name."""
    for i, line in enumerate(lines):
        if line.strip() == f'name = "{name}"' and i and lines[i - 1].strip() == "[[parameter]]":
            end = i
            while end < len(lines) and lines[end].strip() and not lines[end].startswith("[["):
                end += 1
            return i, end
    raise RegistryError(f"Unknown parameter {name}")


def set_value(text, name, key, value):
    """Return registry text with key of parameter name set to the TOML literal
    value, or removed when value is None. Comments and layout are kept; a new
    tuning_default goes right after default."""
    lines = text.split("\n")
    start, end = _entry_span(lines, name)
    index = next((i for i in range(start, end) if lines[i].split("=")[0].strip() == key), None)
    if value is None:
        if index is not None:
            del lines[index]
    elif index is not None:
        lines[index] = f"{key} = {value}"
    else:
        after = next(i for i in range(start, end) if lines[i].split("=")[0].strip() == "default")
        lines.insert(after + 1, f"{key} = {value}")
    return "\n".join(lines)
