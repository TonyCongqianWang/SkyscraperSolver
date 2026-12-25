"""The puzzle bank file: SQLite in the layout of the tuning databases (puzzle_data).

The tables `meta` and `squares` and the packing of squares and clues are those of
puzzle_data. The masks of the bank are chosen, so they cannot be generated again
from a seed: the table `puzzles` stores them with their rating.
"""
import json
from pathlib import Path
import sqlite3

import numpy as np

from skyscraper_tools.puzzle_data.format import (
    pack_values, packed_length, puzzle_vectors, unpack_values, visibility_clues,
)
from skyscraper_tools.puzzle_data.reader import PuzzleBatch
from .levels import BANDS, COUNTER_WEIGHTS, LEVELS, LIMITS, RATING

FORMAT = "skyscraper_puzzle_bank"
FORMAT_VERSION = 1
BANK_VERSION = "v3"
BITS = 4
SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE squares (
    id INTEGER PRIMARY KEY,
    split TEXT NOT NULL,
    size INTEGER NOT NULL,
    square BLOB NOT NULL,
    clues BLOB NOT NULL
);
CREATE TABLE puzzles (
    square_id INTEGER NOT NULL REFERENCES squares (id),
    mask_index INTEGER NOT NULL,
    mask BLOB NOT NULL,
    level INTEGER NOT NULL,
    points INTEGER NOT NULL,
    nodes INTEGER NOT NULL,
    clue_checks INTEGER NOT NULL,
    cells_checked INTEGER NOT NULL,
    PRIMARY KEY (square_id, mask_index)
) WITHOUT ROWID;
"""
COUNTS = ("nodes", "clue_checks", "cells_checked")


def rating_meta():
    return {"rating": RATING, "counter_weights": COUNTER_WEIGHTS, "levels": LEVELS,
            "level_limits": LIMITS, "bands": BANDS}


def write_database(path, split, sizes, meta):
    """Write a bank. sizes maps a size to (squares, owner, shown, points, counts).

    owner is the row in squares of each puzzle. Puzzles of a square keep their order.
    """
    path = Path(path)
    pending = path.with_suffix(".tmp")
    pending.unlink(missing_ok=True)
    connection = sqlite3.connect(pending)
    try:
        connection.executescript(SCHEMA)
        values = {"format": FORMAT, "format_version": FORMAT_VERSION, "bank_version": BANK_VERSION,
                  "split": split, "bits_per_value": BITS, **rating_meta(), **meta}
        connection.executemany("INSERT INTO meta VALUES (?, ?)", [
            (key, json.dumps(value)) for key, value in values.items()])
        first = 1
        for size, (squares, owner, shown, points, counts) in sorted(sizes.items()):
            packed = pack_values(squares, BITS)
            clues = pack_values(visibility_clues(squares), BITS)
            connection.executemany("INSERT INTO squares VALUES (?, ?, ?, ?, ?)", (
                (first + row, split, size, square.tobytes(), clue.tobytes())
                for row, (square, clue) in enumerate(zip(packed, clues))))
            order = np.argsort(owner, kind="stable")
            owner = owner[order]
            starts = np.searchsorted(owner, owner)
            columns = zip((first + owner).tolist(), (np.arange(owner.size) - starts).tolist(),
                          map(bytes, pack_values(shown[order], 1)),
                          np.searchsorted(LIMITS, points[order]).tolist(), points[order].tolist(),
                          *counts[order].T.tolist())
            connection.executemany("INSERT INTO puzzles VALUES (?, ?, ?, ?, ?, ?, ?, ?)", columns)
            first += len(squares)
        connection.commit()
        connection.execute("VACUUM")
    finally:
        connection.close()
    pending.replace(path)


class PuzzleBank:
    """A bank file opened read-only. A puzzle reference is (square_id, mask_index)."""

    def __init__(self, path):
        path = Path(path).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"puzzle bank {path} does not exist")
        self.path = path
        self._connection = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
        try:
            self.meta = {key: json.loads(value) for key, value in
                         self._connection.execute("SELECT key, value FROM meta")}
            if (self.meta.get("format"), self.meta.get("format_version")) != (FORMAT, FORMAT_VERSION):
                raise ValueError(f"{path} is not a puzzle bank of format version {FORMAT_VERSION}")
            self.sizes = [size for (size,) in self._connection.execute(
                "SELECT DISTINCT size FROM squares ORDER BY size")]
        except (sqlite3.DatabaseError, ValueError) as error:
            self.close()
            raise ValueError(f"{path} is not a readable puzzle bank: {error}") from error
        self.levels = tuple(self.meta["levels"])

    def close(self):
        self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def counts(self):
        """{size: {level: puzzles}} without empty levels."""
        result = {size: {} for size in self.sizes}
        for size, level, count in self._connection.execute(
                "SELECT size, level, count(*) FROM puzzles JOIN squares ON square_id = id "
                "GROUP BY size, level ORDER BY size, level"):
            result[size][self.levels[level]] = count
        return result

    def solutions(self, size):
        """The solutions of a size, as bytes with one value per cell."""
        blobs = [blob for (blob,) in self._connection.execute(
            "SELECT square FROM squares WHERE size = ?", (size,))]
        if not blobs:
            return set()
        packed = np.frombuffer(b"".join(blobs), dtype=np.uint8).reshape(len(blobs), -1)
        return {row.tobytes() for row in unpack_values(packed, BITS, size * size)}

    def refs(self, size, level=None):
        """(N, 2) references of a size, and of one level if it is given by name."""
        query = ("SELECT square_id, mask_index FROM puzzles JOIN squares ON square_id = id "
                 "WHERE size = ?")
        values = [size]
        if level is not None:
            query += " AND level = ?"
            values.append(self.levels.index(level))
        rows = self._connection.execute(query + " ORDER BY square_id, mask_index", values)
        return np.array(rows.fetchall(), dtype=np.int64).reshape(-1, 2)

    def sample(self, size, count, rng, level=None):
        """References of `count` different puzzles, drawn uniformly."""
        refs = self.refs(size, level)
        return refs[rng.choice(len(refs), size=count, replace=False)]

    def materialize(self, refs):
        """(PuzzleBatch, ratings) of references of one size, in their order.

        ratings is a dictionary of arrays: level (index), points and search counts.
        """
        refs = np.asarray(refs, dtype=np.int64).reshape(-1, 2)
        if not len(refs):
            raise ValueError("no puzzle references")
        self._connection.execute("CREATE TEMP TABLE IF NOT EXISTS wanted (row INTEGER PRIMARY KEY, "
                                 "square INTEGER, mask INTEGER)")
        self._connection.execute("DELETE FROM wanted")
        self._connection.executemany("INSERT INTO wanted VALUES (?, ?, ?)", (
            (row, *ref) for row, ref in enumerate(refs.tolist())))
        rows = self._connection.execute(
            "SELECT size, s.square, clues, p.mask, level, points, nodes, clue_checks, cells_checked "
            "FROM wanted w JOIN puzzles p ON p.square_id = w.square AND p.mask_index = w.mask "
            "JOIN squares s ON s.id = w.square ORDER BY row").fetchall()
        self._connection.rollback()
        if len(rows) != len(refs):
            raise KeyError("unknown puzzle reference")
        columns = list(zip(*rows))
        if len(set(columns[0])) != 1:
            raise ValueError("references must share one size")
        size = columns[0][0]
        edges, cells = 4 * size, size * size

        def unpack(blobs, bits, count):
            data = np.frombuffer(b"".join(blobs), dtype=np.uint8)
            return unpack_values(data.reshape(len(refs), packed_length(count, bits)), bits, count)

        solution = np.ascontiguousarray(unpack(columns[1], BITS, cells))
        shown = unpack(columns[3], 1, edges + cells).astype(bool)
        values = puzzle_vectors(solution, unpack(columns[2], BITS, edges), shown, size)
        batch = PuzzleBatch(size, refs, np.ascontiguousarray(values[:, :edges]),
                            np.ascontiguousarray(values[:, edges:]), solution,
                            shown[:, :edges].sum(axis=1), shown[:, edges:].sum(axis=1))
        return batch, dict(zip(("level", "points") + COUNTS, map(np.array, columns[4:])))
