# Puzzle bank

The bank v3 has uniquely solvable puzzles of sizes 4–9 in 50 difficulty levels.
It is made by `generate.py` and stored as SQLite files:

- `puzzle-bank-v3-training.sqlite`: public, used by the website. It can be
  generated again from `puzzle_bank/bank_v3.json`.
- `puzzle-bank-v3-multiplayer.sqlite`: private. It is generated with a random seed
  that is not stored, and has no solution of the public file in any orientation.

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

### Experimental scan cost

`Engine.scan_points(full, shown, a=..., b=...)` charges the same fixed cost
`a` per operation and `b` per cell visited. It returns the geometric mean of
the eight orientations. `Engine.scan_counts(full, shown)` returns both counts
for one orientation so different weights can be compared without solving again.

| Operation | Cells charged |
|---|---|
| Visibility walk | Cells actually walked after trimming |
| Branch selection | Width of the selected line |
| Placement other than a given | Row and column, counting the intersection once (2n − 1) |
| Removal of one candidate | One cell |

Visits count repeated scans. The placement rule estimates how far a person
might look, even if only a few candidates change. Setup, solution storage
and checks settled without a walk have no separate charge. These scores
have no human calibration or level cutoffs. The bank generator continues
to use `work_points_v1`.


## Rules

- Every puzzle has exactly one solution, at least `n` clues, and at most 70% of
  its cells given.
- A solution can have several puzzles. Two of them differ in at least `n` shown
  items, and neither shows everything that the other one shows. This also holds
  after rotating or reflecting the board.
- A (size, level) with fewer than 200 generated puzzles is left out (140 in a
  private bank).
- Sizes 4 and 5 have few solutions: 108 and about 20,000 up to rotation and
  reflection. The public file has 30% of them, the others are left to private
  banks. Of sizes 6 to 9 all generated puzzles are public.

## Contents

The public file has 1,839,324 puzzles:

| Size | Easy | Medium | Hard | Extreme | Total | Hardest level |
|---|---|---|---|---|---|---|
| 4 | 3,531 | | | | 3,531 | Easy 8 |
| 5 | 45,000 | 16,685 | | | 61,685 | Medium 10 |
| 6 | 150,000 | 147,650 | 17,909 | | 315,559 | Hard 8 |
| 7 | 150,000 | 150,000 | 93,806 | 3,936 | 397,742 | Extreme 5 |
| 8 | 150,000 | 150,000 | 150,000 | 33,013 | 483,013 | Extreme 13 |
| 9 | 150,000 | 150,000 | 150,000 | 127,794 | 577,794 | Extreme 20 |

Most levels have 15,000 puzzles, or 4,500 at size 5. The hardest levels of each
size have fewer, but at least 200 at sizes 6 to 9.

## Generation

```sh
pip install -e ".[generation]"
python -m skyscraper_native.build
bank=scratch/bank_v3/puzzle-bank-v3-training.sqlite
python -m skyscraper_tools.puzzle_bank.generate run --output scratch/bank_v3
python -m skyscraper_tools.puzzle_bank.generate verify $bank

# A private bank with 70% of the quotas
python -m skyscraper_tools.puzzle_bank.generate private --output scratch/private --public $bank
python -m skyscraper_tools.puzzle_bank.generate verify \
  scratch/private/puzzle-bank-v3-multiplayer.sqlite --public $bank
```

`puzzle_bank/bank_v3.json` has the seed and the quotas. `puzzles` is the number
wanted in each level of a size. The result does not depend on `--workers`. A
finished size is kept, so an interrupted run continues with the next one. This
needs the same settings, solver build and public file; otherwise use another
folder. With `--sizes` the file contains only the given sizes.

`verify` solves and rates every puzzle again and checks the first two rules above,
and with `--public` that no solution is in the public file. It needs the solver
version of the rating; with other versions use `--no-ratings`.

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
