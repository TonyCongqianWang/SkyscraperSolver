# Recalibration and retuning after the restructure: change preview

Status: **preview, not implemented**. Base: `main` at `fee5095` (#122).
This document describes the planned changes and the Kaggle campaign.
Decided points are marked as such. The remaining open questions (Q1, Q2) are
in the last section.

## Summary

| # | Area | Change | Neutral at defaults? |
|---|---|---|---|
| S1 | Solver | Count givens as progress in the effective-depth coordinate | No (deliberate) |
| S2 | Solver | le7 size polynomials for the total entropy weight and the threshold multiplier; an s8 threshold multiplier | Yes |
| S3 | Solver | Priority levels for pruning methods instead of the fixed first-due order | Yes (checked empirically) |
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
| `WEIGHT_TOTAL_SCALE_LE7_LIN` (new) | c1 | 0 | −4000 – 4000 | math:7 |
| `WEIGHT_TOTAL_SCALE_LE7_QUAD` (new) | c2 | 0 | −2000 – 2000 | math:7 |

**Threshold multiplier** (decided: le7 polynomial + s8; s9 is the reference
at 1, because the shared thresholds were converted on the size-9 scale.
A third multiplier for s9 would be redundant with the thresholds themselves).

| Parameter | Role | Default | Range | Group |
|---|---|---|---|---|
| `MIN_ENTROPY_SCALE_LE7` (new) | c0 | 1.0 | 0.1 – 4.0, log | math:7 |
| `MIN_ENTROPY_SCALE_LE7_LIN` (new) | c1 | 0 | −1.0 – 1.0 | math:7 |
| `MIN_ENTROPY_SCALE_LE7_QUAD` (new) | c2 | 0 | −0.5 – 0.5 | math:7 |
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

**Now** (`prune_strat_depth_bucket`): methods are tried in enum order
(CONSTR, D1, D3), and the first one that is due on at least one line runs on
its due lines. Two binary tests decide whether a method can run:

1. **Entropy gate:** `remaining_entropy ≥ PRUNE_MIN_ENTROPY_<m>[bucket]`. Below
   it, the method is not scheduled at this node.
2. **Due test per line** (`is_line_due`): each method keeps, per line, the line
   potential at its last run (`sched_marks`, the "timestamp"; the potential only
   falls as the search goes deeper). The method is due on the line when the
   potential fell by more than `period × M[m][m]` since its own last run, and
   by at least `period × M[m][k]` since every other method `k` ran there.

**New:** each line gets a level `p ∈ {−1, 0, 1, 2}` per method. `−1` means
that today's tests fail. The method with the highest `P(m) = max_line p` runs.
Ties keep today's order (CONSTR, D1, D3). **It runs only on its lines at level
`P(m)`** (decided, Q3). Its due lines at lower levels keep their marks and come
up again at the next step. How levels 0–2 are assigned is open question Q1;
the two readings are below.

**Reading A – time since the last run (default plan).** The levels come from
the method's own clock on the line:

```
progress = sched_marks[m][line] − potential[line]
p = 2 if progress > period × T1[m] × T2[m]
    1 if progress > period × T1[m]
    0 otherwise (but due)
```

| Parameter | Default | Range | Scale | Group |
|---|---|---|---|---|
| `PRUNE_PRIORITY_T1_{CONSTR,D1}`, `PRUNE_PRIORITY_T2_{CONSTR,D1}` | 1024 | 1 – 1024 | log | strategy:prune-priority (new) |
| `PRUNE_PRIORITY_T1_D3`, `PRUNE_PRIORITY_T2_D3` | 1024 | 1 – 1024 | log | d3 |

`T2` is a ratio ≥ 1 over `T1`, so the levels stay ordered without a
`[[constraint]]`. A method that has waited long on a line moves ahead of the
methods before it in the order.

**Reading B – entropy ladder.** Today's entropy gate is the −1→0 step. Two more
entropy thresholds per method raise the level to 1 and 2:
`p = 2 if remaining_entropy ≥ E2[m]`, `1 if ≥ E1[m]`, else `0` (if due). With full
schedules over effective depth this adds 5 knots × 2 levels × 3 methods = 30
parameters. As scalar ratios on the existing gate (`E1 = gate × R1`,
`E2 = E1 × R2`) it adds 6. Then the timestamps decide only due-ness, as now,
and the order depends on the node's state, for example D1 first at high
entropy and CONSTR first deep in the tree.

**Never-run lines (Q2, reading A only).** Marks are reset only at the root, and
children inherit them. A line where a method has never run has mark `2^29`,
i.e. infinite progress. This happens near the root, and on every line when a
method's entropy gate opens for the first time deeper in the tree (typically D1,
whose gate opens later). Proposal: level 0, which keeps the defaults neutral.
Alternative: level 2, so that a method whose gate has just opened gets one
immediate pass over all lines before the others.

