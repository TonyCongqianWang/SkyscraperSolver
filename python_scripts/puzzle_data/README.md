# Puzzle databases for tuning and calibration

Each size group has one SQLite file: `le7` (sizes 5, 6, 7), `s8` and `s9`.
A record stores a uniformly sampled Latin square, its full visibility clues
and 100 random masks that pick the clues and cells to show. Every mask makes
a puzzle, and every puzzle has the generator square as a solution. The data
is not filtered by difficulty or uniqueness of the solution.

The reader needs only the standard library and NumPy. Generation also runs
without Numba, but slowly; Numba only compiles the same kernel and does not
change the output.

## Reading

```python
import numpy as np
from python_interface import Solver
from python_scripts.puzzle_data import PuzzleDatabase

with PuzzleDatabase("puzzle_bank/tuning_data/s9.sqlite") as db:   # opened read-only
    refs = db.sample("train", 9, 2000, np.random.default_rng(1))  # (2000, 2) int64
    batch = db.materialize(refs)
    result = Solver("native_fixed").solve_batch(batch.clues, givens=batch.givens,
                                                max_solutions=2)
```

| Member | Meaning |
| --- | --- |
| `db.group`, `db.sizes` | `'le7'`, `'s8'` or `'s9'`; sorted sizes present |
| `db.masks_per_square` | 100 |
| `db.meta` | the `meta` table, JSON values decoded |
| `db.count(split, size=None)` | squares in a split (`train`, `val`, `benchmark`) |
| `db.puzzle_count(split, size=None)` | squares × masks |
| `db.sample(split, size, n, rng)` | `n` refs, uniform over the puzzles of that size, without replacement; `rng` is a `np.random.Generator` |
| `db.refs(split, size, start=0, stop=None)` | refs in square order, then mask index; `start`/`stop` count puzzles, as a slice |
| `db.materialize(refs)` | a `PuzzleBatch` for refs of one size, in the order given |
| `db.iter_batches(split, size, batch_size)` | materialized batches covering `refs(split, size)` |

A ref is `(square_id, mask_index)`. `PuzzleBatch` has `size`, `refs`,
`clues` (N, 4n), `givens` (N, n²), `solution` (N, n²), `shown_clues` and
`shown_givens` (N,). The arrays are C-contiguous `uint8`, with 0 where a clue
or cell is hidden, so `clues` and `givens` go straight to
`Solver.solve_batch`. `materialize` reads all rows of a batch with one query.

Squares are shuffled within each split, so any prefix of `refs` is
representative. In `le7` the sizes keep the 1:5:20 ratio of
`dataset_generation/le7.py` in every split.

## Format (version 1)

- **`meta(key TEXT PRIMARY KEY, value TEXT)`:** JSON values. It holds the format
  version, group, sizes, `bits_per_value`, the mask layout and distribution,
  the Latin square sampler and its parameters, the seed and how streams derive
  from it, the generator commit, `created_at`, the per-split and per-size
  counts, the number of masks redrawn for uniqueness, and the realised
  `(k_removed, k_shown)` histogram.
- **`squares(id, split, size, square, clues, masks)`,** indexed on `(split, size)`:
  - `square`: the n² values, row-major.
  - `clues`: the 4n clues of the full square in solver/CLI order: top, bottom,
    left, right, with top/bottom from column 0 and left/right from row 0.
  - `masks`: 100 masks of `ceil((4n + n²) / 8)` bytes each, concatenated. Bits
    0..4n-1 mark the clues that are shown, and bits 4n..4n+n²-1 the cells
    shown as givens.
- **Packing:** every value takes `bits_per_value = max(1, size.bit_length())`
  bits, 3 for `le7` and 4 for `s8`/`s9`. Values form one bit stream, least
  significant bit first, where bit k is bit k % 8 of byte k // 8; masks use
  1 bit per entry the same way. Unused high bits are zero. See
  `format.pack_values` and `unpack_values`.

Later per-puzzle measurements, such as node counts or work under a given
build, belong in a separate table keyed by `(square_id, mask_index)`. Version
1 has none.

## How the data is generated

- **Latin squares:** the Jacobson–Matthews Markov chain is ergodic and has a
  uniform stationary distribution. Every chain starts at the cyclic square. It
  burns in for 20·n³ steps and then visits a checkpoint every 2·n³ steps,
  keeping the checkpoints that fall on proper squares. Each chain yields 100
  samples. The old cycle-switch chain is not used: it cannot leave or reach
  the squares whose symbol pairs all form single cycles, which make up 10.7%
  of order-5 squares. Waiting for the next proper square after a checkpoint
  would also bias the sample, towards squares with few intercalates.
- **Unique squares:** squares are unique within a file, across all splits,
  modulo the 8 dihedral symmetries, which also move and reverse the clue
  sides. Relabelling values is not a symmetry. A square whose canonical form
  has been seen before is dropped.
- **Masks:** k_removed and k_shown are independent and geometric on
  {0, 1, 2, ...} with P(k) = 2^-(k+1) and mean 1. They are capped at 4n and n².
  The k_removed hidden clues and the k_shown given cells are chosen uniformly
  without replacement.
- **Unique puzzles:** every (shown clues, givens) puzzle is unique within the
  file modulo the same symmetries. A mask that repeats a puzzle is redrawn, so
  only one mask per square-orbit keeps the full clue set. The realised
  distribution is therefore lighter at (0, 0) than the drawn one; both the
  resample count and the realised histogram are in `meta` and in the
  generation report. Generation detects repeats with a 64-bit hash of the
  canonical form, and a rare hash collision only causes an extra draw.
  `verify` compares the exact canonical forms.
- **Determinism:** every stream is a PCG64 seeded from
  `SeedSequence(seed, spawn_key=...)`. Square chains run as independent tasks,
  in parallel with `--workers`, and are consumed in order. Masks are drawn in
  square id order. The same seed, code, SQLite version and `--created-at`
  give a byte-identical file, whatever the worker count.

## Generating and publishing

The files are large, about 150–270 MB each, and are not committed. Write them
to the gitignored `puzzle_bank/tuning_data/` and publish them as release
assets. The command records each file's group, counts, seed, generator
commit, SHA-256 and size in `puzzle_bank/tuning_data_manifest.json`, which is
committed.

```bash
pip install -r python_scripts/dataset_generation/requirements.txt  # Numba, optional but much faster
for group in le7 s8 s9; do
  nice python -m python_scripts.puzzle_data generate --group $group \
      --output puzzle_bank/tuning_data/$group.sqlite --workers 4
done
python -m python_scripts.puzzle_data verify puzzle_bank/tuning_data/s9.sqlite
python -m python_scripts.puzzle_data info puzzle_bank/tuning_data/s9.sqlite
```

The defaults are seed 20261210 and 100,000 train, 10,000 val and 20,000
benchmark squares per group, each with 100 masks. Override them with `--seed`,
`--train`, `--val`, `--benchmark` and `--masks`. `generate` runs `verify`
unless you pass `--no-verify`, and writes `<output>.report.json` with
timings, resample counts and the realised histogram. To reproduce a
published file byte for byte, check out its `generator_commit` and pass its
seed and `--created-at` value from the manifest.
