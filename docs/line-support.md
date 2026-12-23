# Line support

An assignment changes the candidates of its row and column, and the singles it
forces change more lines. Every changed line is queued once (it is *dirty*).
Before the search branches, `check_node_validity` empties the queue. Each dirty
line with a clue gets one of two checks:

- **Line support:** find every candidate that occurs in some permutation of the
  line that fits both clues and the other candidates, and remove the rest. The
  removals make further lines dirty, so this runs to a fixed point.
- **Clue-bound check:** only test that the clues can still be met.

A line that did not change is never checked again: line support would find
nothing new. There is no other schedule.

## Which check

A line runs line support if the node's remaining entropy is at least
`CHECK_MIN_ENTROPY_*` (a schedule over the
[effective depth](effective-depth.md)), or if its clue pair leaves at most 128
permutations, where the table lookup costs no more than the clue-bound check. At
the root the threshold is 0. Near the leaves, singles alone finish most nodes
and line support on long permutation lists no longer pays.

## How it is computed

All three ways take the same inputs and never remove a valid candidate:

- **Line table** (`line_table.h`), sizes up to 8: lines whose clue pair leaves
  at most 3072 permutations look their support up in a table of those
  permutations. Exact.
- **Interval relaxation** (`line_interval.h`): lines with more than
  `CP_INTERVAL_MIN_WIDTH` × size candidates. It keeps the occupied interval
  instead of the occupied positions, so it can keep a candidate that has no
  support and can miss an infeasible line. Its cost depends only on the size.
- **Position-set DP** (`line_support.h`): everything else. Exact.

`CP_INTERVAL_MIN_WIDTH` is the tuning parameter between the exact and the
approximate DP. At its maximum, 9, the DP is always exact, which costs 45% more
time at size 9 and 10% at size 8; 3 costs 4% at size 9 and lengthens the tail.

The root domain (`init_root_domain`) already leaves out the candidates that a
line's clues rule out whatever the rest of the line holds, and those that clash
with the givens.

## What was removed

Until December 2026 two scheduled passes ran between the check and the
branching: visibility propagation with a global and a line clock (`CP_*`) and
value probing (`PROBE_*`), which tested one candidate against the clues of its
row and column. Once line support ran on every dirty line, neither helped:

- Without probing the solver visited the same nodes on the training puzzles
  and took between 0.8% less and 0.3% more time. Exact line support on
  both lines of a cell removes everything a probe of that cell can.
- Without the scheduled pass size 9 took 4–9% less time and sizes 5 to 8
  changed by less than 2%.
- The line windows and the threshold for later rounds (`CHECK_LINE_*`,
  `CHECK_CONT_*`) made about 1% difference in either direction.

This removed about 1,500 lines of C and half of the parameters (105 to 54).

A DP over two crossing lines at once, or over two parallel ones, was not tried.
It would prune more than iterated line support, because it sees combinations
that each line alone allows, but its state is the product of two line states.
Size 9 needs about 26 nodes (geometric mean), so there is little left to prune for that
price.
