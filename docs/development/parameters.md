# Solver parameters

The solver's tunable algorithm parameters are defined once, in
[`config/parameters.toml`](../../config/parameters.toml). The C configuration,
the native ABI's parameter table and the Python tuning metadata are generated
from it and committed.

## Kinds of values

| Kind | Where | Changes |
|---|---|---|
| Structural compile-time constants | `#define`s and `const` tables such as `MAX_SIZE` | Only by recompiling. Not in the registry. |
| Raw algorithm parameters | `t_solver_params` (`src/c/parameters/params_struct.h`), one member per registry entry | Compiled defaults; tunable builds can replace them between solves. |
| Execution options | Budgets, solution limits, stop requests and work models: `sky_batch`, `sky_budget`, `sky_set_work_model`, and the CLI flags | Per call or per row; the budget, work model and work counters are held by the solver instance (`t_search_timeout`, `t_work_model`, `t_work_state`; no budget or model by default). Not parameters. |

## The configuration in C

- Each solver instance (`t_solver_state`, the native workspace) holds its
  configuration in `config` (`t_solver_config`,
  `src/c/parameters/solver_config.h`): the parameters. No parameter is a
  global variable.
- `solver_params(instance)` returns `const t_solver_params *`, the
  parameters in force for that instance. The solver reads parameters only
  through it.
- `solver_params_default()` returns the compiled defaults, a private
  `static const` object in the generated `params_defaults.c`.
- Every instance owns a copy of its parameters (`config.params`), filled
  with the defaults by `solver_config_ensure`.
- Without `SKY_MUTABLE_PARAMETERS` (the CLI and the `native_fixed` library)
  there is no setter, so the copy always equals the defaults.
  `solver_params()` therefore returns the `static const` default object
  itself. With LTO the compiler folds its values into the code; a copy in a
  writable instance is not folded, even if declared `const`. The robustness
  harness (`tests/c/robustness_harness.c`) checks that the copy matches the
  defaults member by member and that `solver_params()` returns the default
  object.
- With `SKY_MUTABLE_PARAMETERS` (`native_tunable`, `work_tunable`,
  `work_timing_tunable`, and test builds), `solver_params()` returns the
  instance's own copy. `solver_config_set(&instance->config, values)`
  replaces it as a whole.

### Lifetime and ownership

- A zeroed instance means the compiled defaults: `solver_config_ensure`
  fills them in on first use, and `sky_workspace_init` does so for a native
  workspace. Puzzle resets keep the configuration.
- `sky_set_parameters(workspace, ...)` and `sky_reset_parameters(workspace)`
  copy the values into that workspace only. The caller's array is not
  retained. `sky_check_parameters` validates a vector without applying it.
- Change a workspace's configuration only between its solves. Different
  workspaces may hold different configurations and solve at the same time.
- In Python each `Solver` owns its parameters. Before a batch it applies
  them to the workspace the batch uses, unless that workspace already holds
  them, so `Solver`s of one library never see each other's changes.
- The CLI's runtime-override overlay (tuning and benchmarking builds) sets
  the instance's configuration through `cli_configure_instance`; the normal
  CLI uses the defaults.

## The registry

Each `[[parameter]]` entry has:

- `name`: the stable public name (Python interface, tuning, winner files).
- `member`: its `t_solver_params` member.
- `type`: `"int"` or `"double"`.
- `default`: the compiled default.
- `tuning_default` (optional): the SPSA/sweep starting point, when it differs
  from `default`. Only `apply_winners --no-update-tune` writes it; no entry
  has one now. (Before Phase 4, 34 compiled defaults were rounded to about 8
  significant digits for Norminette's line length; the registry now compiles
  the full-precision values the tuning already used.)
- `min`, `max`: physical validity. The native interface rejects values outside
  them. They are also the tuning range.
- `scale`: tuning coordinates, `"linear"` (default) or `"log"`.
- `perturb`: the perturbation scale, a fraction of the range in tuning
  coordinates, times `--perturb`. Integers with a small range need more than 1,
  so that a step is about one unit.
- `frozen`: tuning policy only. A frozen parameter is left out of every tune
  mode and sweep, but any value within `[min, max]` stays valid to set.
- `group`: the sizes the parameter acts on: `"7"` (sizes up to 7), `"8"`, `"9"`
  or `"all"`.

`[[constraint]]` entries (`low`, `high`, `eps`) are tuning constraints:
`value(low) <= value(high) + eps`.

The solver has seven parameters: the weight of line failures per size group, the
weights of clues and of the distance to the open clue, the lowest clue whose
check waits for a second building ([how-it-works.md](../how-it-works.md)), and the
dead ends after which a large search starts again and changes its branching rule
(`src/c/core/restarts.h`). Only the last two are integers.
`SEARCH_RESTART_DEAD_ENDS` is frozen: its range reaches up to "never", so a
perturbation in proportion to the range would switch the restarts off. It
replaces `SEARCH_RESTART_NODES` and `SEARCH_RESTART_LEVELS` of v2.0.0, which
counted guesses; files that set those are rejected. None is log-scaled or
constrained at the moment.
`tests/python/sample_parameters.toml` is a registry that uses these features, so
that the tools stay tested with them.

The entry order is the native ABI's parameter index order and the tuning
vector order. Append new parameters; never reorder or rename them.

## Generated files

| File | Contents |
|---|---|
| `src/c/parameters/params_struct.h` | `t_solver_params`, `PARAM_COUNT` and the accessors |
| `src/c/parameters/params_defaults.c` | the compiled defaults and the accessors |
| `src/c/interfaces/python/params_table.h` | names, types, bounds and member offsets for `sky_parameter_*` |
| `src/python/skyscraper_native/param_registry.py` | the registry as Python tuples, read through `param_metadata` |

- The generated files are deterministic: no timestamps, and the fixed date
  in their 42 headers.
- They are marked "do not edit". The C files pass Norminette.

| Command | Effect |
|---|---|
| `make generate` | Regenerate every file. |
| `make check-generated` | Fail if any file differs from its input. CI runs this check in the `generated-files` job. |
| `python -m skyscraper_tools.parameters write` / `check` | The same for the parameter files only. |
| `python -m skyscraper_tools.parameters write --set NAME=VALUE` | Generate the parameter files with overridden defaults for a one-off build; `config/parameters.toml` is unchanged, so `check` then fails until a plain `write`. `NAME` may be a glob (`'SEL_FAILURE_WEIGHT_*=0.5'`). An unknown name, a glob without a match, an invalid number or a value outside `[min, max]` is an error; `--allow-out-of-bounds` admits the last. |

The normal CLI build (`make`, every variant) never runs Python.

## Changing parameters

| Change | Steps |
|---|---|
| A value | Edit `config/parameters.toml`, then run `make generate`. |
| Apply SPSA or sweep winners | `python -m skyscraper_tools.tuning.apply_winners FILE`. It updates `default`, and the tuning start unless `--no-update-tune` is given, then regenerates. |
| Freeze or unfreeze | Set or remove `frozen = true`, then run `make generate`. |
| A new parameter | Append an entry, run `make generate` and read the new member through `solver_params()`. |

At run time, the Python interface sets complete vectors on the tunable
variants (`Solver.set_parameters`). For an independent CLI reference build,
`skyscraper_tools.benchmarking.cli_overrides` generates an overlay that reads
each parameter from the environment variable of its name before `main()`.
The overlay needs `-DSKY_MUTABLE_PARAMETERS`.
