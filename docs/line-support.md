# Propagation: singles and clue checks

## The candidates

A candidate says that a digit may stand in a cell. It has a column, a row and a
digit, and a node (`t_node_state`) stores it as one bit in three views:

| View | Layer | A spot in the layer | A spot with one candidate left |
|---|---|---|---|
| `COLUMN` | column | digit and row | the digit has one place in the column |
| `ROW` | row | digit and column | the digit has one place in the row |
| `DIGIT` | digit | row and column | the cell has one digit left |

A layer of 8 x 8 spots is one 64-bit word. For size 9 its last row and column, 17
spots, are its border. The borders of the three views share a fourth word.

The node also has the spots that are not placed yet. Placing a candidate removes
those it rules out from its own layer of each view, and its spots from the
unplaced ones. Other layers may keep candidates at these spots. They are
**outdated** and never used: a reader masks a layer with the unplaced spots
(`layer_rows.h`), or only uses its result at such spots (`singles.c`). Only a
solution is stored without a mask, as the maps of the digits in a full grid have
no outdated candidates left.

## Propagation

`propagate` alternates two steps until nothing changes:

- **Singles** (`singles.c`). Adding up the layers of a view, with one bit for
  "at least one" and one for "at least two", finds all of its spots with a single
  candidate at once. A spot with none is a contradiction. The layers of the
  singles are read off as binary numbers, also for all spots at once.
- **Clue checks** (`line_check.c`, `clue_check.h`). The clues of the lines that
  changed rule out digits, all lines in one batch. That may create singles and
  change other lines. A line's layer in its own view is just what a check needs
  as input.

A line is only checked when its **tallest building is placed**. That building
hides everything behind it, so it splits the line into two sides, and each clue
only concerns its own side. Before that, a clue rarely rules out more than it did
on the empty line, which the root has taken care of.

Each clue is checked against its side on its own, and skipped if

- the line gained no building since its last check, or
- the clue is **settled**: however the side is filled, the clue can no longer
  rule out anything. It then stays closed for the rest of the subtree. A clue of
  1 is settled from the start, as it only says where the tallest building is, or
- the side has a single cell, which always meets the only clue it can have, 2, or
- only the tallest building is placed and the clue is `CHECK_WAIT_CLUE` (3) or
  more. Most of these checks find nothing: a clue of 4 with 8 cells before the
  tallest building rules out something in 2% of the checks. The next building
  in the line brings the check back, so a complete line is always checked.

A building placed on one side also takes its digit from the other side, so both
clues are checked again. The order within a batch makes no difference.

## Counting the work

Three counts describe the size of a search. They are deterministic and reported
by every build: in the native result, the Python interface, the command line and
the web interface.

| Field | Command line | Counts |
|---|---|---|
| `nodes` | Nodes visited | guesses, and the root |
| `clue_checks` | Clue checks | clues checked against their side of a line |
| `cells_checked` | Cells checked | the cells of these sides |

They replace the total and main nodes of earlier versions. The guesses that the
lookahead of a restart tries at the root count as nodes, too; searches of fewer
than `SEARCH_RESTART_NODES` (40) guesses have none. What happens inside a node
is singles, which are cheap, and clue checks: about 5 per node with 5 cells each
at size 9. The time of a check grows with its cells. Compare `cells_checked` as
well as `nodes` when a change is meant to make the search smaller; a rule that
saves nodes by more propagation gains nothing.

## The relaxation

A check asks which digits the cells of a side can hold so that the clue is met.
The exact answer needs the set of buildings already used, which is up to 256 sets
at size 9. The solver keeps less:

1. Walk from the clue to the tallest building. All that is remembered of the
   cells passed is the tallest building so far and how many are visible.
2. If every walk ends with the right count, the clue is settled. If none does,
   it is a contradiction.
3. Otherwise walk back and keep, for each cell, the digits that lie on a walk
   ending with the right count. This costs about twice as much as the walk
   there, so step 2 pays although it is a jump that is hard to predict.

A state is a pair (tallest, count). With the tallest building left out there are
at most 8 × 8, so a set of states is one 64-bit word, and one step along the line
is a few shifts. The cost does not depend on how many permutations are left.

The price: the used buildings are forgotten, so a walk may use one twice. The
result can keep a digit that no permutation has. It never drops one that some
permutation has, and a line with one candidate per cell is checked exactly.
`tests/c/line_check_harness.c` compares it with an independent state-by-state
version and with all permutations.

