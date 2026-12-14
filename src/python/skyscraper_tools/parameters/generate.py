"""Generate the C and Python parameter code from config/parameters.toml.

Output depends only on the registry: no timestamps, paths or environment.
The C files carry the repository's 42 header with a fixed date and pass
Norminette; normal C builds compile the committed files and never run this.
"""
import copy
import fnmatch
import math
from pathlib import Path

from skyscraper_tools.parameters import RegistryError, load
from skyscraper_tools.repository import ROOT

STRUCT_HEADER = Path("src/c/parameters/params_struct.h")
DEFAULTS = Path("src/c/parameters/params_defaults.c")
TABLE = Path("src/c/interfaces/python/params_table.h")
PYTHON = Path("src/python/skyscraper_native/param_registry.py")
NOTICE = "Generated from config/parameters.toml by skyscraper_tools.parameters; do not edit."
C_NOTICE = ("/* Generated from config/parameters.toml by skyscraper_tools.parameters. */",
            "/* Do not edit: change the registry and run make generate. */")
# A fixed date keeps the 42 header deterministic.
STAMP = "2026/12/11 00:00:00"


def header42(name):
    lines = [
        "/* " + "*" * 74 + " */",
        "/*" + " " * 76 + "*/",
        "/*" + " " * 56 + ":::      ::::::::   */",
        "/*   " + name.ljust(51) + ":+:      :+:    :+:   */",
        "/*" + " " * 52 + "+:+ +:+         +:+     */",
        "/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */",
        "/*" + " " * 48 + "+#+#+#+#+#+   +#+           */",
        "/*   Created: " + STAMP + " by towang            #+#    #+#             */",
        "/*   Updated: " + STAMP + " by towang           ###   ########.fr       */",
        "/*" + " " * 76 + "*/",
        "/* " + "*" * 74 + " */",
    ]
    assert all(len(line) == 80 for line in lines)
    return "\n".join(lines) + "\n"


def literal(value):
    """A C or Python literal for the exact registry value (repr round-trips)."""
    return repr(value) if isinstance(value, float) else str(value)


