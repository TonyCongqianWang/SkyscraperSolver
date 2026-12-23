# Recalibration and retuning, December 2026

_Historical. The warps, schedules and all parameters named here were removed
later ([solver-speedups.md](solver-speedups.md)), and the work model was fitted
anew._

This change updates the work model, the parameter defaults tuned against
it, and the `-s 2` SGM shifts and references of the tuning objective
(`spsa_metrics.SGM_SHIFTS`, `tuning_objective.REFERENCES`), re-measured with
both ([spsa-workflow.md](spsa-workflow.md), "Objective"). It changes no
solver code. The solver structure comes from the
pruning-schedule change (since removed, see [solver-speedups.md](solver-speedups.md)) and the tools from the
tuning-tools change. The workflow is in [spsa-workflow.md](spsa-workflow.md)
and [scripts/kaggle](../scripts/kaggle/README.md).

All timings below are PAR-4 SGM time in predicted work on the masked val
split. The 10k comparisons use 10,000 puzzles per size group (seed 271828);
"full val" is the whole split, about 1M puzzles per size group.

## Work model

`calibration/work_calibration.model.json` averages five Kaggle calibrations
(seeds 7331 to 7335). All ran on Intel Xeon @ 2.20 GHz. Changes from the
previous model:

- Calibration samples sizes 5 to 9, and doubles the sample for each smaller
  size (6,000 size-9 puzzles up to 96,000 of size 5).
- The fit weights errors by 1/runtime² (`weighting: relative`). With the
  absolute fit, the larger sample left size-5 R² at 0.36 to 0.73, and the
  model misranked 1 to 3% of the noise-clear pairs on sizes 7 to 9.
- On the pooled held-out rows, clear-ranking accuracy is 0.995 to 0.998 for
  sizes 7 to 9. Median relative error per size is 0.04 to 0.08, down from
  0.06 to 0.43.
- The machine factors were 0.94 to 1.07, within the seed-to-seed spread, so
  no seed was rescaled.

[work-calibration.md](work-calibration.md)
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
  0.70) and `SEL_PERIOD_SCALE_S9` 0.51 (base 2.19), both far below the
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
the warps included, then SPSA waves up to seed 7906, which the defaults hold.
SPSA rounds 12 to 18 after it were undone: they gained nothing on train or
val and cost 3.4 % SGM on `size9_lvl3`.

Predicted work against the untuned defaults of the layer below (#125), same
solver, same puzzles, this work model (`scripts/kaggle/tail_check.py`):

| Set | Puzzles | SGM | Total | p99 (ms) | Max (s) | Max nodes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| train s9 (seed 2026) | 15,000 | −48 % | −50 % | 3.42 → 1.77 | 0.104 → 0.057 | 11,047 → 4,027 |
| val s5 | 4,000 | −9 % | −10 % | 0.08 → 0.05 | 0.0002 → 0.0001 | 47 → 13 |
| val s6 | 4,000 | −17 % | −19 % | 0.22 → 0.13 | 0.0006 → 0.0002 | 142 → 26 |
| val s7 | 4,000 | −31 % | −33 % | 0.56 → 0.27 | 0.0008 → 0.0005 | 97 → 85 |
| val s8 | 4,000 | −44 % | −45 % | 1.52 → 0.74 | 0.0020 → 0.0036 | 166 → 590 |
| val s9 | 4,000 | −49 % | −50 % | 3.36 → 1.46 | 0.016 → 0.011 | 2,554 → 580 |
| `size9_lvl1` | 9,864 | −59 % | −59 % | 4.57 → 2.73 | 0.029 → 0.014 | 2,567 → 1,454 |
| `size9_lvl2` | 2,216 | −58 % | −58 % | 4.42 → 2.65 | 0.006 → 0.008 | 353 → 622 |
| `size9_lvl3` | 800 | −54 % | −48 % | 4.55 → 14.79 | 0.017 → 0.025 | 150 → 554 |

No puzzle timed out. The size 9 train and val tails are better. The
calibrated hard sets trade the other way: `size9_lvl3` p99 is 3.3 times
higher, and the maxima of `size9_lvl2`, `size9_lvl3` and val s8 are higher.

The values were tuned with the lookahead that value probing replaced. They
carry over: on the new solver their SGM is 0–5 % lower on every set. SPSA
round 20 (5 runs from these values, old solver) was not applied: on the new
solver it costs 0.8 % SGM on train s9 and 4.9 % on `size9_lvl3`.

The objective's `-s 2` shifts and references are still those measured with
the first carried-over defaults. These defaults have about a third of that
p75 (size 9: 0.00092 s of work against 0.0029 s), so re-measuring would also
cut the shift of the training loss (30 × p75) to a third and let blowups
count less. Re-measure them together with the shift scale, not on their own.

## Next

Continue SPSA on size 9 from these values, then sizes 8 and le7. Recalibrate
the work model if the probe mix changes much.
