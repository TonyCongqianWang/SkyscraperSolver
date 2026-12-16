# Work calibration

## Current counter and output schema

The single supported solver counter schema is `WORK_COUNTERS v1`, with
48 fixed-count / variable-volume event counters. The counter names in
`src/c/instrumentation/work_instrumentation.h`, `src/c/instrumentation/work_instrumentation_names.c`
(printed by the CLI's `src/c/cli/print_work.c`), and
`src/python/skyscraper_tools/calibration/calibrate_work.py` must agree exactly; the interface's
`work_names` follow the same order, and calibration checks it. The native
variants do not count work. Only `work_timing_tunable` (the CLI's
`WORK_MICRO_TIMING` build) has section timers.

The sole supported compact model schema is `v1`, with format
`skyscraper-work-model` version 1. A fully allocated 48-counter pooled model is committed at
`calibration/work_calibration.model.json`, the default SPSA tuning path.
Fresh calibrations produce candidates in `scratch/`; promotion is explicit.
A model with `averaged_calibration_seeds` is the mean of several seeds'
models: its `seconds_per_count`, `intercept_seconds` and
`held_out_score` are averaged, but `calibration_seed`, `dropped_counters`,
`merged_group_coefficients`, `merged_group_allocations` and
`regression_held_out_score` are one seed's fit metadata (see its
`allocation_note`). Prediction uses only `seconds_per_count` and
`intercept_seconds`. `calibrate_work.py --micro-only` refuses such a model,
because refreshing it would replace the average with that one seed's fit;
refresh the per-seed models and average them instead. Benchmark training
overlap for such a model is the union of all its seeds' training splits.
The previous 33-counter fit is obsolete. The work tuning objective uses **seconds**
and fails if the model is missing or incompatible. No obsolete-model fallback is used.
The measured **time + nodes** objective remains separately available.

## Run calibration

Calibration runs on the Python interface (`src/python/skyscraper_native/`, driven by
`src/python/skyscraper_native/runner.py`): no solver subprocesses, no CLI text
and no environment variables. Build the interface libraries and get the
puzzle databases first (see `src/python/skyscraper_tools/puzzle_data/README.md`).
The commands here need the `src/python` packages importable: install them
with `pip install -e .` or set `PYTHONPATH=src/python`:

```sh
python -m skyscraper_native.build
python3 -m skyscraper_tools.calibration.calibrate_work
# Reproduce the puzzle sample, holdout and perturbations:
python3 -m skyscraper_tools.calibration.calibrate_work --seed 123456
# Databases elsewhere:
python3 -m skyscraper_tools.calibration.calibrate_work --data-dir /path/to/tuning_data
```

When `--seed` is omitted, the script draws a fresh 64-bit seed and prints
it. The seed is stored in the detailed report, the journal manifest and the
compact model (`calibration_seed`). With the same seed, databases and code,
the puzzle sample, the holdout and the parameter configurations are
reproducible. Native runtimes and micro timings remain subject to machine
load.

### Data

Puzzles come from the **train split** of the binary puzzle databases in
`puzzle_bank/tuning_data/` (`--data-dir`): `le7.sqlite` for sizes 5 to 7,
`s8.sqlite` and `s9.sqlite`. Sizes 5 and 6 joined in December 2026: tuning
cut their searches to a few nodes, where per-solve costs that larger
puzzles cannot pin down dominate.
**6000** puzzles of size 9, doubled for every smaller size (**12,000**
of size 8, **24,000** of size 7, **48,000** of size 6, **96,000** of size 5) (`--puzzles-sizeN` per size, `--puzzles-per-size` for
every size at once) are drawn for the sizes in `--sizes` (default
`5 6 7 8 9`) uniformly over the split's (square, mask)
puzzles with `PuzzleDatabase.sample`, from a NumPy generator seeded with
`[seed, size, 72]`. The data is **not filtered** by difficulty: hard
instances are bounded by per-row budgets and excluded on timeout (below).
A database too small for the request is an error; coverage is never
silently reduced. The counts were 6000 for every size until December 2026,
when the first calibration with sizes 5 and 6 scored a held-out R² of only
0.56 on size 5: the smaller sizes cost a fraction of a size-9 puzzle to
measure, and their timings sit close to the per-solve overheads that only
many rows pin down. The report is streamed to disk: `json.dumps`
with `indent` would join every chunk of the multi-gigabyte report in
memory.