def _tabs(text, column):
    """Tabs that move from the end of text to column (a multiple of 4)."""
    count, position = 0, len(text.expandtabs(4))
    while position < column or count == 0:
        position = (position // 4 + 1) * 4
        count += 1
    return "\t" * count


def _declare(type_name, rest, column):
    return type_name + _tabs(type_name, column) + rest


def render_struct_header(registry):
    params = registry["parameter"]
    members = [f"\t{_declare(p['type'], p['member'] + ';', 8)}" for p in params]
    column = 24
    lines = [
        header42(STRUCT_HEADER.name),
        *C_NOTICE,
        "",
        "#ifndef PARAMS_STRUCT_H",
        "# define PARAMS_STRUCT_H",
        "",
        f"# define PARAM_COUNT {len(params)}",
        "",
        "/*",
        "** The raw algorithm parameters. Each solver instance holds its",
        "** configuration (params_config.h); solver_params_default() is the",
        "** compiled default, which builds without SKY_MUTABLE_PARAMETERS use",
        "** for every instance. Solves only read it.",
        "*/",
        "typedef struct s_solver_params",
        "{",
        *members,
        "}\tt_solver_params;",
        "",
        _declare("const t_solver_params", "*solver_params_default(void);", column),
        "",
        "#endif",
        "",
    ]
    return "\n".join(lines)


def _initializer(registry, declaration):
    values = [f"\t.{p['member']} = {literal(p['default'])}," for p in registry["parameter"]]
    return [declaration + " = {", *values, "};"]


def render_defaults(registry):
    lines = [
        header42(DEFAULTS.name),
        *C_NOTICE,
        "",
        '#include "params_struct.h"',
        "",
        *_initializer(registry, _declare("static const t_solver_params", "g_default_params", 32)),
        "",
        "const t_solver_params\t*solver_params_default(void)",
        "{",
        "\treturn (&g_default_params);",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_table(registry):
    rows = [f'    {{"{p["name"]}", {int(p["type"] == "int")}, {literal(p["min"])}, '
            f'{literal(p["max"])}, offsetof(t_solver_params, {p["member"]})}},'
            for p in registry["parameter"]]
    lines = [
        f"/* {NOTICE} */",
        "/* Names, types and validity bounds of the native ABI's parameters, in",
        "   index order (sky_parameter_name). Adapter-only. */",
        "#ifndef PARAMS_TABLE_H",
        "#define PARAMS_TABLE_H",
        "#include <stddef.h>",
        '#include "params_struct.h"',
        "",
        "static const struct param_entry {",
        "    const char *name;",
        "    int integer;",
        "    double low, high;",
        "    size_t offset;",
        "} param_table[PARAM_COUNT] = {",
        *rows,
        "};",
        "#endif",
        "",
    ]
    return "\n".join(lines)


def _python_value(value):
    return "None" if value is None else repr(value)


def render_python(registry):
    rows = []
    for p in registry["parameter"]:
        fields = (p["name"], p["member"], p["type"], p["default"], p.get("tuning_default"),
                  p["min"], p["max"], p["scale"], p["perturb"], p["frozen"], p["group"])
        rows.append("    (" + ", ".join(map(_python_value, fields)) + "),")
    constraints = [f"    ({c['low']!r}, {c['high']!r}, {c['eps']!r}),"
                   for c in registry["constraint"]]
    lines = [
        f'"""{NOTICE}',
        "",
        "Read it through skyscraper_native.param_metadata.",
        '"""',
        "",
        "FIELDS = ('name', 'member', 'type', 'default', 'tuning_default', 'min', 'max',",
        "          'scale', 'perturb', 'frozen', 'group')",
        "",
        "PARAMETERS = (",
        *rows,
        ")",
        "",
        "CONSTRAINTS = (",
        *constraints,
        ")",
        "",
    ]
    return "\n".join(lines)


def _override_value(entry, text):
    """The value text for parameter entry: an integer for an int, a finite
    number for a double."""
    name = entry["name"]
    try:
        value = int(text) if entry["type"] == "int" else float(text)
    except ValueError:
        raise RegistryError(f"{name}: {text!r} is not a valid {entry['type']}") from None
    if not math.isfinite(value):
        raise RegistryError(f"{name}: {text!r} is not finite")
    return value


def apply_overrides(registry, assignments, allow_out_of_bounds=False):
    """A copy of registry whose defaults are overridden by NAME=VALUE assignments.

    NAME is a parameter name or a glob over the names (fnmatch, case
    sensitive); every NAME must match a parameter. Each value must be within
    the parameter's [min, max] unless allow_out_of_bounds; a later assignment
    to the same parameter wins. Returns the copy and the [(name, old, new)]
    changes; the registry and its file are left alone.
    """
    registry = copy.deepcopy(registry)
    entries = {entry["name"]: entry for entry in registry["parameter"]}
    changes = []
    for assignment in assignments:
        pattern, sep, text = assignment.partition("=")
        pattern, text = pattern.strip(), text.strip()
        if not sep or not pattern or not text:
            raise RegistryError(f"Override {assignment!r} is not NAME=VALUE")
        names = [name for name in entries if fnmatch.fnmatchcase(name, pattern)]
        if not names:
            raise RegistryError(f"Override {pattern!r} matches no parameter")
        for name in names:
            entry = entries[name]
            value = _override_value(entry, text)
            if not allow_out_of_bounds and not entry["min"] <= value <= entry["max"]:
                raise RegistryError(f"{name}: {value!r} is outside "
                                    f"[{entry['min']!r}, {entry['max']!r}]")
            changes.append((name, entry["default"], value))
            entry["default"] = value
    return registry, changes


RENDERERS = {STRUCT_HEADER: render_struct_header, DEFAULTS: render_defaults,
             TABLE: render_table, PYTHON: render_python}


def outputs(registry=None):
    """Map each generated file (relative to the repository) to its content."""
    registry = load() if registry is None else registry
    return {path: render(registry) for path, render in RENDERERS.items()}


def write(root=ROOT, registry=None):
    """Write the generated files; return the paths that changed."""
    changed = []
    for path, content in outputs(registry).items():
        target = Path(root) / path
        if not target.exists() or target.read_text(encoding="utf-8") != content:
            target.write_text(content, encoding="utf-8")
            changed.append(path)
    return changed


def stale(root=ROOT, registry=None):
    """Generated files that are missing or differ from the registry."""
    return [path for path, content in outputs(registry).items()
            if not (Path(root) / path).exists()
            or (Path(root) / path).read_text(encoding="utf-8") != content]