Time per line and nodes, on up to 400,000 lines that the solver checks on 5,000
validation puzzles per size. The old kernels ran on the same lines:

| Size | Exact DP | Line table | Interval relaxation | This relaxation | Nodes, exact support | Nodes, this |
|---|---|---|---|---|---|---|
| 5 | 116 ns | 45 ns | 258 ns | 46 ns | 1.62 | 1.63 |
| 6 | 265 ns | 78 ns | 403 ns | 58 ns | 3.74 | 3.83 |
| 7 | 445 ns | 141 ns | 488 ns | 62 ns | 7.79 | 8.07 |
| 8 | 883 ns | (covers 54%) | 612 ns | 78 ns | 13.5 | 14.1 |
| 9 | 1623 ns | none | 756 ns | 85 ns | 21.3 | 22.6 |

Nodes are geometric means of the solver with either kind of support. The table
is from round 2 of [solver-speedups.md](experiments/solver-speedups.md), when a check covered
the whole line and tried every place of the tallest building.

## The root

The clues of an empty line rule out digits by position alone. The same check
finds them, once for each place of the tallest building (`clue_tables.c`). These
masks are tabulated per size, combined with the givens, and followed by
the same propagation as every other node. Contradictory givens and clues are
found there or by the search.

## Branching

A line scores

    (open cells) + failure_weight × (failures) − clue_weight × (sum of its clues)

where a failure is a check that found the line impossible, or a choice in the
line that led to a contradiction at once.
`select_choice` (`node_selection.c`) then takes

1. the line with the highest score, among those whose clues are not yet sure to
   be met if any is left,
2. its tallest building that is not placed, as tall buildings decide what is
   visible,
3. the cell for it with the least

       (digits left) + distance_weight × (steps to the clue that is open)

   and among equals the one whose other line scores best. With few digits left
   the guess is most likely right. A tall building near the clue hides most of
   the line, so the clue is settled early and later checks have fewer cells. If
   both clues of the line are open the distances add up to the same everywhere,
   so only the digits count, as when both are settled.

`SEL_FAILURE_WEIGHT_*` (0.2), `SEL_CLUE_WEIGHT` (0.1) and `SEL_DISTANCE_WEIGHT`
(1.25) are the tuning parameters of the choice. Average times are within about 1% for
failure weights from 0.1 to 0.3, clue weights from 0.05 to 0.2 and distance
weights from 1 to 3. At size 9 the search takes 3% longer
without failures and 4% longer without clues, and single puzzles take many times
longer: the failures lead the search back to the lines that contradict an early
choice.

All lines are scored, and masked afterwards, without a jump per line. The part
of the score that does not depend on the node is kept in `run.line_scores`, so
further terms that depend on the puzzle or the search so far cost nothing here.

After the chosen digit fails, it is removed from the cell and the node is
propagated and a new choice is made, so the next choice may be in another cell.

## Restarts

An early guess that proves wrong late can make a search very large. So a search
that takes `SEARCH_RESTART_NODES` (40) guesses without a solution starts again at
the root (`restarts.h`). It may take twice as many for each of the lowest
`SEARCH_RESTART_LEVELS` (2) levels it has come back to, and twice as many in each
further attempt. After the first solution there are no restarts. The next
attempt starts with what was learned:

- The lines keep their failures, so the search guesses differently.
- The **lookahead** (`lookahead.h`) tries the digits of root cells that have few
  left, one guess and one propagation each. Digits that fail are removed, and so
  are candidates that all other digits of the cell rule out.
- The **kept path** (`kept_path.h`) is a copy of the nodes given up. Where the
  search meets the same first guesses again, it takes over all that was ruled out
  below them.

## What was removed

| Removed | Why |
|---|---|
| Value probing and the scheduled pass (`PROBE_*`, `CP_LINE_*`, `CP_PERIOD_*`) | The clue checks on both lines of a cell removed everything these probes could. Trying a guess in full removes more, but costs more than it saves ([solver-speedups.md](experiments/solver-speedups.md#refuting-weak-guesses-early)). |
| Line tables, the exact position-set DP and its interval relaxation | The one-word relaxation replaces all three. |
| The clue-bound check and its entropy thresholds (`CHECK_MIN_ENTROPY_*`) | A check is now cheap enough for every changed line. |
| Line entropies | Open cells score as well. |
| Effective depth, warps and depth schedules | No setting that depends on the depth was faster ([solver-speedups.md](experiments/solver-speedups.md)). |
