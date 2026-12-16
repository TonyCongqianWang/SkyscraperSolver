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
`LA_VALUE_LOCAL_WEIGHT`.

| Role | CP (DP) | LA | Check | Former name |
| --- | --- | --- | --- | --- |
| Global entropy gate | `CP_MIN_ENTROPY_*` | `LA_MIN_ENTROPY_*` | `CHECK_MIN_ENTROPY_*` | `PRUNE_MIN_ENTROPY_CONSTR_*`, `PRUNE_MIN_ENTROPY_D1_*`, `PRUNE_MIN_ENTROPY_MAIN_PROP_GRID_*` |
| Line window, lower bound | `CP_LINE_MIN_ENTROPY_*` | | `CHECK_LINE_MIN_ENTROPY_*` | `PRUNE_MIN_ENTROPY_CONSTR_PROP_LINE_*`, `PRUNE_MIN_ENTROPY_MAIN_PROP_LINE_*` |
| Line window, upper bound | `CP_LINE_MAX_ENTROPY_*` | | `CHECK_LINE_MAX_ENTROPY_*` | `CONSTR_LOCAL_MAX_ENTROPY_*`, `MAIN_CONSTR_LOCAL_MAX_ENTROPY_*` |
| Period | `CP_PERIOD_COEF_SCALE_*` | `LA_PERIOD_COEF_SCALE_*` | | `PERIOD_COEF_SCALE_*` |
| Clock weight | | `LA_VALUE_LOCAL_WEIGHT` | | |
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
| DP | `CP_PERIOD_COEF_SCALE_*` | `period-base` |
| Lookahead | `LA_PERIOD_COEF_SCALE_*` | `lookahead-schedule` |

A per-set-cell term (`PERIOD_COEF_UNSET_*`, `LA_PERIOD_COEF_UNSET_*`) was
removed in December 2026: setting it to 0 left every benchmark set within
±0.1 %.

## Visibility propagation: lines

DP is due on a line once the global entropy has fallen by more than the
period since DP last ran there. (A line-entropy term, `SCHED_LOCAL_WEIGHT`,
was removed in December 2026: it sat at 0 and no value in its range moved
the objective.) Candidate lines are open,
clued, and within the relative-entropy window: at least
`CP_LINE_MIN_ENTROPY_*` and at most `CP_LINE_MAX_ENTROPY_*`.
DP also needs a global entropy of at least `CP_MIN_ENTROPY_*`.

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
a candidate. The value's progress is

```
LA_VALUE_LOCAL_WEIGHT · (max / N³) · Δcandidates
```

`max / N³` is the empty grid's mean entropy per candidate. (A global-entropy
term, `LA_VALUE_TOTAL_WEIGHT`, was removed in December 2026: it sat at 0 and
no value in its range changed any result.)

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
gate on the global entropy; its seed is 0, which leaves the decision to the
period.