The holdout is at **square level**: a seeded, size-stratified 25%
(`--validation-fraction`) of the sampled squares, computed on the whole
sample before any timeout, so all masks of a square and every configuration
of a puzzle stay on one side and the split can be rebuilt from the seed
alone. Nested training-only splits (also by square) select the ridge and
contrast penalties. The databases' `val` split is used only by the final
micro-timing verification, never for fitting or selection.

Every database is identified by its `meta` (group, format version, seed,
generator commit, `created_at`, counts) plus the SHA-256 of the file. The
identities are stored in the report (`provenance.puzzle_databases`), the
journal manifest and the compact model (`puzzle_databases`;
`dataset_sha256` maps the file names to the SHA-256).

### Parameter configurations

Puzzles are grouped into blocks of `--puzzles-per-pair` (default **1**)
same-size puzzles in sample order, and each block receives **one
independently seeded antithetic plus/minus pair** of parameter sets. With
the default every puzzle has its own pair, as before. Every parameter
active for the size (`param_metadata.get_active_param_names("all", size)`)
is perturbed, including the shared strategy parameters and the math
parameters of that size; other-size and frozen parameters
(`FROZEN_PARAMS`) keep the library defaults. The direction is drawn from an
ellipsoid in tuning coordinates (`param_metadata.to_unit`/`from_unit`, so
the log-scaled `CP_PERIOD_COEF_SCALE_*` move multiplicatively, see
`docs/spsa-workflow.md`) and scaled by each parameter's
perturbation scale. Its marginal scale is about `4 * c` (`--perturb`,
default `c = 0.03`; `--perturb-radius` 4); a `sqrt(d)` factor keeps
individual changes from collapsing as the number of active parameters
grows. Linked constraints are projected with the SPSA rule, moving only the
block's perturbed parameters (frozen and other-size parameters are not sent,
so they keep their defaults), and integer parameters are rounded. Before
anything is sampled, the run checks once per size that the perturbed
parameters can satisfy every constraint with the others fixed, and fails with
the fixed sides named if not. The configurations are passed to the interface as
`parameters=` mappings of physical values; nothing is recompiled.
`--no-perturb` measures one baseline configuration (library defaults) per
block. A larger `--puzzles-per-pair` trades configuration diversity for
batches that several workers can share (see Workers).

### What each variant measures

For each block and configuration, in this order:

1. **Counters (b), one run.** The 48 work counters come from
   `work_tunable` with `work=True`, or, for the section-timed member of the
   pair, from `work_timing_tunable` with `work=True, micro=True`. Counters
   are deterministic and identical in both variants (checked by the
   tests), so one counter run per puzzle and configuration is exact: the
   old fractional `--instrumented-repeats` parity runs are gone. A seeded
   hash picks the timed member of each pair; with `--no-perturb`, half of
   each size's blocks (rounded up). `--no-section-timing` takes every
   counter from `work_tunable`.
2. **Section micro timing (c).** The timed run also returns, per counter,
   calls, samples, sampled process-CPU ticks and sampled volume
   (`RunResult.micro`, `micro_ticks_per_second`); the sections in
   `work_section_plausibility.TIMED_SECTIONS` and `ATOMIC_SECTIONS` feed the
   section plausibility check and the allocation of merged coefficients,
   exactly as the CLI's `WORK_MICRO` lines did. Section timing never enters
   the regression.
3. **Native runtime (a), `--native-repeats` runs (default 2).**
   `native_tunable` with `timing=True`. The runtime of a row is
   **`setup_ns + solve_ns`**: elapsed time on the monotonic clock
   (`CLOCK_MONOTONIC`, `QueryPerformanceCounter` on Windows) around the
   native reset, initialization and search, without Python, IPC or output
   copies. It is not CPU time; only the `cpu_seconds` budget is. Setup is
   included because the counters include setup work (`setup_cell`,
   `setup_cache_slot`); it is 1-3% of the runtime. The repeats run in
   **ABBA** order across configurations (repeat 0: plus then minus; repeat
   1: minus then plus; ...), so slow drift cancels in the pair comparison.
   Two kinds of discarded solves keep cold-start costs out of the timed
   rows:
   - **Primer.** Setting parameters that differ from a worker's current
     ones invalidates the solver's depth-schedule tables, and the next
     solve of a size rebuilds them inside its `setup_ns`: about 0.25 ms at
     size 7 and 0.75 ms at size 9, invisible to the counters. With the ABBA
     order every native call changes the parameters, so before the timed
     rows of each call, after its parameters are applied, every worker
     solves a trivial puzzle (no clues, every cell given) of the block's
     size and discards it. This is calibration's own step and does not
     depend on the runner warming up its workers; it costs one setup per
     worker and call.
   - **Same-row warm-up.** The first solve of a puzzle after a different
     one also runs slower (cold caches and branch predictors), so each
     timed row of a puzzle whose counter runs needed at most 20,000 nodes
     follows a discarded solve of the same row, with the same parameters,
     on the same worker. Heavier rows skip it; there the cache effect is
     negligible next to the solve.

   The runtime fitted is the median of the repeats; the spread is saved as
   a stability proxy.

