# Replaced methods

_What the rewrite for v2.0.0 replaced, and why. How the solver works now is in
[how-it-works.md](../how-it-works.md)._

## What was removed

| Removed | Why |
|---|---|
| Value probing and the scheduled pass (`PROBE_*`, `CP_LINE_*`, `CP_PERIOD_*`) | The clue checks on both lines of a cell removed everything these probes could. Trying a guess in full removes more, but costs more than it saves ([solver-speedups.md](solver-speedups.md#refuting-weak-guesses-early)). |
| Line tables, the exact position-set DP and its interval relaxation | The one-word relaxation replaces all three. |
| The clue-bound check and its entropy thresholds (`CHECK_MIN_ENTROPY_*`) | A check is now cheap enough for every changed line. |
| Line entropies | Open cells score as well. |
| Effective depth, warps and depth schedules | No setting that depends on the depth was faster ([solver-speedups.md](solver-speedups.md)). |

## Kinds of clue checks

Time per line and nodes, on up to 400,000 lines that the solver checks on 5,000
validation puzzles per size. The old kernels ran on the same lines:

| Size | Exact DP | Line table | Interval relaxation | One word (now used) | Nodes, exact support | Nodes, this |
|---|---|---|---|---|---|---|
| 5 | 116 ns | 45 ns | 258 ns | 46 ns | 1.62 | 1.63 |
| 6 | 265 ns | 78 ns | 403 ns | 58 ns | 3.74 | 3.83 |
| 7 | 445 ns | 141 ns | 488 ns | 62 ns | 7.79 | 8.07 |
| 8 | 883 ns | (covers 54%) | 612 ns | 78 ns | 13.5 | 14.1 |
| 9 | 1623 ns | none | 756 ns | 85 ns | 21.3 | 22.6 |

Nodes are geometric means of the solver with either kind of support. The table
is from round 2 of [solver-speedups.md](solver-speedups.md), when a check covered
the whole line and tried every place of the tallest building.