**Cost.** Today the loop stops at the first due method. Now it checks every
method unless the first one reaches level 2. D3 has probe depth 0 at every
nesting (`g_probe_depths`), so it yields no lines, and the extra cost is one
`due_lines` pass for D1. The extra scans are counted in `prune_line_scan`.

**Neutrality check.** With the defaults, levels above 0 are practically
unreachable (reading A: `T = 1024`; reading B: ratios at their upper bound).
The selected method and line set equal today's. This is verified by identical
node counts on a val subset and the benchmark sets (`make test` exact counts
plus a Python A/A run).

The new group adds a sweep mode `prune-priority`. Like the other strategy groups,
it is tuned on sizes 8 and 9.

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
defaults with the new shifts, so the loss at the defaults stays about 0. Both are
measured after S1–S3 (wave 0). The measurement script is committed, so the
numbers can be reproduced.

**le7 weights 1:2:4.** `SIZE_WEIGHTS[7]` becomes 1/7, 2/7, 4/7 (was 1/26,
5/26, 20/26). The training panels, sweep panels and the val comparison subset are
drawn in the same ratio: `size_shares` gets a `weights` argument instead of
always using puzzle counts. An SPSA batch of 1024 becomes 146 / 293 / 585.

---

## Roadmap

Kaggle constraint: up to 5 CPU notebooks in parallel (4 vCPUs each, 12-hour
session). Per `AGENT_RULES.md`, every wave ends with a report and waits for
approval before the next one starts.

**Phase A: code (this PR, local)**

1. S1 effective depth, with tests and the doc update.
2. S2 multipliers and le7 polynomials: registry entries, getters, table scaling, tests.
3. S3 priority levels (after Q1/Q2): registry entries, scheduler, neutrality A/A.
4. T1–T3 tooling: validation-only defaults, seed constant and clash check,
   batch/panel/direction defaults, 1:2:4 weights and stratified draws, p75 shift
   measurement script, docs.
5. Verification routine: `make norm`, `make re`, `make test`, `setup_and_tune.sh`,
   pytest.

**Phase B: Kaggle waves**

| Wave | Notebooks | Content | Output |
|---|---|---|---|
| 0: probe | 2 | (a) timing: 5 SPSA iterations per group at the T2 sizes, plus one sweep pass per group; (b) p75 shifts and references per size, then an A/A of the 10k val comparison (defaults vs defaults) | s/iteration → iteration counts; new `SGM_SHIFTS`/`REFERENCES` (committed); noise floor of the comparison |
| 1: recalibration | 4 (+1) | work-model calibration, 4 seeds, on the Phase A code; optional 5th: S1 alone (old vs new coordinate) on val | averaged `calibration/work_calibration.model.json` |
| 2: sweeps | 5 | `math7` (polynomials, multiplier), `math8` (multiplier), `math9`, `effective-depth`, `prune-method` + `prune-priority` | sweep winners, applied after analysis |
| 3: SPSA | 5 | `--size 7/8/9` from the wave-2 defaults; second seeds for s8 and s9 | SPSA winners, analysed with `analyze_spsa_runs` |
| 4: confirmation | 1–3 | final defaults vs `main` on the 10k val subset **and** the untouched `benchmark` split | merge decision |

Waves 2 and 3 can be repeated from the new defaults as long as the gains on val
stay above the wave-0 noise floor.

---

## Decisions so far

- Q3: the selected method runs only on its top-level lines.
- Q4: a threshold multiplier for le7 (polynomial) and s8; s9 is the reference.
- Q5: le7 sizes weighted 1:2:4.
- Q6 / batches: SPSA 1024 / 512 / 256, sweeps 2^14 / 2^13 / 2^12, 8 directions.
- Shifts: 75th percentile per size.

## Open questions

- **Q1 – priority signal.** Reading A (time since the method last ran on the
  line, in multiples of the period) or reading B (an entropy ladder above
  today's gate)?
- **Q2 – never-run lines (reading A only).** Level 0 (neutral, proposed) or
  level 2 (a method whose gate just opened gets one immediate pass)?