Native runs must agree with the counter run on status, solutions, nodes
and main nodes, or calibration stops. Each run solves with
`--max-solutions` **2** by default: find a solution and prove uniqueness,
the tuning objective (`0` enumerates, `1` stops at the first solution).
The previous per-size modes (size-7 enumeration, first solution for 8/9)
are gone.

### Budgets and timeouts

Every solve has a per-row **thread-CPU** budget, `cpu_seconds` of the
interface: 2 s for sizes 5 to 8 (`--cpu-seconds-size5` .. `--cpu-seconds-size8`)
and 5 s for size 9 (`--cpu-seconds-size9`) by default (the old `--cpu-timeout-sizeN` names
still work). Budgets are checked at main-node checkpoints, so a row can
overshoot by one main node. A row that runs out reports `TIMEOUT`. A
puzzle with a TIMEOUT in **any** of its runs, counter or native, in any
configuration, is excluded from the fit for **all** of its configurations,
since the fit needs complete searches; native runs are skipped once its
counter run timed out, and later native runs once a native run did. Every
exclusion is counted: `sample_counts.excluded_timeouts` in the report
(per size: puzzles, observations, counter and native timeouts) and
`excluded_timeouts` in the compact model, with each puzzle listed in
`excluded_puzzles`. The previous checkpoint-replay of partial searches is
gone. Any other non-finished status (`INVALID`, `ERROR`, `CANCELLED`) stops
calibration.

The compact model records the budgets (`calibration_cpu_seconds_by_size`)
and native repeats (`calibration_native_repeats`) of its run. A
`--micro-only` refresh and `benchmark_work_calibration.py` use the recorded
budgets unless `--cpu-seconds-sizeN` is given, so the same puzzles time
out; models exported before they were recorded fall back to the defaults
above.

A preflight log prints the workload (distinct puzzles, configuration
pairs, counter rows of each variant, native timed and warm-up rows, and
native primer calls) before
anything runs, and progress lines report elapsed time and exclusions per
size.

### Workers

`--workers` (default 1) sets the worker processes of each interface
runner, and `--pin-cpus` pins native-timing worker *i* to the *i*-th
available CPU. One runner call solves the rows of one block under one
configuration, so extra workers only help when `--puzzles-per-pair` is
larger than 1; they also time rows concurrently on several cores, which
adds noise. `--workers 0` runs in the calling process.

Rough wall times on a 4-core machine (serial defaults, measured on 150-400
puzzle samples of the published databases and extrapolated): about 13 ms
per size-7 puzzle, 35 ms per size-8 puzzle and 110-170 ms per size-9
puzzle, so 15-20 minutes of measurement for 6000 puzzles per size, most
of it on size 9 (wall times from before the December 2026 restructure and
per-size counts). No single row dominates: on the format 3 databases the
slowest default-parameter size-9 solve takes about 0.25 s, far below the
5 s budget. The pure-Python fit of 36,000 rows adds about 5 minutes and the
controlled microbenchmark about a minute (more if adaptive retries kick
in). `--puzzles-per-pair 16 --workers 2 --pin-cpus` measured size 9 about
1.9 times faster.

## Interruptions and resuming

