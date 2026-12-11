"""Full consistency check and summary of a puzzle database."""

from pathlib import Path

import numpy as np

from .format import (
    GROUPS, SPLITS, canonical_words, group_bits, hash_words, is_latin, mask_bytes,
    pack_values, packed_length, puzzle_vectors, symmetry_permutations, unpack_values,
    visibility_clues,
)
from .reader import PuzzleDatabase

CHUNK = 4096


class VerificationError(Exception):
    pass


def info(path):
    """Summary: group, sizes, per-split/size counts, seed, commit, size on disk."""
    with PuzzleDatabase(path) as db:
        return {
            "path": str(db.path),
            "bytes": Path(db.path).stat().st_size,
            "group": db.group,
            "sizes": db.sizes,
            "masks_per_square": db.masks_per_square,
            "bits_per_value": db.bits,
            "squares": {split: {str(n): db.count(split, n) for n in db.sizes}
                        for split in SPLITS},
            "puzzles": {split: db.puzzle_count(split) for split in SPLITS},
            "seed": db.meta.get("seed"),
            "generator_commit": db.meta.get("generator_commit"),
            "created_at": db.meta.get("created_at"),
            "mask_resamples": db.meta.get("mask_resamples"),
        }


def _duplicates(keys):
    """Indices of rows whose key equals an earlier row's (keys: (rows, w))."""
    if not len(keys):
        return np.empty(0, dtype=np.intp)
    order = np.lexsort(keys.T[::-1])
    ranked = keys[order]
    same = (ranked[1:] == ranked[:-1]).all(axis=1)
    return np.sort(order[1:][same])


def _blobs(rows, column, width):
    data = b"".join(row[column] for row in rows)
    if len(data) != width * len(rows) or any(len(row[column]) != width for row in rows):
        raise VerificationError(f"column {column}: blob of the wrong length")
    return np.frombuffer(data, dtype=np.uint8).reshape(len(rows), width)


