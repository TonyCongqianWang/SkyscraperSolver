# Recalibration and retuning, December 2026

This change updates two things: the work model, and the parameter defaults
tuned against it. It changes no code. The solver structure comes from the
[pruning-schedule change](pruning-schedule.md) and the tools from the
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

`src/c/instrumentation/work_calibration_coefficients.h` is generated from
the model (`make generate`).

## Parameter values

The values come from six coordinate-sweep passes (waves 2 to 2f). Each pass
ran three seeds per mode. Winners were picked on the 10k val comparison,
with checks on the train and val tails. Between passes the grid widened from
±4 to ±2048 perturbation widths. The last two passes found no winner at the
grid edge.

| Wave | Applied | Gain on val vs the previous defaults (s5, s6, s7, s8, s9) |
| --- | --- | --- |
| 2 | `math7/8/9`, `effective-depth`, `prune-method` | −55%, −41%, −9%, −17%, −3% |
| 2b | same modes | −3%, −10%, −14%, −10%, −4% |
| 2c | `math7/9`, `effective-depth`, `prune-method` | +6%, −19%, −10%, −17%, −15% |
| 2d | `math7/8/9`, `effective-depth`, `prune-method` | −19%, −8%, −19%, −9%, −14% |
| 2e | `math7/8/9` (with the new work model) | −6%, −12%, −13%, −15%, −25% |
| 2f | `math8/9` | s8 −3.1%, s9 −4.7% |

Some winners were left out because they hurt the heavy tails:

- Longer selection periods (`SEL_PERIOD_SCALE_*`, `SEL_CACHE_RESCORE_PERIOD_S9`)
  turn rare 1,000-node puzzles into 70,000 to 1.8M nodes.
- `NUM_SET_WARP_0_S9` stays at 0.95. At 1.0 it doubled the largest s9 train
  case; at 0.43 a few 30-node puzzles took millions of nodes.
- `WEIGHT_TOTAL_SCALE_S9` (2,468) sits above a cliff. At 2,000 some hard
  puzzles take 130,000 nodes, and at the lower bound millions.
- `WEIGHT_CELL_CONSTR_RATIO_*` stays at most 0.998. At 1.0 the constraint
  weight is zero, and some le7 solves ran for minutes.

## Carried into the new pruning schedule

The sweeps ran on the old scheduler (a shared period, a period matrix and
priority levels). The new structure reuses these values as follows:

- All math, selection, effective-depth and check parameters keep their tuned
  values.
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
  every set.
- The warps are the tuned ordinates sorted into increasing order, at least
  0.02 apart. The registry now enforces this order.

## Next

Re-sweep the lookahead schedule (`lookahead-schedule`), `period-base` and
`prune-method` on the new structure, then the math modes. Recalibrate the
work model if the probe mix changes much.
