# Work calibration

## Current counter and output schema

The single supported solver counter schema is `WORK_COUNTERS v1`, with
48 fixed-count / variable-volume event counters. The counter names in
`src/work_instrumentation.h`, `src/work_instrumentation_report.c`, and
`python_scripts/calibrate_work.py` must agree exactly. The normal native
solver does not emit these counters. The instrumented solver includes no
wall-clock timers unless explicitly compiled with `WORK_MICRO_TIMING`.

The sole supported compact model schema is `v1`, with format
`skyscraper-work-model` version 1. A fully allocated 48-counter pooled model is committed at
`calibration/work_calibration.model.json`, the default SPSA tuning path.
Fresh calibrations produce candidates in `scratch/`; promotion is explicit.
A model with `averaged_calibration_seeds` is the mean of several seeds'
refreshed models: its `seconds_per_count`, `intercept_seconds` and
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

```sh
python3 python_scripts/calibrate_work.py
# Reproduce the puzzle choice, train/validation splits, and perturbations:
python3 python_scripts/calibrate_work.py --seed 123456
```

When `--seed` is omitted, the script generates a fresh 64-bit random seed
and prints it. The seed is stored in the detailed report with the puzzle
identities and all configurations. With the same seed, dataset files and
code, puzzle selection, splits and parameter variants are reproducible.
Native runtime measurements and CPU microtimings naturally remain subject
to machine scheduling and load.

Default sampling draws 6,000 symmetry-distinct puzzles of each size 7, 8
and 9 from the corresponding **active SPSA training datasets**, across
their entire files:

- `puzzle_bank/spsa_datasets/le7_train.txt` (size-7 entries)
- `puzzle_bank/spsa_datasets/size8_train.txt`
- `puzzle_bank/spsa_datasets/size9_train.txt`

The sampler uses a seeded hash-priority reservoir to avoid file-order bias.
A separate seeded, puzzle-identity-level 25% holdout is selected within
each size. Every configuration of a puzzle stays on the same split, and
nested training-only splits select ridge and contrast penalties.
Independent SPSA validation datasets are used only for the final
micro-timing verification, not for fitting or regularization selection.

Each distinct puzzle now receives **one independently seeded antithetic
plus/minus pair**. Every SPSA-active parameter is perturbed, including the
shared strategy parameters and the math parameters relevant to that size;
the other-size parameters and the frozen parameters (`FROZEN_PARAMS` in
`python_scripts/param_metadata.py`) remain at their defaults. The direction is
drawn from an ellipsoid in normalized SPSA coordinates (log coordinates for the
log-scaled `PERIOD_COEF_SCALE_*`, see `python_scripts/SPSA_WORKFLOW.md`) and
scaled by each parameter's SPSA perturbation scale. Its marginal scale is approximately
`4 * c` (`c=0.03` by default). The high-dimensional sampling includes a
`sqrt(d)` factor so individual changes do not collapse to zero as the
number of active parameters grows; legal ranges and linked constraints
are projected using the same rules as SPSA.

This gives **36,000 distinct puzzle–configuration observations**
(18,000 puzzles × two parameter configurations) by default.
Each observation receives two native runtime measurements and exactly one
counter-producing execution. For every antithetic pair, a seed-dependent
hash selects one member for section timing; the other uses plain
instrumentation. Both supply the full 48 work counters. Section timing
therefore covers exactly half the observations without sacrificing any
counter coverage or fitting observations.
The default budget is **72,000 native, 18,000 section-timed and 18,000 plain
instrumented executions** (108,000 solver invocations total, excluding the
independent validation and controlled microbenchmark). Native timing spreads
are saved as a simple stability proxy. Native solution and node counts must
agree for every observation. Extra plain runs on timed observations, if
requested, must match all 48 counters.
A preflight log prints the exact budget and fails clearly when any requested
puzzle size lacks enough unique puzzles rather than silently reducing
coverage. Each required binary is compiled only once; a temporary generated
runtime override constructor applies parameter values through environment
variables without editing the repository's C source files. The default calibration
model remains unchanged until a new calibration is run. `--perturb`,
`--perturb-radius`, `--no-perturb`, and `--seed` configure or reproduce
these choices.

Size 7 runs full enumeration by default; sizes 8 and 9 run first-solution
search. `--max-solutions` overrides this. Use `--puzzles-per-size`,
`--native-repeats` (minimum 2) and `--instrumented-repeats` (default 0.5)
to control the workload. With section timing enabled, rates below 0.5
are raised to 0.5 to guarantee counter coverage. The default 0.5 uses
one plain and one section-timed execution per pair. A rate of 1 adds a
plain parity check to each timed observation; higher rates add repeats.
Fractional extra runs are hash-ranked independently within each size,
rounding the total plain budget to the nearest observation (half up).
With `--no-perturb`, half of each size's single observations are timed
(rounding up), with the rest covered by plain instrumentation; rounding
the plain budget may add a parity check. Any missing counters or parity
mismatch is fatal. With `--no-section-timing`, plain instrumentation
supplies all counters, so rates below 1 are raised to 1 and logged.
Section-timing diagnostics use only timed observations; regression and
ranking diagnostics use all observations.

