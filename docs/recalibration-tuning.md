# Recalibration and retuning after the restructure: change preview

Status: **Phase A implemented** (S1–S3 and T1–T3 in this PR); the Kaggle
waves (Phase B) have not started. Base: `main` at `fee5095` (#122).
This document describes the changes and the Kaggle campaign. All design
questions are decided (last section). Parameter names follow the registry's
size-suffix convention (`_LIN_LE7`, not `_LE7_LIN`), which the sweep's size
mapping relies on.

## Summary

| # | Area | Change | Neutral at defaults? |
|---|---|---|---|
| S1 | Solver | Count givens as progress in the effective-depth coordinate | No (deliberate) |
| S2 | Solver | le7 size polynomials for the total entropy weight and the threshold multiplier; an s8 threshold multiplier | Yes |
| S3 | Solver | Priority levels −1…2 from a cascade of scaled due tests, with separate total/line marks | Yes, exactly |
| T1 | Tuning | Default comparison: a fixed 10k subset of `val` only, with a fixed seed distinct from training | n/a |
| T2 | Tuning | SPSA batches 1024/512/256, sweep panels 2^14/2^13/2^12, 8 directions | n/a |
| T3 | Tuning | SGM shifts at the 75th percentile; le7 sizes weighted 1:2:4 | n/a |

The tuners already read the masked databases `puzzle_bank/tuning_data/{le7,s8,s9}.sqlite`
(format 3, 100 masks per square: about 10M train, 1M val and 2M benchmark
puzzles per group). Only the legacy generator under `skyscraper_tools/generation`
still writes `puzzle_bank/spsa_datasets/*.txt`; no tuner or comparison reads
them. T1 makes this explicit and adds a test for it.

---

## S1. Effective depth: givens count as progress

**Now** (`src/c/parameters/params_effective_depth.c`):

```
s = (N - num_unset - given_count) / N        # solver-assigned cells only
bucket = depth * DEPTH_STRIDE + (N - num_unset - given_count)
```

This was a stopgap: the tuning sets had no givens, so subtracting them kept the
schedule on its trained coordinate. The masked databases now show givens in
every split, so the coordinate can count every set cell.

**New:**

```
s = (N - num_unset) / N                      # every set cell, givens included
bucket = depth * DEPTH_STRIDE + (N - num_unset)
```

- The table shape stays the same: columns `0..N`, built for every (depth, set-cell)
  pair. Only the meaning of the column changes. Lookup stays constant-time.
- `run.given_count` has no other reader, so it is removed, along with its
  setter in `puzzle_solver.c` and `puzzle_reset.c`.
- Puzzles without givens behave exactly as before. A puzzle with givens now
  starts further along the schedule, at `s = givens / N` at the root.
- Update `docs/effective-depth.md`, `tests/c/effective_depth_checks.c` and
  `tests/python/test_effective_depth.py`.

## S2. Size dependence of entropy weight and thresholds

### Why the per-size multiplier was removed in #96

Before #96, the two grid gates (`*_CONSTR_PROP_GRID`, `*_LA_PROP_GRID`) were
stored in millionths of the empty-grid entropy and converted per size:

```
effective = cutoff_ppm / 1e6 × GLOBAL_ENTROPY_MULTIPLIER_<size> × max_entropy(size)
```

The main pruning gate (which became the D1 threshold) was already in raw entropy units, so the
multiplier never touched it. In #96, every method got its own threshold
schedule. To make the units consistent, all thresholds were switched to raw
entropy units (converted with the size-9 scale, ×0.675). After that switch, the
multiplier had nothing left to convert, and it was removed with the rest of the
ppm path. There was no ablation or measurement behind the removal. The tuned values
were 1.04 (le7), 1.07 (s8) and 1.05 (s9), close to 1. The commit message
says only that the multiplier "only rescaled the relative grid thresholds".

**Why it is useful again.** The thresholds are now absolute and shared by all
sizes. The only per-size lever is `WEIGHT_TOTAL_SCALE_*`. It works as an inverse
multiplier on every gate, but it also rescales everything else measured in
entropy units: the line-potential clock of the scheduler, the selection-cache
refresh periods and the lookahead entropy drop. It also changes the integer
truncation of the cell and constraint weights. A dedicated multiplier moves the
gates alone. A manual sweep (2026-12) showed size 7 about 40% faster with the main
grid gate at half its value, while size 9 got slower. The gates want to depend on size.

### Parameters

The le7 quantities get a quadratic in size, centred at 7 so that the existing
parameter keeps its meaning and the new coefficients default to 0:

```
v(n) = c0 + c1·(n − 7) + c2·(n − 7)²          n ≤ 7
```

**Total entropy weight** (le7 only): `get_weight_total_scale` returns
`clamp(v(n), 1500, 20000)` for `n ≤ 7`.

| Parameter | Role | Default | Range | Group |
|---|---|---|---|---|
| `WEIGHT_TOTAL_SCALE_LE7` (existing) | c0, the value at n = 7 | unchanged | 1500 – 20000 | math:7 |
| `WEIGHT_TOTAL_SCALE_LIN_LE7` (new) | c1 | 0 | −4000 – 4000 | math:7 |
| `WEIGHT_TOTAL_SCALE_QUAD_LE7` (new) | c2 | 0 | −2000 – 2000 | math:7 |

**Threshold multiplier** (decided: le7 polynomial + s8; s9 is the reference
at 1, because the shared thresholds were converted on the size-9 scale.
A third multiplier for s9 would be redundant with the thresholds themselves).

| Parameter | Role | Default | Range | Group |
|---|---|---|---|---|
| `MIN_ENTROPY_SCALE_LE7` (new) | c0 | 1.0 | 0.1 – 4.0, log | math:7 |
| `MIN_ENTROPY_SCALE_LIN_LE7` (new) | c1 | 0 | −1.0 – 1.0 | math:7 |
| `MIN_ENTROPY_SCALE_QUAD_LE7` (new) | c2 | 0 | −0.5 – 0.5 | math:7 |
| `MIN_ENTROPY_SCALE_S8` (new) | multiplier | 1.0 | 0.1 – 4.0, log | math:8 |

- `m(n) = max(0.05, v(n))` for le7, `MIN_ENTROPY_SCALE_S8` for 8, 1 for 9.
- The multiplier applies to the seven integer schedules in entropy units:
  `PRUNE_MIN_ENTROPY_{CONSTR,D1,D3}`, `{LA,MAIN}_PROP_GRID`, `{LA,MAIN}_PROP_CONT`.
  It does not apply to the relative line windows or the continuation slopes,
  which have no unit.
- It is applied once, when `init_depth_schedules_at` fills the tables for the
  puzzle's size. The tables are already per size, so the hot path is unchanged.
- New entries are appended to `config/parameters.toml` (never reordered), and
  the generated files are rebuilt with `make generate`.
- A quadratic through 3 sizes has 3 degrees of freedom, as many as
  separate values for sizes 5, 6 and 7. The centred form keeps the current
  value as c0, makes the defaults exactly neutral, and allows freezing c2 for
  a linear model.

## S3. Pruning-method priority

**Now.** Two binary tests decide whether a method can run (code in
`prune_strat_bucket.c`, `prune_method_lines.c`, `pruning_schedule.c`):

1. **Entropy gate** (`method_lines`): `remaining_entropy ≥ PRUNE_MIN_ENTROPY_<m>[bucket]`.
   Below it, the method is not scheduled at this node.
2. **Due test per line** (`is_line_due`): each method keeps, per line, the line
   potential at its last run (`sched_marks`, the "timestamp"), where
   `potential = remaining_entropy + (int)(2·size·SCHED_LOCAL_WEIGHT·line_entropy)`.
   For every method `since`, `progress = sched_marks[since][line] − potential`
   must clear `wait = period × M[m][since]`: strictly (`>`) for `since == m`,
   and `≥` for the other methods.

`prune_strat_depth_bucket` runs the first method, in enum order (CONSTR, D1,
D3), that has at least one due line, on all its due lines.

**New.** The entropy gate stays unchanged. The due test becomes a cascade over
levels 2, 1 and 0. The first level whose test passes is the line's level, and
`−1` means today's "not due":

```c
/* factor[m][0] = 1, factor[m][1] = 1 + P1[m], factor[m][2] = 1 + P1[m] + P2[m] */
static int	clears_level(node, sched, method, line, level)
{
	since = -1;
	while (++since < PRUNE_METHOD_COUNT)
	{
		progress = level_progress(node, sched, since, line, level);
		wait = sched->period * get_period_multiplier(p, method, since)
			* factor[method][level];
		if (since == method && progress <= wait)
			return (0);
		if (since != method && progress < wait)
			return (0);
	}
	return (1);
}

static int	line_level(node, sched, method, line)
{
	level = 3;
	while (--level >= 0)
		if (clears_level(node, sched, method, line, level))
			return (level);
	return (-1);
}
```

- The method with the highest line level runs, **only on its lines at that level**.
  Ties keep the enum order. Its lower-level due lines keep their marks and come
  up again at the next step.
- `P1[m]` and `P2[m]` (≥ 0) scale the method's whole row of the period matrix,
  cross terms included.
- Lines where a method has never run (marks at `SCHED_MARK_UNSET`, 2^29) are level 0.
  Marks are reset only at the root, and children inherit them. (Superseded
  by [the clock changes](#s3b-scheduler-clocks-december-2026) below.)

**Split marks.** `sched_marks` becomes a struct of two arrays
(`t_sched_marks`), set together by `checkpoint_lines` and `mark_line_run`:

- `sched_marks.total[m][line]`: `remaining_entropy` at the last run;
- `sched_marks.line[m][line]`: `line_entropy(line)` at the last run.

Each level gets its own progress measure:

```
Δtotal     = sched_marks.total[since][line] − remaining_entropy
Δline      = sched_marks.line[since][line]  − line_entropy(line)
progress_0 = today's potential difference, recomputed from the two marks
             with today's integer rounding (bit-identical)
progress_L = α_L · Δtotal + 2·size·w_L · Δline           (L = 1, 2)
```

For example, "level 2 only cares about the own line" is `α_2 = 0`. A
never-run line gets level 0 regardless of its progress values.

**Parameters** (appended to the registry; new sweep mode `prune-priority`,
tuned on sizes 8 and 9 like the other strategy groups):

| Parameter | Default | Range | Group |
|---|---|---|---|
| `PRUNE_PRIORITY_P1_CONSTR`, `PRUNE_PRIORITY_P2_CONSTR` | 1 | 0 – 16 | strategy:prune-priority |
| `PRUNE_PRIORITY_P1_D1`, `PRUNE_PRIORITY_P2_D1` | 1 | 0 – 16 | strategy:prune-priority |
| `PRUNE_PRIORITY_P1_D3`, `PRUNE_PRIORITY_P2_D3` | 1 | 0 – 16 | d3 |
| `SCHED_TOTAL_WEIGHT_L1`, `SCHED_TOTAL_WEIGHT_L2` (α) | 0 | 0 – 2 | strategy:prune-priority |
| `SCHED_LOCAL_WEIGHT_L1`, `SCHED_LOCAL_WEIGHT_L2` (w) | 0 | 0 – 2 | strategy:prune-priority |

That is 10 parameters, 8 active while D3 is off. The level weights are shared by all
methods (one set per method would be 12).

**Exact neutrality at the defaults.** With `α_L = w_L = 0`, levels 1 and 2 have
progress 0, and the own-method term needs `0 > wait` with `wait ≥ 0`, which is
always false. Every due line is then level 0, the selection and line sets equal
today's, and level 0 is bit-identical. Checks: `make test` exact counts and a
Python A/A on a val subset with identical node counts. The cost of the default
start: α and w begin at their lower bound, so SPSA's first steps there are
one-sided. The `prune-priority` sweep goes first (wave 2) and moves them off
the bound.

**Cost.**

- **Memory:** the marks grow from `int[3][18]` to two such arrays, 216 more
  bytes per search node. They are copied with every node and probe.
- **Scheduler time:** the loop no longer stops at the first due method. It
  evaluates every method that passes its gate, up to 3 levels each, unless the
  first one reaches level 2. D3 has probe depth 0 at every nesting, so it yields
  no lines.
- **Counting:** the extra scans are not counted (`prune_line_scan` stays at
  coefficient 0, as before), so predicted work is unchanged at the defaults.
  Revisit if the wave-1 recalibration shows unexplained scheduler time.

**Measured (Phase A, local).**

- Neutrality: on the 10k val subsets of le7, s8 and s9 (40,000 puzzles),
  node counts, all work counters and statuses at the defaults are
  bit-identical to the S2 build; `make test` signatures are unchanged. A
  non-default probe (α₁ = w₁ = α₂ = 1, P1(D1) = 0.5) changes the search on
  0.1–4% of the puzzles per size and about triples s8/s9 nodes, so the
  levels are live (and such weights are far from useful).
- Cost: a balanced AB/BA elapsed-time A/B against S2 on the same subsets
  (8 rounds, pinned workers) gives median per-round ratios 0.99 (le7), 1.02
  (s8) and 1.00 (s9), inside the spread of a HEAD-vs-HEAD control (round
  ratios 0.80–1.25 on this shared machine). No cost is detectable at that
  resolution; instruction counts were not available (`perf` counters are
  blocked locally, no valgrind). The wave-0 A/A on Kaggle gives the finer
  noise floor.

### S3b. Scheduler clocks (December 2026)

At the wave 2e defaults D1 never ran: restoring the earlier D1 thresholds
multiplied nodes by 37 (s7) and 91 (s9), because every D1 clock started as
if the lookahead had run infinitely long ago, so its first run probed every
line. D3 never ran either (probe depth 0) and is removed; the depth table
keeps its per-nesting `{positive, negative}` depths for D1.

- **Lookahead clock.** D1's marks start at the empty grid's entropy
  (`init_puzzle_entropy`): it becomes due on a line only once propagation
  or assignments have lowered that line's potential by its wait. Its cross
  wait on propagation is unchanged.
- **Propagation clock.** A line support run marks its line after its
  prunings are applied (`process_constraint`), so its own prunings never make
  it due again; only later changes to the line do. Visibility propagation
  still starts at `SCHED_MARK_UNSET`, due everywhere at the root.
- **Ran bits.** `sched_marks.ran[m]` holds the lines where method `m` did
  run. A method that never ran on a line imposes no cross wait there, so the
  seeded D1 clock does not delay the root propagation, and levels 1 and 2
  need the method's own bit.
- **Branching scores removed.** With D1 off the lookahead branching scores
  were always stale. The blend, its period (`SEL_CACHE_BLEND_PERIOD_*`), the
  split and entropy weights and the per-entry probe records are gone. In
  their place each rescore adds `SEL_LINE_ENTROPY_WEIGHT_*` times one minus
  the entropy left in the transition's row and column, relative to an empty
  grid: a weighted term like the blend, not a separate comparison. The
  weights default to 0, the order before S3b. A first version broke exact
  score ties by line entropy instead; any nonzero weight, of either sign,
  doubles s9 val nodes (31 to 53–68 SGM) at the tuned s9 parameters, which
  rely on the collection order among ties. The work counters
  `lookahead_blend` and `rescore_scan` keep their schema-v1 slots, never
  incremented, until the next recalibration changes the schema.

---

## T1. Comparisons: validation only, fixed subset

| | Now | New |
|---|---|---|
| Default comparison sets | first 10% of the training panel + 2,000 `val` | **10,000 `val` only** |
| Subset seed | `--comparison-seed 0` (SPSA/sweep), `--seed 0` (`compare_performance`) | one constant `VALIDATION_SUBSET_SEED` (e.g. `271828`) shared by all three |
| Training comparison | always | opt-in `--compare-train` (capped at `--comparison-count`) |
| Seed clash | not checked | a training `--seed` equal to the validation seed is rejected |

- The 10k subset is deterministic in (database sha256, split, count, seed).
  Sidecars already record its `refs_identity`, so every run of a group compares
  on the same puzzles. For le7 it is stratified 1:2:4, as in T3
  (about 1,429 / 2,857 / 5,714).
- `compare_performance` CLI defaults: `--count 10000`, `--seed VALIDATION_SUBSET_SEED`.
- The `benchmark` split stays untouched until the final confirmation. Choosing
  winners on the same val subset many times selects for that subset; the final
  check on `benchmark` measures that bias.
- A test asserts that the default data paths are `tuning_data/*.sqlite` and that
  nothing in `tuning/` or `benchmarking/` opens `spsa_datasets`.

## T2. Batch sizes, panels and directions (decided)

| | le7 | s8 | s9 |
|---|---|---|---|
| SPSA batch (now → new) | 128 → **1024** | 128 → **512** | 256 → **256** |
| Sweep panel (now → new) | 2048 → **16384** | 1024 → **8192** | 2048 → **4096** |
| Puzzles per ± pair at 8 directions | 128 (≈ 18/37/73 for sizes 5/6/7) | 64 | 32 |

- The default `--directions` goes from 4 to 8, a power of two, so Hadamard
  directions stay exact where the active count allows.
- Relative cost from the `-s 2` medians (tails make the means higher): per SPSA
  iteration about 0.4 s (le7), 0.8 s (s8) and 0.8 s (s9) CPU: 7×, 4× and 1×
  the current cost. A sweep candidate costs about 3 s, 6 s and 7 s CPU. Wave 0
  measures the actual times on Kaggle and sets the iteration and pass counts for
  the 12-hour limit.
- These change `DEFAULT_BATCH_SIZES`, `PANEL_SIZES`, the directions default, the
  tests that pin them and `docs/spsa-workflow.md`.

## T3. Shifts and le7 balance (decided)

**SGM shifts at the 75th percentile.** Each size keeps its own shift
(`spsa_metrics.SGM_SHIFTS`). The value changes from the median to the
**75th percentile** of the defaults on a fixed train sample, for each of
work, elapsed time and nodes. A larger shift flattens `log(x + shift)` for
`x ≪ shift`, so easy instances weigh less and the hard tail weighs more.
References (`tuning_objective.REFERENCES`) are re-measured as the SGMs of the
defaults with the new shifts, so the loss at the defaults stays about 0.
`python -m skyscraper_tools.tuning.measure_objective_shifts` measures both; the
committed values come from a local run on the Phase A code (see the table in
`docs/spsa-workflow.md`). Predicted work and nodes do not depend on the
machine, so a local run suffices for them; elapsed times are indicative. The
work columns must be measured again after the wave-1 recalibration.

**le7 weights 1:2:4.** `SIZE_WEIGHTS[7]` becomes 1/7, 2/7, 4/7 (was 1/26,
5/26, 20/26). The training panels, sweep panels and the val comparison subset are
drawn in the same ratio: `size_shares` apportions by `SIZE_WEIGHTS` instead of
puzzle counts. An SPSA batch of 1024 becomes 146 / 293 / 585.

---

## Roadmap

Kaggle constraint: up to 5 CPU notebooks in parallel (4 vCPUs each, 12-hour
session). Per `AGENT_RULES.md`, every wave ends with a report and waits for
approval before the next one starts.

**Phase A: code (this PR, local)**

1. S1 effective depth, with tests and the doc update.
2. S2 multipliers and le7 polynomials: registry entries, getters, table scaling, tests.
3. S3 priority cascade and split marks: registry entries, scheduler, neutrality A/A,
   micro benchmark and A/B for the node-size and scheduler cost.
4. T1–T3 tooling: validation-only defaults, seed constant and clash check,
   batch/panel/direction defaults, 1:2:4 weights and stratified draws, p75 shift
   measurement script, docs.
5. Verification routine: `make norm`, `make re`, `make test`, `setup_and_tune.sh`,
   pytest.

**Phase B: Kaggle waves**

| Wave | Notebooks | Content | Output |
|---|---|---|---|
| 0: probe | 2 | (a) timing: 5 SPSA iterations per group at the T2 sizes, plus one sweep pass per group; (b) an A/A of the 10k val comparison (defaults vs defaults) | s/iteration → iteration counts; noise floor of the comparison |
| 1: recalibration | 4 (+1) | work-model calibration, 4 seeds, on the Phase A code; optional 5th: S1 alone (old vs new coordinate) on val | averaged `calibration/work_calibration.model.json`; then the work shifts and references re-measured locally |
| 2: sweeps | 5 | `math7` (polynomials, multiplier), `math8` (multiplier), `math9`, `effective-depth`, `prune-method` + `prune-priority` | sweep winners, applied after analysis |
| 3: SPSA | 5 | `--size 7/8/9` from the wave-2 defaults; second seeds for s8 and s9 | SPSA winners, analysed with `analyze_spsa_runs` |
| 4: confirmation | 1–3 | final defaults vs `main` on the 10k val subset **and** the untouched `benchmark` split | merge decision |

Waves 2 and 3 can be repeated from the new defaults as long as the gains on val
stay above the wave-0 noise floor.

---

## Decisions

- Q1: the priority levels come from today's due test as a cascade: waits ×(1 + P1)
  and ×(1 + P1 + P2) per method row; each level has its own progress from split
  total/line marks.
- Q2: lines a method has never run on are level 0; the defaults are exactly
  neutral.
- Q3: the selected method runs only on its top-level lines.
- Q4: a threshold multiplier for le7 (polynomial) and s8; s9 is the reference.
- Q5: le7 sizes weighted 1:2:4.
- Q6 / batches: SPSA 1024 / 512 / 256, sweeps 2^14 / 2^13 / 2^12, 8 directions.
- Shifts: 75th percentile per size.

---

## Results

**Wave 0.** An A/A of the 10k val comparison put the noise floor of the median
SGM-time difference at about ±0.1% (s9), ±1.5% (s8) and ±4% (le7 per size);
node counts were identical. One SPSA iteration took 0.9 s (le7, s8) and 1.5 s
(s9); one sweep pass 7 to 13 minutes.

**Wave 1.** Five calibrations (seeds 7302 to 7306) ran on Intel Xeon @ 2.20GHz
machines; their machine factors lay within ±5% of each other, inside the
seed-to-seed fit spread, so no seed was rescaled. The averaged model scored
held-out R^2 0.985 to 0.994 and ranking 0.983 to 0.988; the previous model
scored 0.83 to 0.90 and 0.95 and over-predicted the restructured solver 2 to 6x.
On fresh val timings of sizes 5 and 6, which calibration does not sample, the
model ranked every noise-clear pair correctly.

**Wave 2.** One sweep pass per mode, three seeds each, from the Phase A
defaults. Applied: `math7` seed 3072, `math8` seed 3082, `math9` seed 3091
without `WEIGHT_TOTAL_SCALE_S9`, and the common `effective-depth` and
`prune-method` winners. Against the previous defaults on the 10k val subset:
s5 −55%, s6 −41%, s7 −9%, s8 −17% and s9 −3% median SGM time, no timeouts.

- Two `math9` winners raised `SEL_CACHE_RESCORE_PERIOD_S9`; on one val puzzle
  that turns 1,199 nodes into about 1.8M (a 10 s timeout). All three lowered
  `WEIGHT_TOTAL_SCALE_S9` to 2337, which turns two train puzzles of about 1,000
  and 2,000 nodes into about 150,000. A 4,096-puzzle panel cannot see such
  1-in-10,000 tails; check the val maximum and the train maximum
  (`measure_objective_shifts.py`) before applying s9 winners.
- `prune-priority` did not move: one coordinate at a time from the neutral
  defaults, only the total level weights change the search, and they only
  slow it. P1/P2 and the local weights act only jointly; tune them with SPSA.
- Nearly every moved parameter stopped at the ±4-width edge of the grid. The
  second pass uses `--sweep-grid=-16,-8,-4,-2,-1,-0.5,0.5,1,2,4,8,16`, and
  `WEIGHT_CELL_CONSTR_RATIO_*` may now reach 0.95 (was 0.85).

**Wave 2b.** A second pass with offsets up to ±16 widths, three seeds per
mode (six for `math9`). Applied: `math7` seed 3271 without
`MIN_ENTROPY_SCALE_QUAD_LE7` and `WEIGHT_TOTAL_SCALE_QUAD_LE7`, `math8` seed
3282 and `math9` seed 3295, both without `SEL_PERIOD_SCALE_*`, `effective-depth`
seed 3302 and `prune-method` seed 3311. Against the wave 2 defaults on val:
s5 −3%, s6 −10%, s7 −14%, s8 −10% and s9 −4% PAR-4 SGM time, no timeouts.

- The two le7 quadratic terms cut size-5 nodes by about half, but drive its
  pruning threshold toward zero; the model prices that pruning at −2% work
  while measured time rises 9%. Size 5 and 6 are outside the calibration
  sample (Wave 1).
- Raising `SEL_PERIOD_SCALE_S8` (2.4 to 6.2) or `SEL_PERIOD_SCALE_S9`
  (2.2 to 2.7) makes rare train puzzles of about 1,000 nodes take 72,000
  (s9) or 328,000 (s8). Together with the `SEL_CACHE_RESCORE_PERIOD_S9` tail
  of wave 2, longer selection periods are the main heavy-tail risk.
- Most moved parameters again stopped at the grid edge. The SPSA perturbation
  widths are about 0.6% of a range, too fine for a coordinate sweep; the
  next pass offers ±0.5 to ±256 widths (powers of two and their midpoints),
  which spans every range.

**Wave 2c.** A third pass with offsets of ±0.5 to ±256 widths (powers of two
and their midpoints). Applied: `math7` seed 3371 without
`MIN_ENTROPY_SCALE_QUAD_LE7`, `math9` seed 3391, `effective-depth` seed 3402
and `prune-method` seed 3412. Against the wave 2b defaults on val: s5 +6%,
s6 −19%, s7 −10%, s8 −17% and s9 −15% PAR-4 SGM time (le7 −10% at its 1:2:4
weights), with 57 to 88% fewer nodes per size and no timeouts.

- The `prune-method` thresholds moved by up to 256 widths and act on every
  size: at its own seed it cut s8 time by 19% and nodes by 85%. The `math8`
  winner, swept at the old thresholds, cost 11 points of that s8 gain in
  combination and was left out.
- The largest train case is 12,060 nodes (s8, 0.12 s predicted work, just
  over the 0.1 s training budget) and 24,036 (s9, 0.10 s).
- Winners still reached the bounds of the warps (`.05–.95`), the
  effective-depth coefficients (`-2–2`) and `WEIGHT_CELL_CONSTR_RATIO_*`
  (`0.95`); these became `0–1`, `-4–4` and `0.99`, with perturb scales cut so
  the physical SPSA widths stay the same. The prune thresholds and
  `SEL_POWER_CONSTR_S9`, whose widths are under 0.15% of their ranges,
  still stopped at ±256 widths; the next pass adds offsets up to ±2048.
  Lower bounds of zero for weights and thresholds, and the split's upper
  bound of 1, are the parameters' own limits.

**Wave 2d.** A fourth pass with offsets up to ±2048 widths; no winner
stopped at the grid edge. Applied: `math7` seed 3472, `math8` seed 3483,
`math9` seed 3492 without `NUM_SET_WARP_0_S9`, `effective-depth` seed 3503
and `prune-method` seed 3513. Against the wave 2c defaults on val: s5 −19%,
s6 −8%, s7 −19%, s8 −9% and s9 −14% PAR-4 SGM time (le7 −16% at its 1:2:4
weights), no timeouts.

- `math8` now combines well: it was swept at the wave 2c prune thresholds.
  Of the three `prune-method` seeds, 3513 (which raises `D1_P100` to the
  never-run bound) did best in combination; the seed with the best s9 alone
  (3511) lost 6 points at le7.
- `NUM_SET_WARP_0_S9` at 0.43 (from 0.95) makes rare s9 train puzzles of
  about 30 nodes take up to 2.8 million; reverting it alone removes them
  (largest case 11,767 nodes, 0.11 s predicted work) and costs 3% val time.
  Reverting `SEL_CACHE_SORT_PERIOD_S9` or `WEIGHT_TOTAL_SCALE_S9` instead also
  removes them, at a worse node SGM.
- The largest s8 train case fell from 12,060 to 3,069 nodes. Node SGMs are
  now 3.3 (s5), 7.8, 17, 30 and 29 (s9).
- Bounds still reached: `WEIGHT_CELL_CONSTR_RATIO_*` (`0.99`, now `0.998`;
  see wave 2e for why not 1), the selection exponents `SEL_POWER_*`
  (`-1.6–0.5`, now `-3–2`), the selection periods (`16`, now `32`) and `EFFECTIVE_DEPTH_CDD` (`4`, coefficients now
  `-8–8`), with perturb scales cut so the physical SPSA widths stay the
  same. Warps at 0 or 1, a lookahead weight at 0 and a prune threshold at
  the never-run bound are the parameters' own limits.

**Wave 3: recalibration.** Calibration now samples sizes 5 and 6 and doubles
the sample per smaller size (6,000 size-9 puzzles up to 96,000 of size 5).
With the absolute-error fit, larger samples left size-5 R² at 0.36 to 0.73 and
misranked 1 to 3% of the noise-clear pairs of sizes 7 to 9; the fit is now
weighted by 1/runtime² (`--fit-weighting relative`). Five seeds (7331 to
7335, all Intel) were averaged: on the pooled held-out rows clear-ranking
accuracy rose to 0.995 to 0.998 on sizes 7 to 9, and median relative error
fell to 0.04 to 0.08 per size, from 0.06 to 0.43 (docs/work-calibration.md).
The re-measured work shifts fell 39% (s5), 32%, 20% and 8% (s8) and rose 4%
(s9); predicted work is now about 1.6x the local elapsed p75 on every size.
Nodes are unchanged.

**Wave 2e.** A fifth pass from the wave 2d defaults with the wave 3 work
model, offsets up to ±2048 widths (seeds 3671 to 3713); no winner stopped
at the grid edge. Applied: `math7` seed 3673, `math8` seed 3682 and `math9`
seed 3696 without `NUM_SET_WARP_0_S9`. Against the wave 2d defaults on val:
s5 −6%, s6 −12%, s7 −13%, s8 −15% and s9 −25% PAR-4 SGM time, no timeouts.

- The `effective-depth` (best 3702) and `prune-method` winners each cost 3
  to 5 points of the s9 gain in combination and were left out; they were
  swept at the wave 2d math defaults.
- The math winners trade nodes for cheaper ones: s9 node SGM rose from 29
  to 34 while time fell. `NUM_SET_WARP_0_S9` at 1.0 (from 0.95) doubled the
  largest s9 train case to 32,522 nodes; reverting it cuts that to 17,156
  (0.52 s predicted work, under the 1 s budget) within the val noise, and
  takes the first `minimal20` benchmark puzzle from 51,751 nodes to 679.
  Reverting `DEPTH_WARP_0_S9` instead would give back 16 points of s9 time.
- `WEIGHT_TOTAL_SCALE_S9` (2468) sits above a cliff: at 2000 the
  `minimal20` puzzles take up to 130,000 nodes and at its lower bound 1500
  millions, while at 20000 none needs more than about 800. The shared test
  parameter change now uses that upper bound.
- Bounds reached: `WEIGHT_CELL_CONSTR_RATIO_*` (`0.998`) in 9 of 12 math
  winners, `SEL_CACHE_BLEND_PERIOD_LE7` (`32`) once, and natural limits
  (warps at 0 or 1, prune thresholds at the never-run bound). The selection
  periods now reach `128` (perturb scale `0.125`, same SPSA width). The
  ratio stays at `0.998`: at 1.0 the constraint weight is zero, the median
  le7 val solve takes 571 nodes instead of 7, and some solves ran for over
  10 minutes despite the 10 s thread-CPU budget. At 0.998 the integer
  constraint weight is already only 2 to 3.

**Wave 2f.** A sixth pass from the wave 2e defaults (seeds 3771 to 3796),
swept on the code before [S3b](#s3b-scheduler-clocks-december-2026). No
winner stopped at a grid edge; only the natural warp bounds 0 and 1 were
reached. Applied: `math8` run 2 and `math9` run 1 of v1086, without the
removed score parameters and with `NUM_SET_WARP_0_S9` kept at 0.95.
`math7` was left out (s5 +0.5 to +1.3%, s6 and s7 −0.3 to −0.8%).

- The combined math8 and math9 winners gave −2.6% (s8) and −11.1% (s9)
  PAR-4 SGM time on val with the code they were swept on, and −3.1% and
  −4.7% after S3b; the line-entropy tiebreak changes the search.
- After S3b the defaults take a minimal20 puzzle to 176,367 nodes. The
  math9 winner cuts that to 6,009; keeping `NUM_SET_WARP_0_S9` at 0.95
  (or `WEIGHT_TOTAL_SCALE_S9` at 2468) cuts it to about 2,800 for −3.6%
  s9 val time, and keeping both to 2,434 for only −0.8%.
- D1 at the S3b clocks: with DP in its probes and thresholds at or below
  400k it takes the worst minimal20 puzzle from 176,367 nodes to 645 and
  the set from 0.91 s to 0.03 s, but costs ×1.6 (s7), ×3.3 (s8) and ×5.3
  (s9) val SGM time. Above 450k it does not run early enough to matter.
  DP in probes alone is neutral at the defaults while D1 stays off.
- Seeded D1 for the next wave: thresholds 400k at every knot and
  `PERIOD_MATRIX_D1_D1` = `PERIOD_MATRIX_D1_CONSTR` = 40 (bounds widened to
  60). Longer D1 waits cut the val cost of running it; on 2,000 val puzzles
  per size (SGM time against D1 off, noisy between runs) the factors are
  about ×1.6–2.3 (s7), ×2.7–4.1 (s8) and ×1.7–3.0 (s9) at waits 20–60,
  against ×1.9, ×3.7 and ×2.8 at the old waits. minimal20 drops from 8,313 to 3,761 worst-case
  nodes; 350k reaches 702 but costs ×2–8 on val.
- How often DP runs: at the branching nodes of the main search the line
  had changed since its last DP on 43% (s9) to 72% (s6) of clued lines, and
  the node was below the propagation threshold at 84% (s9) to 98% (s7) of
  them. DP runs near the top of the tree, not at every node.
