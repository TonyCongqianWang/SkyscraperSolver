# Propagation: singles and line support

## The candidates

A candidate says that a digit may stand in a cell. It has a column, a row and a
digit, and a node (`t_node_state`) stores it as one bit in three views:

| View | Layer | A spot in the layer | A spot with one candidate left |
|---|---|---|---|
| `COLUMN` | column | digit and row | the digit has one place in the column |
| `ROW` | row | digit and column | the digit has one place in the row |
| `DIGIT` | digit | row and column | the cell has one digit left |

A layer of 8 x 8 spots is one 64-bit word. For size 9 a second word holds the
last row and column of the layer; smaller sizes never touch it.

## Propagation

`propagate` alternates two steps until nothing changes:

- **Singles** (`singles.c`). Adding up the layers of a view, with one bit for
  "at least one" and one for "at least two", finds all of its spots with a single
  candidate at once. A spot with none is a contradiction. Placing a single
  (`placement.h`) removes the others of its spot in every view.
- **Line support** (`line_support.c`, `line_sweep.c`, `line_join.c`). Every
  clued line that changed is checked once, all in one batch. The clues rule out
  digits, which may create singles and change other lines. A line's layer in its
  own view is just what line support needs as input.

A line that did not change is never checked again: line support would find
nothing new. A line without open cells only has its visible buildings counted
(`full_line.c`). The order within a batch makes no difference. Skipping line
support on other lines or nodes, for example almost finished ones, was slower or
made no difference ([solver-speedups.md](solver-speedups.md#skipping-line-support)).

## The relaxation

Line support asks which digits a cell can hold in some completion of the line
that fits both clues. The exact answer needs the set of buildings already used,
which is up to 512 sets at size 9. The solver keeps less:

1. Try the line's tallest building at each of its places. It hides everything
   behind it, so each clue only concerns its own side.
2. Walk from the clue to the tallest building. All that is remembered of the
   cells passed is the tallest building so far and how many are visible.
3. Walk back and keep, for each cell, the digits that lie on a walk ending with
   the right count.

A state is a pair (tallest, count). With the tallest building left out there are
at most 8 × 8, so a set of states is one 64-bit word, and one step along the line
is a few shifts. The cost does not depend on how many permutations are left.

The price: the used buildings are forgotten, so a walk may use one twice. The
result can keep a digit that no permutation has. It never drops one that some
permutation has, and a line with one candidate per cell is checked exactly.
`tests/c/line_support_harness.c` compares it with an independent state-by-state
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
is from round 2 of [solver-speedups.md](solver-speedups.md); the relaxation has
become faster since.

## Closed lines

Some lines cannot violate their clues any more, whatever completes them. They
are dropped from the open lines for the rest of the subtree, and later changes
do not queue them. The check that finds this also skips its backward walk, as
there is nothing to remove.

A side can be settled on its own: if the tallest building has one place and every
walk to it ends with a right count, the clue removes nothing there and the walk
back is skipped. All that is lost is a digit that the forgotten used buildings
would have ruled out, which the singles find anyway.

## The root

The clues of an empty line rule out digits by position alone: with clue c, the
cell k places from the edge holds at most n − c + 1 + k. These masks are
tabulated per size (`size_tables.c`), combined with the givens, and followed by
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
3. the cell for it with the fewest digits left, where the guess is most likely
   right, and among those the one whose other line scores best.

`SEL_FAILURE_WEIGHT_*` (0.2) and `SEL_CLUE_WEIGHT` (0.1) are the only tuning
parameters. Average times are within about 1% for failure weights from 0.1 to
0.8 and clue weights from 0.05 to 0.2. At size 9 the search takes 3% longer
without failures and 4% longer without clues, and single puzzles take many times
longer: the failures lead the search back to the lines that contradict an early
choice.

All lines are scored, and masked afterwards, without a jump per line. The part
of the score that does not depend on the node is kept in `run.line_scores`, so
further terms that depend on the puzzle or the search so far cost nothing here.

After the chosen digit fails, it is removed from the cell and the node is
propagated and a new choice is made, so the next choice may be in another cell.

## What was removed

| Removed | Why |
|---|---|
| Value probing and the scheduled pass (`PROBE_*`, `CP_LINE_*`, `CP_PERIOD_*`) | Line support on both lines of a cell removes everything a probe can. |
| Line tables, the exact position-set DP and its interval relaxation | The one-word relaxation replaces all three. |
| The clue-bound check and its entropy thresholds (`CHECK_MIN_ENTROPY_*`) | Line support is now cheap enough for every changed line. |
| Line entropies | Open cells score as well. |
| Effective depth, warps and depth schedules | No setting that depends on the depth was faster ([solver-speedups.md](solver-speedups.md)). |
