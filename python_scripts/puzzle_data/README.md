# Puzzle databases for tuning and calibration

Each size group has one SQLite file: `le7` (sizes 5, 6, 7), `s8` and `s9`.
A record stores a uniformly sampled Latin square and its full visibility
clues. Each square has 100 masks that pick the clues and cells to show. The
masks are not stored: they are regenerated from a counter-based integer RNG
keyed by (seed, square id, attempt), plus a short list of attempts to skip.
Every mask makes a puzzle, and every puzzle has the generator square as a
solution. The data is not filtered by difficulty or uniqueness of the
solution.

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
`Solver.solve_batch`. `materialize` reads all rows of a batch with one query
and regenerates, vectorised in NumPy, only the masks of the referenced
squares up to the largest mask index requested. On s9, 10,000 random train
refs take about 0.4–0.5 s, and a full pass with `iter_batches` takes about
1.2 s per million puzzles.

Additions beyond the table: `db.mask_seed`, `db.skip_count`, `db.perms(size)`
(the 8 symmetry permutations of a puzzle vector) and
`db.mask_words(ids, squares, size, needed)`, which returns the raw mask
words.

Squares are shuffled within each split, so any prefix of `refs` is
representative. In `le7` the sizes keep the 1:5:20 ratio of
`dataset_generation/le7.py` in every split.

## Format (version 2)

Version 1 files, which stored the masks, are not readable. Opening one
raises an error that names the version.

- **`meta(key TEXT PRIMARY KEY, value TEXT)`:** JSON values. It holds:
  - the format version, group, sizes and `bits_per_value`;
  - the mask layout, `mask_rng` (`"splitmix64-v1"`), `mask_rng_spec`,
    `mask_selection`, `mask_seed` and the mask distribution;
  - the Latin square sampler and its parameters, the seed and how its
    streams derive from it;
  - the generator commit and `created_at`;
  - the per-split and per-size counts;
  - the selection statistics: attempts, local skips and `mask_skips`;
  - the realised `(k_removed, k_shown)` histogram and its means.
- **`squares(id, split, size, square, clues)`,** indexed on `(split, size)`:
  - `square`: the n² values, row-major.
  - `clues`: the 4n clues of the full square in solver/CLI order: top, bottom,
    left, right, with top/bottom from column 0 and left/right from row 0.
- **`mask_skips(square_id, attempt)`,** `WITHOUT ROWID`: the attempts the
  selection rule must skip (see below). In the published files, s8 and s9
  have none. le7 has 57,959, almost all of them for size 5: its 5,000
  squares have only 4,284 distinct full clue sets modulo symmetry, so the
  full-clue and one-change puzzles of squares that share a clue set
  collide, and each repeat of such an attempt is listed.
- **Packing:** every value takes `bits_per_value = max(1, size.bit_length())`
  bits, 3 for `le7` and 4 for `s8`/`s9`. Values form one bit stream, least
  significant bit first, where bit k is bit k % 8 of byte k // 8. Unused high
  bits are zero. See `format.pack_values` and `unpack_values`.

Later per-puzzle measurements, such as node counts or work under a given
build, belong in a separate table keyed by `(square_id, mask_index)`. Version
2 has none.

## Masks: generator and selection rule

A mask of a size-n square has L = 4n + n² bits. Bit i < 4n means clue i is
shown, and bit 4n + p means cell p is shown as a given. The generator is a
pure function of (seed, square_id, attempt). It uses only wrapping unsigned
64-bit integer operations, so its output is the same on every platform and
with every NumPy version. `masks.py` implements it vectorised, and
`masks.reference_mask` is a plain-Python version of the same algorithm.