## Interruptions, resuming, and timeouts

The assigned counter-producing execution establishes the checkpoint: the
section-timed build for its half of the pair, otherwise the plain
instrumented build. Static CPU budgets are **2 seconds for size 7, 2 for
size 8, and 5 for size 9**; override with `--cpu-timeout-size7`,
`--cpu-timeout-size8`, or `--cpu-timeout-size9`. The outer DFS checks
the clock only at main-node advances after nested probes return. A
checkpoint can overshoot the budget by the work of one main node.
If interrupted, the solver emits `SEARCH_STATUS timeout`, main and total
node counts, all counters, and completed section samples. Both native
repeats and optional plain parity runs replay that exact main-node
checkpoint with no CPU-clock checks. Completed solves replay without
a node limit. Ordinary solver usage has no timeout unless explicitly
configured by environment variables `SOLVER_CPU_TIMEOUT` or
`SOLVER_MAIN_NODE_LIMIT` (mutually exclusive).

Matched partial prefixes contribute to coefficient fitting and
collinearity, but only completed solves contribute to configuration
ranking and within-puzzle contrast terms. Regression error metrics
include partial prefixes and explicitly report their count; complete-only
MAE is also reported. Independent section validation uses the same
size-specific CPU budgets. SPSA's training policy is unchanged.
The emergency wall-clock subprocess timeout defaults to 60 seconds
(`--timeout SECONDS`); if exceeded, calibration stops and preserves
the journal rather than fabricating a partial result. Progress logs
show per-size cumulative runtime by mode every 16 puzzles and identify
invocations still running after 10 seconds. These CPU budgets are not
a strict whole-job wall-clock guarantee.

Every completed solver invocation is appended immediately to
`scratch/work_calibration.raw.jsonl`, including runs from partially completed
puzzles. Existing journals are protected from accidental overwriting.
If calibration stops, preserve the JSONL file and resume using the **original
seed and all original sampling/benchmark options**:

```sh
python3 python_scripts/calibrate_work.py --seed 123456 --resume
```

Resume validates puzzle identities, dataset hashes, parameter perturbations,
the deterministic per-observation parity schedule, run counts and
work-counter schemas before reusing records; completed runs are not rerun.
A companion `.raw.build.json` manifest binds the journal to the source revision, actual C/header and generated override contents, compiler/build settings and machine. Resume rejects a mismatched manifest. For an existing legacy journal without a manifest, resume warns and assumes the measurements were made with the current build, then records that identity for future resumes. Keep the manifest alongside the raw journal; `--fresh` starts a new identity.
New raw records include the seed, repeat settings, section-timing mode
and sampling versions, CPU budgets and checkpoint policy so changes are
rejected. The original leader status and checkpoint are preserved and
validated against all replays; earlier journals without checkpoint metadata
require the original revision. Journals from the prior
all-observation timing schedule with a recorded run plan cannot be resumed
under the new schedule. Preserve them and use the original revision to
resume, or choose a separate `--output` path for a new calibration. For a new calibration using the same output file, specify
`--fresh` to intentionally discard the existing raw journal. Never use
`--fresh` when you wish to recover an interrupted run.

## Numerical fitting and cost splits

Work features with near-duplicate counter patterns are merged before
regression. Nonnegative RMS-scaled ridge regression with optional
within-puzzle contrast weighting fits the merged feature coefficients.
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

Independent SPSA validation *still runs* when timing cost allocation is
unresolved. The validator uses an in-memory algebraic projection of the
single fitted **pooled regression**, and records those validation outcomes
alongside observed CPU timing ratios; it explicitly withholds only
conclusions about unresolved individual cost ratios. This projected
predictor is solely for diagnostics, never substituted into the exported
tuning model. A separate evaluation reports the allocated model's held-out
ranking and prediction drift only if every split is resolved.

The controlled microbenchmark covers the previously merged groups plus
additional genuine operations including `lookahead_scan`, `resume_scan`,
`rescore_scan`, `base_score`, `rel_entropy_value`, and representative
node/solution copies, score blending, provisional rollback, successful
domain invalidation, and line scoring. Missing or unidentifiable counters remain visible in
the 48-counter coverage report instead of being silently assumed timed.
The `counter_diagnostics` reason distinguishes `not_benchmarked`,
`insufficient_timing_evidence`, and `unstable`. These are diagnostic
states, not calibration-fatal errors.

