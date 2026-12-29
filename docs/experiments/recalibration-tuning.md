# Recalibration and retuning, December 2026

_Historical. The warps, schedules and all parameters named here were removed
later ([solver-speedups.md](solver-speedups.md)), and the work model was fitted
anew._

This change updates the work model, the parameter defaults tuned against
it, and the `-s 2` SGM shifts and references of the tuning objective
(`spsa_metrics.SGM_SHIFTS`, `tuning_objective.REFERENCES`)
([spsa-workflow.md](../development/spsa-workflow.md), "Objective"). It changes no
solver code. The solver structure comes from the
pruning-schedule change (since removed, see [solver-speedups.md](solver-speedups.md)) and the tools from the
tuning-tools change. The workflow is in [spsa-workflow.md](../development/spsa-workflow.md)
and [scripts/kaggle](../../scripts/kaggle/README.md).

All timings below are PAR-4 SGM time in predicted work on the masked val
split. The 10k comparisons use 10,000 puzzles per size group (seed 271828);
"full val" is the whole split, about 1M puzzles per size group.

## Work model

`calibration/work_calibration.model.json` averages five Kaggle calibrations
(seeds 7441 to 7445). All ran on Intel Xeon @ 2.20 GHz, on the solver with
value probing instead of the lookahead.

- Calibration samples sizes 5 to 9, and doubles the sample for each smaller
  size (6,000 size-9 puzzles up to 96,000 of size 5). The fit weights errors
  by 1/runtime² (`weighting: relative`).
- On the pooled held-out rows, clear-ranking accuracy is 0.995 to 0.998 for
  sizes 7 to 9, and the median relative error is 0.04 to 0.08 per size.
- It replaces the average of seeds 7331 to 7335, with the same settings but
  fitted before value probing. On the same rows that model misranked 1.1 to
  1.3% of the noise-clear pairs on sizes 8 and 9 (now 0.2 to 0.5%) and
  under-predicted sizes 7 to 9 by 6 to 10%. The parameter values below were
  tuned with it, or with models before it.
- The machine factors were 0.955 to 1.005, within the seed-to-seed spread, so
  no seed was rescaled.

[work-calibration.md](../development/work-calibration.md)
describes the model and how it was averaged
(`scripts/kaggle/average_models.py`).

## Parameter values

The values come from six coordinate-sweep passes (waves 2 to 2f). Each pass
ran three seeds per mode. Winners were picked on the 10k val comparison,
with checks on the train and val tails. Between passes the grid widened from
±4 to ±2048 perturbation widths. The last three passes (2d to 2f) found no
winner at the grid edge. Several shipped values do sit on a registry bound or
on the minimum warp gap:

- `WEIGHT_CELL_CONSTR_RATIO_*` = 0.998, the maximum (see below).
- `DEPTH_WARP_0_*` and `NUM_SET_WARP_0_S9` = 0.02, the minimum.
- `NUM_SET_WARP_2_S8` and `DEPTH_WARP_2_S8` = 0.98, the maximum.
- `DEPTH_WARP_1_S9` = 0.04, the minimum gap of 0.02 above `DEPTH_WARP_0_S9`.

