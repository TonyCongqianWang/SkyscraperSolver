"""Read-only access to a puzzle database (stdlib sqlite3 and NumPy only)."""

from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import threading

import numpy as np

from . import masks as mask_rng
from .format import FORMAT_VERSION, SPLITS, packed_length, symmetry_permutations, unpack_values


@dataclass(frozen=True)
class PuzzleBatch:
    """Puzzles of one size, in the order of `refs`.

    clues (N, 4n) and givens (N, n*n) are C-contiguous uint8 arrays, 0 where
    hidden, ready for skyscraper_native.Solver.solve_batch(clues, givens=...).
    solution (N, n*n) is the generator square (a solution of every puzzle).
    """
    size: int
    refs: np.ndarray
    clues: np.ndarray
    givens: np.ndarray
    solution: np.ndarray
    shown_clues: np.ndarray
    shown_givens: np.ndarray

    def __len__(self):
        return self.refs.shape[0]


REQUIRED_META = ("format_version", "group", "mask_rng", "mask_seed", "masks_per_square",
                 "bits_per_value")


def _check_split(split):
    if split not in SPLITS:
        raise ValueError(f"unknown split {split!r}; expected one of {SPLITS}")


class PuzzleDatabase:
    """A puzzle database opened read-only.

    A puzzle reference is (square_id, mask_index). Within a split and size,
    puzzles are ordered by square id, then mask index.
    """

    def __init__(self, path):
        """Open path read-only.

        Raises FileNotFoundError if path is not an existing file, and
        ValueError if it is not a readable puzzle database of this format
        version (not SQLite, corrupt, missing tables or meta keys, other
        versions). The connection is closed on any error.
        """
        path = Path(path).resolve()
        if not path.is_file():
            raise FileNotFoundError(
                f"puzzle database {path} " + ("is not a file" if path.exists() else
                                              "does not exist") +
                "; generate it with python -m skyscraper_tools.puzzle_data generate")
        self.path = path
        self._lock = threading.Lock()
        self._ids = {}
        self._perms = {}
        self._connection = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True,
                                           check_same_thread=False)
        try:
            self._load()
        except sqlite3.DatabaseError as error:
            self.close()
            raise ValueError(f"{path} is not a readable puzzle database: {error}") from error
        except BaseException:
            self.close()
            raise

    def _load(self):
        path = self.path
        rows = self._query("SELECT key, value FROM meta")
        meta = {}
        for key, value in rows:
            try:
                meta[key] = json.loads(value)
            except (TypeError, ValueError) as error:
                raise ValueError(f"{path}: meta value of {key!r} is not JSON") from error
        self.meta = meta
        version = meta.get("format_version")
        if version != FORMAT_VERSION:
            raise ValueError(f"{path} has puzzle database format version {version}; this "
                             f"reader supports only version {FORMAT_VERSION}. Regenerate "
                             "it with python -m skyscraper_tools.puzzle_data generate")
        missing = [key for key in REQUIRED_META if key not in meta]
        if missing:
            raise ValueError(f"{path}: meta lacks {', '.join(missing)}")
        if meta["mask_rng"] != mask_rng.MASK_RNG:
            raise ValueError(f"{path}: unsupported mask generator {meta['mask_rng']!r}")
        try:
            self.mask_seed = int(meta["mask_seed"])
            self.masks_per_square = int(meta["masks_per_square"])
            self.bits = int(meta["bits_per_value"])
        except (TypeError, ValueError) as error:
            raise ValueError(f"{path}: malformed meta value ({error})") from error
        self.group = meta["group"]
        if self.masks_per_square < 1 or not 1 <= self.bits <= 8:
            raise ValueError(f"{path}: masks_per_square or bits_per_value out of range")
        self.sizes = sorted(size for (size,) in self._query(
            "SELECT DISTINCT size FROM squares"))
        if any(not isinstance(size, int) or size < 1 or size.bit_length() > self.bits
               for size in self.sizes):
            raise ValueError(f"{path}: bits_per_value is too small for the stored sizes")
        skips = self._query("SELECT square_id, attempt FROM mask_skips")
        self.skip_count = len(skips)
        self._skips = np.sort(mask_rng.skip_codes(
            [row[0] for row in skips], [row[1] for row in skips])) if skips else \
            np.empty(0, dtype=np.uint64)

    def _query(self, sql, parameters=()):
        with self._lock:
            return self._connection.execute(sql, parameters).fetchall()

    def close(self):
        self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _square_ids(self, split, size):
        _check_split(split)
        key = (split, int(size))
        if key not in self._ids:
            rows = self._query("SELECT id FROM squares WHERE split = ? AND size = ? ORDER BY id",
                               key)
            self._ids[key] = np.array([row[0] for row in rows], dtype=np.int64)
        return self._ids[key]

    def count(self, split, size=None):
        """Number of squares in split (of the given size)."""
        if size is not None:
            return int(self._square_ids(split, size).size)
        return sum(self.count(split, n) for n in self.sizes)

    def puzzle_count(self, split, size=None):
        return self.count(split, size) * self.masks_per_square

    def _refs_for(self, ids, positions):
        positions = np.asarray(positions, dtype=np.int64)
        refs = np.empty((positions.size, 2), dtype=np.int64)
        refs[:, 0] = ids[positions // self.masks_per_square]
        refs[:, 1] = positions % self.masks_per_square
        return refs

    def sample(self, split, size, n, rng):
        """n puzzle refs drawn uniformly without replacement from split/size."""
        ids = self._square_ids(split, size)
        total = ids.size * self.masks_per_square
        if not 0 <= n <= total:
            raise ValueError(f"cannot sample {n} of {total} puzzles")
        return self._refs_for(ids, rng.choice(total, size=n, replace=False))

    def refs(self, split, size, start=0, stop=None):
        """Puzzle refs [start:stop] of split/size: by square order, then mask index.

        start and stop count puzzles and follow Python slice rules.
        """
        ids = self._square_ids(split, size)
        positions = range(ids.size * self.masks_per_square)[start:stop]
        return self._refs_for(ids, np.arange(positions.start, positions.stop,
                                             dtype=np.int64))

    def iter_batches(self, split, size, batch_size):
        """Materialized batches covering every puzzle of split/size in refs order."""
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        total = self.puzzle_count(split, size)
        for start in range(0, total, batch_size):
            yield self.materialize(self.refs(split, size, start, start + batch_size))

    def perms(self, size):
        if size not in self._perms:
            self._perms[size] = symmetry_permutations(size)
        return self._perms[size]

    def _fetch(self, ids):
        """(size, squares (U, n*n), full clues (U, 4n)) for sorted unique ids."""
        fetched = self._query(
            "SELECT id, size, square, clues FROM squares "
            "WHERE id IN (SELECT value FROM json_each(?)) ORDER BY id",
            (json.dumps(ids.tolist()),))
        if len(fetched) != ids.size:
            missing = sorted(set(ids.tolist()) - {row[0] for row in fetched})
            raise KeyError(f"unknown square ids: {missing[:10]}")
        sizes = {row[1] for row in fetched}
        if len(sizes) > 1:
            raise ValueError(f"refs mix sizes {sorted(sizes)}")
        if not fetched:
            raise ValueError("refs must not be empty")
        size = sizes.pop()
        clue_count, cell_count = 4 * size, size * size
        squares = unpack_values(
            np.frombuffer(b"".join(row[2] for row in fetched), dtype=np.uint8).reshape(
                ids.size, packed_length(cell_count, self.bits)), self.bits, cell_count)
        clues = unpack_values(
            np.frombuffer(b"".join(row[3] for row in fetched), dtype=np.uint8).reshape(
                ids.size, packed_length(clue_count, self.bits)), self.bits, clue_count)
        return size, squares, clues

    def mask_words(self, ids, squares, size, needed):
        """Regenerate the first needed[i] masks of squares ids[i].

        Returns (owner, mask_index, attempt, words) ordered by owner and mask
        index; words are (rows, ceil(L/64)) uint64 with mask bit i in bit
        i % 64 of word i // 64.
        """
        return mask_rng.accepted_masks(self.mask_seed, ids, squares, size, needed,
                                       self._skips, self.masks_per_square, self.perms(size))

    def materialize(self, refs):
        """Build the clue/given/solution arrays for refs, which share one size.

        Only the masks of the referenced squares are regenerated, up to the
        largest mask index requested for each.
        """
        refs = np.asarray(refs, dtype=np.int64)
        if refs.ndim != 2 or refs.shape[1] != 2:
            raise ValueError("refs must have shape (N, 2)")
        if refs.size and (refs[:, 1].min() < 0 or refs[:, 1].max() >= self.masks_per_square):
            raise ValueError("mask index out of range")
        ids, rows = np.unique(refs[:, 0], return_inverse=True)
        rows = rows.reshape(-1)
        size, squares, full_clues = self._fetch(ids)
        clue_count, cell_count = 4 * size, size * size
        needed = np.zeros(ids.size, dtype=np.int64)
        np.maximum.at(needed, rows, refs[:, 1] + 1)
        owner, index, _, words = self.mask_words(ids, squares, size, needed)
        position = np.full((ids.size, self.masks_per_square), -1, dtype=np.int64)
        position[owner, index] = np.arange(owner.size)
        shown = mask_rng.words_to_bits(words[position[rows, refs[:, 1]]],
                                       clue_count + cell_count)
        solution = np.ascontiguousarray(squares[rows])
        clues = np.where(shown[:, :clue_count], full_clues[rows], 0).astype(np.uint8)
        givens = np.where(shown[:, clue_count:], solution, 0).astype(np.uint8)
        return PuzzleBatch(
            size=size, refs=refs.copy(), clues=np.ascontiguousarray(clues),
            givens=np.ascontiguousarray(givens), solution=solution,
            shown_clues=shown[:, :clue_count].sum(axis=1, dtype=np.uint8),
            shown_givens=shown[:, clue_count:].sum(axis=1, dtype=np.uint8))
