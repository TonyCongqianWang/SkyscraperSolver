# Puzzle databases for tuning and calibration

Each size group has one SQLite file: `le7` (sizes 5, 6, 7), `s8` and `s9`.
A record stores a sampled Latin square and its full visibility clues; no two
squares of a file share their full clue set modulo symmetry. Each square has 100 masks that pick the clues and cells to show. The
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
from skyscraper_native import Solver
from skyscraper_tools.puzzle_data import PuzzleDatabase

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
refs take about 0.8 s, and a full pass with `iter_batches` takes about
1.8 s per million puzzles.

Additions beyond the table: `db.mask_seed`, `db.skip_count`, `db.perms(size)`
(the 8 symmetry permutations of a puzzle vector) and
`db.mask_words(ids, squares, size, needed)`, which returns the raw mask
words.

Opening a path that is not an existing file raises `FileNotFoundError`.
A file that is not a readable puzzle database of this format version (not
SQLite, corrupt, a missing table or `meta` key, another version) raises
`ValueError` with the reason, and the connection is closed.

Squares are shuffled within each split, so any prefix of `refs` is
representative. In `le7` the sizes keep the 1:5:20 ratio of
the former size 5 to 7 text dataset in every split.

## Format (version 3)

Only version 3 is readable. Version 1 stored the masks, and version 2 drew
the counts with mean 1. Opening an older file raises an error that names
its version.

- **`meta(key TEXT PRIMARY KEY, value TEXT)`:** JSON values. It holds:
  - the format version, group, sizes and `bits_per_value`;
  - the mask layout, `mask_rng` (`"splitmix64-v2"`), `mask_count`
    (`"geometric pool/20"`), `mask_rng_spec`, `mask_selection`, `mask_seed`
    and the mask distribution;
  - the Latin square sampler and its parameters, the seed and how its
    streams derive from it;
  - `generator_source_sha256` (a hash of the generator sources, see
    below) and `created_at`. The git commit is not stored, so the bytes do
    not depend on it;
  - the per-split and per-size counts;
  - the selection statistics: attempts, local skips and `mask_skips`;
  - the realised `(k_removed, k_shown)` histogram and its means.
- **`squares(id, split, size, square, clues)`,** indexed on `(split, size)`:
  - `square`: the n² values, row-major.
  - `clues`: the 4n clues of the full square in solver/CLI order: top, bottom,
    left, right, with top/bottom from column 0 and left/right from row 0.
- **`mask_skips(square_id, attempt)`,** `WITHOUT ROWID`: the attempts the
  selection rule must skip (see below). The list is short: it holds the
  rejected attempts that rule 2 below does not already skip, i.e.
  collisions with the puzzles of other squares, and collisions with an
  earlier puzzle of the same square under a symmetry that does not map the
  square onto itself.
- **Packing:** every value takes `bits_per_value = max(1, size.bit_length())`
  bits, 3 for `le7` and 4 for `s8`/`s9`. Values form one bit stream, least
  significant bit first, where bit k is bit k % 8 of byte k // 8. Unused high
  bits are zero. See `format.pack_values` and `unpack_values`.

Later per-puzzle measurements, such as node counts or work under a given
build, belong in a separate table keyed by `(square_id, mask_index)`. Version
3 has none.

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

bounded(M):   1 <= M <= 2^56. x = next word; accept x mod M if
              x < 2^64 - (2^64 mod M), else reject and take the next word
digits(b0, b1, ...):
              t = the largest prefix length with b0 * ... * b(t-1) <= 2^56;
              u = bounded(b0 * ... * b(t-1));
              d_i = u mod b_i, u = u div b_i for i < t; returns d_0 .. d(t-1)
count(pool):  k = 0; b = 20 + pool
              loop: for d in digits(b, b, b, ...):
                      if d < 20: return k        (a success)
                      k += 1; if k == pool: return pool
              (pool = 0 returns 0 and draws nothing)
pick(k, m):   deck = [0, 1, ..., m - 1]; j = 0
              while j < k: for r in digits(m - j, m - j - 1, ..., m - k + 1):
                             swap deck[j] and deck[j + r]; j += 1
              returns deck[0 .. k-1]
