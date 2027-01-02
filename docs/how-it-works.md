# How the solver works

## The puzzle

A puzzle of size n is a grid of n × n cells. Each row and column holds every number
from 1 to n once. The numbers are the heights of buildings, and a clue at the edge
says how many of them are visible from there: a building hides all lower ones
behind it. In the row `2 4 1 3`, two buildings are visible from the left (2 and 4)
and two from the right (3 and 4).

## Overview

The solver alternates between two things:

1. **Propagation** removes candidates, the numbers that a cell can still have, that
   contradict the rules or a clue. Often that leaves a single candidate somewhere,
   which is then placed and rules out more.
2. **Search.** When propagation finds nothing more, the solver guesses: it places one
   candidate and propagates again. If that leads to a contradiction, the guess was
   wrong. It goes back, removes the candidate and propagates.

Each state of the grid on this way is a **node**. The first one, the **root**, has
only the clues and givens, and each guess leads to a new one. A complete grid
without a contradiction is a solution. If more are wanted, the solver goes back and
removes the last guess as if it had failed, so it finds each solution once and
finally all of them. The search ends when it has found enough, or when nothing is
left to try at the root.

The time depends on both parts: better propagation and better guesses mean fewer
nodes, but each node must stay cheap. Most of the solver's design is about doing
little per node, with a few operations on 64-bit words. The rest of this page goes
through the parts:

