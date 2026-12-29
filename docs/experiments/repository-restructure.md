# Repository restructure: implementation brief

> This is a record of the restructuring. Later changes removed the CLI's
> `SOLVER_*` environment variables, the `WORK_TIMEOUT` build with its generated
> header, the SEARCH_STATUS line and every CPU clock. The native ABI has changed since, see `include/skyscraper/solver_api.h`.

**Status: complete.** All six phases are merged (#112, #114–#118) and
tracking issue #111 is closed; see [Completion](#completion) for the
follow-ups. The brief below and the phase checkpoints are kept as the
record of what was planned and delivered.

Tracking issue: [#111](https://github.com/TonyCongqianWang/SkyscraperSolver/issues/111).
Working draft: [#112](https://github.com/TonyCongqianWang/SkyscraperSolver/pull/112).

## Prerequisite and scope

PR #113 has priority and must be completed and merged before implementation begins here. Its agent is responsible only for #113. Once merged, bring this branch up to date with main (prefer a normal merge, preserving the existing draft and history; do not force-push). Inspect the actual merged tree rather than assuming any earlier snapshot is current. Confirm that #113's relevant CI is green, and establish the post-#113 baseline. If #113 remains open, stop and report the blocker.

This is the implementation brief for the restructure agent. First implement Phase 1 (layout migration) and only the mechanical build-component changes from Phase 2 required by the new layout. Stop and report at that checkpoint. Subsequent phases require separate approval under AGENT_RULES.md. Keep PR #112 in draft; do not open a competing PR, merge it or mark it ready.

Read AGENT_RULES.md, .agents/AGENTS.md and applicable local instructions before editing. Keep temporary scripts, logs, experiments and walkthroughs in scratch/. Use portable paths and do not overwrite unrelated work. No expensive calibration, tuning, optimization or dataset regeneration without explicit approval.

## Motivation and target architecture

The project is now a solver ecosystem, not just a CLI. The core is a reusable C library consumed by the native CLI, Python native bindings and WASM. The independent Python Z3/OR-Tools CP-SAT solvers provide reference verification. Tuning and calibration use the native Python batch interface, not CLI subprocesses. Preserve that direction.

Proposed layout (avoid empty or needless directories):

```text
src/
  c/
    core/                    # flat, keep descriptive prefixes
    parameters/
    search_control/          # may remain in core
    instrumentation/
    cli/
    interfaces/
      python/
      wasm/
  python/
    skyscraper_api/          # small dependency-free contract
    skyscraper/              # backend-agnostic frontend
    skyscraper_native/       # ctypes, build, native solver, runner
    skyscraper_reference/    # independent Z3 and CP-SAT
    skyscraper_tools/        # tuning, benchmarking, calibration, puzzle_data,
                            # generation, verification, puzzle_bank
include/skyscraper/         # public C headers only
tests/                      # C harnesses, Python, integration, fixtures
scripts/
examples/
config/
web/
docs/
puzzle_bank/                # tuning_data databases; ci/ the CI verification sets; archive/ the legacy text sets
calibration/
```

Private headers live alongside implementations. Keep core flat and use search_control only if useful; do not introduce a vague runtime directory. Retain the web site's assets and data separately. Decide exact file placement from actual responsibilities, not prefixes alone.

## Phase 1: mechanical migration

1. Inventory source paths, public entry points, build variants, imports, include paths, data paths, generated files and external consumers. Inspect CI path filters, shell entry points, Kaggle workflows, releases/web builds, test fixtures and historical revision/reference build tooling (which must still handle old layouts).
2. Record a lightweight baseline on the merged #113 code: default CLI, native interface variants, reference solvers, runner, tooling, data and WASM checks as applicable. Preserve flags, ABI, defaults, algorithms, result/status semantics, ordering and deterministic correctness signatures.
3. Move sources, headers, Python packages, tests, scripts, examples and adapters. Update all affected references, including parameter mappings and generators, build/test scripts, docs, CI and shell commands. Use stable package imports and editable installation where practical; do not rely on current working directory or sys.path side effects. Preserve compatibility entry points where valuable; explicitly document intentional changes.
4. Keep Make. Replace fragile flat globs and per-consumer blacklists with explicit shared component membership for CLI, native library, WASM and C harnesses. Preserve relative object paths and variant-specific object directories. Keep every supported variant and platform workflow. The normal CLI must build using Make and the C toolchain alone, without Python, packaging or generation.
5. Keep Norminette mandatory for the full CLI dependency closure (core, parameters, public/private headers, search control, relevant instrumentation variants, generated C and CLI). Adapter-only and harness code may be exempt. Provide a reliable make norm/CI check; fail on checker crashes or invalid output as well as errors.
6. Re-run relevant lightweight tests and report. Do not mix in algorithmic rewrites, parameter/state migrations, floating-point flag changes or optimization experiments. Introduce only packaging needed for reliable imports in Phase 1; full backend contract/discovery belongs to Phase 3.

## Preserve #113's architecture and data

- Move InterfaceRunner into skyscraper_native (e.g. runner.py), not auxiliary tooling: its spawned-process batch execution, scheduling, per-row budgets, parameter/work-model handling, cancellation, input ordering and NumPy result arrays are useful native API capabilities. Keep NumPy optional for the low-level native binding where feasible. Importing the native package should not require tuning/calibration, Z3 or OR-Tools. Move test-only shared helpers out of higher-level tooling and avoid circular imports or cross-test-module dependencies when practical.
- Preserve the multiprocessing implementation and workers=0 behavior. Do not introduce thread-based execution until independent native instances are verified; then consider threads as an additional execution strategy, not an automatic replacement for process isolation.
- Preserve all #113 runner fixes and tests: large-message IPC/deadlock handling, rejected-input recovery, consistent configuration broadcasts, warm-up, affinity, worker errors and cancellation. Keep regression coverage and CI triggering for downstream consumers of the native interface, including data tests.
- Move the SQLite puzzle_data package into skyscraper_tools/puzzle_data. Preserve schema/format versions, integer-only mask RNG, uniqueness and symmetry rules, square/mask identities, splits, seed, database paths, manifest checksums and verify-before-replace behavior. Do not regenerate the full databases just because files move. Retain the historical generator hash and reproduction commands, and document how to reproduce from the recorded generator revision. Source hashing should not inadvertently depend on checkout location; preserve the existing hash algorithm/virtual paths for existing provenance, and distinguish pure relocation from actual source-byte edits. If moving or editing imports changes the generator hash, document that explicitly; do not relabel old databases or rewrite their provenance. Test with small fixtures and existing databases if available.
- Preserve tuning/calibration behavior: physical parameter values, log-scale transformations, frozen/inactive policy, constraints, groups, perturbation scales, historical sidecars, max_solutions=2 objective, PAR-4 timeout policy, budgets/watchdog, timing labels, primer solves, AB/BA comparisons, build_info and resume/journal identity. Do not change calibration model or numerical defaults as part of the restructure.
- Existing work-model limitations are documented in #113. Defer expensive recalibration and SPSA to a separately approved follow-up after the architecture and compiler configuration stabilize (now #121). Lightweight correctness and smoke checks are expected.

## Later phases (design constraints, not current implementation scope)

### Phase 2: library boundaries
CLI, native and WASM consume the core; no core dependency on argv, environment, printing or foreign adapters. Remove artificial argv construction from WASM in a dedicated change. Public headers and getters rather than exported global variables. Preserve allocation-free solving and caller-owned workspace model; version any unavoidable ABI break and update consumers/tests/docs.

### Phase 3: Python contract and plugin discovery
Define common puzzle/options/result/status types and a minimal typing.Protocol in dependency-free skyscraper_api; the frontend and concrete backends depend on the API, never the reverse. Keep reference algorithms independent. Use optional capability protocols where warranted; native-specific tuning, instrumentation and optimized batches remain directly usable.

The frontend accepts an injected backend instance or resolves a name lazily using importlib.metadata entry points in group skyscraper.backends. No hardcoded concrete backend imports or registry in frontend code. Register native, z3, cpsat in packaging metadata; external distributions can add backends without changes to the frontend. Detect duplicate names, distinguish registered from usable, handle missing optional dependencies or native libraries clearly. Start with one root pyproject.toml and multiple packages; separate installable distributions can follow if needed. No Python requirements for building the C CLI.

### Phase 4: parameters and generation
Separate structural compile-time constants, raw algorithm parameters, prepared tables and execution options. No public global variables. Use ordinary parameter struct members, private static const default object, const-qualified getter and read-only access during solves. Document lifetime and ownership; native instances own or safely retain configurations. Prepare derived tables per configuration and board size; reuse across a batch. Consider immutable sharing only if worthwhile.

One canonical machine-readable registry (e.g. config/parameters.toml) with stable names/order, types, defaults, bounds, groups, constraints, scales, perturbation scales and frozen tuning policy. Separate physical validity from tuning policy: frozen for SPSA does not necessarily mean invalid for a consumer to change. Generate C and Python metadata/validation/registry deterministically. Commit generated C files, mark generated/do not edit, avoid timestamps, provide explicit generation/check-generated commands and CI drift detection. Generated CLI files must pass Norminette. No generation dependency in normal CLI compilation.

### Phase 5: instance ownership and concurrency
Separate persistent configuration, per-puzzle state, reusable workspace/cache metadata, search control and instrumentation by lifetime. Replace layout-dependent offsetof/memset resets with structure-specific reset functions; preserve buffers and large reusable storage, reset validity metadata and preserve pending atomic stop requests. Audit mutable globals/statics: parameter/derived arrays, timeout state, model, work counters, micro-timing, etc. Avoid TLS as a substitute for instance ownership. Remove library-wide solve serialization only after independent instances are proven safe; same-instance simultaneous solves may remain prohibited/serialized. Test interleaved sizes, params, budgets/models, reset reuse and cancellation isolation; TSan where supported. Preserve process runner and consider optional thread strategy later.

### Phase 6: performance and numerical semantics
Keep post-#113 baseline flags and numerical behavior in structural changes. Compare parameter representations with matched compiler flags; investigate -O3, LTO, IPA constant propagation/cloning, GCC IPA/inlining budgets and PGO on representative/held-out datasets. CLI defaults should be visible to static/LTO linking. Const members alone do not ensure optimization. No -Ofast, -ffast-math or unsafe reassociation; evaluate -ffp-contract=off separately where it changes rounding. No explicit specialization unless measured benefit justifies it. Separate build profiles/object directories; inspect compiler IPA output and measure setup/solve time, time/instructions per node, cache behavior, binary size and parallel throughput. Expensive experiments need explicit approval.

## Verification and checkpoint report

Run relevant lightweight checks: make, Norminette, native correctness and harnesses, Python native interface variants and runner tests, reference solver tests, tooling/data fixture tests, packaging/import checks, WASM build/smoke tests if available, CI filters and scripts. Ensure native C-only builds work in an environment without Python. Preserve result counts and deterministic signatures, where applicable, and compare with the post-#113 baseline. Explicitly identify unavailable toolchains/dependencies, skipped or failing tests and limitations. Do not claim tests passed without running them.

Use reviewable commits, no force-push, update existing draft PR #112 with findings. At Phase 1 checkpoint report actual tree, changes, dependency/build boundaries, compatibility decisions, exact commands and results, remaining risks and recommended next phase. Stop; do not automatically proceed to later phases.

## Phase 1 status (checkpoint)

Phase 1 is merged (#112). The checkpoint report, with commands and results,
is on that PR.

Layout as implemented:

```text
include/skyscraper/solver_api.h      # only public header (native ABI)
src/c/components.mk                  # component membership, read by make and Python
src/c/{core,parameters,search_control,instrumentation,cli}/
src/c/interfaces/{python,wasm}/
src/python/{skyscraper_native,skyscraper_reference,skyscraper_tools}/
tests/{c,python}/
scripts/  examples/  docs/
```

Decisions and known boundaries at the Phase 1 checkpoint (Phase 2 below
resolves the first two):

- Components: CORE, PARAMETERS, SEARCH_CONTROL, INSTRUMENTATION,
  CLI_FRONTEND, CLI_ENTRY (main.c, cli_env.c), PYTHON_ADAPTER, WASM_ADAPTER.
  LIBRARY = the first four; CLI = LIBRARY + CLI_FRONTEND + CLI_ENTRY;
  PYTHON = LIBRARY + PYTHON_ADAPTER; WASM = LIBRARY + CLI_FRONTEND +
  WASM_ADAPTER. WASM still goes through the CLI front end (argv), as before
  (Phase 2).
- search_control/search_timeout.h includes cli/cli_env.h, so every
  component searches src/c/cli for headers (Phase 2).
- `make norm` checks the CLI closure (SKY_NORM_DIRS). Exempt, as before
  the move: include/skyscraper/solver_api.h, the adapters, the harnesses and
  the generated WORK_TIMEOUT header, which does not pass Norminette (Phase 2
  or Phase 4 generation).
- The native Python build writes to src/python/skyscraper_native/build, so
  the libraries are found from a source checkout or an editable install.
- The root setup_and_tune.sh is kept as a wrapper for
  scripts/setup_and_tune.sh; other shell entry points moved to scripts/.
- puzzle_data's generator hash keeps the virtual prefix
  python_scripts/puzzle_data/. Edits made by the move changed the hash; the
  committed databases keep their recorded provenance, and
  puzzle_bank/tuning_data_generator_relocation.json records the reverse
  edits that reproduce the historical hash (checked by test_puzzle_data).

## Phase 2 status (checkpoint)

Phase 2 (library boundaries) is merged (#114).
Layout changes: `src/c/interfaces/native/solver_api.c` (moved from
`interfaces/python`), `src/c/core/puzzle_text.[ch]`, and the CLI-only headers
and printing in `src/c/cli` (`search_timeout_cli.h`,
`solution_storage_owned.h`, `print_work.[ch]`).

- Components: NATIVE_API (the native C ABI, `include/skyscraper/solver_api.h`)
  is split from PYTHON_ADAPTER, which keeps only the runtime parameter
  registry (`parameters.c`, built with the generated `parameters.inc`;
  Phase 4 replaced it with the committed `params_table.h`).
  PYTHON = LIBRARY + NATIVE_API + PYTHON_ADAPTER; WASM = LIBRARY + NATIVE_API
  + WASM_ADAPTER; CLI unchanged.
- The library and the adapters see only SKY_LIBRARY_INCLUDE_DIRS; `src/c/cli`
  is on SKY_CLI_INCLUDE_DIRS only. `search_timeout.h` no longer includes
  `cli_env.h`; the CLI's budget configuration, SEARCH_STATUS line and timeout
  environment names are in `cli/search_timeout_cli.h`.
- No argv, environment, console output, exits or allocation in the library or
  adapters (checked in tests/python/test_build_components.py and, on the
  built Python libraries, by `nm` in test_interface.py):
  - `--work-model-sha256` is handled in `cli/main.c`; the library only
    provides `search_timeout_work_model_sha256()`.
  - WORK_COUNTERS / WORK_MICRO printing moved to `cli/print_work.c`;
    instrumentation keeps the counters and their names
    (`work_instrumentation_names.c`).
  - The malloc-based `init_puzzle`, `init_solution_storage` and
    `free_solution_storage` are declared in `cli/solution_storage_owned.h`
    (CLI and C harnesses); the library binds caller-owned storage only.
- WASM no longer builds an argv or uses the CLI front end: `wasm_api.c`
  parses the text with `core/puzzle_text` (shared with the CLI) and solves
  one row through `sky_solve_batch` with static, caller-owned buffers. Its
  `solve_web` contract and results are unchanged; it no longer prints the
  CLI's parse errors to the browser console.
- Exported globals: the native ABI exports functions only (the Python
  libraries build with `-fvisibility=hidden`; `nm -D` shows no data
  symbols). The internal parameter globals declared `extern` in
  `src/c/parameters` remain until the Phase 4 parameter struct and static
  const defaults; PYTHON_ADAPTER still reads and writes them through
  `parameters.inc`. (Done in Phase 4; see below.)
- The generated WORK_TIMEOUT header stays outside `make norm` until Phase 4
  makes generated C deterministic and Norminette-compliant.
- No ABI change (`sky_abi_version()` is 3).

## Phase 3 status (checkpoint)

Phase 3 (Python contract and backend discovery) is merged (#115). Usage and the extension recipe are in
[python-api.md](../usage/python-api.md).

- `src/python/skyscraper_api`: dependency-free contract. It has `Puzzle`,
  `SolveOptions`, `SolveResult`, `Status`, `check_solution`, the `Backend`
  protocol with the optional `BatchBackend` capability, the backend errors and
  `ENTRY_POINT_GROUP`.
- `src/python/skyscraper`: the frontend.
  - `solve`, `solve_many`, `get_backend`, `backend_names`,
    `describe_backends`, and `python -m skyscraper`.
  - It takes an injected instance or resolves a name lazily from the
    `skyscraper.backends` entry points. Its code names no backend.
  - Duplicate names, missing names and registered-but-unusable backends
    raise distinct errors; listing reports them without raising.
- Backends, registered in `pyproject.toml`:
  - `native`: `skyscraper_native/backend.py`, a thin adapter over `Solver`.
  - `z3` and `cpsat`: `skyscraper_reference/backends.py`. They use the
    existing models, unrandomized, and enumerate solutions as `solve_sky`
    does.
  - The adapters are new modules: no existing solver, runner, tuning or
    reference code changed. `solve_sky`, `verify`, `Solver`, the runner and
    the tools behave as before.
- Import direction: `skyscraper_api` imports no other package of the
  repository; `skyscraper` imports only `skyscraper_api`; the backend packages
  never import the frontend; `skyscraper_reference` and `skyscraper_native`
  do not import each other (tests/python/test_package_boundaries.py).
- Registration needs an installed distribution (`pip install -e .`).
  `PYTHONPATH=src/python` alone keeps every package importable but registers
  no names. One root `pyproject.toml` still builds every package; separate
  distributions can follow if needed. The C CLI still needs no Python.
- Only the common options (`max_solutions`, `return_solutions`) are in the
  contract. Budgets, parameters and instrumentation stay native-specific,
  and a common time limit is left for later (CPU versus wall time differs
  between backends).

## Phase 4 status (checkpoint)

Phase 4 (parameters and generation) is merged (#116). Details: [parameters.md](../development/parameters.md).

- Registry: `config/parameters.toml` holds the 160 parameters in ABI order.
  - Each entry has its name, struct member, type, compiled default,
    validity bounds, scale, perturbation scale, frozen flag and tuning group.
    The 18 tuning constraints are separate entries.
  - `frozen` is tuning policy only: frozen values stay settable within the
    bounds.
  - The 34 compiled defaults that were rounded to about 8 significant digits
    (for Norminette's line length) now use the full-precision values the
    tuning already started from. The solver's results are unchanged on every
    check (CLI transcripts, `make test`, library runs, SPSA smoke); only the
    reported defaults differ. An optional `tuning_default` remains for
    `apply_winners --no-update-tune`.
- Generation (`python -m skyscraper_tools.parameters`, standard library only):
  - The generated files are `params_struct.h`, `params_defaults.c`,
    `params_table.h` and `param_registry.py`, plus the default work model's
    header (`src/c/instrumentation/work_calibration_coefficients.h`).
  - They are committed, marked "do not edit", have no timestamps (the fixed
    42 header date), and the C files pass Norminette.
  - `make generate` writes them and `make check-generated` checks them. The
    CI job `generated-files` runs the check.
  - No CLI build runs Python, including `INSTRUMENT=1 WORK_TIMEOUT=1`.
    Only an explicit `WORK_MODEL=path` generates a header into `generated/`.
- C: no parameter is a global variable any more.
  - Raw parameters are the members of `t_solver_params`, read through the
    const getter `solver_params()`.
  - The defaults are a private `static const` object. The CLI and
    `native_fixed` read it directly; nothing can write it.
  - `-DSKY_MUTABLE_PARAMETERS` (the tunable libraries and test builds) adds
    a private active copy, which `solver_params_set` replaces as a whole.
    This replaces `_fixed_sources`, which rewrote the sources to
    const-qualify the globals for `native_fixed`.
  - The derived depth tables are a private `t_depth_tables`, read through
    `depth_tables()`. They are prepared per board size at puzzle
    initialization, reused across rows and batches, and invalidated when the
    configuration changes.
  - The schedule and period-matrix tables use member offsets instead of
    pointers to globals.
  - Structural constants (`g_probe_depths`, the sizes) stay compile-time
    constants.
- Search budgets (brought forward from Phase 5): the solver instance owns
  its budget and the state of its solve.
  - `t_search_timeout` (`search_control/search_timeout.h`) is a member of
    `t_solver_state`. It replaces the process-wide timeout state
    (`search_timeout_state.h`, removed).
  - All zero, as after `reset_instance_state`, means no budget. A caller
    sets one between solves with `search_timeout_set_budget` and reads the
    outcome from the same instance.
  - The CLI parses its environment once and applies the budget to the
    instance before each solve (`cli/search_timeout_cli.h`). The native ABI
    sets each row's `sky_budget` on the workspace. The library does not read
    the CLI's configuration.
  - The CLI output, the `--stdin` budgets, the library statuses and the
    WASM results are unchanged.
- Python:
  - `param_metadata` reads the generated registry. Its API and every value
    are unchanged: `PARAM_METADATA`, the scales, frozen set, constraints,
    groups and `get_active_param_names` are equal to before.
  - `PARAMETER_MAPPING` is replaced by `PARAM_MEMBERS` and
    `COMPILED_DEFAULTS`.
  - `apply_winners` edits the registry and regenerates.
  - The CLI override overlay sets the struct.
  - `examples/apply_env_overrides.py` is removed: it rewrote the C globals,
    and the overlay covers its use.
- Unchanged:
  - The ABI (v3), its parameter order, names, bounds and rejection
    behaviour; the defaults except the 34 full-precision values above.
  - Flags and algorithms.
  - The CLI output of all four variants.
  - The library results and parameter handling, the WASM results, the
    `make test` signatures and the SPSA smoke winners.
- Left for Phase 5 (done there; see Phase 5 status):
  - The configuration is still one per loaded library (or CLI process), set
    between solves.
  - Per-instance configurations and the other mutable statics (work model,
    work counters, micro-timing) belong to instance ownership. The search
    budget is already per instance (above).
- Left for Phase 6: whether the representation changes the optimized code
  (const and LTO visibility, IPA) was not measured.

## Phase 5 status (checkpoint)

Phase 5 is merged (#117). Instance ownership is complete: everything mutable that a solve reads or
writes belongs to the solver instance (`t_solver_state`, the native
workspace), and the library keeps no mutable state of its own.

- Lifetimes (`src/c/core/puzzle_structs.h`):

  | Member | Holds | Reset |
  |---|---|---|
  | `run` (`t_puzzle_run`) | per-puzzle state | cleared by `reset_instance_state` |
  | `tables` (`t_size_tables`) | what depends only on the size and the parameters: index maps, entropy and score tables, clue bounds | kept while both stay the same |
  | `line_support` | line-support workspace and line table | kept; the table is rebuilt when the size changes |
  | `config` (`t_solver_config`) | parameters, prepared depth tables, prepared size | kept |
  | `timeout` | search budget and its run state | cleared (no budget), except the CPU clock anchor |
  | `work` (`t_work_state`) | work counters and micro-timing | `work_reset` by the caller before each solve |
  | `work_model` (`t_work_model`) | runtime work model | kept |
  | `stop` | pending atomic stop request | kept |

- `reset_instance_state` resets each member by its type; the
  layout-dependent `offsetof`/`memset` reset and its `_Static_assert` on
  member order are gone. The robustness harness checks each group.
- Configuration: a zeroed instance means the compiled defaults
  (`solver_config_ensure`). Getters take the parameter pointer;
  `solver_params(instance)` returns the instance's copy in tunable builds and
  the `static const` defaults otherwise, so the CLI and `native_fixed` still
  see constant values under LTO. The depth tables are prepared per instance
  and size and go stale only when a parameter's bytes change.
- Instrumentation: the work counters, micro-timing samples and clock-failure
  flag are `t_work_state`; every `work_*` call takes it explicitly (from the
  node's solver, the puzzle, or a pointer in the line-support workspace and
  the visibility scan). Work budgets read the counters and model through
  pointers given to `search_timeout_init`. No thread-local storage.
- Audit of mutable statics: the library sources have none. What remains is
  the CLI process (`main.c`, `stdin_mode.c`, `search_timeout_cli.c`) and the
  single-threaded WASM adapter (`wasm_api.c`). A test checks that the shared
  libraries' writable sections hold only C runtime objects.
- ABI v4 (`include/skyscraper/solver_api.h`): `sky_parameter_value`,
  `sky_set_parameters`, `sky_reset_parameters`, `sky_set_work_model` and
  `sky_clear_work_model` take a workspace; `sky_check_parameters` validates a
  vector without applying it; `sky_workspace_init` starts a workspace with
  the default parameters and no work model. Different workspaces may solve
  concurrently; one workspace serves one call at a time, apart from the stop
  calls.
- Python: each `Solver` owns its parameters and work model and applies them
  to the workspace of each batch unless it already holds them. The
  library-wide solve lock is gone: each workspace has its own lock and stop
  tracking, and `Solver.request_stop()` stops only that Solver's batches.
  The process runner is unchanged apart from dropping its shared-library
  parameter comparison.
- CLI: `cli_configure_instance` (no-op in the normal CLI) lets the tuning
  overlay set an instance's parameters.
- Tests (`tests/python/test_concurrency.py`): Solvers on concurrent threads
  with different parameters, sizes, budgets and work models reproduce their
  serial results; Solvers with different configurations take turns on one
  workspace; concurrent batches on one workspace wait for each other; a stop
  reaches only its own batch; the writable-section check; and
  `tests/c/concurrency_harness.c`, independent workspaces on pthreads
  compared with a serial run plus stop isolation, built with
  `-fsanitize=thread` where the compiler supports it. (Checked: an injected
  shared counter in `work_add` makes ThreadSanitizer fail the harness.)
- Unchanged: flags and algorithms; the CLI output of all four variants; the
  WASM results; the `make test` and deep-lookahead signatures; the library
  results, counters and parameter handling (interface dump identical apart
  from the ABI number). Normal-CLI CPU time on 12 size-8 enumerations is
  within run-to-run noise of Phase 4 (69.6-70.2 s against 68.8-71.3 s).
- Left for Phase 6: performance work, including whether instance-held
  configuration costs anything against constants in the tunable builds. (Measured in Phase 6: about 0.8%
  more instructions per node.)

## Phase 6 status (checkpoint)

Phase 6 (performance and numerical semantics) is merged (#118); two
post-merge review fixes followed in #120. Details and full tables: [compiler-profiles.md](compiler-profiles.md).

- Default flags and numerical behaviour are unchanged (`-O2 -flto`).
- Profiles: `make PROFILE=<name>` builds in its own object directory and
  binary. Two remain: `baseline` (byte-identical code, the reference) and
  `x86-64-v3` (`-march=x86-64-v3 -ffp-contract=off`, opt-in and not
  portable).
- Tool: `skyscraper_tools.benchmarking.compare_profiles`.
  - Checks every instance's results against the reference.
  - Measures pinned, interleaved CPU time with per-round ratios, and times a
    byte-identical control binary to show the noise.
  - Also reports parallel throughput in separate rounds, cachegrind counts
    with a fixed cache geometry, binary size and IPA clones.
  - Optionally times the Python libraries' setup and solve time.
- Measured and removed:
  - `-O3`, PGO (trained on puzzles that are never evaluated),
    `-fipa-cp-clone`, the `-O3` inlining budgets and `-march=x86-64-v2` gave
    no gain beyond the control's noise (about ±1.5% on the long workloads).
  - `-O3` and PGO grew the code by 26% and 19%.
  - `-ffp-contract=off` alone produces identical code on x86-64.
  - `-fno-lto` needs 68% more instructions per node and up to twice the
    time, so LTO stays.
- Parameter representation:
  - Every instance owns its parameters. In fixed builds the copy always
    equals the defaults (no setter), so `solver_params()` returns the
    `static const` default object and LTO folds the values. A `const` copy
    in the instance would not fold. The robustness harness checks the
    invariant.
  - Instance-held parameters (tunable builds) cost 0.8% instructions per
    node and 0.2–0.5% time, so no specialisation.
  - Setup is 4–5 µs per puzzle.
- Kept: `x86-64-v3`.
  - It is 2–15% faster per workload, with +9.7% parallel throughput.
  - It gives identical results, including with FMA allowed. Contraction
    stays off because allowing FMA gave no extra speed.
  - Python libraries get the same flags through `skyscraper_native.build
    --cflags`.
- Measurement lessons:
  - A parallel run slowed the single-process run after it by up to 13%.
  - Valgrind's default cache model and the VM's processor both changed
    during the session.
  - The tool now guards against both.

## Completion

Every phase of #111 is merged:

| Phase | PR |
|---|---|
| 1. Layout | #112 |
| 2. Library boundaries | #114 |
| 3. Python contract and backend discovery | #115 |
| 4. Parameters and generation | #116 |
| 5. Instance ownership and concurrency | #117 |
| 6. Performance and numerical semantics | #118, review fixes in #120 |

Follow-ups, outside the restructure:

- Work-model recalibration, re-measured tuning constants and a new SPSA
  round on the settled build: #121. These runs need approval
  (`AGENT_RULES.md`).
- Optional, unscheduled:
  - a thread-based execution strategy for `InterfaceRunner`, now possible
    because native instances are independent;
  - immutable sharing of prepared tables between instances;
  - separately installable backend distributions.

## References

- https://packaging.python.org/en/latest/guides/creating-and-discovering-plugins/
- https://packaging.python.org/en/latest/specifications/entry-points/
- https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html
- https://github.com/42School/norminette
