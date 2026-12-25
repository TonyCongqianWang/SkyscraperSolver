# Puzzle bank

The bank v3 has uniquely solvable puzzles of sizes 4–9 in 50 difficulty levels.
It is made by `generate.py` and stored in two SQLite files:

- `puzzle-bank-v3-training.sqlite`: public, used by the website
- `puzzle-bank-v3-multiplayer.sqlite`: private

Neither is in the repository. No solution, in any orientation, is in both.

## Difficulty

The levels are Easy 1–10, Medium 1–10, Hard 1–10 and Extreme 1–20, named
`easy_1` to `extreme_20`. They grade the work that this solver needs to find the
solution and prove it unique. They are not tested with people.

`levels.py` defines the rating `work_points_v1`:

    points = 30 constraint_check_call + 7 constraint_check_cell
           + 112 selection_call + 10 selection_cell
           + 17 (assignment - n²) + 35 domain_invalidation

One point was about a nanosecond in the work model from which the weights were
taken. Setup, storing the solution and placing each cell once are needed for
every board of a size, so they do not count. The same level therefore means the
same extra work at every size. A puzzle gets the geometric mean over its eight
rotations and reflections.

Easy 1 has at most 500 points. From level to level the limit grows by a factor of

| Easy | Medium | Hard | Extreme |
|---|---|---|---|
| 1.2 | 1.2 | 1.25 | 1.25 |

Extreme 20 starts above 10,322,956 points and has no upper limit. Small sizes do
not reach the hard levels.

The weights and limits are part of the bank. A new calibration of the work model
does not change them. Points also depend on the solver: the file stores the commit
that rated it, and later solvers can need a different amount of work.

## Rules

- Every puzzle has exactly one solution, at least `n` clues, and at most 70% of
  its cells given.
- A solution can have several puzzles. Two of them differ in at least `n` shown
  items, and neither shows everything that the other one shows. This also holds
  after rotating or reflecting the board.
- A (size, level) with fewer than 200 puzzles in both files together is left out.

## Contents

| Size | Easy | Medium | Hard | Extreme | Hardest level | Public | Private |
|---|---|---|---|---|---|---|---|
| 4 | 13,116 | | | | Easy 8 | 3,531 | 9,585 |
| 5 | 150,000 | 55,699 | | | Medium 10 | 61,685 | 144,014 |
| 6 | 150,000 | 147,650 | 17,909 | | Hard 8 | 94,628 | 220,931 |
| 7 | 150,000 | 150,000 | 93,806 | 3,936 | Extreme 5 | 119,317 | 278,425 |
| 8 | 150,000 | 150,000 | 150,000 | 33,013 | Extreme 13 | 144,921 | 338,092 |
| 9 | 150,000 | 150,000 | 150,000 | 127,794 | Extreme 20 | 173,379 | 404,415 |

The band columns count both files together. In total there are 597,461 public and
1,395,462 private puzzles. The smallest level has
208 puzzles in both files together.

## Generation

```sh
python -m skyscraper_native.build
export PYTHONPATH=src/python
python -m skyscraper_tools.puzzle_bank.generate run --output scratch/bank_v3
python -m skyscraper_tools.puzzle_bank.generate verify \
  scratch/bank_v3/puzzle-bank-v3-training.sqlite
```

`puzzle_bank/bank_v3.json` has the seed and the quotas. `puzzles` is the number
wanted in each level of a size. The result does not depend on `--workers`. A
finished size is kept, so an interrupted run continues with the next one.
`verify` solves and rates every puzzle again and checks the rules above. It needs
the solver version of the rating; with other versions use `--no-ratings`.

1. `sample` draws random Latin squares (Jacobson–Matthews), shows some clues and
   hides whatever is not needed. For the easier levels it then shows more again,
   as many items as the levels that still need puzzles call for.
2. `search` starts from the hardest of many such puzzles. It repeatedly hides one
   item, repairs the puzzle with others and mostly keeps harder results. The
   rarest levels come from here, and they aim for `rare_puzzles` instead. Several
   puzzles of one search are related, within the rules above.

The puzzles are not a uniform sample of all puzzles of a level.

## File

The tables `meta` and `squares` and the packing are those of the
[tuning databases](../puzzle_data/README.md). Those draw their masks from a seed;
the masks here are selected, so the table `puzzles` stores them:

| Column | Content |
|---|---|
| `square_id`, `mask_index` | the puzzle's reference |
| `mask` | `4n + n²` bits: the shown clues, then the shown cells |
| `level` | index in `meta.levels` |
| `points` | the rating |
| `nodes`, `clue_checks`, `cells_checked` | search counts in the stored orientation |

```python
import numpy as np
from skyscraper_tools.puzzle_bank.database import PuzzleBank

with PuzzleBank("scratch/bank_v3/puzzle-bank-v3-training.sqlite") as bank:
    print(bank.counts()[9])
    refs = bank.sample(9, 100, np.random.default_rng(1), "hard_3")
    batch, ratings = bank.materialize(refs)  # batch.clues, batch.givens, batch.solution
```

## Website and releases

`release_assets.py` stages the public banks from a data release, and
`export_api_metadata.py` writes the JSON files of the website. See the
[website README](../../../../web/README.md). The export refuses the private file.

The website also keeps the archived banks v1 and v2. They were rated by the nodes
of the v1.0.0 solver, which needs far more of them, so their levels cannot be
compared with v3. Their generator was removed; it is in the history up to commit
`239db94`.

Tests: `python -m pytest tests/python/test_puzzle_bank.py tests/python/test_web_assets.py`.