The warp values are not tuned points; see [Warps](#warps).

| Wave | Applied | Gain on val vs the previous defaults (s5, s6, s7, s8, s9) |
| --- | --- | --- |
| 2 | `math7/8/9`, `effective-depth`, `prune-method` | −55%, −41%, −9%, −17%, −3% |
| 2b | same modes | −3%, −10%, −14%, −10%, −4% |
| 2c | `math7/9`, `effective-depth`, `prune-method` | +6%, −19%, −10%, −17%, −15% |
| 2d | `math7/8/9`, `effective-depth`, `prune-method` | −19%, −8%, −19%, −9%, −14% |
| 2e | `math7/8/9` (with the new work model) | −6%, −12%, −13%, −15%, −25% |
| 2f | `math8/9` | s8 −3.1%, s9 −4.7% |

Some winners were left out because they hurt the heavy tails:

- (These parameters have been removed since, with the candidate cache they
  scheduled.) Much longer selection periods turn rare puzzles of about 1,000 nodes into
  70,000 to 1.8M nodes. Left out were `SEL_PERIOD_SCALE_S8` raised from 2.4
  to 6.2 and `SEL_PERIOD_SCALE_S9` from 2.2 to 2.7 (wave 2b; 328,000 and
  72,000 nodes), and two wave 2 `math9` winners that raised
  `SEL_CACHE_RESCORE_PERIOD_S9` from 3.64 (1.8M nodes on one val puzzle;
  the raised value is not recorded). Later passes did lengthen some periods
  by less: the shipped `SEL_PERIOD_SCALE_S8` is 0.94 (base 0.46, wave 2e
  0.70) and `SEL_PERIOD_SCALE_S9` 0.376 (base 2.19), both far below the
  rejected values. `SEL_CACHE_RESCORE_PERIOD_S9` is 3.88 (base and wave 2e
  3.64); since the rejected wave 2 value is not recorded, whether 3.88 is
  below it is unknown.
- The first s9 `NUM_SET` ordinate (at a quarter of the progress) was kept at
  0.95 from wave 2d on: moving it to 0.43 (wave 2d) made a few s9 train
  puzzles of about 30 nodes take up to 2.8M nodes, and 1.0 (wave 2e) doubled
  the largest s9 train case. Both experiments ran on the unsorted curve. In
  this change the ordinates are sorted ([Warps](#warps)), so that 0.95 is now
  `NUM_SET_WARP_2_S9`, and `NUM_SET_WARP_0_S9` is 0.02.
- `WEIGHT_TOTAL_SCALE_S9` sits above a cliff. All three wave 2 `math9`
  winners lowered it from 2,600 to 2,337, which turned two train puzzles of
  about 1,000 and 2,000 nodes into about 150,000; it was left out then
  (wave 2d later applied 2,337 together with other values). At the wave 2e
  value, 2,468, lowering it to 2,000 made `minimal20` puzzles take up to
  130,000 nodes, and the lower bound 1,500 millions, while at 20,000 none
  needed more than about 800. The shipped value, 2,204.85, is the wave 2f
  `math9` winner, 10% above 2,000. With all wave 2f values `minimal20`
  took 22,293 nodes in total (226,323 at the wave 2e values), and on this
  change's solver its largest puzzle takes 696 nodes (`-s 0`), so 2,204.85
  is not past the cliff on that set. Where between 2,000 and 2,204.85 the
  cliff starts, and so the margin, was not measured, and `minimal20` is a
  verification set (2 to 4 solutions per puzzle), not a sample of hard
  instances.
- `WEIGHT_CELL_CONSTR_RATIO_*` stays at most 0.998. At 1.0 the constraint
  weight is zero, and some le7 solves ran for minutes.
- `CP_LINE_MAX_ENTROPY_P1_64` is 1.0 (its upper gate is off) and frozen. The
  tuned value was 0.977. Both give the same predicted work and nodes while
  `WEIGHT_CELL_CONSTR_RATIO_S9` is 0.998, but at 0.977, lowering that ratio
  one probe width, to 0.984, makes 25 of 30,000 size 9 train puzzles time out
  at 1 s of work. At 1.0 the ratio changes SGM by 0.1 % at most down to 0.9,
  without timeouts. SPSA probes both parameters at once, so half of its probe
  pairs reached that corner. All 3,261 loss spikes of round 21 had both on
  their low side, and the timeouts gave other parameters false gradients:
  they pushed `CP_PERIOD_COEF_SCALE_P1_64` down to its trust radius in all
  five runs, although that raises the loss at the real values. With 1.0 that
  gradient is gone (0.003 % against 0.167 % of the loss between its two
  probes).
- `SEL_CACHE_COMPACT_PERIOD_S9`, `SEL_CACHE_RESCORE_PERIOD_S9` and
  `SEL_CACHE_SORT_PERIOD_S9` are all 3.88 and frozen (3.88, 3.88 and 3.86
  before). The three operations are cheapest on the same step, so equal
  periods are a sharp optimum: moving compaction or sorting alone to 3.0 or
  4.5 costs 0.2 to 0.8 % SGM on train s9. While they are equal, only their
  product with `SEL_PERIOD_SCALE_S9` matters. SPSA probes and moves each
  one on its own. All five runs of its round 23 pulled them apart, to 2.23,
  4.55 and 2.00 on average, which alone gains nothing on train s9 and costs 2.4 % on
  `size9_lvl3`. Tune `SEL_PERIOD_SCALE_S9` instead.
- The same three periods are frozen for le7 (all 7.72, unchanged) and s8 (all
  2.92). For s8, `SEL_CACHE_SORT_PERIOD_S8` was 0.29, which sorted at nearly
  every cache access. Raising it to 2.92 like the others gives −1.9 % SGM and
  −2.0 % total on 100,000 val puzzles, with no higher p99, p99.9 or maximum.
  Raising `SEL_PERIOD_SCALE_S8` as well gained 0.5 % more at most and
  thickened the tail, so it stays 0.94.

The le7 threshold multiplier `MIN_ENTROPY_SCALE_*_LE7` is a quadratic in
n − 7, floored at 0.05: the shipped values give 0.758 at n = 7, 0.548 at
n = 6 and 0.278 at n = 5, and reach the 0.05 floor below n = 5. Sizes under
5 were never sampled.

## Carried into the new pruning schedule

The sweeps ran on the old scheduler (a shared period, a period matrix and
priority levels). The new structure reuses these values as follows:

- All math, selection, effective-depth and check parameters keep their tuned
  values, except the warps ([Warps](#warps)).
- `PERIOD_COEF_*` absorb the old propagation self-wait
  `PERIOD_MATRIX_CONSTR_CONSTR` (1.72).
- The lookahead's own period starts at 1000× the old base period
  (`LA_PERIOD_COEF_*`), with value weights 1 (global) and 9 (per value). On
  the value-schedule tests this ratio was best for s8 and s9; s7 got worse
  under every setting.
- The lookahead's hard gate `PRUNE_MIN_ENTROPY_D1_*` is 0, so the period
  alone decides.
- Propagation inside probes keeps the cheap pre-wave-2f thresholds
  (`PRUNE_MIN_ENTROPY_LA_PROP_*`, `LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_*`).
  Running it at every probe cost 3 to 6× in total time and worsened p99 on
  every set. (Later sweeps kept its gate closed, and these settings were
  removed in December 2026.)
- The warps were reordered and moved into the new bounds
  ([Warps](#warps)).

## Warps

`warp_progress` (`src/c/parameters/params_effective_depth.c`) maps a
progress u in [0, 1] through the points (0, 0), (0.25, w0), (0.5, w1),
(0.75, w2) and (1, 1): each ordinate belongs to a fixed abscissa. The
sweeps tuned the three ordinates independently in [0, 1], and five of the
six triples came out non-monotone. The registry now requires
0.02 ≤ w0, w0 + 0.02 ≤ w1, w1 + 0.02 ≤ w2 and w2 ≤ 0.98, and the
shipped triples are the tuned ordinates sorted into increasing order and
moved into these limits. Sorting changes the curve, so for those five
triples the shipped curve is a point the sweeps never evaluated:

| Warp | Tuned (w0, w1, w2) | Shipped (w0, w1, w2) |
| --- | --- | --- |
| `NUM_SET` le7 | 0.251, 0.332, 0.140 | 0.140, 0.251, 0.332 |
| `NUM_SET` s8 | 1.0, 0.311, 0.482 | 0.311, 0.482, 0.98 |
| `NUM_SET` s9 | 0.95, 0.0, 0.491 | 0.02, 0.491, 0.95 |
| `DEPTH` le7 | 0.0, 0.073, 0.772 | 0.02, 0.073, 0.772 |
| `DEPTH` s8 | 0.0, 1.0, 0.879 | 0.02, 0.879, 0.98 |
| `DEPTH` s9 | 0.017, 0.003, 0.761 | 0.02, 0.04, 0.761 |

Only `DEPTH` le7 was monotone; its first ordinate moved from 0 to the 0.02
bound. The wave gains above were measured with the tuned curves on the old
scheduler. The runtime comparison of this change against its base (C
defaults against the base defaults, in the pull request) measures the
shipped values. The warps were retuned later
([Current values](#current-values-the-two-tier-schedule)).

## Current values: the two-tier schedule

The sections above record the values as first carried over. The defaults have
since been retuned on the two-tier propagation schedule
(since removed): sweep waves for every group,
the warps included, then SPSA waves up to seed 7906, then SPSA rounds 23 to
25 with equal cache periods (below). SPSA rounds 12 to 18 were undone: they gained nothing on train or
val and cost 3.4 % SGM on `size9_lvl3`.

Predicted work against the untuned defaults of the layer below (#125), same
solver, same puzzles, this work model (`scripts/kaggle/tail_check.py`):

| Set | Puzzles | SGM | Total | p99 (ms) | Max (s) | Max nodes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| train s9 (seed 2026) | 15,000 | −43 % | −38 % | 3.05 → 1.90 | 0.109 → 1.253 | 11,047 → 151,309 |
| val s5 | 4,000 | −7 % | −9 % | 0.09 → 0.05 | 0.0002 → 0.0001 | 47 → 14 |
| val s6 | 4,000 | −16 % | −18 % | 0.23 → 0.14 | 0.0006 → 0.0002 | 142 → 26 |
| val s7 | 4,000 | −28 % | −30 % | 0.55 → 0.28 | 0.0007 → 0.0006 | 97 → 85 |
| val s8 | 4,000 | −40 % | −42 % | 1.43 → 0.77 | 0.0017 → 0.0038 | 166 → 590 |
| val s9 | 4,000 | −44 % | −45 % | 2.98 → 1.65 | 0.017 → 0.010 | 2,554 → 705 |
| `size9_lvl1` | 9,864 | −53 % | −53 % | 4.10 → 2.77 | 0.029 → 0.032 | 2,567 → 4,351 |
| `size9_lvl2` | 2,216 | −53 % | −52 % | 3.86 → 3.24 | 0.006 → 0.009 | 353 → 537 |
| `size9_lvl3` | 800 | −47 % | −38 % | 3.96 → 15.76 | 0.016 → 0.029 | 150 → 668 |

No puzzle timed out (limit 10 s). The size 9 train and val p99 are better,
but the maxima on train s9, val s8 and all three calibrated sets are higher,
and `size9_lvl3` p99 is 4.0 times higher. The train s9 maximum is a single
puzzle, see below.

SPSA round 23 (5 runs of 500 iterations with this work model) gained mainly
through `SEL_PERIOD_SCALE_S9`; its other moves outside the cache periods
change train and val s9 by 0.1 % at most and are kept. With the cache periods
equal, a scan of the scale gave, against the values before it (0.27; 400,000
train puzzles, seed 99):

| `SEL_PERIOD_SCALE_S9` | SGM | Total | p99 (ms) | p99.9 (ms) | Max (s) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.27 (before) | | | 1.78 | 4.8 | 0.44 |
| 0.315 | −1.0 % | −1.1 % | 1.78 | 4.8 | 0.26 |
| 0.35 (applied) | −1.5 % | −1.5 % | 1.79 | 4.9 | 0.47 |
| 0.4 | −1.9 % | −1.6 % | 1.84 | 5.3 | 0.53 |

0.4 gains little more and starts to thicken the tail. On 60,000 val puzzles
0.35 gives −1.5 %, on `size9_lvl1` −1.8 %, on `size9_lvl2` −1.3 % and on
`size9_lvl3` +1.2 %. Sizes 5 to 8 change by 0.1 % at most. One train puzzle
(in the 15,000 above) goes from 3 ms to over 1 s and 130,000 nodes at every
scale tested from 0.33 up, and stays at 3 ms up to 0.315. None of the
400,000 takes over 1 s at any scale, so it did not decide the value.

SPSA round 24 (its selection-period moves left out, because it started from
the unequal periods) changed nothing on train or val s9. Round 25, from equal
periods, raised `SEL_PERIOD_SCALE_S9` to 0.376 in line with the scan: −0.3 %
SGM on train s9 (200,000 puzzles) and val s9 (100,000), −0.5 % on
`size9_lvl1`, and no significant change on `size9_lvl2` and `size9_lvl3`. That
scale alone gives the same gain, so SPSA finds nothing more to gain in the
other parameters here.

SPSA rounds 26 to 31 are not applied. Together they raised
`SEL_PERIOD_SCALE_S9` to 0.406 and moved the other parameters only slightly.
On the same sets they give −0.3 % SGM on train and val s9, −0.4 % on
`size9_lvl1`, −0.9 % on `size9_lvl2` and no change on `size9_lvl3`, but raise
p99.9 from 5.2 to 5.8 ms on val s9 and from 5.3 to 5.7 ms on train s9. In all
30 runs `SEL_PERIOD_SCALE_S9` had significantly more loss spikes on its high
side. With the scale kept at 0.376 the other moves gain at most 0.1 % on train
and val s9.

The values up to seed 7906 were tuned with the lookahead that value probing
replaced. They carry over: on the new solver their SGM is 0–5 % lower on every set (both
comparisons here use the previous work model). SPSA round 20 (5 runs from
these values, old solver) was not applied: on the new solver it costs 0.8 %
SGM on train s9 and 4.9 % on `size9_lvl3`.

The objective's `-s 2` shifts and references are still those measured with the
first carried-over defaults and the previous work model. The new model
predicts 6 to 10 % more work on sizes 7 to 9, so against it the shifts are
that much smaller, which hardly changes the loss. These defaults have about a
third of that p75 (size 9: 0.00092 s of work against 0.0029 s), so
re-measuring would also cut the shift of the training loss (30 × p75) to a
third and let blowups count less. Re-measure them together with the shift
scale, not on their own.

## Next

Continue SPSA on size 9 from these values with the new work model, then
sizes 8 and le7.