Every solver row (counter, micro-timed and native, including timeouts) is
appended to `scratch/work_calibration.raw.jsonl` as soon as its runner
call returns. A row is keyed by (database, square, mask, configuration,
kind, repeat). The companion `.raw.build.json` manifest binds the journal to
the run plan (seed, sizes, puzzles per size and per pair, perturbation,
repeats, ordering, warm-up and primer rules, section timing, `max_solutions`, CPU
budgets), the database identities, the interface build of every variant
(`runner.build_info`: commit with a `-dirty` suffix for a modified
checkout, compiler, variant, ABI, plus the SHA-256 of the library file,
which also covers the compiler flags) and the machine: CPU model, logical
CPU count, architecture and operating system. The hostname and kernel
version are deliberately not bound (they are recorded in the report's
`provenance.host`): container and cloud hosts are renamed on restart, and a
kernel update does not change the measured native code, so neither should
make an interrupted run unresumable. Existing journals are
protected from accidental overwriting. If calibration stops, keep the
journal and resume with the **original seed and options**:

```sh
python3 -m skyscraper_tools.calibration.calibrate_work --seed 123456 --resume
```

Resume rejects a different manifest, and any journal row outside the
workload: unknown puzzles or configurations, changed parameters, an
unscheduled run kind or repeat, a different `max_solutions` or counter
schema, or duplicates. A final line cut off mid-write is dropped. Journaled
rows are reused, including timeouts, so exclusions are reproduced, and only
missing rows run. Rows left unused at the end are an error. Journals of
the earlier CLI-based calibration have no such manifest and cannot be
resumed; keep them and use a new `--output` path. Journals written before
the native primer (or with the old hostname/kernel machine identity) have a
different manifest and are refused as well: their native rows carry the
parameter-change cost. `--fresh` explicitly
starts over; never use it to recover an interrupted run.

## Numerical fitting and cost splits

Work features with near-duplicate counter patterns are merged before
regression. Nonnegative RMS-scaled ridge regression with optional
within-puzzle contrast weighting fits the merged feature coefficients.
Since December 2026 the fit minimizes **relative** error
(`--fit-weighting relative`, the default): each row's squared error is
weighted by 1/runtime² (runtime floored at 1 µs) and each puzzle's centered
errors by 1/mean runtime², normalized to a mean row weight of 1. The tuning
objective is a geometric mean per size, so relative error is what it needs.
On the first 48k-per-size calibrations, the absolute-error fit
(`--fit-weighting absolute`, used before) followed the longest solves: it
misranked 2.4-2.8% of the clearly separated configuration pairs of sizes 7
to 9 and had a held-out R² of 0.58 on size 5. The relative fit misranked
0.1-0.3% and reached 0.91 on size 5, at the price of a lower absolute R²
on sizes 7 to 9 (0.97-0.98 instead of 0.995-0.997).
The target runtimes are converted from seconds to **milliseconds inside
the numerical optimizer**, improving the scale of its absolute convergence
threshold. The resulting intercept, per-count coefficients, predictions
and every exported field remain in **seconds**. This internal conversion
does not change the units of tuning losses or the meaning of ridge alpha.

Once the pooled regression has been fitted, section timings from the
initial solver runs and a controlled C microbenchmark of **each original
counter in the known collinear groups** are combined to estimate
relative operation costs. Those timing-derived ratios distribute the
single fitted merged-group coefficient algebraically among its original
members, preserving total training-set group contribution. No refitting
occurs. Unmeasured or unstable members are recorded as warnings, not used for
arbitrary equal-weight fallback, and not a reason to discard any calibration
results. The detailed report preserves the pooled regression, solver timings
and counter measurements. The compact model is still written, but an
unresolved group has `null` per-counter coefficients and is tagged
`status: incomplete` / `usable_for_tuning: false`; tuning refuses it.
The collinearity export identifies each unresolved group and missing
member. Already resolved allocations remain in the report.

Independent micro verification *still runs* when timing cost allocation is
unresolved. The validator uses an in-memory algebraic projection of the
single fitted **pooled regression**, and records those validation outcomes
alongside observed CPU timing ratios; it explicitly withholds only
conclusions about unresolved individual cost ratios. This projected
predictor is solely for diagnostics, never substituted into the exported
tuning model. A separate evaluation reports the allocated model's held-out
ranking and prediction drift only if every split is resolved.

The controlled microbenchmark covers the previously merged groups plus
additional genuine operations including `lookahead_scan`, `resume_scan`,
`base_score`, `rel_entropy_value`, and representative
node/solution copies, provisional rollback, successful
domain invalidation, and line scoring. Missing or unidentifiable counters remain visible in
the 48-counter coverage report instead of being silently assumed timed.
`lookahead_blend` and `rescore_scan` counted the removed lookahead branching
scores; they keep their slots in schema v1 but are never incremented.
The `counter_diagnostics` reason distinguishes `not_benchmarked`,
`insufficient_timing_evidence`, and `unstable`. These are diagnostic
states, not calibration-fatal errors.

