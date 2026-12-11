"""Shared C build component membership, read from src/c/components.mk.

The Makefile includes the same file, so make, the native Python libraries,
the WASM build and the C test harnesses select their sources from one
definition. The file is kept to plain `NAME = values` assignments (with `\\`
continuations and `$(NAME)` references to earlier variables), which this
module parses without make. Paths in it are relative to the repository root.
"""

from functools import lru_cache
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
COMPONENTS_FILE = ROOT / "src" / "c" / "components.mk"

_ASSIGNMENT = re.compile(r"([A-Z][A-Z0-9_]*)\s*=(.*)")
_REFERENCE = re.compile(r"\$\(([A-Z][A-Z0-9_]*)\)")


class ComponentError(ValueError):
    """components.mk is not in the plain format this module reads."""


def parse_components(text):
    """Return {variable: [words]} with $(NAME) references expanded."""
    logical, pending = [], ""
    for number, line in enumerate(text.splitlines(), 1):
        if not pending and (not line.strip() or line.lstrip().startswith("#")):
            continue
        if line.rstrip().endswith("\\"):
            pending += line.rstrip()[:-1] + " "
            continue
        logical.append((number, pending + line))
        pending = ""
    if pending:
        raise ComponentError("components.mk ends inside a line continuation")
    variables = {}
    for number, line in logical:
        match = _ASSIGNMENT.fullmatch(line.strip())
        if match is None:
            raise ComponentError(f"components.mk:{number}: expected NAME = values")
        name, words = match[1], []
        if name in variables:
            raise ComponentError(f"components.mk:{number}: {name} is assigned twice")
        for word in match[2].split():
            reference = _REFERENCE.fullmatch(word)
            if reference:
                if reference[1] not in variables:
                    raise ComponentError(
                        f"components.mk:{number}: {reference[1]} is not defined above")
                words += variables[reference[1]]
            elif "$" in word or "%" in word or "*" in word:
                raise ComponentError(f"components.mk:{number}: unsupported word {word!r}")
            else:
                words.append(word)
        variables[name] = words
    return variables


@lru_cache(maxsize=None)
def _variables(path):
    return parse_components(Path(path).read_text(encoding="utf-8"))


def variable(name, *, root=ROOT):
    """Paths of one components.mk variable, resolved against `root`."""
    root = Path(root)
    variables = _variables(root / "src" / "c" / "components.mk")
    if name not in variables:
        raise ComponentError(f"components.mk defines no {name}")
    return [root / word for word in variables[name]]


def sources(component, *, root=ROOT):
    """C sources of a component, e.g. sources("LIBRARY") for SKY_LIBRARY_SRCS."""
    return variable(f"SKY_{component}_SRCS", root=root)


def include_dirs(consumer="LIBRARY", *, root=ROOT):
    """Directories searched for quoted includes: "LIBRARY" for the library and
    its adapters (Python, WASM), "CLI" for the CLI and the C test harnesses."""
    return variable(f"SKY_{consumer}_INCLUDE_DIRS", root=root)


def norm_dirs(*, root=ROOT):
    """Directories of the CLI dependency closure checked by Norminette."""
    return variable("SKY_NORM_DIRS", root=root)


def include_flags(consumer="LIBRARY", *, root=ROOT):
    """`-I` arguments for include_dirs(consumer)."""
    return [flag for directory in include_dirs(consumer, root=root)
            for flag in ("-I", str(directory))]
