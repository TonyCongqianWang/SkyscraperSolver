# Solver parameters

The solver's tunable algorithm parameters are defined once, in
[`config/parameters.toml`](../config/parameters.toml). The C configuration,
the native ABI's parameter table and the Python tuning metadata are generated
from it and committed.

## Kinds of values

| Kind | Where | Changes |
|---|---|---|
| Structural compile-time constants | `#define`s and `const` tables such as `MAX_SIZE`, `DEPTH_STRIDE` and the probe depths (`g_probe_depths`, `src/c/parameters/lookahead_depth.c`; alternative tables in `tests/c/config`) | Only by recompiling. Not in the registry. |
| Raw algorithm parameters | `t_solver_params` (`src/c/parameters/params_struct.h`), one member per registry entry | Compiled defaults; tunable builds can replace them between solves. |
| Prepared tables | `t_depth_tables` (`src/c/parameters/solver_config.h`): schedules interpolated per (depth, assigned cells) bucket | Derived from the instance's parameters for one board size. |
| Execution options | Budgets, solution limits, stop requests and work models: `sky_batch`, `sky_budget`, `sky_set_work_model`, the CLI flags and `SOLVER_*` environment | Per call or per row; the budget, work model and work counters are held by the solver instance (`t_search_timeout`, `t_work_model`, `t_work_state`; no budget or model by default). Not parameters. |

## The configuration in C

- Each solver instance (`t_solver_state`, the native workspace) holds its
  configuration in `config` (`t_solver_config`,
  `src/c/parameters/solver_config.h`): the parameters, their prepared tables
  and the board size the tables were prepared for. No parameter or table is
  a global variable.
- `solver_params(instance)` returns `const t_solver_params *`, the
  parameters in force for that instance. The solver reads parameters only
  through it, the getters in `src/c/parameters` (which take that pointer)
  and the prepared tables.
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
  replaces it as a whole and marks the instance's tables stale.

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

### Prepared tables

- The depth tables are prepared at puzzle initialization
  (`ensure_depth_arrays`) for the puzzle's board size, and only read during
  the solve.
- They are reused for every later puzzle of the same size on the same
  instance, across the rows of a batch and across batches, until the size or
  the configuration changes. `sky_set_parameters` marks them stale only when
  a value's bytes changed, so reapplying a configuration costs nothing.
- The solver reads them through `depth_tables(instance)`, which returns a
  const pointer.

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
  coordinates.
- `frozen`: tuning policy only. A frozen parameter is left out of every tune
  mode and sweep, but any value within `[min, max]` stays valid to set.
- `group`: the tuning group: `"strategy:<subgroup>"` or `"math:<all|7|8|9>"`.

`[[constraint]]` entries (`low`, `high`, `eps`) are tuning constraints:
`value(low) <= value(high) + eps`.

The entry order is the native ABI's parameter index order and the tuning
vector order. Append new parameters; never reorder or rename them.

## Generated files

| File | Contents |
|---|---|
| `src/c/parameters/params_struct.h` | `t_solver_params`, `PARAM_COUNT` and the accessors |
| `src/c/parameters/params_defaults.c` | the compiled defaults and the accessors |
| `src/c/interfaces/python/params_table.h` | names, types, bounds and member offsets for `sky_parameter_*` |
| `src/python/skyscraper_native/param_registry.py` | the registry as Python tuples, read through `param_metadata` |
| `src/c/instrumentation/work_calibration_coefficients.h` | the default work model for `make INSTRUMENT=1 WORK_TIMEOUT=1` (from `calibration/work_calibration.model.json`) |

- The generated files are deterministic: no timestamps, and the fixed date
  in their 42 headers.
- They are marked "do not edit". The C files pass Norminette.

| Command | Effect |
|---|---|
| `make generate` | Regenerate every file. |
| `make check-generated` | Fail if any file differs from its input. CI runs this check in the `generated-files` job. |
| `python -m skyscraper_tools.parameters write` / `check` | The same for the parameter files only. |
| `python -m skyscraper_tools.parameters write --set NAME=VALUE` | Generate the parameter files with overridden defaults for a one-off build; `config/parameters.toml` is unchanged, so `check` then fails until a plain `write`. `NAME` may be a glob (`'LA_PERIOD_COEF_*=0'`). An unknown name, a glob without a match, an invalid number or a value outside `[min, max]` is an error; `--allow-out-of-bounds` admits the last (the CI nested-lookahead build). |
| `make INSTRUMENT=1 WORK_TIMEOUT=1 WORK_MODEL=path` | Generate a header for another model into `generated/` (ignored by git), which takes precedence. |

The normal CLI build (`make`, every variant) never runs Python.

## Changing parameters

| Change | Steps |
|---|---|
| A value | Edit `config/parameters.toml`, then run `make generate`. |
| Apply SPSA or sweep winners | `python -m skyscraper_tools.tuning.apply_winners FILE`. It updates `default`, and the tuning start unless `--no-update-tune` is given, then regenerates. |
| Freeze or unfreeze | Set or remove `frozen = true`, then run `make generate`. |
| A new parameter | Append an entry, add a getter that reads the new member, and run `make generate`. |

At run time, the Python interface sets complete vectors on the tunable
variants (`Solver.set_parameters`). For an independent CLI reference build,
`skyscraper_tools.benchmarking.cli_overrides` generates an overlay that reads
each parameter from the environment variable of its name before `main()`.
The overlay needs `-DSKY_MUTABLE_PARAMETERS`.