The controlled microbenchmark uses actual C operations, repeated under
`-O2 -flto` to amortize timer overhead. It is a separate C harness
(`src/python/skyscraper_tools/calibration/work_micro_controlled.c`, compiled with `--cc`, default
`gcc`), not the solver CLI, so it stays as it is. The independent
section-timing check uses `val`-split puzzles and never changes
coefficients.
Timing disagreements and their source measurements remain visible.
The controlled harness now also measures real successful `assignment`
operations. It constructs a consistent seven-by-seven state and resets
that state before each operation. The paired control performs the same
18 invalidations and two dirty-constraint enqueues, but no assignment;
the instrumented build checks these exact counter increments for both
paths. The reported assignment-only cost is the difference between the
full assignment time and this matched nested-work control. Both gross
and control times are retained in the raw benchmark records. The
difference is an approximate residual, not a guarantee of independently
identifying an instruction-level exclusive cost: near-zero or negative
estimates remain visible, are flagged as unstable, and never silently
converted to positive coefficients.

## Output artifacts

```text
scratch/work_calibration.raw.jsonl
scratch/work_calibration.raw.build.json
scratch/work_calibration.json
scratch/work_calibration.model.json
scratch/work_calibration.collinearity.json
scratch/work_calibration.micro.json
```

The journal, its manifest and the detailed report are records for
analysis; the report holds one row per included puzzle and configuration
(counters, native times, micro sections, split and predictions) and the
provenance: seed, database identities, `build_info` of every variant,
`max_solutions`, budgets, run plan and configurations. The compact model
contains the deployable pooled per-counter coefficients, intercept, holdout
scores and hyperparameters, and the training provenance needed to rebuild
the sample: `calibration_seed`, `calibration_puzzles_per_size` (one count,
or a `{"size": count}` mapping when the sizes differ),
`calibration_validation_fraction`, `calibration_sizes`,
`calibration_puzzles_per_pair`, the perturbation settings,
`puzzle_databases`, `max_solutions`, `build_info`, `runtime_measure` and
`excluded_timeouts`. These are metadata; the format (`skyscraper-work-model`
version 1) and prediction are unchanged. The collinearity file
contains original merged groups and timing-derived allocations. The micro
file independently verifies timing ratios on `val`-split puzzles
(`--micro-puzzles-per-size`, default 32, seed + 1009, default parameters,
the same budgets; timeouts are counted in `timeouts_excluded_by_size`).
When individual allocations remain unresolved, the micro report is still
produced with `completed_with_unresolved_allocation`, using independently
sampled validation puzzles and the pooled predictor. The report preserves
measured ratios and marks unsupported split comparisons `unresolved`.
An actual validation execution error produces a warning and a `failed` report,
without deleting the calibration outputs. Explicit
`--no-micro-verify` writes a `skipped_by_request` report.

To export the compact files again from the detailed report:

```sh
python3 -m skyscraper_tools.calibration.work_model_export \
    --input scratch/work_calibration.json
```

For a cheap pipeline check without reliable statistical conclusions:

```sh
nice python3 -m skyscraper_tools.calibration.calibrate_work --seed 42 \
    --puzzles-per-size 40 --no-micro-verify \
    --micro-repeats 1000 --micro-max-repeats 1000 --micro-rounds 3 \
    --output scratch/smoke/work_calibration.json
```

The standalone microcheck can be invoked with:

```sh
python3 -m skyscraper_tools.calibration.work_micro_probe \
    --model scratch/work_calibration.model.json \
    --collinearity scratch/work_calibration.collinearity.json \
    [--data-dir DIR] [--puzzles-per-size 32] [--max-solutions 2]
```

The key optimization metric is **clear within-puzzle ranking accuracy**:
compare configurations of the same puzzle only when their measured
runtime difference exceeds the maximum of 50 microseconds and twice
the estimated combined standard error of the native timing medians.
Absolute R² alone does not measure ranking ability. The primary fit
is pooled; size-specific fits are diagnostics.

