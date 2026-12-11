"""Environment-override overlay for an independent CLI reference build.

Tuning and calibration pass parameters to the Python interface directly and
never use this. python_interface/tests/test_interface.py compiles a CLI
reference with this overlay so the interface's parameter handling can be
checked against the CLI, which keeps its SOLVER_* environment reads.
Standard library only.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from param_metadata import PARAM_METADATA, PARAMETER_MAPPING  # noqa: E402


def runtime_override_source():
    """Runtime override constructor for the entire SPSA parameter set (CLI only)."""
    declarations, assignments, seen = [], [], set()
    for name, _, _, _, kind, _ in PARAM_METADATA:
        if name not in PARAMETER_MAPPING:
            raise ValueError(f"Missing SPSA parameter mapping: {name}")
        _, symbol, c_type = PARAMETER_MAPPING[name]
        if symbol in seen:
            raise ValueError(f"Duplicated mapped parameter: {name}")
        seen.add(symbol)
        if c_type != ("int" if kind is int else "double"):
            raise ValueError(f"C type mismatch: {name}")
        declarations.append(f"extern {c_type} {symbol};")
        conversion = "atoi" if kind is int else "atof"
        assignments.append(
            f'    value = getenv("{name}");\n'
            f'    if (value != NULL) {symbol} = {conversion}(value);')
    return ("\n#include <stdlib.h>\n" + "\n".join(declarations) +
            "\n__attribute__((constructor))\n"
            "static void calibration_runtime_overrides(void)\n{\n"
            "    const char *value;\n" + "\n".join(assignments) +
            "\n}\n")