The controlled microbenchmark uses actual C operations, repeated under
`-O2 -flto` to amortize timer overhead. The independent section-timing
check uses SPSA validation puzzles and never changes coefficients.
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
scratch/work_calibration.json
scratch/work_calibration.model.json
scratch/work_calibration.collinearity.json
scratch/work_calibration.micro.json
```

The first two are detailed records for analysis. The compact model contains
the deployable pooled per-counter coefficients, intercept, training
provenance, holdout scores and hyperparameters. The collinearity file
contains original merged groups and timing-derived allocations. The micro
file independently verifies timing ratios on validation puzzles.
When individual allocations remain unresolved, the micro report is still
produced with `completed_with_unresolved_allocation`, using independently
sampled validation puzzles and the pooled predictor. The report preserves
measured ratios and marks unsupported split comparisons `unresolved`.
An actual validation execution error produces a warning and a `failed` report,
without deleting the calibration outputs. Explicit
`--no-micro-verify` writes a `skipped_by_request` report.

To export the compact files again from the detailed report:

```sh
python3 python_scripts/work_model_export.py \
    --input scratch/work_calibration.json
```

For a cheap pipeline check without reliable statistical conclusions:

```sh
python3 python_scripts/calibrate_work.py --seed 42 \
    --puzzles-per-size 4 --native-repeats 3 \
    --instrumented-repeats 0.5 --no-perturb --no-micro-verify
```

The standalone microcheck can be invoked with:

```sh
python3 python_scripts/work_micro_probe.py \
    --model scratch/work_calibration.model.json \
    --collinearity scratch/work_calibration.collinearity.json