| Part | Section | Source in `src/c/core/` |
|---|---|---|
| Loop of the search | this one | `tree_search.c`, `search_steps.h` |
| Storing candidates | [The candidates](#the-candidates) | `candidates.h`, `placement.h` |
| Removing candidates | [Propagation](#propagation) | `propagation.c`, `singles.c`, `line_check.c` |
| Checking a clue | [Checking a clue](#checking-a-clue) | `clue_check.h` |
| First node | [The root](#the-root) | `root_domain.c`, `root_layers.c`, `clue_tables.c` |
| Choosing a guess | [Branching](#branching) | `node_selection.c`, `hard_selection.c`, `line_scores.c` |
| Escaping large searches | [Restarts](#restarts) | `restarts.c`, `lookahead.c`, `kept_path.c` |
| Storing solutions | [Solutions](#solutions) | `solution_storage.c`, `solution_growth.c` |

A **line** is a row or a column. **Digits** are the numbers of the grid.

## The candidates

A candidate says that a digit may be in a cell. It has a column, a row and a
digit, and a node (`t_node_state`) stores it as one bit in three views:

| View | Layer | A spot in the layer | A spot with one candidate left |
|---|---|---|---|
| `COLUMN` | column | digit and row | the digit has one place in the column |
| `ROW` | row | digit and column | the digit has one place in the row |
| `DIGIT` | digit | row and column | the cell has one digit left |

A layer of 8 x 8 spots is one 64-bit word. For size 9 its last row and column, 17
spots, are its border. The borders of the three views share a fourth word. The
four words of a layer number lie next to each other, so that they can be changed
together.

Six functions that work on many bits at once have a version with vectors and one
in plain C. They are in `src/c/core/vector/`, and the rest of the solver only
includes its `vectors.h`. All versions make the same search. `vector_level.h`
picks one when the solver is compiled:

| Target | Version |
|---|---|
| x86-64 | vectors of 16 bytes (SSE2), or of 32 bytes if the compiler may use AVX2 |
| ARM with NEON and WebAssembly with SIMD, with clang or GCC 12 | the vector types of the compiler |
| all others | plain C |

`-DSKY_VECTORS=VECTORS_NONE` asks for plain C on every target.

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
  rule out anything. It then stays closed for the rest of the subtree, or
- the side has a single cell, which always meets the only clue it can have, 2, or
- only the tallest building is placed and the clue is `CHECK_WAIT_CLUE` (3) or
  more. Most of these checks find nothing: a clue of 4 with 8 cells before the
  tallest building rules out something in 2% of the checks. The next building
  in the line brings the check back, so a complete line is always checked.

Each clue has an open bit that the search copies into child nodes. The
initial domains already enforce a clue of 1, an opposite 2 paired with
that 1, and a clue equal to the grid size. Those clues start closed.
A building placed on one side also takes its digit from the other side,
so both open clues are considered again.

A clue can close while cells are still undecided. In `5 ? ? 7 ? ? 9`,
suppose the first pair can take 1 and 2 in either order and the second
pair can take 3 and 4 in either order. Every walk sees just 5, 7 and 9.
The solver clears the bit for a clue of 3 and skips it in all descendants.

## Checking a clue

The solver can sometimes shorten a side again. Suppose a clue faces
`? ? 7 ? ? 9` and every unknown before the 9 is limited to heights 1–6.
The 7 and 9 are both visible, and the two cells between them are hidden.
Only the first two cells need a walk. This shortcut requires a fixed
building taller than every other candidate on the side, a nonempty domain
in every cell, and a height at least as large as the number of cells before
the 9. That last condition preserves the walk's rule that the tallest of
the first k buildings must be at least k.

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

What this saves over exact methods, and what it costs in nodes, is in
[replaced-methods.md](experiments/replaced-methods.md).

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

### Hard puzzles

On normal puzzles about 95% of the guesses are right, so the rule above is made
to fill the grid with few of them. On hard puzzles most guesses are in branches
that prove wrong, and it matters more to have few and small ones. The solver
takes a puzzle for hard after `SEARCH_RESTART_DEAD_ENDS` (16) dead ends, which
are guesses that lead to a contradiction at once. Few normal puzzles get there.

For the rest of the search, `select_hard_choice` (`hard_selection.c`) replaces
steps 1 and 2. It looks at the two highest digits that are not placed everywhere,
and takes the line and the digit with the highest

    (digit) − (places for it in the line) + (score without the open cells) / 5

so mostly a digit with two places, where one of two guesses is right. Step 3
stays the same.

## Restarts

An early guess that proves wrong late can make a search very large. So a search
with `SEARCH_RESTART_DEAD_ENDS` (16) dead ends and no solution starts again at the
root (`restarts.h`). Each further attempt may have four times as many as the
last. After the first solution there are no restarts. The next attempt follows
the rule for [hard puzzles](#hard-puzzles) and starts with what was learned:

- The lines keep their failures, so the search guesses differently.
- The **lookahead** (`lookahead.h`) tries the digits of root cells that have few
  left, one guess and one propagation each. Digits that fail are removed, and so
  are candidates that all other digits of the cell rule out.
- The **kept path** (`kept_path.h`) is a copy of the nodes given up. Where the
  search meets the same first guesses again, it takes over all that was ruled out
  below them.

## Solutions

A solution is a node without empty cells. With a limit the solver stores each one,
and stops at the limit. When it counts all solutions, it stores only the last one,
but adds the candidates of every solution to a common set. At the end these are the
values that each cell has in at least one solution.

## Counting the work

Three counts describe the size of a search. They are deterministic and reported
by every build: in the native result, the Python interface, the command line and
the web interface.

| Field | Command line | Counts |
|---|---|---|
| `nodes` | Nodes visited | guesses, and the root |
| `clue_checks` | Clue checks | visibility walks, excluding clues resolved directly |
| `cells_checked` | Cells checked | cells in those walks, after shortening the side |

They replace the total and main nodes of earlier versions. The guesses that the
lookahead of a restart tries at the root count as nodes, too; searches with fewer
than `SEARCH_RESTART_DEAD_ENDS` (16) dead ends have none. What happens inside a node
is singles, which are cheap, and clue checks: about 5 per node with 5 cells each
at size 9. The time of a check grows with its cells. Compare `cells_checked` as
well as `nodes` when a change is meant to make the search smaller; a rule that
saves nodes by more propagation gains nothing.
