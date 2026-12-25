# Propagation: singles and line support

A node of the search holds the candidates of every cell and, for each line and
digit, the places left (`t_node_state`). `propagate` empties two queues:

- **Singles** (`singles.c`). A cell with one digit left, or a digit with one
  place left in a line, is placed. This removes the digit from the rest of the
  row and column and may create more singles.
- **Line support** (`line_support.c`, `line_sweep.c`). Every clued line that
  changed is queued once. Its clues then rule out digits, which may change more
  lines.

Both run until nothing is left to do. A line that did not change is never
checked again: line support would find nothing new.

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

Nodes are geometric means of the new solver with either kind of support.

## Closed lines

Some lines cannot violate their clues any more, whatever completes them. They
are dropped from the open lines for the rest of the subtree, and later changes
do not queue them.

## The root

The clues of an empty line rule out digits by position alone: with clue c, the
cell k places from the edge holds at most n − c + 1 + k. These masks are
tabulated per size (`size_tables.c`), combined with the givens, and followed by
the same propagation as every other node. Contradictory givens and clues are
found there or by the search.

## Branching

`select_choice` scores every open digit of every open cell. For both lines of
the cell it adds

    weight × (candidates left in the line) + failure_weight × (failures of the line) − (places left for the digit)²

and takes the best score. `weight` (`SEL_CANDIDATE_WEIGHT_*`, 1.4) and
`failure_weight` (`SEL_FAILURE_WEIGHT`, 1) are the only tuning parameters. The
square is fixed: average times are within 5% for exponents from 1 to 2.2, and
the size 9 tail is best at 2. Negative exponents and a
lexicographic order, which prefer a digit that is tight in one line over one that is
tight in both, took 3% to 11% longer at size 9 and up to 10% longer at size 8. The failures count how often propagation found the
line impossible, up to the count at which the 16-bit scores could overflow
(`selection_weights.c`; 142 at size 9 with the default weights). They lead the search back to the lines that contradict
an early choice; without them that contradiction is found again and again
below it. A size 9 puzzle that took 352 ms without this term takes under 2 ms.

After the chosen digit fails, it is removed from the cell and the node is
propagated and scored again, so the next choice may be in another cell.

## What was removed

| Removed | Why |
|---|---|
| Value probing and the scheduled pass (`PROBE_*`, `CP_LINE_*`, `CP_PERIOD_*`) | Line support on both lines of a cell removes everything a probe can. |
| Line tables, the exact position-set DP and its interval relaxation | The one-word relaxation replaces all three. |
| The clue-bound check and its entropy thresholds (`CHECK_MIN_ENTROPY_*`) | Line support is now cheap enough for every changed line. |
| Line entropies | Candidate counts score as well. |
| Effective depth, warps and depth schedules | No setting that depends on the depth was faster ([solver-speedups.md](solver-speedups.md)). |