**Scope:** calibration is trained on `max_solutions=2` searches (a
solution plus the uniqueness proof) of unfiltered train-split puzzles of
sizes 5 to 9 (7 to 9 before December 2026) that finish within the budgets. Other modes, such as full
enumeration, are out of distribution until separately calibrated with
`--max-solutions`. The committed model below predates this and was fitted
on size-7 enumeration and size-8/9 first-solution CLI runs; refitting it on
the interface and the format 3 databases is deferred until the planned
repository restructuring (see "Known limitations" in
`docs/spsa-workflow.md`).

## Work-counter terminology and constraint-checking coverage

The `dp_*` and `propagate_dp_update` counters now measure the **exact line
support** kernel that replaced the visibility DP (#85). The names are kept so
the 48-counter schema and model file stay valid; the default model is
calibrated for the kernel:
`dp_init_call`/`dp_init_write` count one setup per line and its one
position-set write per height (read straight from the node's line position
masks), `dp_candidate_check` and `dp_prefix_candidate_scan`
count position sets expanded and placements in the forward pass,
`propagate_dp_update` and `dp_suffix_candidate_scan` count sets written and
placements in the backward pass, and `dp_prune_value_scan` counts heights
scanned for unsupported positions (once per line, and again for each
position that lost a candidate) when removals are applied. Both passes
visit the same sets whenever the backward pass runs (it is skipped only
when the forward pass already finds the line infeasible), so
`dp_candidate_check` and `propagate_dp_update` are nearly collinear and the
regression merges them; the controlled microbenchmark times each pass as an
affine experiment over line sizes 2-9 (sets against placements) so the
merged coefficient can be split. The kernel is unrelated to the
removed all-different subset pruning (#68). `cache_build_candidate`
counts candidate values examined during cache construction (the candidate
may also generate a transition). `provisional_solution_rollback` counts
a reversal of a speculative solution registration, **not** ordinary search
backtracking. These label-only changes preserve existing fitted coefficients.

`assignment` counts one event regardless of puzzle size, whereas its
candidate invalidation attempts and the ordinary clue-bound checks that
follow are size dependent. Successful domain invalidations are counted
separately. `check_line_clues` reads a dirty line's cells once and scans
away from each clue; it counts one `constraint_check_call` per clue
scanned, one `constraint_check_cell` per cell scanned and one
`constraint_check_unset_cell` per scanned cell whose domain still has more
than one candidate. Pending singles are drained before a dirty line is
checked, so these are exactly the unplaced cells; placed and unplaced cells
take the same path.

The deployed model is the mean of five Kaggle calibrations (seeds 7331 to
7335, commit `7c0277a`, `--perturb 0.06`, relative-error fit, 96,000 /
48,000 / 24,000 / 12,000 / 6,000 puzzles of sizes 5 to 9), all on Intel Xeon
@ 2.20GHz machines. Each seed's machine factor, the median actual/predicted
ratio of the other four seeds' mean model on its held-out rows, was 0.94 to
1.07, inside the seed-to-seed fit spread, so no seed was rescaled
(`machine_scale_factors` are all 1). `seconds_per_count` and
`intercept_seconds` (3.2 µs) are the plain means and `held_out_score` is the
mean of the five seeds' scores; `merged_group_coefficients`,
`merged_group_allocations`, `held_out_score_by_size`, `hyperparameters` and
`calibration_seed` are the fit metadata of seed 7332, the first of
`averaged_calibration_seeds` (`allocation_note`). The averaging script is
`scripts/kaggle/average_models.py`, run without `--scale`. The five source runs
(`kaggle_v1073` to `kaggle_v1077`) are not in the repository, so the model
cannot be rebuilt from the repository alone.

On the five held-out splits pooled (each may share puzzles with other seeds'
training splits), against the previous, absolute-error model:

| Size | R² | Median relative error | Clear-ranking accuracy |
|---|---:|---:|---:|
| 5 | 0.72 (was −0.17) | 0.07 (0.43) | 0.966 (0.962) |
| 6 | 0.95 (0.78) | 0.08 (0.40) | 0.994 (0.993) |
| 7 | 0.985 (0.988) | 0.06 (0.20) | 0.997 (0.992) |
| 8 | 0.986 (0.990) | 0.04 (0.08) | 0.998 (0.992) |
| 9 | 0.988 (0.988) | 0.04 (0.06) | 0.995 (0.987) |

Only 1.4% of size-5 and 12% of size-6 pairs are clear of timing noise, so
their clear-ranking accuracy rests on few pairs. The previous model
over-predicted size 5 by about 1.5x relative to size 9; the new one is
within ±5% across sizes, which matters because the loss compares sizes
through their own shifts and references. The pooled scores were computed
from the per-seed held-out rows, which are not in the repository; the
model's own `held_out_score_by_size` is seed 7332's split alone.

How this model was put together, as far as the repository records it:

- **Averaging.** `scripts/kaggle/average_models.py` computes and prints
  each seed's machine factor, divides a seed's coefficients by it only with
  `--scale`, and writes `coefficient_allocation_method`
  `mean_of_seed_models`; without `--scale` it stores 1 for every seed in
  `machine_scale_factors`, as committed. The script now builds
  `allocation_note` from its inputs. For these five runs it would write
  "Mean of 5 Kaggle calibration(s) (seeds in averaged_calibration_seeds;
  commit 7c0277a; perturb 0.06)" and the five factors with "they were not
  applied (no --scale)". The committed note was written by the script's
  first committed version (`373da7e`), which hard-coded the perturbation
  and the machine type; it differs in wording only: it also names the
  machine type, which the script no longer records, and says the factors
  (0.950, 0.966, 1.074, 0.943, 1.014, in the order of
  `averaged_calibration_seeds`) are within the fit spread.
- **`hyperparameters`.** Each seed's calibration picks its own
  `ridge_alpha` and `contrast_weight` on an inner holdout
  (`choose_regularization` in `calibrate_work.py`, ridge grid 0, 1e-6,
  1e-4, 1e-2). A mean of five seed models has no single value: the field
  holds seed 7332's choice (`ridge_alpha` 0.0, `contrast_weight` 4.0,
  `weighting` relative), and the repository does not record the other
  seeds' choices. Nothing reads this field: it is metadata only and does
  not affect predictions.

