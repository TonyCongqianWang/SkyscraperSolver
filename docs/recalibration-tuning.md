# Recalibration and retuning after the restructure: change preview

Status: **preview, not implemented**. Base: `main` at `fee5095` (#122).
This document describes the planned changes and the Kaggle campaign. The open
questions in the last section need answers before implementation starts.

## Summary

| # | Area | Change | Neutral at defaults? |
|---|---|---|---|
| S1 | Solver | Count givens as progress in the effective-depth coordinate | No (deliberate) |
| S2 | Solver | le7: size polynomial for the total entropy weight and a min-entropy threshold multiplier | Yes |
| S3 | Solver | Priority levels for pruning methods instead of the fixed first-due order | Yes (by construction, see S3) |
| T1 | Tuning | Default comparison: a fixed 10k subset of `val` only, with a fixed seed distinct from training | n/a |
| T2 | Tuning | Larger SPSA batches and sweep panels | n/a |
| T3 | Tuning | le7: per-size balance of the loss (SGM shifts, weights, stratified draws) | n/a |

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
- Update `docs/effective-depth.md` ("Scheduling coordinate" and the table
  paragraph), `tests/c/effective_depth_checks.c` and
  `tests/python/test_effective_depth.py`.

Expected effect: behaviour changes for every puzzle with givens. The current
schedules were fitted to the old coordinate, so the `effective-depth`,
`prune-method` and warp parameters are retuned afterwards (roadmap wave 3).

## S2. le7: size polynomials

le7 covers sizes 5, 6 and 7 (4 also routes there) with one parameter per category.
Two quantities get a quadratic in size, centred at 7 so that the existing
parameter keeps its meaning and the new coefficients default to 0:

```
v(n) = c0 + c1·(n − 7) + c2·(n − 7)²          n ≤ 7
```

**Total entropy weight.** `get_weight_total_scale(p, size)` for `size <= 7`
returns `clamp(v(n), 1500, 20000)`:

| Parameter | Role | Default | Range | Group |
|---|---|---|---|---|
| `WEIGHT_TOTAL_SCALE_LE7` (existing) | c0, the value at n = 7 | unchanged | 1500 – 20000 | math:7 |
| `WEIGHT_TOTAL_SCALE_LE7_LIN` (new) | c1 | 0 | −4000 – 4000 | math:7 |
| `WEIGHT_TOTAL_SCALE_LE7_QUAD` (new) | c2 | 0 | −2000 – 2000 | math:7 |

**Min-entropy threshold multiplier.** All entropy thresholds are absolute
entropy units, shared by every size and tuned on sizes 8 and 9 only.
The per-size `GLOBAL_ENTROPY_MULTIPLIER_*` was removed in #96. This reintroduces
one, for le7 only, as a polynomial: `m(n) = max(0.05, v(n))`.

| Parameter | Role | Default | Range | Group |
|---|---|---|---|---|
| `MIN_ENTROPY_SCALE_LE7` (new) | c0 | 1.0 | 0.1 – 4.0, log | math:7 |
| `MIN_ENTROPY_SCALE_LE7_LIN` (new) | c1 | 0 | −1.0 – 1.0 | math:7 |
| `MIN_ENTROPY_SCALE_LE7_QUAD` (new) | c2 | 0 | −0.5 – 0.5 | math:7 |

- The multiplier applies to the seven integer schedules in entropy units:
  `PRUNE_MIN_ENTROPY_{CONSTR,D1,D3}`, `{LA,MAIN}_PROP_GRID`, `{LA,MAIN}_PROP_CONT`.
  It does not apply to the relative line windows or the continuation slopes,
  which have no unit.
- It is applied once, when `init_depth_schedules_at` fills the tables for the
  puzzle's size. The tables are already per size, so the hot path is unchanged.
- Sizes 8 and 9 keep multiplier 1. An `S8` multiplier relative to `S9` is open
  question Q4.
- The new entries are appended to `config/parameters.toml`, never reordered,
  and the generated files are rebuilt with `make generate`.
- Note: a quadratic through 3 sizes has 3 degrees of freedom, as many as
  separate values for sizes 5, 6 and 7. The centred form keeps the current
  value as c0, makes the defaults exactly neutral, and lets c2 be frozen for a
  linear model if c2 turns out to be only noise.

## S3. Pruning-method priority

**Now** (`prune_strat_depth_bucket`): methods are tried in enum order
(CONSTR, D1, D3), and the first one that is due on at least one line runs on
its due lines. A line is due for method `m` when `is_line_due` holds: the
potential fell by more than `period × M[m][m]` since `m` last ran on the line,
and by at least `period × M[m][k]` since every other method `k` ran there.
Each method also has an entropy gate (`PRUNE_MIN_ENTROPY_*`): below it, the
method is not scheduled.

**New:** each due line gets a priority level in {−1, 0, 1, 2} from its last-run
marks (`sched_marks`, the potential at the last run, i.e. the "timestamps"):

```
progress = sched_marks[m][line] − potential[line]          (own clock)
p(line)  = −1  if the entropy gate is closed or not is_line_due(...)   ← current binary test
         =  2  if progress > period × T1[m] × T2[m]
         =  1  if progress > period × T1[m]
         =  0  otherwise
P(m)     = max over m's candidate lines of p(line)
```

- The method with the highest `P(m) ≥ 0` runs. Ties go to the current enum
  order (CONSTR, then D1, then D3), so the current order is the tie-break.
- The chosen method runs on all of its due lines (`p ≥ 0`), as now. Open
  question Q3 covers the alternative: only its top-level lines.
- Lines where `m` has never run (`SCHED_MARK_UNSET`) get level 0, not 2.
  Otherwise D1 would outrank CONSTR whenever D1 had not yet touched a line,
  and the defaults would not be neutral (Q2).
- `T2` is a ratio ≥ 1 over `T1`, so the levels stay ordered without a
  `[[constraint]]` entry.
- Cost: today the loop stops at the first due method. Now it checks all
  methods unless the first one reaches level 2. D3 has probe depth 0 at every
  nesting (`g_probe_depths`), so it yields no lines. In practice the cost is one
  extra `due_lines` pass for D1 when CONSTR is due. The extra scans are counted in `prune_line_scan`.

| Parameter | Default | Range | Scale | Group |
|---|---|---|---|---|
| `PRUNE_PRIORITY_T1_CONSTR`, `PRUNE_PRIORITY_T2_CONSTR` | 1024 | 1 – 1024 | log | strategy:prune-priority (new) |
| `PRUNE_PRIORITY_T1_D1`, `PRUNE_PRIORITY_T2_D1` | 1024 | 1 – 1024 | log | strategy:prune-priority |
| `PRUNE_PRIORITY_T1_D3`, `PRUNE_PRIORITY_T2_D3` | 1024 | 1 – 1024 | log | d3 |

**Neutrality:** with `T = 1024`, a level above 0 needs more than 1024 periods of own progress
since the last run. With never-run lines at 0, this is practically unreachable.
Where `period ≈ 0` every due line reaches level 2 for every method, and the
tie-break gives the current order again. Check: node counts identical to `main`
on a val subset and the benchmark sets (`make test` exact counts plus a
Python A/A run).

The new group `strategy:prune-priority` adds a sweep mode `prune-priority`
(4 parameters). Like the other strategy groups, it is tuned on sizes 8 and 9.

---

## T1. Comparisons: validation only, fixed subset

| | Now | New |
|---|---|---|
| Default comparison sets | first 10% of the training panel + 2,000 `val` | **10,000 `val` only** |
| Subset seed | `--comparison-seed 0` (SPSA/sweep), `--seed 0` (`compare_performance`) | one constant `VALIDATION_SUBSET_SEED` (e.g. `271828`) shared by all three |
| Training comparison | always | opt-in `--compare-train` (capped at `--comparison-count`) |
| Seed clash | not checked | a training `--seed` equal to the validation seed is rejected |

- Train and val are disjoint splits, so there is no instance overlap in any case.
  The distinct seed keeps the two draw streams independent and visibly different
  in sidecars.
- The 10k subset is deterministic in (database sha256, split, count, seed). The
  sidecars already record `refs_identity`. Every run of a group therefore
  compares on the same puzzles.
- `compare_performance` CLI defaults: `--count 10000`, `--seed VALIDATION_SUBSET_SEED`.
- The `benchmark` split (20k squares × 100 masks) is untouched until the final
  confirmation. Choosing winners on the same val subset many times selects for
  that subset. The final check on `benchmark` measures that bias.
- A test asserts that the default data paths are `tuning_data/*.sqlite` and that
  nothing in `tuning/` or `benchmarking/` opens `spsa_datasets`.

## T2. Batch and panel sizes

Requested:

| | le7 | s8 | s9 |
|---|---|---|---|
| SPSA batch, now → requested | 128 → **256** | 128 → **256** | 256 → **128** |
| Sweep panel, now → requested | 2048 → **4096** | 1024 → **2048** | 2048 → **1024** |

Brainstorm, using the measured `-s 2` medians in `tuning_objective.py`
(5: 0.035 ms, 6: 0.14, 7: 0.26, 8: 0.75, 9: 1.6 ms elapsed). Means are higher
because of tails, so these are only relative costs:

| Per SPSA iteration (2 × batch solves) | le7 | s8 | s9 |
|---|---|---|---|
| Requested | ≈ 0.12 s | ≈ 0.38 s | ≈ 0.41 s |
| Puzzles per ± pair at 4 directions | 64 | 64 | **32** |

1. The requested numbers make the cost per iteration about equal for s8 and s9,
   which looks like the intent. However, **s9 goes down** in both tables (256 → 128,
   2048 → 1024), the opposite of "increase all to reduce noise". s9 becomes
   the noisiest group, with 32 puzzles per ± pair.
2. le7 is cheap: at 256 it costs about a third of s8. It also gets the
   least signal per size. With the 1:5:20 split, 256 puzzles become 10/49/197,
   so size 5 has 2–3 puzzles per ± pair (see T3).
3. Suggestion: **SPSA le7 384 (128 per size), s8 256, s9 256; sweeps le7 4096, s8 2048,
   s9 2048.** Wave 0 measures seconds per iteration on Kaggle. Drop s9 to
   128 / 1024 only if s9 cannot reach a useful iteration count within the
   12-hour session limit.

These numbers change `DEFAULT_BATCH_SIZES` and `PANEL_SIZES`, the tests that
pin them, and `docs/spsa-workflow.md`.

## T3. le7: one size must not dominate

Each size already has its own SGM shift and reference
(`spsa_metrics.SGM_SHIFTS`, `tuning_objective.REFERENCES`): the work shift is
1.5 ms for size 5, 2.3 ms for size 6 and 3.1 ms for size 7. Each size's
mean-log loss uses its own shift, and every comparison task is per size.
Size 7 dominates through the **weights and draws**: `SIZE_WEIGHTS` are 1/26, 5/26,
20/26, and panels are drawn in the same 1:5:20 ratio.

Proposal:

- **Re-measure** each size's shift (median) and reference (SGM at defaults) on the
  new defaults after S1, from a fixed train sample. The current values come from
  the old coordinate (wave 0).
- **Equal size weights** in the le7 group loss: 1/3 each. This is open question Q5.
  The alternative, `√` of the ratio (≈ 0.11, 0.25, 0.50), is a middle ground.
- **Stratified draws** that match the weights: SPSA and sweep panels, and the 10k
  val comparison subset, are split over sizes by the weights, not by puzzle
  counts. `size_shares` gets a `weights` argument. With equal weights, the
  10k val subset becomes about 3,334 puzzles per size.

---

## Roadmap

Kaggle constraint: up to 5 CPU notebooks in parallel (4 vCPUs each, 12-hour
session). Per `AGENT_RULES.md`, every wave ends with a report and waits for
approval before the next one starts.

**Phase A: code (this PR, local)**

1. S1 effective depth, with tests and the doc update.
2. S2 le7 polynomials: registry entries, getters, table scaling, tests.
3. S3 priority levels: registry entries, scheduler, neutrality A/A on a val
   subset and the benchmark sets.
4. T1–T3 tooling: validation-only defaults, seed constant and clash check,
   batch and panel sizes, stratified le7 draws and weights, docs.
5. Verification routine: `make norm`, `make re`, `make test`, `setup_and_tune.sh`,
   pytest.

**Phase B: Kaggle waves**

| Wave | Notebooks | Content | Output |
|---|---|---|---|
| 0: probe | 2 | (a) timing probe: 10 SPSA iterations per group at the T2 sizes, plus one sweep pass per group; (b) A/A of the 10k val comparison, defaults vs defaults, plus re-measured per-size shifts and references | s/iteration → iteration counts and final batch sizes; noise floor of the 10k comparison; new `SGM_SHIFTS`/`REFERENCES` |
| 1: recalibration | 4 (+1) | work-model calibration, 4 seeds (as for the current model), on the Phase A code; optional 5th: work-model check of S1 alone (old vs new coordinate) on val | averaged `calibration/work_calibration.model.json` |
| 2: sweeps | 5 | `math7` (incl. new polynomials), `math8`, `math9`, `effective-depth`, `prune-method` + `prune-priority` | sweep winners, applied after analysis |
| 3: SPSA | 5 | `--size 7/8/9` full modes from the wave-2 defaults; the remaining 2 notebooks run second seeds for s8 and s9 | SPSA winners, analysed with `analyze_spsa_runs` (sign tests, Holm) |
| 4: confirmation | 1–3 | final defaults vs `main` on the 10k val subset **and** the untouched `benchmark` split | merge decision |

Waves 2 and 3 can be repeated (another sweep wave from the new defaults) as long
as the gains on the val subset stay above the wave-0 noise floor.

---

## Open questions

- **Q1 – priority signal.** The plan above reads "last timestamps" as the
  per-line last-run marks (`sched_marks`). Levels 1 and 2 come from the method's
  own progress since its last run, in multiples of the period. The alternative
  reading: levels from successive **entropy** thresholds per method, where
  today's `PRUNE_MIN_ENTROPY_*` is the −1→0 step. Which one is meant?
- **Q2 – lines never run.** Level 0 (proposed; this makes the defaults neutral),
  or top level, so that unexplored lines are preferred?
- **Q3 – lines the winner runs on.** All of its due lines (proposed, same
  batching as now), or only the lines at its top level?
- **Q4 – threshold multiplier for s8.** le7 only (proposed), or also an
  `S8` multiplier relative to s9, since the shared thresholds are tuned on 8 and 9 together?
- **Q5 – le7 size weights.** Equal 1/3 (proposed), √-ratio, or keep 1:5:20?
- **Q6 – s9 batch and panel.** Keep 256 / 2048 (proposed), or the requested
  128 / 1024 (equal cost to s8)?