k_removed = count(4n);  k_shown = count(n^2)
hidden clues = pick(k_removed, 4n);  shown cells = pick(k_shown, n^2)
```

Words are consumed in that order. Unused digits of a draw are discarded,
and each call to `digits` starts a fresh draw. A uniform u over a product of
bases is equivalent to independent uniform digits, so `count` makes
independent trials that each succeed with probability 20 / (20 + pool),
and `pick` is an ordinary partial Fisher–Yates shuffle with
r uniform in [0, m − j). Packing up to 2^56 of range into one 64-bit word
needs about 4 words per mask at size 9, against about 14 for one 32-bit
draw per trial. The rejection probability per word is below 2^-8.

**Count distribution.** Each count counts the failures before the first
success, where a trial succeeds when a uniform integer in [0, 20 + pool) is
below 20. Before the cap it is geometric on {0, 1, 2, …} with
p = 20 / (20 + pool), so P(k) = p (1 − p)^k and the mean is pool / 20. The pool
is 4n clues for k_removed and n² cells for k_shown. The cap at the pool
stops the trials early, giving min(K, pool). Sampling is exact and uses
integers only (no floating point).

| Size | Clue pool | Mean k_removed | Cell pool | Mean k_shown |
| --- | --- | --- | --- | --- |
| 5 | 20 | 1.00 | 25 | 1.25 |
| 6 | 24 | 1.20 | 36 | 1.80 |
| 7 | 28 | 1.40 | 49 | 2.45 |
| 8 | 32 | 1.60 | 64 | 3.20 |
| 9 | 36 | 1.80 | 81 | 4.05 |

These means are of the drawn distribution, before deduplication. They are
5% of the pool, so the masks scale with the size, and large sizes get more
givens. Version 2 used mean 1 for both counts at every size, which made
near-empty masks frequent: the full clue set with no givens had
probability 1/4 per attempt. Repeats of it had to be redrawn, and many
squares that share a clue set collided. Since version 3, squares also have
distinct clue sets (below).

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

**Realised distribution.** Duplicate puzzles are forbidden, so the frequent
small masks are redrawn more often than large ones. That raises the stored
means a little above pool / 20. The realised histogram and means are in
`meta` (`mask_k_histogram`, `mask_k_means`) and in the generation report.
For the files in the manifest (seed 20261210, 100 masks per square):

| Size | Mean k_removed (drawn) | Realised | Mean k_shown (drawn) | Realised | Attempts per mask | mask_skips |
| --- | --- | --- | --- | --- | --- | --- |
| 5 | 1.00 | 1.35 | 1.25 | 1.70 | 1.40 | 1,506 |
| 6 | 1.20 | 1.46 | 1.80 | 2.20 | 1.23 | 262 |
| 7 | 1.40 | 1.60 | 2.45 | 2.81 | 1.15 | 23 |
| 8 | 1.60 | 1.76 | 3.20 | 3.52 | 1.10 | 0 |
| 9 | 1.80 | 1.92 | 4.05 | 4.33 | 1.07 | 0 |

Nearly all redrawn attempts repeat a mask of the same square (rule 2).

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
- **Unique clue sets:** a square is also dropped if its full clue set
  equals, modulo the same symmetries, the clue set of a square kept earlier,
  across all splits. So no two squares share the full-clue puzzle, and no
  puzzle that shows only cells (and all clues) can come from two squares;
  only masks that hide clues can still collide across squares, when the two
  clue sets differ only in hidden positions, and those land in `mask_skips`.
  The rule changes the sample: squares are uniform among those whose clue
  set has not been taken, not over all Latin squares, which favours squares
  with rare clue sets. It matters only for sizes 5 and 6: order 5 has
  161,280 Latin squares but only 12,982 clue sets modulo symmetry. The
  counts are in `meta` under `square_generation`: `duplicates_rejected`,
  `clue_sets_rejected`, and `distinct_clue_sets_without_rule` (the distinct
  clue sets among the squares the orbit rule alone would have kept).
- **Unique puzzles:** every (shown clues, givens) puzzle is unique within the
  file modulo the same symmetries (see the selection rule above).
  Generation compares puzzles by a 64-bit hash of the canonical form; a rare
  hash collision only adds a skip. `verify` regenerates every mask and
  compares the exact canonical forms.
- **Determinism:** the Latin square streams are PCG64 Generators seeded from
  `SeedSequence(seed, spawn_key=...)`. Square chains run as independent tasks,
  in parallel with `--workers`, and are consumed in order. Masks depend only
  on (seed, square id, attempt) and the skips. The same generator sources,
  seed, counts, SQLite version and `--created-at` give a byte-identical
  file, whatever the worker count, the git commit and whether or not Numba
  is installed.

## Generating and checking the files

The three files (8–12 MB each, about 31 MB in total) are committed in
`puzzle_bank/tuning_data/`, and `puzzle_bank/tuning_data_manifest.json`
records how each was made and its SHA-256. You do not need to generate them.
The generator has moved since they were made
([tuning_data_generator_relocation.json](../../../../puzzle_bank/tuning_data_generator_relocation.json)).
The current code generates the same puzzles, but each file also stores
`generator_source_sha256`, which has changed. To check the committed files, use
`verify`. To reproduce them byte for byte, see "Reproducing a file" below.

This generates new files with the same puzzles (about 25 minutes for all three
groups with 4 workers and Numba). It replaces the committed files and their
manifest entries:

```bash
pip install -r src/python/skyscraper_tools/puzzle_data/requirements.txt  # Numba, optional but much faster
for group in le7 s8 s9; do
  nice python -m skyscraper_tools.puzzle_data generate --group $group \
      --output puzzle_bank/tuning_data/$group.sqlite --workers 4 \
      --created-at 2026-12-11T00:00:00Z
