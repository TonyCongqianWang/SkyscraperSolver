# Pruning schedule

Before the search branches at a node it runs pruning steps. Each step runs at
most one method: visibility propagation (DP, line support on clued lines) if
it is due on any line, otherwise the D1 lookahead if it is due on any value.
Steps repeat: after any run, DP takes the next step if it is due. DP and the
lookahead can each run several times before the search branches, which it
does only once neither is due. The two methods keep separate clocks
and separate parameters, because they schedule different things: DP works on
lines, the lookahead on values across the whole grid.

Code: `prune_strat_bucket.c` (the step), `pruning_schedule.c` and
`line_potential.c` (DP), `value_lookahead.c` (lookahead).

## Parameter names

Each mechanism's parameters carry its prefix: `CP_` for the scheduled
visibility propagation (constraint propagation, DP above), `LA_` for the
lookahead and `CHECK_` for the propagation the validity check runs in the
main search after a grid operation. All are five-knot depth schedules except
the lookahead's clock share, `LA_CLOCK_VALUE_SHARE`.

| Role | CP (DP) | LA | Check | Former name |
| --- | --- | --- | --- | --- |
| Global entropy gate | `CP_MIN_ENTROPY_*` | `LA_MIN_ENTROPY_*` | `CHECK_MIN_ENTROPY_*` | `PRUNE_MIN_ENTROPY_CONSTR_*`, `PRUNE_MIN_ENTROPY_D1_*`, `PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_*` |
| Line window, lower bound | `CP_LINE_MIN_ENTROPY_*` | | `CHECK_LINE_MIN_ENTROPY_*` | `PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_*`, `PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_*` |
| Line window, upper bound | `CP_LINE_MAX_ENTROPY_*` | | `CHECK_LINE_MAX_ENTROPY_*` | `CONSTR_LOCAL_MAX_ENTROPY_*`, `MAIN_CONSTR_LOCAL_MAX_ENTROPY_*` |
| Period (CP: global tier) | `CP_PERIOD_COEF_SCALE_*` | `LA_PERIOD_COEF_SCALE_*` | | `PERIOD_COEF_SCALE_*` |
| Line period (CP: line tier) | `CP_LINE_PERIOD_COEF_SCALE_*` | | | |
| Clock share (local vs global) | | `LA_CLOCK_VALUE_SHARE` | | `SCHED_LOCAL_WEIGHT`, `LA_VALUE_LOCAL_WEIGHT`, `CP_CLOCK_LINE_SHARE` (removed) |
| Later rounds | | | `CHECK_CONT_MIN_ENTROPY_*` | `PRUNE_MIN_ENTROPY_MAIN_PROP_CONT_*` |

The former names were in use until December 2026. Winners files and run
sidecars that use them are read with the current names
(`winners_file.RENAMED_PARAMS`).

## Period

Both methods compare their progress since they last ran with a period. The
period grows as the entropy falls:

```
period = scale · ((max − rem) / rem)^0.75
```

`max` is the empty grid's entropy, `rem` the node's. `scale` is
interpolated over effective depth from five knots (`_P00`, `_P1_64`, `_P25`,
`_P50`, `_P100`; see [effective-depth.md](effective-depth.md)). A negative
period is clamped to 0, so a run that pruned nothing is never due again at
the same node.

| Method | Knots | Sweep group |
| --- | --- | --- |
| DP, global tier | `CP_PERIOD_COEF_SCALE_*` | `period-base` |
| DP, line tier | `CP_LINE_PERIOD_COEF_SCALE_*` | `period-base` |
| Lookahead | `LA_PERIOD_COEF_SCALE_*` | `lookahead-schedule` |

A per-set-cell term (`PERIOD_COEF_UNSET_*`, `LA_PERIOD_COEF_UNSET_*`) was
removed in December 2026: setting it to 0 left every benchmark set within
±0.1 %.

## Visibility propagation: two tiers

DP is scheduled in two tiers (December 2026, experiment branch
`claude/exp-cp-two-tier`):

1. **Global tier: whether DP runs at all.** DP is due only once the global
   entropy has dropped by more than the global period
   (`CP_PERIOD_COEF_SCALE_*`) since the node's global mark. The mark moves
   to the global entropy right after a DP run that executed at least one
   line; when no line passes the line tier the mark stays, so the next step
   checks the lines again. The root's mark is unset, so DP runs there.