## Recalibration required after adding work counters

The 15 new counters capture clue-bound checking calls and actual per-line
positions, unset-cell bounds processing, dirty-entry dequeue/enqueue,
failed-or-successful domain invalidation attempts, cell-bound skips,
cache-build cell traversal, candidate selection and resumption scans,
next-valid-value probes, pruning line traversal, and DP prefix/suffix/prune
candidate loop probes. The existing successful `domain_invalidation` counter
remains distinct, and `assignment` remains one fixed event.

All previous 33-counter coefficients were fitted without these operations,
so they must **not** be reused as a tuning cost model. Full recalibration
produces the replacement model at `scratch/work_calibration.model.json`.
The new counters are counted in instrumentation without modifying solver
logic. The controlled microbenchmark must also independently time every
member of any new collinear group before coefficient allocation can complete;
calibration fails closed when this is not possible.

### Adaptive controlled timing and zero-weight groups

A zero merged coefficient is allocated exactly to all-zero member weights, without inventing timing ratios; missing timing diagnostics remain recorded. Positive groups still require stable independent evidence. Controlled DP initialization varies actual table size; suffix DP timing varies candidate density at fixed scan volume, with instrumented shadow checks of counts. The constraint checker also has a zero-cell call measurement. `--micro-repeats` starts each independent timing batch and `--micro-max-repeats` (default 4000000) bounds doubling retries for insufficient or unstable evidence in positive merged groups. Accepted estimates retain their first complete independent batch; raw attempts are recorded. The regression is never refitted during allocation. Default controlled timing starts at 400000 repetitions and five rounds.

### Validate or refresh a fixed regression