done
python -m skyscraper_tools.puzzle_data info puzzle_bank/tuning_data/s9.sqlite
```

The defaults are seed 20261210 and 100,000 train, 10,000 val and 20,000
benchmark squares per group, each with 100 masks. Override them with `--seed`,
`--train`, `--val`, `--benchmark` and `--masks`. `generate` writes
`<output>.tmp`, verifies it (unless you pass `--no-verify`) and only then
replaces `<output>`. If verification fails, it prints `FAILED: …`, removes
the temporary file, exits with status 1 and leaves the old file and the
manifest untouched. On success it writes `<output>.report.json` with
timings, selection statistics, the realised histogram and the provenance
below. `verify <path>` re-runs the full check on any file. The CLI prints
`FAILED: …` and exits with status 1 for missing, corrupt or non-database
files too.

**Reproducing a file.** For each file the manifest records its group,
counts, seed, `created_at`, SHA-256, size, `generator_source_sha256` and
`command`, the generate command line with every option that affects the
bytes spelled out, `--created-at` included. To reproduce a file byte for
byte, check out any commit whose generator sources hash to the recorded
`generator_source_sha256` (`python -c "from skyscraper_tools.puzzle_data.generate
import generator_source_sha256 as h; print(h())"`), run the recorded command
from the repository root and compare the SHA-256. The SQLite library
version can in principle change the bytes, so the manifest also records
`sqlite_version`, and `numpy_version` for reference.

`generator_source_sha256` is a SHA-256 over every `*.py` file of this
package, sorted by name. Each file is named by the fixed logical path
`python_scripts/puzzle_data/<file name>`, whatever directory the package
is actually in, so moving the package keeps the hash (and the identity of
the committed databases) as long as the file names and bytes stay the same.
Each file contributes that path in UTF-8, a NUL byte, its length as an 8-byte
little-endian integer and its bytes. The README and the tests are not part
of it. The package imports nothing else from the repository, so these files
are the whole generator. The hash is over the bytes as checked out, so a
checkout that rewrites line endings (Git `core.autocrlf` on Windows) gets a
different hash.

The manifest's top-level `format_version` is the manifest's own schema
version (1); each entry records its database's `format_version`.

The entries also record `generator_commit`, for information only: squash
merges can make the commit disappear, and it is not needed to reproduce a
file. It is `git rev-parse HEAD`, with `-dirty-<diff hash>` appended if
tracked files differ from it. The diff ignores
`puzzle_bank/tuning_data_manifest.json`, which `generate` rewrites after
each group. Untracked files are not included.

`verify` regenerates every mask and checks the following:

- squares are Latin, match their clues and are unique modulo symmetry;
- puzzles are unique modulo symmetry, comparing exact canonical forms;
- the realised histogram matches `meta`;
- every skip names an existing square and lies before that square's last
  accepted attempt;
- every skip repeats a puzzle accepted earlier in id/attempt order, compared
  by hash.

A missing skip shows up as a duplicate puzzle.
