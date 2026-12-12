"""Environment-override overlay for an independent CLI reference build.

Tuning and calibration pass parameters to the Python interface directly and
never use this. tests/python/test_interface.py compiles a CLI
reference with this overlay so the interface's parameter handling can be
checked against the CLI, which keeps its SOLVER_* environment reads.
The overlay replaces the configuration before main() with
solver_params_set(), so it needs a build with OVERLAY_CFLAGS.
Standard library only.
"""
from skyscraper_native.param_metadata import PARAM_MEMBERS, PARAM_METADATA

# The overlay sets the configuration, which only mutable builds allow.
OVERLAY_CFLAGS = ("-DSKY_MUTABLE_PARAMETERS",)


def runtime_override_source():
    """Runtime override constructor for the entire SPSA parameter set (CLI only)."""
    assignments, seen = [], set()
    for name, _, _, _, kind, _ in PARAM_METADATA:
        member = PARAM_MEMBERS[name]
        if member in seen:
            raise ValueError(f"Duplicated parameter member: {name}")
        seen.add(member)
        conversion = "atoi" if kind is int else "atof"
        assignments.append(
            f'    value = getenv("{name}");\n'
            f'    if (value != NULL) params.{member} = {conversion}(value);')
    return ("\n#include <stdlib.h>\n#include \"params_struct.h\"\n"
            "#ifndef SKY_MUTABLE_PARAMETERS\n"
            "# error \"The override overlay needs -DSKY_MUTABLE_PARAMETERS\"\n"
            "#endif\n"
            "__attribute__((constructor))\n"
            "static void calibration_runtime_overrides(void)\n{\n"
            "    t_solver_params params = *solver_params();\n"
            "    const char *value;\n" + "\n".join(assignments) +
            "\n    solver_params_set(&params);\n}\n")
