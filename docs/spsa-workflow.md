# SPSA runs and comparisons

SPSA (`spsa_tune.py`), the coordinate sweep (`sweep_tune.py`) and the
post-tuning comparison (`compare_performance.py`) all run puzzles through the
Python interface (`src/python/skyscraper_native/`, driven by
`src/python/skyscraper_native/runner.py`). There are no solver subprocesses, no
per-puzzle process start-ups, no CLI text parsing and no parameter environment
variables: parameters go to the library as a physical `{name: value}` mapping
in each `InterfaceRunner.run(parameters=...)` call.

## Setup

The commands in this document need the `src/python` packages importable: install them
with `pip install -e .` or set `PYTHONPATH=src/python`.

1. Build the interface libraries (all four variants, about a minute):

   ```bash
   python3 -m skyscraper_native.build
   ```

   `./setup_and_tune.sh [tuner arguments]` does the same build and then runs
   the tuner; `./setup_and_tune.sh --sweep ...` runs the sweep. The wrapper
   can be started from any directory; relative paths in its arguments are
   resolved from the caller's directory.

2. The puzzle databases `puzzle_bank/tuning_data/{le7,s8,s9}.sqlite` are
   committed (about 31 MB in total); nothing needs to be generated.
   `puzzle_bank/tuning_data_manifest.json` records their SHA-256 and the
   exact command that made each one. To reproduce them, see
   `src/python/skyscraper_tools/puzzle_data/README.md` ("Generating and checking the
   files", about 25 minutes for all three with 4 workers).

   `--data-dir` points the tuners at another directory, and
   `spsa_tune.py --database PATH` at one file. A missing database fails at
   start-up with the command to generate it.

Invalid options stop before anything runs (argparse, exit code 2). A missing
database or work model, or an unusable one (`FileNotFoundError` or
`ValueError`), ends `spsa_tune.py`, `sweep_tune.py` and
`compare_performance.py` with exit code 2 and a one-line `error:` message
instead of a traceback.

## Running

```bash
python3 -m skyscraper_tools.tuning.spsa_tune --size 8 --tune-mode math \
  --iterations 500 --seed 42 --log scratch/tune_s8.log
python3 -m skyscraper_tools.tuning.spsa_tune --size 7 --nodes-time --iterations 500 --seed 42
python3 -m skyscraper_tools.tuning.sweep_tune --mode math9 --seed 42
python3 -m skyscraper_tools.benchmarking.compare_performance --size 8 \
  --winners scratch/spsa_winners_s8_0.txt --log scratch/comparison_s8.log
```

`--size 7` tunes the le7 group (sizes 5, 6 and 7), `--size 8` and `--size 9`
the s8 and s9 groups. Pass `--seed` for a reproducible run; without it the
tuner draws a seed and records it. The seed fixes the training panels and the
perturbation sequence. With the default work objective it fixes the whole run,
since predicted work does not depend on timing or load. `--max-workers N`
(default 4) sets the runner's worker processes, capped at the number of CPUs
the process may run on (its affinity mask, `os.sched_getaffinity`, where the
OS has one; otherwise the CPU count).

## Training data

Each SPSA iteration draws `--batch-size` puzzles (default 4,096 for le7,
4,096 for s8, 8,192 for s9; see "Shift scale") from the database's `train` split with
`PuzzleDatabase.sample`. The data are the committed masked databases
`puzzle_bank/tuning_data/{le7,s8,s9}.sqlite` (format 3, 100 masks per Latin
square; s8 and s9 hold 10 million train puzzles each). For le7 the batch is
split over sizes 5, 6 and 7 in the 1:2:4 ratio of their loss weights
(`tuning_objective.SIZE_WEIGHTS`, largest remainder; the database holds them
1:5:20), and each size runs in its own `runner.run` call. A size whose split
holds fewer puzzles than its share (never the case on the committed
databases) contributes all of them and the rest is spread over the other
sizes by weight; a size outside 5 to 9, or a request above the split's
puzzles, is an error.
The sweep draws one fixed panel per group at the start of the pass
(`--s7-panel 16384`, `--s8-panel 8192`, `--s9-panel 16384`) and records the
references (square id, mask index) of every panel in its sidecar. The draw
uses NumPy generators seeded from the run's `random.Random(--seed)`, so the
same seed and database give the same puzzles. Symmetry augmentation is gone:
the database already holds many masks of each Latin square.

## Objective

The primary objective is `max_solutions=2`: find a solution and prove it
unique, or find a second one (the CLI's `-s 2`). The database masks are not
filtered for uniqueness: in the measured train sample 60%, 16%, 3.7%, 0.9% and
0.3% of the size 5–9 puzzles have a unique solution. The others end with
status LIMIT after the second solution, which is a normal, scored result.
On this unfiltered data the `-s 2` objective therefore mostly measures
*disproving* uniqueness, i.e. finding a second solution, since most puzzles of
size ≥ 7 have several solutions; disproving uniqueness is an intended task in
its own right. `--max-solutions 0` (full
enumeration) and `--max-solutions 1` stay available; `--enumeration-only` is
an alias for `--max-solutions 0`. The CLI-era mixing of single-solution and
enumeration panels (and their mode weights) is gone.

Two objectives share the loss code in `tuning_objective.py`:

| Objective | Flag | Library variant | Time measure |
|---|---|---|---|
| work (default) | — | `work_tunable` | predicted seconds: model intercept + counters · coefficients |
| nodes-time | `--nodes-time` | `native_tunable` | elapsed (monotonic) native seconds, `setup_ns + solve_ns` |

For each puzzle size the loss of a measure `x` is
`mean(log((x + shift) / (reference + shift)))` over the batch, for the time
measure and for search nodes. The work objective optimizes the time loss
alone. Nodes-time keeps SPSA's separate time and node gradients (each normalized
by its own running scale) and steps on their mean; the sweep blends
`w × time + (1 − w) × nodes` with `w` = 0.70 (le7), 0.64 (s8) and 0.66 (s9).
The le7 group loss weighs the losses of sizes 5, 6 and 7 by 1/7, 2/7 and
4/7 (`tuning_objective.SIZE_WEIGHTS`), the ratio in which its panels are
drawn, so it equals the mean per-puzzle loss of the panel. Final SPSA
winners use SWA over at most the last 10 iterations.

SPSA steps in **perturbation widths**: a parameter's width is
`--perturb × perturb_scale` in tuning coordinates `u`, the distance its probes
move it. The gradient is measured per width (the loss difference divided by
`2 × c × delta`), and the step is taken in the same unit, so a parameter's
step is `lr × normalized gradient` of its own widths and the step in `u` is
that times its width. `--lr` (default 0.5) is in widths per unit of
normalized gradient (see [SPSA update](#spsa-update)), and each iteration's step of a
parameter is at most `--step-cap` (default 0.05) widths, so SPSA never steps
further than its probes reached: a cliff in the loss shows up in a probe
before a step can cross it, and a step stays well inside the region the
probes measured. `--step-cap 0` disables the cap.

The default lr and step cap come from round 20 and the simulation under
[SPSA update](#spsa-update): real slopes move a parameter about three times
as far as noise does. A parameter without effect ends a 500-iteration run
within about one width of its start; one with a consistent slope moves
further. Earlier, wave 11 (size 9 strategy, 5 runs of 600 iterations per
setting, step cap 0.25) had favoured lr 2 over 3 to 8 by its results on
lvl3, but most of that movement was noise.

Before December 2026 the step was taken in range units `u`: `--lr` 0.01 per
unit of momentum, capped only by `--lr × --mom-clip` (0.015). The step was
therefore the same in `u` for every parameter while the gradient was per
width, so a parameter moved `1 / (c × perturb_scale)` widths per unit of
step: SEL_POWER_CELL_S9 (perturb_scale 0.0084) up to 60 widths per
iteration, PROBE_CLOCK_VALUE_SHARE (2.0) at most a quarter of one. Waves then
stepped onto settings past cliffs their probes had not seen; the old lr 0.01
is about 1.4 widths for a CP period (perturb_scale 0.24). Sidecars of
width-stepping runs record `optimizer: spsa_widths`.

Nodes-time measures `setup_ns + solve_ns`: the per-puzzle setup (clue
parsing, the initial propagation) depends on the tuned parameters too, and
leaving it out would hide setup costs that the defaults pay. Both are elapsed
(`CLOCK_MONOTONIC`) time of the native code, not CPU time, so they include
any time the worker is descheduled; the workers are pinned to one CPU each to
reduce that noise. Only the per-puzzle budget (`--cpu-timeout`, the
interface's `cpu_seconds`) counts thread CPU time, so the budget and the
measured time use different clocks. Sidecars name the measure
`elapsed_seconds_setup_plus_solve` (`cpu_seconds_setup_plus_solve` in runs
before this was corrected), and the shift and reference tables call it
`elapsed` (`cpu` is still read as an alias).

Shifts and references are keyed by (size, max_solutions) in `spsa_metrics.py`
and `tuning_objective.py`. For `max_solutions=2` they come from one
measurement of the defaults on train-split samples of the masked format 3
databases (10,000 puzzles each of sizes 5 and 6, 20,000 each of sizes 7
and 8, 15,000 of size 9, the script's default counts; sampling seed 1 +
size, four workers, `nice`, a 20 s CPU watchdog and a 10 s budget that no
solve reached; about 30 seconds in all on a four-core Intel Xeon @ 2.10GHz
virtual machine) by
`python -m skyscraper_tools.tuning.measure_objective_shifts --max-workers 4`.
Each puzzle ran once on `work_tunable` for predicted work and once on
`native_tunable` for elapsed native time (`setup_ns + solve_ns`) and nodes.
The shift is the 75th percentile (p75) of the size and the reference the
shifted geometric mean (SGM) at that shift, both rounded to two significant
figures, so each loss starts near zero. A shift at p75 rather than the
median flattens the log below the harder quarter of the puzzles, so they
weigh more in the loss than the many easy solves. Each size has its own
shift, so no size of le7 dominates the group loss through its scale. Predicted work and nodes
do not depend on the machine; elapsed times come from a shared machine and
are only indicative. Measure again whenever the work model is recalibrated.

### Shift scale

The training loss multiplies these shifts by a shift scale (`--shift-scale`;
`tuning_objective.SWEEP_SHIFT_SCALE` and `SPSA_SHIFT_SCALE`, both 30). The
reported SGMs, the references and the
comparisons keep the measured shifts. Once the shift is well above typical
solve times, `log(x + shift)` ≈ `log(shift) + x / shift`, so a larger scale
moves the loss from a geometric towards an arithmetic mean and lets rare
blowups count.

At scale 1 the sweep and SPSA traded those blowups for small typical gains.
Some CP timings tip about 2 in 15,000 size 9 puzzles, which take 39–51 nodes
under the defaults (the 66th and 83rd percentiles of work), into a search of
1.5–1.9 s and about 150,000 nodes. One such puzzle weighs less than a 0.05%
gain on the other 15,000. Scored on per-puzzle predicted work of the 15,000
puzzle size 9 train sample (`tail_check.py --split train --count 15000
--dump`, seed 2026), changed against the defaults of 1fe1397, the loss ranks
known seeds as follows (×10⁻⁴; the total is the change in total work):

| Seed | Blown-up puzzles | Scale 1 | Scale 10 | Scale 30 | Scale 100 | Total |
|---|---|---|---|---|---|---|
| Wave S2 s9 strategy seed 1170 | 2 (1.5 s, 1.9 s) | −26 | +2.5 | +3.4 | +2.5 | +27% |
| `CP_PERIOD_COEF_SCALE_P25` ×24 | 1 (1.5 s) | −28 | −0.5 | +1.3 | +1.2 | +13% |
| `CP_MIN_ENTROPY_P25` 250000 with the ×24 period | 0 (max 0.08 s) | −18 | −3.1 | −1.0 | −0.3 | −1.0% |
| Wave S2 s9 strategy seed 1168 | 0 | −12 | −1.3 | −0.4 | −0.1 | −0.5% |

Scale 30 is the smallest of these that rejects every seed with a blowup and
keeps the clean ones. A typical gain then moves the loss about 30 times less
than at scale 1. The sweep scores predicted work, which is deterministic, so
it still ranks small gains, but a 1% gain is now worth about one 0.3 s
outlier. A loss this close to the mean only sees outliers in its panel.
The size 9 panel is therefore 16,384 puzzles, which holds about two such
puzzles.

SPSA splits its batch over the perturbation directions, so each direction's
loss difference rests on batch / directions puzzles. Measured on six random
strategy-mode directions (perturbation 0.03, seed of e256a3a), with the
per-puzzle work of the 15,000-puzzle s8 and s9 train samples at θ ± cΔ:

- **Size 8** has no blowups. With 1,024 puzzles per direction the sign of the
  direction's loss difference matches the full sample in 70–100% of draws at
  scale 10 or 30 (81–100% with 4,096).
- **Size 9:** half of the probes (6 of 12) blow one or two of the 15,000
  puzzles up to 1.6 s, and at scale 30 those decide the full-sample sign. A
  batch without them reports the sign of the typical puzzles, the opposite,
  so in five of the six directions 256–1,024 puzzles per direction match the
  full sample in only 11–20% of draws, 4,096 in 26–49%. At scale 1 the
  typical puzzles decide, and 256 puzzles match in 88–95%.

The defaults (le7 4,096, s8 4,096, s9 8,192 with 8 directions; 1,024 size 9
puzzles per direction) are a compromise with cost: an iteration evaluates
16,384 size 9 puzzles, about 10 s on four Kaggle cores. Blowups therefore
enter the size 9 gradient as rare spikes; [SPSA update](#spsa-update)
describes how a step handles them.

### SPSA update

Each iteration averages the gradients of its probe pairs and divides them by
a running gradient scale; the step of a parameter is `lr` times its entry of
that normalized gradient, in widths, then:

1. **No momentum.** The step uses this iteration's gradient only. With
   momentum (decay 0.9, until December 2026) a spike kept pushing for about
   ten iterations after it was seen, and a run kept drifting in one direction
   after the evidence for it was gone.
2. **Blowups shrink the following steps.** The running gradient scale is an
   exponential average (decay 0.9) of the raw gradient norm, bias-corrected
   like Adam's, so it equals the first iteration's norm from the start. A
   blowup enters it in full: the scale jumps, and the steps of the next
   iterations shrink until it decays (about a tenth per iteration). The
   blowup's own step is bounded by the step cap. The gradient is not clipped
   relative to the scale (`--grad-clip`, 2.5× until December 2026): at the
   default lr a clipped spike still moved most parameters by the full step
   cap (2.5 / sqrt(D) × lr ≈ 0.7 widths at D = 46), so the clip changed
   little that the cap does not. Before December 2026 the scale also started at 1.0, far above
   the real norms of about 1e-3, so the steps of the first ~60 iterations
   were tiny.
3. **Per-parameter blowup damping.** A probe pair whose loss difference is
   above `--spike-ratio` (8) times the running median of |difference| (the
   last 256 pairs, once there are 32) is a blowup spike. Every perturbed
   parameter then gets +1 if the blown-up probe had it on its high side and
   −1 on its low side. Over `n` spikes a parameter unrelated to the blowups
   collects a random walk, `side² / n ≈ 1`; one whose high (or low) side
   causes them collects `side² / n = n`. Steps of a parameter towards its
   blowup side are divided by `z² / 9`, with `z² = side² / n`, once that
   exceeds 1 (`|z| > 3`); steps away from it, and every step of the other
   parameters, keep their size. In round 20 (December 2026) damping began at
   `z² = 1`, so parameters drifted away from sides that were pure chance:
   those with `z²` between 1 and 4 ended on the other side in 94% of cases.
   SPSA perturbs all parameters at once, so a single spike cannot be
   attributed: only the consistency of the side over many spikes can. The
   run's log and sidecar (`blowups`) list the parameters with `|z| ≥ 3`.
4. **Step cap and trust region.** A step is at most `--step-cap` (0.05)
   widths, and a run never moves a parameter more than `--trust-radius` (4)
   widths from its start. In December 2026 an aggregated round without the
   radius moved CP_PERIOD_COEF_SCALE_P1_64 15.5 widths (52×) and cost lvl3
   2.7%; with it, one round moves a parameter at most 4 widths and the next
   round re-measures from there. The radius is a safety net, not a target: at
   lr 2 and a step cap of 0.25, 57% of round 20's moves ended on it. A
   simulation with round 20's rate of spikes (46 parameters, 500 iterations)
   gives, for a parameter without effect against one with a real slope:

   | lr, step cap, damping from | Noise (sd, widths) | Real slope (mean, widths) |
   | --- | ---: | ---: |
   | 2, 0.25, z² > 1 (round 20) | 2.74 | 2.65 |
   | 2, 0.25, z² > 9 | 2.33 | 3.28 |
   | 0.5, 0.05, z² > 9 (default) | 0.75 | 2.23 |

| Size | Work p75 / SGM / max (s) | Elapsed p75 / SGM / max (s) | Nodes p75 / SGM / max |
|---|---:|---:|---:|
| 5 | 4.18e-05 / 3.55e-05 / 0.000308 | 2.78e-05 / 2.45e-05 / 0.00594 | 7 / 4.55 / 193 |
| 6 | 0.000195 / 0.000111 / 0.000811 | 0.00013 / 8.28e-05 / 0.00522 | 83 / 32.2 / 480 |
| 7 | 0.000526 / 0.000369 / 0.00236 | 0.000331 / 0.000234 / 0.00848 | 214 / 146 / 1,127 |
| 8 | 0.00114 / 0.000765 / 0.00906 | 0.000835 / 0.000575 / 0.0167 | 366 / 224 / 1,488 |
| 9 | 0.00288 / 0.00236 / 0.133 | 0.00223 / 0.00167 / 0.104 | 926 / 798 / 69,127 |

Measured with the defaults of abc9773, before the two-tier schedule (why they
are kept: `docs/recalibration-tuning.md`), and the work model before the
committed one, also a mean of five Kaggle calibrations; the committed model
(`docs/work-calibration.md`) predicts 6 to 10 % more work on sizes 7 to 9. Predicted work is in the Kaggle machines'
seconds (the model's intercept is 3.2 µs): its p75 and SGM are 1.3x to 1.6x
the local elapsed ones at every size (see
[Known limitations](#known-limitations)); only ratios matter for the loss.
Predicted work and nodes were identical in a repeat run. Local elapsed times
drift between runs on a shared machine: in a run just before, without
`nice`, the size 8 elapsed p75 was 0.00066 s rather than 0.00084 s, so the
elapsed column is only indicative.
`max_solutions` 0 and 1 keep the CLI-era group values (le7 0.002 s / 100 nodes
for 1 and 0.005 s / 1,000 for 0; s8 0.2 s / 10,000 and 2 s / 100,000; s9
1 s / 120,000) until they are measured on the databases.

## Budgets, timeouts and failures

SPSA and the sweep run every puzzle on the Python interface under per-row
budgets (`src/python/skyscraper_native/README.md`, "Search budgets and the work model");
no subprocess, CLI build or wall-clock timer is involved. The per-group
defaults are:

| Group | `--work-timeout` (predicted work s) | `--cpu-timeout` (thread CPU s) |
|---|---:|---:|
| le7 | 0.05 | 0.05 |
| s8 | 0.1 | 0.1 |
| s9 | 1.0 | 1.0 |

Either flag replaces the defaults of every group with one value.

- **Work objective (default):** the budget is the library's `work_seconds`
  check of the predicted work (intercept + counters · coefficients of the
  work model set with `set_work_model`), the `SOLVER_WORK_TIMEOUT` of the
  CLI's `make INSTRUMENT=1 WORK_TIMEOUT=1` build. It is checked at the main-node checkpoint
  and once more when the search ends, so a row that finished but used up its
  budget after the last checkpoint is also a TIMEOUT. Being predicted, it
  does not depend on the machine or its load.
- **Work watchdog:** the same rows also get a thread-CPU budget
  (`--work-watchdog`, default 10 s; the interface's `cpu_seconds`) that only
  stops runaway rows: predicted work is not an upper bound on the actual
  run time, and a row is not stopped by its work budget before the next
  checkpoint. It must exceed the work budget of every group the run
  evaluates (`--work-timeout`, or the largest default of those groups);
  otherwise the arguments are rejected. A row that timed out with less
  predicted work than its budget and no node-limit trip was stopped by the
  watchdog: that depends on the machine, so it is a measurement failure, not
  a score. The run stops with `WatchdogError`, naming `--work-watchdog` and
  the machine load as the things to change.
- **Nodes-time objective:** the budget is `--cpu-timeout`, thread CPU time
  of the worker (`cpu_seconds`, checked at the main-node checkpoint). The
  scored time is elapsed native time (`setup_ns + solve_ns`, see
  [Objective](#objective)), a different clock; on a pinned, otherwise idle
  worker the two are close.
- **Node budget:** `--main-node-limit N` (default off) adds a main-search
  node budget to either objective; a trip is a charged TIMEOUT.

Budgets are checked only at the existing main-node checkpoints, so a row can
overshoot its budget until the next one. The defaults are 21 (le7), 11 (s8)
and 7.5 (s9) times the slowest measured default solve in predicted work, and
about 6, 6 and 10 times the slowest in elapsed time (the CPU budget; one run,
so indicative), so no default solve of the measurement timed out; they bound
the cost of a bad candidate without biting on normal ones.

A TIMEOUT row from the work, CPU or node budget (not the watchdog) is charged `budget × --timeout-penalty` (default
4, PAR-4; at least 1) seconds and its nodes at the trip × the penalty, and is
counted, never dropped: the log reports timeouts per iteration, the sweep log
per pass, and the sidecar keeps per-iteration counts (SPSA) and
`timeouts_total` (both; the sweep also `evaluated_rows`).

Rows with any other status stop the run: INVALID, ERROR, CANCELLED and
UNPROCESSED raise `BadStatusError` with the offending (square id, mask index)
references. LIMIT (the `max_solutions` count was reached) is a complete result
and is scored as measured.

The post-tuning and standalone comparisons use their own budget,
`--comparison-timeout` / `--timeout` (default 10 s of thread CPU per puzzle),
charged `penalty × limit` (see [Post-tuning comparison](#post-tuning-comparison)).

## Sidecars

Each winner file has a JSON sidecar (schema version 2) written when the run
starts and marked complete with the final winner. It records the seed, the
config, defaults, initial and active parameters, the database identity (group,
format version, generator seed and commit, creation time, path, bytes,
SHA-256), the objective (`objective_mode`, `max_solutions`, shifts,
references and size weights per size), the evaluation (variant, budgets,
watchdog, node limit, penalty, workers, library `build_info`, work model
SHA-256 and source), per-iteration row/timeout/LIMIT counts and
`timeouts_total`, source hashes, the Python, NumPy and SQLite versions, the
`parameter_metadata` of every parameter (bounds, default, `scale` and
`perturb_scale`), and the comparison status and summary paths.
`analyze_spsa_runs.py` and `aggregate_runs.py` read these and the older
CLI-era sidecars alike.

Only the active parameters of a run are sent to the library, during training
and in the comparison; every other parameter keeps the library's compiled
default. Constraint projections move only active coordinates, and the SWA
average covers only them, so inactive and frozen coordinates stay exactly at
their start. Before it opens the database, the run checks once that the
active coordinates can satisfy every constraint with the others fixed; a
freeze that makes that impossible fails there, with the fixed sides named. Winner text files (including intermediate checkpoints) contain
only the parameters tuned for the selected mode and size; frozen parameters
are excluded. Active parameters whose final value equals their start are still
included. The final console/log table shows each tuned parameter's projected
starting value, final SWA value and absolute change in physical units
(rounded for integer settings). The sensitivity table also reports that
absolute change and includes only tuned parameters.

## Directions and sensitivity

The tuner defaults to eight perturbation pairs per iteration; `--directions N`
controls this, and `--directions 1` retains the original single-pair sampling
and optimizer behavior. Each direction uses a portion of the configured batch,
with the same instances evaluated at its plus/minus perturbations. For a
power-of-two number of active parameters, Hadamard directions are exactly
orthogonal when the requested count does not exceed that number. Otherwise
independent randomized sign vectors are used. The requested direction count
must not exceed the batch size; larger values are rejected with the
arguments. Each iteration evaluates only the paired
perturbations. The progress log reports gradient norms from those probes.

For two or more directions, sensitivity reports the average across iterations
of the absolute *combined* raw gradient (after directional averaging, before
normalization). One direction reports N/A for sensitivity, while still
showing absolute parameter changes; a single SPSA pair cannot distinguish
per-parameter absolute sensitivity.

## Post-tuning comparison

Unless `--no-compare` is given, SPSA and the sweep compare the tuned
parameters with the library defaults on one `native_tunable` runner
(`timing=True`, workers pinned to reduce noise, time = `setup_ns + solve_ns`,
elapsed native time) on a `val`-split subset of `--comparison-count`
puzzles (default 10,000, spread 1:2:4 over the sizes of le7) drawn with
`--comparison-seed` (default 271828, `tuning_objective.VALIDATION_SUBSET_SEED`),
so every run of a group compares on the same subset. A training `--seed`
equal to the comparison seed is rejected, and drawn seeds never take it.
`--compare-train` adds the first 10% of the training puzzles the run drew
(capped at `--comparison-count`), per size; the train split is too large for
that to say much, so it is off by default.

The comparison runs balanced rounds, baseline/optimized and then
optimized/baseline (`--comparison-repeats`, a positive even number, default
2), each arm preceded by an unmeasured warmup of
`--comparison-warmup × workers` puzzles (default 1). Each puzzle has a
thread-CPU (`cpu_seconds`) limit of `--comparison-timeout` (default 10 s);
timeouts are
charged `--comparison-timeout-penalty × limit` (default 4, PAR-4) and do not
invalidate the comparison. `--comparison-win-tolerance` defaults to 0.10.
`--report-work-prediction` adds a predicted-work comparison on a
`work_tunable` runner. The final winner is saved before the comparison, so a
comparison failure does not discard completed tuning.

For a standalone comparison give a database (or a size, which selects
`<data-dir>/<group>.sqlite`), a split and optionally a size and a winners
file:

```bash
python3 -m skyscraper_tools.benchmarking.compare_performance --database puzzle_bank/tuning_data/s8.sqlite \
  --split val --winners scratch/spsa_winners_s8_0.txt \
  --max-workers 4 --repeats 4 --warmup 1 --timeout 10 --log scratch/comparison.log
```

Flags: `--database`, `--data-dir`, `-s/--size {5..9}`, `--split
{train,val,benchmark}` (default `val`), `--count` (10000), `--seed` (271828, the
shared validation subset seed),
`-w/--winners` (`#define NAME VALUE` or `NAME = VALUE` lines, `#`
comments and the tuners' title lines; any other line or a parameter set
twice is an error, and `apply_winners`, `aggregate_runs` and
`analyze_spsa_runs` read the files the same way; without
it the defaults are compared with themselves, an A/A control),
`--max-solutions` (2), `-l/--log`,
`--max-workers` (4), `--repeats` (2), `--warmup` (1), `--timeout` (10),
`--timeout-penalty` (4), `--win-tolerance` (0.10), `--records`,
`--report-work-prediction`, `--work-model` and `--no-pin-cpus`.

Each comparison writes per-instance JSONL and a JSON summary alongside its log
(or to `scratch/` if no log is supplied). `--records` selects the standalone
JSONL path. Records include the dataset label, row index, square id and mask
index, round, evaluation order, arm, time, nodes, main nodes, status, raw
interface status, solution count and worker. The summaries also record the
database identity, split, subset seed and refs hash, `max_solutions` and the
library `build_info`. Summary tables show median per-round metrics, median
paired percentage changes and their ranges. Timing summaries include every
instance, assigning each timeout `penalty × limit` seconds. Raw time and status
are preserved alongside `scored_seconds`, timeout and penalty in JSONL. The
timing shift (the elapsed shift of the size and `max_solutions`) is applied after
charging timeouts. Errors (INVALID, ERROR, CANCELLED), misaligned records and
differing solution counts invalidate the comparison and cause a nonzero exit.
A successful-versus-timeout pair cannot be checked for matching solution
counts.

Node summaries use only pairs completed by both solvers within each round; their
sample counts are printed. A timeout has no trustworthy final node count, so no
node penalty is invented. If no pairs finish, node metrics are `n/a` while the
penalized timing summary remains valid. Both-timeout instances stay in the timing
summary at the same penalty for both solvers and receive no win.

The outcome table shows solved instances, timeouts, errors, decisive wins and
near-best wins. A successful solve beats a timeout. With both solved, runtimes
within 10% of the faster time are ties; otherwise the faster solver wins.
Near-best wins count every solver within 10% of the fastest successful solve,
so both solvers can receive one on a tied instance. `--win-tolerance` changes the
relative tolerance. Every round persists its per-instance outcome in the JSON
summary. Counts are per-round medians with min/max ranges, never pooled as
additional independent puzzles.

This follows SCIP's separation of solved/timeout/error counts and its
[within-10%-of-fastest wins convention](https://www.scipopt.org/scip/doc/html/TEST.php).
Unlike SCIP's optimization-specific handling of unfinished primal bounds, our
both-timeout pairs are unranked because the puzzle protocol supplies no comparable
progress bound. Gurobi publishes
[penalized geometric runtime means (PAR-10)](https://www.gurobi.com/misc/lp/all/unmatched-performance);
our PAR-4 multiplier is an explicit policy choice, not a universal benchmark
standard. Balanced repeated comparisons retain timing variability, consistent
with [Gurobi's comparison guidance](https://support.gurobi.com/hc/en-us/articles/26992650628369-How-can-I-make-accurate-comparisons).

## What changed from the CLI flow

- Execution: one persistent `InterfaceRunner` per run replaces per-puzzle
  solver subprocesses, the stdin protocol and the environment-override build.
  `--no-stdin`, `--no-use-stdin`, `--baseline` and `--tunable` are gone, as
  is the instrumented tuning solver build (`build_tuning_solver`).
- Data: SQLite databases with train/val/benchmark splits replace the
  `puzzle_bank/spsa_datasets/*.txt` banks and symmetry augmentation.
- Objective: `max_solutions=2` replaces the -s 1 / -s 0 mixture and its mode
  weights; shifts (75th percentiles) and references are measured for it; le7
  sizes are weighted 1:2:4.
- Budgets: per-group work and thread-CPU budgets (milliseconds to a second) replace
  the 10-second training limit and the 100,000-node failure fallback.
  INVALID/ERROR rows stop the run instead of being charged.
- Sweep panel flags: `--s7-panel`, `--s8-panel`, `--s9-panel` replace
  `--s7-single`, `--s7-enumeration`, `--s8-single`, `--s8-enumeration` and
  `--s9-single`.
- Comparison: a val subset of the database (seed 0) replaces the full
  validation text files; the standalone CLI takes a database, split and size.

## Known limitations

- **Work model.** The committed `calibration/work_calibration.model.json`
  is the mean of five interface calibrations (relative-error fit on sizes
  5 to 9, the format 3 databases) on Kaggle Intel Xeon @ 2.20GHz machines
  (`docs/work-calibration.md`), fitted on the solver with value probing. Its predicted work is in those
  machines' seconds, 1.3x to 1.6x the local elapsed p75 and SGM at every
  size (table above), so a work budget is somewhat stricter than the same
  elapsed budget on this machine. The objective uses log ratios against
  references measured with the same model, so only ratios matter. Its
  per-size held-out scores and fit metadata are one seed's, and the
  per-seed runs are not in the repository, so the model cannot be rebuilt
  from it alone.
- **Measured constants.** The `-s 2` shifts and references (table above)
  were measured once on a shared machine; elapsed times are
  indicative. Re-measure them after every recalibration.
- **Clocks.** Nodes-time scores and comparisons use elapsed monotonic time;
  only the `cpu_seconds` budget and the work watchdog use thread CPU time.
  The thread-CPU paths of Windows and macOS are not exercised in CI.
- **Objective.** On the unfiltered data most puzzles of size 7 and larger
  have several solutions, so `-s 2` mostly measures disproving uniqueness
  (intended), and rarely full uniqueness proofs.
- **Data.** The rule of distinct full clue sets makes small squares
  (sizes 5 and 6) non-uniform, favouring rare clue sets, and forbidding duplicate puzzles shifts
  the realised mask means a little above pool / 20; both are documented with
  numbers in `src/python/skyscraper_tools/puzzle_data/README.md`.

## Fetching and analysing runs

Fetch winners with the existing `fetch_kaggle_runs.py` commands. Adjacent JSON
metadata is downloaded automatically, and multiple winners in a version receive
distinct names even with an index-only destination template. Transient network,
rate-limit and server errors are retried with bounded backoff; downloads replace
the destination only after success.

```bash
python3 -m skyscraper_tools.tuning.analyze_spsa_runs --size 8 'scratch/run_s8_*.txt' \
  --json scratch/analysis.json
python3 -m pytest tests/python
```

Analysis uses recorded initial values and groups by size, mode, defaults,
datasets, sources, the objective (objective, max_solutions, budgets, penalty)
and optimizer settings; seeds may differ within a cohort. Keys missing from
CLI-era sidecars read as empty, so those runs still group together.
Legacy downloads can use a sibling historical `param_metadata.py` snapshot
(parsed without executing it), plus the fetch manifest for mode. Otherwise the
analyzer explicitly labels its current-defaults fallback as unverified.

Every parameter reports its own sample count and up/down/tied counts. The signal
to spread thresholds are exactly 2 for strong and 1 for moderate, with no extra
percentage-shift threshold. A single sample is insufficient. This ratio measures
parameter displacement, not statistical significance or measured performance.

Directional evidence uses an exact two-sided binomial sign test against a 50/50
up/down null, excluding numerical ties from its sample size. The direction is
not assumed in advance. The analyzer reports raw `P SIGN`, Holm-adjusted
`P HOLM`, and a supported direction at family-wise alpha 0.05 (`--alpha` changes
this). The correction family includes **all parameter/cohort tests displayed by
that invocation**, not just promising parameters. Different direction counts are
also part of cohort identity. A fixed agreement percentage is not a selection rule.

The exploratory `TUNE DIR` column flags candidates at raw `P SIGN` ≤ 0.05.
Six unanimous non-tied runs pass this screen in either direction (p = 0.03125).
Five unanimous runs fall short (p = 0.0625). Use this column to shortlist
parameter changes for validation. Screening many parameters can produce false
positives, so `HOLM DIR` separately reports family-wise evidence.

Holm accommodates dependence between parameter tests, but sign-test calibration
still assumes independent runs with fair signs under the null. This tests update
direction repeatability conditional on the data/optimizer, not runtime benefit;
projection or optimizer bias can also cause directional drift. Keep effect sizes,
provenance and optimizer-family comparisons alongside the p-values. The existing
signal-to-spread labels remain descriptive heuristics, not significance decisions.

Method references: [exact binomial test](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/binom.test.html)
and [Holm adjustment](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html).
## Single-parameter sweeps

Use `--sweep` as the **first** wrapper argument to select the coordinate-sweep
script instead of SPSA:

```bash
./setup_and_tune.sh --sweep --mode math7 --seed 42 --no-compare
./setup_and_tune.sh --sweep --mode math8 --seed 42 --no-compare
./setup_and_tune.sh --sweep --mode math9 --seed 42 --no-compare
./setup_and_tune.sh --sweep --mode strategy --seed 42
./setup_and_tune.sh --sweep --mode effective-depth --seed 42
./setup_and_tune.sh --sweep --mode prune-line --seed 42
./setup_and_tune.sh --sweep --mode period-base --seed 42
./setup_and_tune.sh --sweep --mode prune-method --sweep-grid=-8,-6,-4,-2,0,2,4,6,8
```

`math7`, `math8` and `math9` each tune only the size-specific math parameters: 16 per size (12 math
parameters plus four cache-period controls), plus the size dependence of the entropy weight and thresholds
(`math7`: the linear and quadratic terms of `WEIGHT_TOTAL_SCALE_*_LE7` and the threshold multiplier
`MIN_ENTROPY_SCALE_*_LE7`, 5 parameters; `math8`: `MIN_ENTROPY_SCALE_S8`; see
`src/c/parameters/params_size_poly.c`), less the frozen ones (see
[Parameter scales and frozen parameters](#parameter-scales-and-frozen-parameters)),
so 20 for `math7`, 15 for `math8` and 12 for `math9`.
`math7` uses the mixed sizes-5–7 le7 dataset and tunes only `_LE7` parameters.
The le7 dataset is loaded only for `math7`; shared strategy sweeps
(including all the subsections below) evaluate sizes 8 and 9 exclusively.
`strategy` still tunes all shared parameters: 64, of which 29 are frozen, so 35
are swept. For shorter tuning sessions, select a disjoint strategy subsection
with `--mode` (counts are of swept parameters, frozen ones excluded):

| Sweep mode | Parameters | Scope |
| --- | ---: | --- |
| `prune-method` | 7 | Entropy thresholds of visibility propagation and value probing |
| `prune-line` | 2 | Visibility-propagation line thresholds and their paired bounds |
| `check-main` | 8 | Main-search check: grid threshold and line bounds |
| `main-continue` | 3 | Main-search check continuation thresholds |
| `period-base` | 6 | Visibility propagation's depth-dependent period coefficients: the global and the line tier |
| `effective-depth` | 5 | Effective-depth coefficients (existing subsection) |
| `probe-schedule` | 4 | The probes' value schedule: its clock share and its own depth-dependent period coefficients |

The seven subsections are the `strategy:<subgroup>` groups of
[`config/parameters.toml`](../config/parameters.toml) (read through
`param_metadata.py`), alongside the existing `effective-depth` group, and
cover every strategy parameter exactly once. A subsection
sweep holds all other parameters at their current defaults: only the swept
parameters are sent to the library, as in SPSA, so the others keep its
compiled values (the `PARAM_METADATA` defaults equal them unless the
registry records a separate `tuning_default`, see [parameters.md](parameters.md)). It does not automatically inherit winners from another sweep. Apply desired winners before
starting a later session. Each mode writes its own uniquely named winner files.
Repeating `--mode` sweeps the union of several groups that tune the same sizes.

The SPSA `--tune-mode strategy` also includes effective depth;
`--tune-mode effective-depth` selects it alone, and `--tune-mode math` selects
only size-specific math parameters.

Each invocation performs one pass in a seeded random parameter order, accepting
the best value before moving to the next parameter. The candidate grid is the
current value plus `0, ±0.5, ±1, ±2, ±4` normal SPSA perturbation widths, where a
width is `--perturb × perturb_scale` in tuning coordinates (for a linear
parameter `--perturb × perturb_scale × (max − min)`; for a log parameter a
factor of `(max / min) ^ (--perturb × perturb_scale)`) and `--perturb` defaults to
0.03. Override the default grid with `--sweep-grid=...` and a comma-separated
list of offsets. Zero is included automatically. Candidate order is randomized.
Bounds, integer rounding and pair constraints
can merge candidates; the script evaluates each distinct value once. Pair
constraints limit the selected coordinate's interval without moving another
parameter. Ties retain the current value.

The fixed training panels hold `--s7-panel` (16,384) le7, `--s8-panel` (8,192)
size-8 and `--s9-panel` (16,384) size-9 puzzles from the databases' `train`
splits, drawn once per pass from the seed; the le7 panel is split 1:2:4 over
sizes 5, 6 and 7. A math sweep loads only its own group. The sidecar records
each panel's references (square id, mask index) and their hash.

The evaluator is the SPSA one: the same objective (`work` by default,
`--nodes-time`), `--max-solutions`, budgets, watchdog, node limit and timeout
penalty. A group's score is its time loss for the work objective, or
`w × time loss + (1 − w) × node loss` with `w` = 0.70 (le7), 0.64 (s8) and
0.66 (s9) for nodes-time. Shared-parameter sweeps give the evaluated groups
equal weight. Cached current scores supply the no-move candidate; only
affected groups are re-evaluated. Timeouts and scored rows are counted in the
sidecar (`timeouts_total`, `evaluated_rows`).

Unique sparse winners, progress logs and JSON provenance/checkpoints are written
under `scratch/sweep_winners_<mode>_<index>.*` by default. `--log` selects a progress
log path. The JSON includes the seed, parameter order, fixed panels, candidate
scores, selected values, database identities, the evaluation (variant, budgets,
penalty, build info, work model hash), timeout counts, source hashes, and
completion/comparison status.
Winners can be applied with `src/python/skyscraper_tools/tuning/apply_winners.py`, which
updates `config/parameters.toml` and regenerates the C and Python parameter
code; sweeps do not change defaults automatically.

Several complete runs of one mode from the same start (for example, different
seeds) can be combined with `src/python/skyscraper_tools/tuning/aggregate_runs.py`, which shrinks
their mean displacement towards the start with positive-part James-Stein and
writes one winner file plus a JSON report. Displacements are measured in tuning
coordinates `u` (below) in each optimizer's own step unit: perturbation widths
`(u(value) − u(start)) / perturb_scale` for sweeps (sidecar
`optimizer: coordinate_sweep`) and for SPSA runs that step in widths
(`optimizer: spsa_widths`), and range units `u(value) − u(start)` for older
SPSA runs (sidecar without `optimizer`). James-Stein shrinks the whole
displacement vector by one factor, so its unit decides how much each
parameter counts: in widths, every coordinate's noise is about the same. For a linear parameter these are
`(value − start) / ((max − min) × perturb_scale)` and
`(value − start) / (max − min)`. Each run is read with the `scale` and
`perturb_scale` its sidecar records; sidecars from before scales were recorded
were linear, and sidecars without a `perturb_scale` used 0.285 for
`CP_PERIOD_COEF_SCALE_*` (0.5 since issue #110) and the current value for the
others. A mode that mixes these optimizers, or runs with different scales
or perturb scales, is rejected. Frozen
parameters are dropped from the runs and listed in the report.

Without `--no-compare`, the sweep runs the post-tuning comparison of each
swept group (see [Post-tuning comparison](#post-tuning-comparison)): the
seeded val subset and, with `--compare-train`, the first 10% of its training
panel. Shared sweeps use
separate `_s8` and `_s9` comparison filenames. Comparison repeats, warmup,
timeout, penalty, count and seed flags match SPSA. The final winner is saved
before the comparison, so a comparison failure does not discard completed
tuning.


## Parameter scales and frozen parameters

The parameter registry, [`config/parameters.toml`](../config/parameters.toml)
(read through `param_metadata.py`; see [parameters.md](parameters.md)), keeps
every bound and default in physical units. The
optimizers work in **tuning coordinates** `u ∈ [0, 1]`, given by `to_unit(name,
value)` and `from_unit(name, u)` with the scale in `PARAM_SCALES` (the
registry's `scale`; unlisted parameters are linear):

| Scale | `u` |
|---|---|
| linear | `(value − min) / (max − min)` |
| log | `log(value / min) / log(max / min)` |

SPSA's theta, its perturbations, steps and clipping, the sweep grid, the work
calibration perturbations and `aggregate_runs.py` all use `u`, so a step of a
log parameter is a constant factor rather than a constant amount. SPSA's
steps and the aggregation measure moves in each parameter's perturbation
width within `u` (above).
`perturb_scale` stays a fraction of the range in `u`. `from_unit` rounds
integer parameters. Winner files, sidecar values, `apply_winners.py` and the
Python interface still use physical values; each sidecar records every
parameter's `scale` in `parameter_metadata`.

The five `CP_PERIOD_COEF_SCALE_*` parameters are log-scaled (issue #110): their
values (74 to 1,267) sit at the bottom of `[2.5, 12500]`, where a linear step
sized for the range overshoots the small ones. The log range is
`log(5000) ≈ 8.52`, and `perturb_scale` 0.5 makes one sweep width (`--perturb
0.03`) a factor of about 1.14: the default grid spans factors 1.07 (±0.5) to
1.67 (±4), and SPSA's ±c probes are ±14 %. The bounds are unchanged.

`FROZEN_PARAMS` (`frozen = true` in the registry) first listed parameters that sit at a natural bound, within about
one sweep step of a hard limit, so their perturbations were clipped and wasted:

| Parameter | Default | Bound |
|---|---:|---|
| `SEL_WEIGHT_CELL_CONSTR_RATIO_LE7` | 0.0038 | 0 |
| `SEL_WEIGHT_CELL_CONSTR_RATIO_S8` | 0.0054 | 0 |
| `SEL_WEIGHT_CELL_CONSTR_RATIO_S9` | 0 | 0 |
| `CP_LINE_MAX_ENTROPY_P25` | 0.998 | 1.0 (gate effectively off) |
| `CP_LINE_MAX_ENTROPY_P1_64` | 1.0 | 1.0 (gate off; frozen later, see `docs/recalibration-tuning.md`) |
| `CHECK_LINE_MAX_ENTROPY_P25` | 0.989 | 1.0 (gate effectively off) |
| `SEL_CACHE_SORT_PERIOD_S8` | 0.29 | 0 |

The three `SEL_CACHE_*_PERIOD_S9` are frozen for another reason: they only
work well when equal, and then `SEL_PERIOD_SCALE_S9` tunes them together (see
`docs/recalibration-tuning.md`).

In December 2026 the sweeps' loss curves (`scripts/kaggle/perturb_scales.py`)
added every parameter whose curve never rose by 0.002 over its whole sweep
range, where it belongs to a family that is live elsewhere: a depth knot of a
live schedule (for example `CP_PERIOD_COEF_SCALE_P00`), a size variant (for
example `SEL_POWER_CELL_S9`), a warp knot, or a term of the effective-depth
polynomial (`EFFECTIVE_DEPTH_CDD`). They stay for the structure. Families
inert as a whole were removed instead. The same pass set each `perturb` so
that SPSA's probe moves a parameter about half the distance at which its loss
rises by 0.01.

They keep their current defaults (the compiled values do not change) and are
left out of every `--tune-mode` and sweep mode, of SPSA and sweep winner files
and of the work-calibration perturbations. `get_active_param_names(...,
include_frozen=True)` still gives the earlier membership, which
`analyze_spsa_runs.py` uses for historical runs without metadata. Tuning a
frozen parameter explicitly (`coordinate_sweep`, `candidate_values`, or an SPSA
active set that contains one) raises an error, and `apply_winners.py` skips
frozen parameters in older winner files with a warning. Frozen is tuning
policy only: the native interface still accepts any value within the bounds.
To tune one again, remove its `frozen = true` from `config/parameters.toml`
and run `make generate`.

## Independent selection-cache periods

Each size group (`LE7`, `S8`, `S9`) has an overall `SEL_PERIOD_SCALE_*` and
three operation-specific factors:

- `SEL_CACHE_COMPACT_PERIOD_*`: remove filled/invalid cached transitions.
- `SEL_CACHE_RESCORE_PERIOD_*`: refresh the branch-selection scores,
  including their line-entropy term (`SEL_LINE_ENTROPY_WEIGHT_*`).
- `SEL_CACHE_SORT_PERIOD_*`: reorder cached transitions by their stored scores.

These factors were seeded at 1; the tuned defaults differ per size (see
`config/parameters.toml`). They, and `SEL_PERIOD_SCALE_*`, have bounds 0–128
(raised from 0–16, which the December 2026 sweeps reached), and belong to the
corresponding math tuning group, including math7. A larger factor allows more reuse. The
existing shared `SEL_PERIOD_COEF_SQRT` and `SEL_PERIOD_COEF_INV` determine the
progress-dependent base period. Each operation uses that period multiplied by
its size's overall scale and its own factor (integer entropy units). Each has
its own last-refresh entropy stamp. Zero is eager maintenance on each eligible
cache access. Initial cache construction still populates all scores/orders.

There is no tie-break: the sort is stable, so transitions with equal scores
keep their current order. The entropy left in a transition's row and column
enters the score itself, as an additive term weighted by
`SEL_LINE_ENTROPY_WEIGHT_*` (default 0, so off), which every rescore
recomputes. Value probes record nothing for branching: they only
prune. Sorting retains an independent schedule even after score updates.
At a scheduled sort, unchanged scores and the same selection criterion reuse
the current order. The refresh stamp still advances, preserving the schedule.

Within a branch domains shrink, so initial candidate collection is sufficient:
subsequent compaction removes candidates without scanning for new ones or
reconciling old metadata. Cache mutations use branch-local copy-on-write,
preserving parent cache state across children and probes.
Cache state is bundled separately from candidate storage: cloning assigns the
state struct and copies only the retained candidate/metadata prefix. Cloning
does not compact that prefix; inactive array capacity is left untouched.
A reused order still checks each candidate's current validity before selecting it.