```text
mix64(z):  z ^= z >> 30; z *= 0xBF58476D1CE4E5B9
           z ^= z >> 27; z *= 0x94D049BB133111EB; z ^= z >> 31
key      = mix64(mix64(mix64(seed mod 2^64) ^ square_id) ^ attempt)
word(c)  = mix64(key + (c + 1) * 0x9E3779B97F4A7C15)      c = 0, 1, 2, ...

k_removed = min(ctz(word(0)), 4n)    # ctz(0) = 64; P(k) = 2^-(k+1)
k_shown   = min(ctz(word(1)), n^2)
hidden clues: partial Fisher-Yates over [0, 4n): for j < k_removed,
              swap entries j and j + bounded(4n - j); entry j is hidden
shown cells:  the same over [0, n^2) with k_shown
bounded(m):   x = next word >> 32; accept x mod m if x < floor(2^32 / m) * m,
              else reject and take the next word
```

Words are consumed in order: the two count words first, then the clue
shuffle, then the cell shuffle.

The selection rule turns attempts into the 100 masks of a square. Try
attempt = 0, 1, 2, … in order:

1. Skip the attempt if `(square_id, attempt)` is in `mask_skips`.
2. Skip it if its mask is the image of an already accepted mask of this
   square under a symmetry that maps the square, as a grid, onto itself. The
   identity always does, so a repeated mask is skipped; nearly all squares
   have no other self-symmetry.
3. Otherwise accept it. Accepted attempts get mask indices 0, 1, … 99.

The generator and the reader run this same rule. During generation, an
attempt whose puzzle (shown clues and givens) equals, under the 8
symmetries, a puzzle accepted earlier in (square_id, attempt) order is
rejected. If rule 2 does not already reject it, it goes into `mask_skips`.
That is usually a collision with another square's puzzle, and rarely one
with the same square under a symmetry that does not fix the square.

**Realised distribution.** Both counts are drawn as geometric with mean 1,
but the stored puzzles have higher means: k_removed / k_shown are
1.44 / 1.46 for size 5, 1.39 / 1.41 for size 6, 1.37 / 1.39 for size 7,
1.36 / 1.38 for size 8 and 1.35 / 1.37 for size 9. Duplicate puzzles are forbidden, so the frequent
small masks get redrawn: the full clue set (k = 0, 0, probability 1/4) can
appear only once per square, and masks with one clue hidden or one cell
shown often repeat. About 1.4 attempts are needed per accepted mask. The
realised histogram and means are in `meta` and in the generation report.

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
- **Unique puzzles:** every (shown clues, givens) puzzle is unique within the
  file modulo the same symmetries (see the selection rule above).
  Generation compares puzzles by a 64-bit hash of the canonical form; a rare
  hash collision only adds a skip. `verify` regenerates every mask and
  compares the exact canonical forms.
- **Determinism:** the Latin square streams are PCG64 Generators seeded from
  `SeedSequence(seed, spawn_key=...)`. Square chains run as independent tasks,
  in parallel with `--workers`, and are consumed in order. Masks depend only
  on (seed, square id, attempt) and the skips. The same seed, code, SQLite
  version and `--created-at` give a byte-identical file, whatever the worker
  count and whether or not Numba is installed.

## Generating and publishing

The files are 9–12 MB each and are not committed. Write them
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
timings, selection statistics and the realised histogram. To reproduce a
published file byte for byte, check out its `generator_commit` and pass its
seed and `--created-at` value from the manifest.

The manifest's top-level `format_version` is the manifest's own schema
version (1); each entry records its database's `format_version`.

`generator_commit` is `git rev-parse HEAD`. If tracked files differ from it,
`-dirty-<diff hash>` is appended. The diff ignores
`puzzle_bank/tuning_data_manifest.json`, which `generate` rewrites after
each group, so generating several groups in a row stamps them all with the
same clean commit. Untracked files are not included in the stamp, so
generate from a clean checkout.

`verify` regenerates every mask and checks the following:

- squares are Latin, match their clues and are unique modulo symmetry;
- puzzles are unique modulo symmetry, comparing exact canonical forms;
- the realised histogram matches `meta`;
- every skip names an existing square and lies before that square's last
  accepted attempt;
- every skip repeats a puzzle accepted earlier in id/attempt order, compared
  by hash.

A missing skip shows up as a duplicate puzzle.