2. **Line tier: which lines.** Among the candidate lines, DP runs on those
   whose own entropy dropped by more than the line period
   (`CP_LINE_PERIOD_COEF_SCALE_*`) since DP last ran there.

A line's entropy here is its share of the global entropy: the cell entropy
of its N cells plus the entropy of its N digits' position masks
(`sched_line_entropy`). One unit of it counts `max / max_line` in global
entropy (`max_line` the empty line's), so both periods are in the same units:
a line that loses the same share of its entropy as the grid moves its clock
as far as the global one. Every candidate the line loses lowers its entropy.

A line where line support last pruned nothing (it is idle) and whose
entropy has not changed since is never due, whatever the period: line
support depends only on the line's position masks and would prune nothing
again. After a run that pruned, the singles it forced may shrink the line
beyond what line support saw, so that line is not skipped. Every line-support
run, scheduled or from a validity check, restarts its line's clock once its
prunings and their singles are applied; only a scheduled run moves the
global mark.

The seed keeps the global knots at the tuned share-0 periods and sets the
line knots to a quarter of the best line-only (share-1) periods, an eighth of
the global ones. Against the share-0 schedule (predicted work, s9 val and
train 2026 samples of 4 000 and 15 000, lvl1–lvl3), SGM fell 3–7 % on sizes
7–9 and every level; s9 train puzzle 430 takes 4 027 nodes (0.057 s). Of the
shrink factors tried (global, line: 1 and 1, 1/2 and 1/2, 1/4 and 1/4, 1/4
and 1, 1 and 1/4, 1 and 0), the line period decides the tail: unshrunk
line periods leave puzzle 430 at 147 295 nodes whatever the global period,
a quarter of them solves it, and shrinking the global period only costs SGM.

Two SPSA waves from the seed (December 2026, 10 runs each; step caps of 1
and 0.25 perturbation widths) moved the same way: every run shortened the
global P1_64 period 2–165×, size 9 runs also shortened the global P50 period,
size 8 runs lengthened it, and `CP_MIN_ENTROPY_P1_64` rose from 37 into the
thousands. No winner beat the seed by more than 0.5 % SGM; the defaults are
the best of them (seed 7906: −0.1 to −0.5 % SGM on every set, lvl3 total
−1.9 %). Shortening the global P50 period 5× or more sends puzzle 430 back to
about 390 000 nodes, a single-puzzle cliff the SPSA loss does not see.

The two tiers replace one clock per line that mixed the global and the line
drop by a share, `CP_CLOCK_LINE_SHARE`. Neither end worked. At share 0 (global
only) the global drop made every changed line due at once: it batched the
runs, but it ran lines that had barely changed. At share 1 (line only) the
line clock alone rarely made a line due again after its first run; every
setting near the tuned periods sent s9 train puzzle 430 of the 2026 sample
from 39 to 147 295 main nodes, and shorter periods traded about 3 % SGM for
the tails. Until December 2026 the line entropy also counted the position
masks alone. Their weight is about 2 units per digit with
`WEIGHT_CELL_CONSTR_RATIO` at 0.998, so a digit counted 3 from 9 down to 3
positions, 2 at two and 0 at one: the line clock moved in steps of about
1/27 of the whole puzzle's entropy, and an idle line that lost candidates
could look unchanged and was skipped. (Before that, the line term,
`SCHED_LOCAL_WEIGHT`, was an unbounded weight added to an always-on global
term; it sat at 0 and was confounded with the period scale, and nothing
skipped unchanged lines.)

The periods grow without bound as the entropy shrinks, so a long enough
period closes DP for good. This is intended: a period is a soft gate that can
act as a hard one.

Candidate lines are open,
clued, and within the relative-entropy window: at least
`CP_LINE_MIN_ENTROPY_*` and at most `CP_LINE_MAX_ENTROPY_*`.
DP also needs a global entropy of at least `CP_MIN_ENTROPY_*`.

`CP_MIN_ENTROPY_*` is capped at 250000, like `LA_MIN_ENTROPY_*`, so that the
period decides when DP runs rather than the hard gate (December 2026). Before
the cap the P00, P25 and P50 knots sat at 1.3–2.3 M and closed DP over most
of the search; at the s9 depths where it closed, a missed earlier run meant
no DP for the rest of the search. Capping the knots at the old periods
cost 9–14 % SGM on every size; the P25 period ×24 and the P50 period ×46
(the seed: `CP_PERIOD_COEF_SCALE_P25` 139395, `_P50` 1237487) bring that
down to +1.3 % s9, +3.0 % s8, +2.3 % s7 and +3.7 % on lvl3 SGM, with the
15 000-puzzle s9 train sample at +1.1 % total and a max of 0.052 s. Longer
periods (P25 ×64, P50 ×200) blow two of those puzzles up again
(1.6–2.1 s). These blowups follow changes to when DP prunes in either
direction, not only a closed gate: a prototype that capped the period so
DP ran more often also blew one up. The P100 period
had no effect on any set and stays frozen. `SEL_PERIOD_COEF_SQRT` and
`SEL_PERIOD_COEF_INV` are frozen: the s8/s9 period sweeps pushed them to
bounds that cost le7 7.7 %, which those sweeps do not score.

At the root DP is due on every line. Line support marks a line, restarting
its clock, only after it has applied its prunings there (`process_constraint`
in `prune_check_constr.c`); a line left without any supported permutation
invalidates the node and is not marked. The prunings go through
`update_domains`, which also places the Latin singles they create, so the
mark is taken after that cascade as well: whatever the run and its singles
remove, on this line or through the crossing lines, is part of the mark and
never makes the line due again. The cascade can shrink the line beyond what
line support saw; a cell it assigns queues the line for the next round of
the same propagation, but a removal alone does not. Otherwise the line is
due again only once later reductions (line support on other lines, the
lookahead, branching) move the global entropy past the period. This is
intentional. Before
the schedules were separated, the mark came before line support ran, so a
line could become due again from the prunings line support had just made
there. Every run of line support marks its line, whether DP scheduled
it or a validity check propagated it.

## Lookahead: values

For each value `v`, the clock records the number of cells where `v` is still
a candidate and the global entropy. The value's progress is

```
s · (max / N³) · Δcandidates + (1 − s) / N · Δglobal
```

with `s = LA_CLOCK_VALUE_SHARE` in [0, 1]. `max / N³` is the empty grid's
mean entropy per candidate, and a global drop is shared among the N values.
(Until December 2026 the two terms had unbounded weights,
`LA_VALUE_LOCAL_WEIGHT` and `LA_VALUE_TOTAL_WEIGHT`.)

A run probes, in node order, every valid assignment of a due value. The
probe depths come from `g_probe_depths` (positive probes only). The clocks
of the probed values restart before the run, so its own prunings count
towards the next one. This is where the lookahead differs from DP: line
support run again on an unchanged line finds nothing new, but probes run
again after a productive lookahead can prune more. A run that pruned
nothing is not due again at the same node. Within a run, a positive probe
that reaches a valid leaf marks every assignment it fixed, the probed one and
the singles it forced, and later probes of a marked assignment in the same run
are skipped: they would pass and prune nothing. This holds at every probe depth,
D1 included (until December 2026 only deeper probes marked, to keep the D1
probe scores that branching no longer uses). The CLI summary reports lookahead
runs, probes and failed (pruning) probes. The clocks start at the empty
grid, before the givens are placed, so the givens and the singles they force
already count as progress: with givens, values can be due at the root before
DP has run. DP still takes the step wherever it is due, which at the root is
every line its gates admit. Without givens nothing has pruned before DP, so
the lookahead waits for it. `LA_MIN_ENTROPY_*` is a hard
gate on the global entropy, capped at 250000 (in entropy units, below a 9×9
root with a few givens) so that the period, not the hard gate, decides at
shallow depths.

### Line probes

Most positive depth-1 probes create no Latin single: every other candidate
of the cell keeps at least two positions in each of the cell's lines, and
every peer that loses the value keeps two candidates and two positions of
the value in its crossing line. Such a probe can only fail the clue checks
of the cell's column and row, so `line_probe` (`lookahead_line_probe.c`)
runs those two checks on the parent's domains with the cell read as holding
only its value and the peers read without it, instead of copying the node
and assigning. The outcome, the marks and the probe counters are those of
the full probe (checked on 18 000 puzzles across s7–s9 and the calibrated
size-9 sets: identical main nodes, failed probes and solutions); only the
probe node is no longer counted in `nodes visited`. The predicate is
charged as `4 · N` candidate checks. On the hard size-9 sets this removes
about 45 % of the visited nodes and 1 % of the predicted work; running the
lookahead before DP instead of after changed the predicted total by under
0.5 %, so the order stays DP first.
