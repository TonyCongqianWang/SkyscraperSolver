"""Environment-override overlay for an independent CLI reference build.

Tuning and calibration pass parameters to the Python interface directly and
never use this. tests/python/test_interface.py compiles a CLI
reference with this overlay so the interface's parameter handling can be
checked against the CLI, which keeps its SOLVER_* environment reads.
The overlay defines cli_configure_instance (src/c/cli/cli_instance_config.h),
which the CLI calls before each puzzle, and sets the instance's
configuration from the environment, so it needs a build with OVERLAY_CFLAGS.
Standard library only.
"""
from skyscraper_native.param_metadata import PARAM_MEMBERS, PARAM_METADATA

# The overlay sets the configuration, which only mutable builds allow, and
# replaces the CLI's own (empty) cli_configure_instance.
OVERLAY_CFLAGS = ("-DSKY_MUTABLE_PARAMETERS", "-DSKY_CLI_CONFIG_OVERLAY")


def runtime_override_source():
    """Instance configuration hook covering the entire SPSA parameter set (CLI only)."""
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
    return ("\n#include <stdlib.h>\n#include \"cli_instance_config.h\"\n"
            "#if !defined(SKY_MUTABLE_PARAMETERS) || !defined(SKY_CLI_CONFIG_OVERLAY)\n"
            "# error \"The override overlay needs its OVERLAY_CFLAGS\"\n"
            "#endif\n"
            "void cli_configure_instance(t_solver_state *puzzle)\n{\n"
            "    t_solver_params params;\n"
            "    const char *value;\n\n"
            "    solver_config_ensure(&puzzle->config);\n"
            "    params = puzzle->config.params;\n" + "\n".join(assignments) +
            "\n    solver_config_set(&puzzle->config, &params);\n}\n")