def verify(path, log=None):
    """Re-check a database; raises VerificationError, returns a summary.

    Checks the meta, the counts, the packing round trips, that every square
    is a Latin square whose stored clues are its visibility clues, that the
    masks have no stray bits and match the recorded (k_removed, k_shown)
    histogram, that squares are unique modulo symmetry, and that puzzles
    are unique modulo symmetry on exact canonical forms.
    """
    problems = []
    with PuzzleDatabase(path) as db:
        meta = db.meta
        group = db.group
        if group not in GROUPS:
            raise VerificationError(f"unknown group {group!r}")
        if db.bits != group_bits(group):
            problems.append(f"bits_per_value {db.bits} != {group_bits(group)}")
        if not set(db.sizes) <= set(GROUPS[group]):
            problems.append(f"sizes {db.sizes} outside group {group}")
        splits = {row[0] for row in db._query("SELECT DISTINCT split FROM squares")}
        if not splits <= set(SPLITS):
            problems.append(f"unknown splits {sorted(splits - set(SPLITS))}")
        expected = meta.get("counts", {})
        for split in SPLITS:
            for size in GROUPS[group]:
                found = db.count(split, size) if size in db.sizes else 0
                want = expected.get(split, {}).get(str(size), 0)
                if found != want:
                    problems.append(f"{split}/size {size}: {found} squares, meta says {want}")
        masks = db.masks_per_square
        summary = {"squares": 0, "puzzles": 0}
        for size in db.sizes:
            ids = np.concatenate([db._square_ids(split, size) for split in SPLITS])
            ids.sort()
            clue_count, cell_count = 4 * size, size * size
            length = clue_count + cell_count
            perms = symmetry_permutations(size)
            square_keys, puzzle_hashes = [], []
            histogram = {}
            for start in range(0, ids.size, CHUNK):
                chunk = ids[start:start + CHUNK]
                rows = db._query(
                    "SELECT id, square, clues, masks FROM squares WHERE size = ? "
                    "AND id BETWEEN ? AND ? ORDER BY id",
                    (size, int(chunk[0]), int(chunk[-1])))
                packed_squares = _blobs(rows, 1, packed_length(cell_count, db.bits))
                packed_clues = _blobs(rows, 2, packed_length(clue_count, db.bits))
                packed_masks = _blobs(rows, 3, masks * mask_bytes(size))
                squares = unpack_values(packed_squares, db.bits, cell_count)
                clues = unpack_values(packed_clues, db.bits, clue_count)
                if not np.array_equal(pack_values(squares, db.bits), packed_squares):
                    problems.append(f"size {size}: square packing does not round-trip")
                if not np.array_equal(pack_values(clues, db.bits), packed_clues):
                    problems.append(f"size {size}: clue packing does not round-trip")
                bad = np.flatnonzero(~is_latin(squares, size))
                if bad.size:
                    problems.append(f"size {size}: ids {[rows[i][0] for i in bad[:5]]} "
                                    "are not Latin squares")
                bad = np.flatnonzero((visibility_clues(squares) != clues).any(axis=1))
                if bad.size:
                    problems.append(f"size {size}: ids {[rows[i][0] for i in bad[:5]]} "
                                    "have clues that do not match their square")
                flat = packed_masks.reshape(-1, mask_bytes(size))
                shown = unpack_values(flat, 1, length).astype(bool)
                if not np.array_equal(pack_values(shown, 1), flat):
                    problems.append(f"size {size}: masks have stray padding bits")
                removed = clue_count - shown[:, :clue_count].sum(axis=1)
                given = shown[:, clue_count:].sum(axis=1)
                pairs, counts = np.unique(np.stack([removed, given], axis=1), axis=0,
                                          return_counts=True)
                for (a, b), c in zip(pairs.tolist(), counts.tolist()):
                    histogram[(a, b)] = histogram.get((a, b), 0) + c
                square_keys.append(canonical_words(squares, perms[:, clue_count:] - clue_count))
                row_of = np.repeat(np.arange(len(rows)), masks)
                vectors = puzzle_vectors(squares[row_of], clues[row_of], shown, size)
                puzzle_hashes.append(hash_words(canonical_words(vectors, perms), size))
                summary["squares"] += len(rows)
                summary["puzzles"] += len(rows) * masks
            recorded = {(a, b): c for a, b, c in
                        meta.get("mask_k_histogram", {}).get("by_size", {}).get(str(size), [])}
            if recorded != histogram:
                problems.append(f"size {size}: mask (k_removed, k_shown) histogram "
                                "differs from meta")
            keys = np.concatenate(square_keys) if square_keys else np.empty((0, 1), np.uint64)
            duplicate = _duplicates(keys)
            if duplicate.size:
                problems.append(f"size {size}: {duplicate.size} squares duplicate another "
                                f"modulo symmetry (ids {ids[duplicate[:5]].tolist()})")
            hashes = np.concatenate(puzzle_hashes) if puzzle_hashes else np.empty(0, np.uint64)
            problems += _exact_puzzle_duplicates(db, size, ids, hashes, perms)
            if log:
                log(f"  size {size}: {ids.size:,} squares checked")
    if problems:
        raise VerificationError("; ".join(problems))
    return summary


def _exact_puzzle_duplicates(db, size, ids, hashes, perms):
    """Compare exact canonical forms of the puzzles whose hashes coincide."""
    order = np.argsort(hashes, kind="stable")
    ranked = hashes[order]
    clash = np.zeros(hashes.size, dtype=bool)
    same = ranked[1:] == ranked[:-1]
    clash[order[1:][same]] = True
    clash[order[:-1][same]] = True
    positions = np.flatnonzero(clash)
    if not positions.size:
        return []
    masks = db.masks_per_square
    refs = np.stack([ids[positions // masks], positions % masks], axis=1)
    batch = db.materialize(refs)
    vectors = np.concatenate([batch.clues, batch.givens], axis=1)
    duplicate = _duplicates(canonical_words(vectors, perms))
    if not duplicate.size:
        return []
    return [f"size {size}: {duplicate.size} puzzles duplicate another modulo symmetry "
            f"(refs {refs[duplicate[:5]].tolist()})"]