`python3 -m skyscraper_tools.calibration.benchmark_work_calibration --model scratch/work_calibration.model.json --model calibration/work_calibration.model.json` compares models on identical fresh native timings and counter traces, measured with the same interface layer as calibration (counters from `work_tunable`, `--native-repeats` 3 warm, ABBA-ordered native runs with the same primer and warm-up solves, the same timeout exclusion, the first model's recorded CPU budgets unless `--cpu-seconds-sizeN` overrides them (older models: the calibration defaults), `--max-solutions` from the first model or 2). It never fits coefficients. By default (`--source holdout`) the puzzles are a seeded subset (`--puzzles-per-size`, default 100) of the first model's own calibration holdout, rebuilt from its `calibration_seed`, `calibration_puzzles_per_size`, `calibration_validation_fraction`, `calibration_sizes` and `puzzle_databases` (`--seed`, `--population-per-size` and `--validation-fraction` override them); the databases must have the recorded SHA-256. `--source val` or `--source benchmark` samples that database split instead, on the first model's `calibration_sizes`, else its `training_sizes` (sizes 7 to 9 for the committed model), else sizes 7 to 9; this also works when the first model predates the interface calibration. Training overlap is decided per model by **(database, square, mask)**: each model's training sample is rebuilt from its own metadata (every seed in `averaged_calibration_seeds` for an averaged model). Reports keep the matched all-puzzle scores, label unknown or overlapping training membership, and add per-model and common nontraining-subset scores when the training samples can be rebuilt. Models without interface metadata, such as the committed model, are labelled unknown, not assumed independent. The report records the database identities, `build_info`, the CPU budgets, the benchmark puzzles and the timeout exclusions.

`python3 -m skyscraper_tools.calibration.calibrate_work --micro-only PATH` refreshes allocation from a detailed report with saved samples, or from a compact model by rebuilding its training sample and configurations from the model metadata (`--data-dir`) and regenerating their counters with `work_tunable` (no native timing or regression; with the model's recorded CPU budgets unless overridden; a puzzle that times out in any configuration is excluded from all of them and counted, as in calibration). Counters are deterministic, but a refresh cannot claim the original allocated held-out accuracy. Allocation completeness and allocated validation are separate: `allocated_validation_status` records whether the current coefficients were evaluated on held-out native timings. Complete and explicitly provisional usable models remain selectable without opt-in; the loader warns if the current allocation has not been evaluated. The final native tuning comparison is the acceptance criterion for tuning effectiveness. The source is not overwritten.

Both validation and compact-model refresh use the saved calibration seed unless `--seed` is explicitly supplied; older models without seed metadata require that option. New compact exports preserve the original seed as decimal text.

The tracked deployment models live in `calibration/`, not `scratch/`. Full calibration and refresh write candidate artifacts and diagnostics to `scratch/` by default; promote a validated candidate explicitly to `calibration/work_calibration.model.json`. `--work-model` selects an alternative model without changing the bundled default.

## Tuning budgets and watchdog

Tuning (SPSA and sweeps) runs on the same Python interface, with no
subprocess, generated header or environment variable. The work objective
sets the model with `InterfaceRunner.set_work_model` and gives every row a
`work_seconds` budget of predicted seconds; the library checks it at
main-node checkpoints. The default work (`--work-timeout`) and CPU
(`--cpu-timeout`) budgets are per size group: 0.05 s for le7, 0.1 s for s8
and 1.0 s for s9. A row over budget reports
TIMEOUT and is charged the budget times `--timeout-penalty` (default 4,
PAR-4), and is counted. A 10 s thread-CPU watchdog (`--work-watchdog`)
stops runaway rows of the work objective; a watchdog trip before the work
budget is a measurement failure that stops the run, never a score.
Predicted seconds are not an upper bound on the time a row actually takes.
See `docs/spsa-workflow.md`, "Budgets, timeouts and failures",
for the details.

The calibration workload need not include every tuning solve mode: diverse
counter observations and independence are the calibration goals, and the
native end-to-end comparison assesses tuning effectiveness. The legacy CLI
still has a work-timeout build (`make INSTRUMENT=1 WORK_TIMEOUT=1
WORK_MODEL=calibration/work_calibration.model.json`, which embeds the model
in a generated header; `--work-model-sha256` prints its identity), but the
tuners do not use it.

## Clocks

- **Native runtime:** `setup_ns + solve_ns` of the interface: elapsed
  (wall-clock) nanoseconds of the native code only, on `CLOCK_MONOTONIC`
  (`QueryPerformanceCounter` on Windows). It is not CPU time, so machine
  load and preemption show up in it; the repeats, ABBA order and discarded
  solves above control for that.
- **Budgets:** only `cpu_seconds` uses CPU time: that of the solving thread
  (`CLOCK_THREAD_CPUTIME_ID`, `GetThreadTimes` on Windows; other threads of
  the process do not count; the CLI's `SOLVER_CPU_TIMEOUT` counts process
  CPU time).
- **Section micro timing** and the **controlled microbenchmark** use the
  process CPU clock: POSIX `CLOCK_PROCESS_CPUTIME_ID` or Windows
  `GetProcessTimes` (kernel plus user CPU time, converted from 100 ns units).
  Windows clock granularity may be coarser than the nominal units; controlled
  timing still rejects inadequate or unstable measurements, and the
  microbenchmark binaries use the `.exe` suffix there.
