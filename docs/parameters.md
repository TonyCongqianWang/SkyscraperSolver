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
| Prepared tables | `t_depth_tables` (`src/c/parameters/params_depth_arrays.h`): schedules interpolated per (depth, assigned cells) bucket | Derived from the parameters for one board size. |
| Execution options | Budgets, solution limits, stop requests and work models: `sky_batch`, `sky_budget`, `sky_set_work_model`, the CLI flags and `SOLVER_*` environment | Per call or per row; the budget is held by the solver instance (`t_search_timeout`, disabled by default). Not parameters. |

## The configuration in C

- `solver_params()` returns `const t_solver_params *`, the configuration in
  force. The solver reads parameters only through it, the getters in
  `src/c/parameters` and the prepared tables. No parameter is a global
  variable.
- `solver_params_default()` returns the compiled defaults, a private
  `static const` object in the generated `params_defaults.c`.
- Without `SKY_MUTABLE_PARAMETERS` (the CLI and the `native_fixed` library),
  `solver_params()` returns that default object. Nothing can change it, and
  with LTO the compiler sees the values.
- With `SKY_MUTABLE_PARAMETERS` (`native_tunable`, `work_tunable`,
  `work_timing_tunable`, and test builds), a private writable copy is in
  force. `solver_params_set(values)` replaces it as a whole and invalidates
  the prepared tables.

### Lifetime and ownership

- The configuration belongs to the loaded library, or to the CLI process,
  and lasts as long as it does. Every solve in that process reads it.
- `sky_set_parameters` and `sky_reset_parameters` copy the values in. The
  caller's array is not retained.
- Change the configuration only between solves. A change during a running
  `sky_solve_batch` is not supported, as before. The Python interface sets
  parameters under the same per-library lock as its solves.
- Per-instance configurations are part of Phase 5 (instance ownership and
  concurrency); see [repository-restructure.md](repository-restructure.md).

### Prepared tables

- The depth tables are prepared at puzzle initialization
  (`ensure_depth_arrays`) for the puzzle's board size, and only read during
  the solve.
- They are reused for every later puzzle of the same size, across the rows of
  a batch and across batches, until the size or the configuration changes.
  `solver_params_set` invalidates them only when a value changed.
- They are private to `src/c/parameters`. The solver reads them through
  `depth_tables()`, which returns a const pointer.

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
- `group`: the tuning group: `"strategy:<subgroup>"`, `"math:<all|7|8|9>"` or
  `"d3"`.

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
