# Work calibration

## Current counter and output schema

The single supported solver counter schema is `WORK_COUNTERS v4`, with
8 fixed-count / variable-volume event counters. The counter names in
`src/c/instrumentation/work_instrumentation.h`, `src/c/instrumentation/work_instrumentation_names.c`
(printed by the CLI's `src/c/cli/print_work.c`), and
`src/python/skyscraper_tools/calibration/calibrate_work.py` must agree exactly; the interface's
`work_names` follow the same order, and calibration checks it. The native
variants do not count work. Only `work_timing_tunable` (the CLI's
`WORK_MICRO_TIMING` build) has section timers.

The sole supported compact model schema is `v4`, with format
`skyscraper-work-model` version 1. A fully allocated 8-counter pooled model is committed at
`calibration/work_calibration.model.json`, the default SPSA tuning path.
Fresh calibrations produce candidates in `scratch/`; promotion is explicit.
A model with `averaged_calibration_seeds` is the mean of several seeds'
models. The current model also applies a common time correction to the
mean coefficients and intercept. It reports scores for the corrected model
on separate rows (see [the current fit](#current-fit)). The fields `calibration_seed`, `dropped_counters`,
`merged_group_coefficients`, `merged_group_allocations` and
`regression_held_out_score` are one seed's fit metadata (see its
`allocation_note`). Prediction uses only `seconds_per_count` and
`intercept_seconds`. `calibrate_work.py --micro-only` refuses such a model,
because refreshing it would replace the average with that one seed's fit;
refresh the per-seed models and average them instead. Benchmark training
overlap for such a model is the union of all its seeds' training splits.
Models of earlier schemas are obsolete. The work tuning objective uses **seconds**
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
active for the size (`param_metadata.get_active_param_names(size)`)
is perturbed; other-size and frozen parameters
(`FROZEN_PARAMS`) keep the library defaults. The direction is drawn from an
ellipsoid in tuning coordinates (`param_metadata.to_unit`/`from_unit`, so
log-scaled parameters move multiplicatively, see
`docs/development/spsa-workflow.md`) and scaled by each parameter's
perturbation scale. The integers `CHECK_WAIT_CLUE` and `SEARCH_RESTART_LEVELS`
have large scales, so most configurations change them, also to extreme values
(the committed model was fitted before that). Its marginal scale is about `4 * c` (`--perturb`,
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

1. **Counters (b), one run.** The 8 work counters come from
   `work_tunable` with `work=True`, or, for the section-timed member of the
   pair, from `work_timing_tunable` with `work=True, micro=True`. Counters
   are deterministic and identical in both variants (checked by the
   tests), so one counter run per puzzle and configuration is exact: the
   old fractional `--instrumented-repeats` parity runs are gone. A seeded
   hash picks the timed member of each pair; with `--no-perturb`, half of
   each size's blocks (rounded up). `--no-section-timing` takes every
   counter from `work_tunable`.
2. **Section micro timing (c).** The timed run also returns, per counter,
   calls, samples, sampled clock ticks and sampled volume
   (`RunResult.micro`, `micro_ticks_per_second`); the sections in
   `work_section_plausibility.TIMED_SECTIONS` feed the
   section plausibility check and the allocation of merged coefficients,
   exactly as the CLI's `WORK_MICRO` lines did. Section timing never enters
   the regression.
3. **Native runtime (a), `--native-repeats` runs (default 2).**
   `native_tunable` with `timing=True`. The runtime of a row is
   **`setup_ns + solve_ns`**: elapsed time on the monotonic clock
   (`CLOCK_MONOTONIC`, `QueryPerformanceCounter` on Windows) around the
   native reset, initialization and search, without Python, IPC or output
   copies. Setup is
   included because the counters include setup work (`setup_cell`). The repeats run in
   **ABBA** order across configurations (repeat 0: plus then minus; repeat
   1: minus then plus; ...), so slow drift cancels in the pair comparison.
   Two kinds of discarded solves keep cold-start costs out of the timed
   rows:
   - **Primer.** Setting parameters that differ from a worker's current
     ones used to make the solver rebuild its depth schedules, invisible to
     the counters. It no longer has any, but the first solve still pays for
     cold caches and, after a change of size, for the size's tables. With the ABBA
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

Native runs must agree with the counter run on status, solutions, nodes,
clue checks and cells checked, or calibration stops. Each run solves with
`--max-solutions` **2** by default: find a solution and prove uniqueness,
the tuning objective (`0` enumerates, `1` stops at the first solution).
The previous per-size modes (size-7 enumeration, first solution for 8/9)
are gone.

### Budgets and timeouts

Every solve has a **wall-clock** limit, `row_timeout` of the runner: 2 s for
sizes 5 to 8 (`--row-timeout-size5` .. `--row-timeout-size8`) and 5 s for size 9
(`--row-timeout-size9`) by default. The worker watches the batch and stops the
solver through its stop flag, so the limit costs the solver nothing. It is never
early and about a tenth late. A row that runs out reports `TIMEOUT`. A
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

The compact model records the budgets (`calibration_row_timeouts_by_size`; older models: `calibration_cpu_seconds_by_size`)
and native repeats (`calibration_native_repeats`) of its run. A
`--micro-only` refresh and `benchmark_work_calibration.py` use the recorded
budgets unless `--row-timeout-sizeN` is given, so the same puzzles time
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
every other counter. Missing or unidentifiable counters remain visible in
the 8-counter coverage report instead of being silently assumed timed.
The `counter_diagnostics` reason distinguishes `not_benchmarked`,
`insufficient_timing_evidence`, and `unstable`. These are diagnostic
states, not calibration-fatal errors.

The controlled microbenchmark uses actual C operations, repeated under
`-O3 -flto` to amortize timer overhead. It is a separate C harness
(`src/python/skyscraper_tools/calibration/work_micro_controlled.c`, compiled with `--cc`, default
`gcc`), not the solver CLI, so it stays as it is. The independent
section-timing check uses `val`-split puzzles and never changes
coefficients.
Timing disagreements and their source measurements remain visible.
It runs clue checks, the choice of a branch and assignments on states of sizes
3 to 9. Each is an affine experiment: the fixed cost per call and the cost per
cell (for assignments: per removed digit) follow from how the time grows with
the size. Assignments change the state, so their time is the difference to a
loop that only restores it. A difference near zero or below stays visible, is
flagged as unstable and never becomes a positive coefficient. The instrumented
build checks the exact counter increments of every experiment.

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
runtime difference exceeds the maximum of 2 microseconds and twice
the estimated combined standard error of the native timing medians, and
their work counters are not all equal: then the search was the same, and
the difference is noise. Such pairs are only counted (`identical_search_pairs`).
With fewer than 20 clear pairs, the penalties are selected by the within-puzzle
error instead. Models from before December 26, 2026,
counted identical searches as ranking pairs too, wrong and excluded as noise, so
their `ranking_accuracy` and `clear_ranking_coverage` are lower and cannot be
compared with those of newer models.
Absolute R² alone does not measure ranking ability. The primary fit
is pooled; size-specific fits are diagnostics.

**Scope:** calibration is trained on `max_solutions=2` searches (a
solution plus the uniqueness proof) of unfiltered train-split puzzles of
sizes 5 to 9 (7 to 9 before December 2026) that finish within the budgets. Other modes, such as full
enumeration, are out of distribution until separately calibrated with
`--max-solutions`. The committed model was fitted this way (see "Known
limitations" in `docs/development/spsa-workflow.md`).

## Work-counter terminology and constraint-checking coverage

| Counter | Counts |
|---|---|
| `setup_cell` | cells of the root set up |
| `constraint_check_call`, `constraint_check_cell` | visibility walks and cells walked, excluding clues resolved directly and hidden cells skipped |
| `selection_call`, `selection_cell` | branches chosen, each entering a new node, and the size of their puzzles |
| `assignment` | cells placed |
| `domain_invalidation` | digits removed from cells by clue checks or after their branch was searched, not by a placement |
| `solution_copy` | solutions stored |

## Current fit

**The model is older than the current branching rule** and the faster singles of
round 20 in [solver-speedups.md](../experiments/solver-speedups.md), so it should
be calibrated again before the next tuning.

The solver of this fit starts implied clues closed and can trim the hidden part of
a side before its visibility walk. The build identifier `8521471+tab` denotes
these changes on top of `8521471`, including the size-specific setup, digit
table, loop unrolling and separate search loop. It is an experiment label.
The two calibration runs used Intel Xeon CPUs at 2.20 GHz with GCC 13.3.0
([run 14](https://www.kaggle.com/code/tony14587/skyscraper-cpu-profile-42385/versions/14)
and [run 15](https://www.kaggle.com/code/tony14587/skyscraper-cpu-profile-42385/versions/15)).

Each run used a different seed (7611 and 7612) and these options in addition
to `--seed` and the path to its libraries.

```sh
python -m skyscraper_tools.calibration.calibrate_work \
  --perturb 0.06 --workers 2 --pin-cpus --puzzles-per-pair 32 --native-repeats 4 \
  --puzzles-size5 16000 --puzzles-size6 8000 --puzzles-size7 4000 \
  --puzzles-size8 2000 --puzzles-size9 1000
```

Both fits resolved all eight counters with no timeouts. To reproduce the
coefficients, average the two models with `scripts/kaggle/average_models.py`
without `--scale`. The unadjusted fits underpredicted elapsed time on both
runs. After inspecting those fits we corrected the common scale. Compute the
median of measured seconds divided by the mean model's predicted seconds on
the 15,338 validation rows of seed 7611. Multiply the mean intercept and
every mean coefficient by this factor (1.1203232051519962). It is **already
included** in the committed values. It preserves the ranking of predictions
for individual puzzles. The per-machine factors remain 1.

For evaluation, remove from seed 7612's validation set every square sampled
by seed 7611, including its training and validation masks. This leaves 6,078
observations with neither coefficient training nor scale estimation on
their squares. Both raw runs were inspected before choosing the correction.

| Size | Rows | Old median absolute relative error | New | Old R² | New R² |
|---|---:|---:|---:|---:|---:|
| 5 | 138 | 14.9% | 12.4% | 0.686 | 0.742 |
| 6 | 2,562 | 17.4% | 12.3% | 0.562 | 0.640 |
| 7 | 1,912 | 18.0% | 11.8% | 0.632 | 0.738 |
| 8 | 974 | 17.1% | 11.0% | 0.684 | 0.723 |
| 9 | 492 | 23.8% | 15.9% | 0.670 | 0.703 |
| All | 6,078 | 17.9% | 12.3% | 0.844 | 0.867 |

The old model ranked 137 of 160 clear configuration pairs correctly and
the new one ranked 136. Within-puzzle R² fell from 0.681 to 0.558.
The fit improves absolute time estimates. Small differences between
configurations still need native checks. The counters omit direct resolutions
and the cost of deciding whether to trim. Setup and assignments both grow
with the grid area, so their individual coefficients are hard to separate.
The near-zero setup coefficient does not imply free initialization.

## Earlier fit on a892053

The previous model was the mean of five Kaggle calibrations (seeds 7501 to 7505,
`kaggle_v1343` to `kaggle_v1347`) of the solver of commit `a892053`, round 10 of
[solver-speedups.md](../experiments/solver-speedups.md). All ran on Intel machines with gcc
11.4.0, `--perturb 0.06` and 96,000 / 48,000 / 24,000 / 12,000 / 6,000 puzzles of
sizes 5 to 9. No puzzle timed out and no counters had to be merged. The machine
factors were 0.93, 0.92, 0.96, 1.11 and 0.91, and no seed was rescaled.

It replaces the model of seed 20261228, one calibration of commit `fba9ee6`
(round 7) on a shared Xeon @ 2.10 GHz with gcc 13.3.0. The five Kaggle machines
also calibrated `fba9ee6`, which separates the machine and its compiler from the
later code changes. Costs in ns per count:

| Counter | Previous model | Kaggle, `fba9ee6` | Kaggle, `a892053` | Machine and compiler | Code |
|---|---:|---:|---:|---:|---:|
| intercept | 255.0 | 212.7 | 454.2 | ×0.83 | ×2.14 |
| `setup_cell` | 10.8 | 17.7 | 14.9 | ×1.63 | ×0.84 |
| `constraint_check_call` | 14.6 | 16.9 | 30.1 | ×1.16 | ×1.78 |
| `constraint_check_cell` | 3.8 | 10.6 | 7.2 | ×2.76 | ×0.68 |
| `selection_call` | 64.6 | 110.8 | 111.8 | ×1.72 | ×1.01 |
| `selection_cell` | 7.4 | 10.7 | 9.7 | ×1.45 | ×0.90 |
| `assignment` | 10.9 | 24.2 | 16.9 | ×2.22 | ×0.70 |
| `domain_invalidation` | 21.8 | 31.8 | 35.2 | ×1.46 | ×1.11 |
| `solution_copy` | 163.2 | 203.0 | 186.2 | ×1.24 | ×0.92 |

The split between counters that grow together is uncertain: for `fba9ee6` the
costs of a check and of its cells vary by 42% and 30% between the seeds, for
`a892053` by 2% and 13%.

The recorded held-out scores are dominated by noise and a few very slow timings,
as solves take 3 to 23 µs on average and are timed twice. Against 3,000 validation puzzles
per size at failure weights 0, 0.1, 0.2 and 1, the fastest of 100 timings on one
pinned core of another machine, with one factor per size removed:

| Size | R², new | Previous | Median relative error, new | Previous | Kaggle measured / predicted, new | Previous |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 0.908 | 0.893 | 4.5% | 4.8% | 0.88 | 1.40 |
| 6 | 0.961 | 0.949 | 3.5% | 3.9% | 0.91 | 1.47 |
| 7 | 0.978 | 0.969 | 2.6% | 3.1% | 0.90 | 1.47 |
| 8 | 0.978 | 0.970 | 2.5% | 3.0% | 0.88 | 1.44 |
| 9 | 0.969 | 0.977 | 2.5% | 3.2% | 0.95 | 1.57 |

The last two columns compare the mean time of validation puzzles on Kaggle, the
fastest of three solves, with the mean prediction at the default weights. The
calibration takes the median of two solves in random order, which is slower.

Both models rank all pairs of weights more than 2 µs apart correctly (1,383 at
size 9). The new model mainly corrects the scale: the previous one predicted 29%
to 36% too little time for Kaggle machines. Conclusions about settings of one size
hardly depend on which of the two is used. The machines differ by about 20%, so
absolute times are only right to about that.

## The schema v3 model

_This and the averaging notes below describe the schema v3 model that the
rewritten solver ([solver-speedups.md](../experiments/solver-speedups.md)) made obsolete. It is
in the repository's history._

The model was the mean of five Kaggle calibrations (seeds 7441 to
7445, commit `fe115c1`, `--perturb 0.06`, relative-error fit, 96,000 /
48,000 / 24,000 / 12,000 / 6,000 puzzles of sizes 5 to 9), all on Intel Xeon
@ 2.20GHz machines. It is the first model fitted on the solver with value
probing instead of the lookahead. Each seed's machine factor, the median
actual/predicted ratio of the other four seeds' mean model on its held-out
rows, was 0.955 to 1.005, inside the seed-to-seed fit spread, so no seed was
rescaled (`machine_scale_factors` are all 1). `seconds_per_count` and
`intercept_seconds` (4.7 µs) are the plain means and `held_out_score` is the
mean of the five seeds' scores; `merged_group_coefficients`,
`merged_group_allocations`, `held_out_score_by_size`, `hyperparameters` and
`calibration_seed` are the fit metadata of seed 7441, the first of
`averaged_calibration_seeds` (`allocation_note`). The averaging script is
`scripts/kaggle/average_models.py`, run without `--scale`. The five source runs
(`kaggle_v1283` to `kaggle_v1287`) are not in the repository, so the model
cannot be rebuilt from the repository alone.

On the five held-out splits pooled (each may share puzzles with other seeds'
training splits), against the previous model (seeds 7331 to 7335, fitted
before value probing) on the same rows:

| Size | R² | Median relative error | Actual / predicted | Clear-ranking accuracy |
|---|---:|---:|---:|---:|
| 5 | 0.711 (was 0.703) | 0.064 (0.093) | 0.97 (0.94) | 0.986 (0.986) |
| 6 | 0.884 (0.860) | 0.077 (0.078) | 0.97 (0.99) | 0.977 (0.974) |
| 7 | 0.993 (0.968) | 0.055 (0.074) | 1.00 (1.07) | 0.998 (0.996) |
| 8 | 0.992 (0.980) | 0.044 (0.095) | 1.02 (1.10) | 0.998 (0.989) |
| 9 | 0.994 (0.985) | 0.039 (0.076) | 1.01 (1.06) | 0.995 (0.987) |

Only 2.0% of size-5 and 5.4% of size-6 pairs are clear of timing noise, so
their clear-ranking accuracy rests on few pairs. The previous model
under-predicted sizes 7 to 9 by 6 to 10%. The new one is within 3.5% at every
size, which matters because the loss compares sizes through their own shifts
and references. The pooled scores were computed from the per-seed held-out
rows, which are not in the repository; the model's own
`held_out_score_by_size` is seed 7441's split alone.

How this model was put together, as far as the repository records it:

- **Averaging.** `scripts/kaggle/average_models.py` computes and prints
  each seed's machine factor, divides a seed's coefficients by it only with
  `--scale`, and writes `coefficient_allocation_method`
  `mean_of_seed_models`; without `--scale` it stores 1 for every seed in
  `machine_scale_factors`, as committed. It builds `allocation_note` from
  its inputs, with the five factors (0.999, 0.955, 0.982, 1.005, 0.957, in
  the order of `averaged_calibration_seeds`).
- **`hyperparameters`.** Each seed's calibration picks its own
  `ridge_alpha` and `contrast_weight` on an inner holdout
  (`choose_regularization` in `calibrate_work.py`, ridge grid 0, 1e-6,
  1e-4, 1e-2). A mean of five seed models has no single value: the field
  holds seed 7441's choice (`ridge_alpha` 0.0, `contrast_weight` 16.0,
  `weighting` relative). The others all chose `ridge_alpha` 0.0, and
  `contrast_weight` 0, 16, 1 and 16 (seeds 7442 to 7445). Nothing reads this
  field: it is metadata only and does not affect predictions.

## Adaptive controlled timing and zero-weight groups

A zero merged coefficient is allocated exactly to all-zero member weights, without inventing timing ratios; missing timing diagnostics remain recorded. Positive groups still require stable independent evidence. `--micro-repeats` starts each independent timing batch and `--micro-max-repeats` (default 4000000) bounds doubling retries for insufficient or unstable evidence in positive merged groups. Accepted estimates retain their first complete independent batch; raw attempts are recorded. The regression is never refitted during allocation. Default controlled timing starts at 400000 repetitions and five rounds.

## Validate or refresh a fixed regression

`python3 -m skyscraper_tools.calibration.benchmark_work_calibration --model scratch/work_calibration.model.json --model calibration/work_calibration.model.json` compares models on identical fresh native timings and counter traces, measured with the same interface layer as calibration (counters from `work_tunable`, `--native-repeats` 3 warm, ABBA-ordered native runs with the same primer and warm-up solves, the same timeout exclusion, the first model's recorded limits unless `--row-timeout-sizeN` overrides them (older models: the calibration defaults), `--max-solutions` from the first model or 2). It never fits coefficients. By default (`--source holdout`) the puzzles are a seeded subset (`--puzzles-per-size`, default 100) of the first model's own calibration holdout, rebuilt from its `calibration_seed`, `calibration_puzzles_per_size`, `calibration_validation_fraction`, `calibration_sizes` and `puzzle_databases` (`--seed`, `--population-per-size` and `--validation-fraction` override them); the databases must have the recorded SHA-256. `--source val` or `--source benchmark` samples that database split instead, on the first model's `calibration_sizes`, else its `training_sizes`, else sizes 7 to 9; this also works when the first model predates the interface calibration. Training overlap is decided per model by **(database, square, mask)**: each model's training sample is rebuilt from its own metadata (every seed in `averaged_calibration_seeds` for an averaged model). Reports keep the matched all-puzzle scores, label unknown or overlapping training membership, and add per-model and common nontraining-subset scores when the training samples can be rebuilt. Models without interface metadata are labelled unknown, not assumed independent. The report records the database identities, `build_info`, the row timeouts, the benchmark puzzles and the timeout exclusions.

`python3 -m skyscraper_tools.calibration.calibrate_work --micro-only PATH` refreshes allocation from a detailed report with saved samples, or from a compact model by rebuilding its training sample and configurations from the model metadata (`--data-dir`) and regenerating their counters with `work_tunable` (no native timing or regression; with the model's recorded limits unless overridden; a puzzle that times out in any configuration is excluded from all of them and counted, as in calibration). Counters are deterministic, but a refresh cannot claim the original allocated held-out accuracy. Allocation completeness and allocated validation are separate: `allocated_validation_status` records whether the current coefficients were evaluated on held-out native timings. Complete and explicitly provisional usable models remain selectable without opt-in; the loader warns if the current allocation has not been evaluated. The final native tuning comparison is the acceptance criterion for tuning effectiveness. The source is not overwritten.

Both validation and compact-model refresh use the saved calibration seed unless `--seed` is explicitly supplied; older models without seed metadata require that option. New compact exports preserve the original seed as decimal text.

The tracked deployment models live in `calibration/`, not `scratch/`. Full calibration and refresh write candidate artifacts and diagnostics to `scratch/` by default; promote a validated candidate explicitly to `calibration/work_calibration.model.json`. `--work-model` selects an alternative model without changing the bundled default.

## Tuning budgets and watchdog

Tuning (SPSA and sweeps) runs on the same Python interface, with no
subprocess, generated header or environment variable. The work objective
sets the model with `InterfaceRunner.set_work_model` and gives every row a
`work_seconds` budget of predicted seconds; the library checks it at
main-node checkpoints. The default work (`--work-timeout`) and wall-clock
(`--row-timeout`) limits are per size group: for le7, s8 and s9
they are 0.0015, 0.004 and 0.1 s of work, and 0.02, 0.02 and 0.1 s of wall-clock time. A row over budget reports
TIMEOUT and is charged the budget times `--timeout-penalty` (default 4,
PAR-4), and is counted. A 10 s wall-clock watchdog (`--work-watchdog`)
stops runaway rows of the work objective; a watchdog trip before the work
budget is a measurement failure that stops the run, never a score.
Predicted seconds are not an upper bound on the time a row actually takes.
See `docs/development/spsa-workflow.md`, "Budgets, timeouts and failures",
for the details.

The calibration workload need not include every tuning solve mode: diverse
counter observations and independence are the calibration goals, and the
native end-to-end comparison assesses tuning effectiveness.

## Clocks

There is one clock everywhere, monotonic wall time.

- **Native runtime:** `setup_ns + solve_ns` of the interface: elapsed
  (wall-clock) nanoseconds of the native code only, on `CLOCK_MONOTONIC`
  (`QueryPerformanceCounter` on Windows), so machine
  load and preemption show up in it; the repeats, ABBA order and discarded
  solves above control for that.
- **Limits:** `row_timeout` is measured outside the solver, by the runner's
  worker. The solver's own budgets count nodes or predicted work, not time.
- **Section micro timing** and the **controlled microbenchmark** read the same
  monotonic clock; controlled timing rejects inadequate or unstable
  measurements.