```

The key optimization metric is **clear within-puzzle ranking accuracy**:
compare configurations of the same puzzle only when their measured
runtime difference exceeds the maximum of 50 microseconds and twice
the estimated combined standard error of the native timing medians.
Absolute R² alone does not measure ranking ability. The primary fit
is pooled; size-specific fits are diagnostics.

**Scope:** calibration is trained on size-7 enumeration and size-8/9
first-solution runs. Size-8 enumeration remains an out-of-distribution
tuning mode until separately validated.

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

The deployed model was recalibrated after the single-read clue check and the
line-support kernel speedups (commit `5329d68`). It is the mean of four Kaggle
calibrations with the earlier model's seeds and `--perturb 0.06`. One of the
four sessions ran on a machine about 1.6× faster than the other three; its
coefficients were scaled onto the common machine (factor in
`machine_scale_factors`) before averaging, since only the ratios between
costs matter for tuning but a plain mean would mix two time scales. On the
four held-out splits the averaged model scores R² 0.993, MAE 5.5 ms, ranking
accuracy 0.969 and clear-ranking accuracy 0.986; the previous model scored
0.983, 11.0 ms, 0.967 and 0.985 on the same rows.

How this model was put together, as far as the repository records it:

- **Machine scaling.** The factor in `machine_scale_factors` (1.603 for
  `kaggle_v1032`, 1.0 for the others) puts the faster session on the time
  scale of the other three: its coefficients were multiplied by it before
  the mean, and its held-out runtimes were scaled the same way for the
  scores above. `allocation_note` says the factor is the median
  actual/predicted ratio of the other seeds' models on `kaggle_v1032`'s
  held-out rows. On a faster machine that ratio, read literally, is below 1
  (about 1/1.6), so the stored factor is its inverse; the script that
  computed it is not in the repository to confirm the exact definition.
  The four source runs (`kaggle_v1031` to `kaggle_v1034`) and the scaling
  and averaging step are not in the repository either, so the model cannot
  be rebuilt from the repository alone. The previous model had the same
  gap.
- **`coefficient_allocation_method`.** This label is set by hand for an
  averaged model; no script in the repository writes either value. The
  previous model (`e3790e5`) averaged seed models that had each been
  re-allocated with `work_calibration_refresh.py`, because the `accc6dc`
  runs could not split `dp_candidate_check+propagate_dp_update`
  (`mean_of_refreshed_seed_models`). That commit added the forward-pass
  affine microbenchmark, which the `5329d68` runs already include, so the
  seeds' own allocations were averaged without a refresh
  (`mean_of_seed_models`). This reading follows from the two commits and
  the two `allocation_note`s; it is not stated anywhere.
- **`hyperparameters.ridge_alpha`.** Each seed's calibration picks its own
  `ridge_alpha` and `contrast_weight` on an inner holdout
  (`choose_regularization` in `calibrate_work.py`, ridge grid 0, 1e-6,
  1e-4, 1e-2). A mean of four seed models has no single value, and the
  repository does not record which seeds chose what or why 0.0 (against
  1e-4 before) was written here. Nothing reads this field: it is metadata
  only and does not affect predictions.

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

A zero merged coefficient is allocated exactly to all-zero member weights, without inventing timing ratios; missing timing diagnostics remain recorded. Positive groups still require stable independent evidence. Controlled DP initialization varies actual table size; suffix DP timing varies candidate density at fixed scan volume, with instrumented shadow checks of counts. The constraint checker also has a zero-cell call measurement. `--micro-repeats` starts each independent timing batch and `--micro-max-repeats` (default 4000000) bounds doubling retries for insufficient or unstable evidence in positive merged groups. Accepted estimates retain their first complete independent batch; raw attempts are recorded. The regression is never refitted during allocation.

### Validate or refresh a fixed regression

Default controlled timing starts at 400000 repetitions and five rounds. `python3 python_scripts/benchmark_work_calibration.py --model calibration/work_calibration.model.json --model scratch/work_calibration.model.json` compares both models on identical fresh native timings and counter traces, using a subset of the original seeded holdout (seed and population read from the first model, or overridden by CLI). Increase `--puzzles-per-size` to 1500 for the entire holdout. This never fits coefficients. Per-model training overlap is reconstructed from each model’s saved seed (every seed in `averaged_calibration_seeds` for an averaged model), population, fraction and dataset checksums when available. Reports retain the matched all-puzzle scores, label unknown or overlapping training membership, and additionally provide per-model and common nontraining-subset scores when reconstructable. Legacy artifacts without split metadata are labeled unknown, not assumed independent. `python3 python_scripts/calibrate_work.py --micro-only PATH` refreshes allocation from a detailed report with saved samples, or from the compact model by regenerating training counters only (no native timing or regression). Regenerated CPU-limited prefixes may differ, so compact refresh cannot claim original allocated held-out accuracy. Allocation completeness and allocated validation are separate: `allocated_validation_status` records whether the current coefficients were evaluated on held-out native timings. Complete and explicitly provisional usable models remain selectable without opt-in; the loader warns if the current allocation has not been evaluated. The final native tuning comparison is the acceptance criterion for tuning effectiveness. The source is not overwritten.

Both validation and compact-model refresh use the saved calibration seed unless `--seed` is explicitly supplied; older models without seed metadata require that option. New compact exports preserve the original seed as decimal text.

The tracked deployment models live in `calibration/`, not `scratch/`. Full calibration and refresh write candidate artifacts and diagnostics to `scratch/` by default; promote a validated candidate explicitly to `calibration/work_calibration.model.json`. `--work-model` selects an alternative model without changing the bundled default.

## Tuning watchdog

Work-based SPSA and sweep compile an isolated tuning executable against a generated `work_calibration_coefficients.h` (exact binary64 literals, named counter designators, and model SHA-256 verified at startup). The ordinary instrumented calibration solver retains CPU-time limits. The tuning build uses `SOLVER_WORK_TIMEOUT` (set by `--work-timeout SECONDS`, default 10 predicted seconds), checks at the existing outer DFS checkpoints, and checks again at final reporting even if a solution was found. A budget hit receives PAR-4 based on the configured predicted budget. The separate emergency wall-clock `--work-watchdog` defaults to 60 seconds and must exceed the work budget; a watchdog/stream failure aborts instead of introducing a wall-clock-derived work loss. Predicted native runtime is not an upper bound on actual instrumented runtime. Measured nodes/time tuning and native performance comparison retain their existing PAR-4 timeout policy. The calibration workload deliberately need not include every tuning solve mode: diverse counter observations and independence are the calibration goals, with native end-to-end comparison assessing tuning effectiveness.

Manual header/build inspection: `make INSTRUMENT=1 WORK_TIMEOUT=1 WORK_MODEL=calibration/work_calibration.model.json` builds a separate `skyscraper_solver_work_tuning` binary. The actual Python tuners compile a private temporary executable with runtime parameter overrides, without changing source files or relying on a previously built model-specific executable. Use `--work-model-sha256` on a work-timeout binary to inspect the embedded model identity.

## Process CPU clock portability

Search time limits, sampled section timing, and the controlled microbenchmark share a process CPU clock: POSIX `CLOCK_PROCESS_CPUTIME_ID` or Windows `GetProcessTimes` (kernel plus user CPU time, converted from 100 ns units). Windows clock granularity may be coarser than the nominal units; controlled timing still rejects inadequate or unstable measurements. Native, instrumented, and micro-timing Windows executables use the `.exe` suffix, including temporary calibration and microbenchmark binaries.
