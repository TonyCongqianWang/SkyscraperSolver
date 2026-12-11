"""Full consistency check and summary of a puzzle database."""

from pathlib import Path

import numpy as np

from . import masks as mask_rng
from .format import (
    GROUPS, SPLITS, canonical_words, group_bits, hash_words, is_latin, pack_values,
    packed_length, puzzle_vectors, unpack_values, visibility_clues,
)
from .reader import PuzzleDatabase

CHUNK = 4096


class VerificationError(Exception):
    pass


def info(path):
    """Summary: group, sizes, per-split/size counts, seed, source hash, size on disk."""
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
            "generator_source_sha256": db.meta.get("generator_source_sha256"),
            "created_at": db.meta.get("created_at"),
            "mask_rng": db.meta.get("mask_rng"),
            "mask_skips": db.skip_count,
            "mask_k_means": db.meta.get("mask_k_means"),
            "storage": storage(db),
        }


def storage(db):
    """Bytes of the square and clue blobs, and pages per table when SQLite has dbstat."""
    squares, clues, rows = db._query(
        "SELECT COALESCE(SUM(LENGTH(square)), 0), COALESCE(SUM(LENGTH(clues)), 0), "
        "COUNT(*) FROM squares")[0]
    out = {"file_bytes": Path(db.path).stat().st_size, "squares": rows,
           "square_blob_bytes": squares, "clue_blob_bytes": clues,
           "mask_skips": db.skip_count}
    try:
        pages = db._query("SELECT name, SUM(pgsize) FROM dbstat GROUP BY name")
    except Exception:  # SQLite built without SQLITE_ENABLE_DBSTAT_VTAB
        return out
    out["table_bytes"] = {name: int(size) for name, size in pages}
    return out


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
    regenerated masks match the recorded (k_removed, k_shown) histogram,
    that squares are unique modulo symmetry, that puzzles are unique modulo
    symmetry on exact canonical forms, and that every mask skip lies before
    its square's last accepted attempt and repeats a puzzle accepted earlier
    (compared by the generator's 64-bit hash).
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
        orphans = db._query("SELECT COUNT(*) FROM mask_skips WHERE square_id NOT IN "
                            "(SELECT id FROM squares)")[0][0]
        if orphans:
            problems.append(f"{orphans} mask skips name unknown squares")
        if db.skip_count != meta.get("mask_skips"):
            problems.append(f"{db.skip_count} mask skips, meta says {meta.get('mask_skips')}")
        summary = {"squares": 0, "puzzles": 0, "mask_skips": db.skip_count}
        for size in db.sizes:
            problems += _verify_size(db, size, summary, log)
    if problems:
        raise VerificationError("; ".join(problems))
    return summary


def _verify_size(db, size, summary, log):
    problems = []
    quota = db.masks_per_square
    ids = np.concatenate([db._square_ids(split, size) for split in SPLITS])
    ids.sort()
    clue_count, cell_count = 4 * size, size * size
    length = clue_count + cell_count
    perms = db.perms(size)
    skips = np.array(db._query(
        "SELECT k.square_id, k.attempt FROM mask_skips k JOIN squares s "
        "ON s.id = k.square_id WHERE s.size = ? ORDER BY k.square_id, k.attempt", (size,)),
        dtype=np.int64).reshape(-1, 2)
    skip_hashes = np.zeros(len(skips), dtype=np.uint64)
    square_keys, clue_keys, puzzle_hashes, puzzle_codes = [], [], [], []
    histogram = {}
    for start in range(0, ids.size, CHUNK):
        chunk = ids[start:start + CHUNK]
        rows = db._query(
            "SELECT id, square, clues FROM squares WHERE size = ? "
            "AND id BETWEEN ? AND ? ORDER BY id", (size, int(chunk[0]), int(chunk[-1])))
        packed_squares = _blobs(rows, 1, packed_length(cell_count, db.bits))
        packed_clues = _blobs(rows, 2, packed_length(clue_count, db.bits))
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
        owner, _, attempt, words = db.mask_words(chunk, squares, size,
                                                 np.full(chunk.size, quota))
        shown = mask_rng.words_to_bits(words, length)
        removed = clue_count - shown[:, :clue_count].sum(axis=1)
        given = shown[:, clue_count:].sum(axis=1)
        pairs, counts = np.unique(np.stack([removed, given], axis=1), axis=0,
                                  return_counts=True)
        for (a, b), c in zip(pairs.tolist(), counts.tolist()):
            histogram[(a, b)] = histogram.get((a, b), 0) + c
        square_keys.append(canonical_words(squares, perms[:, clue_count:] - clue_count))
        clue_keys.append(canonical_words(clues, perms[:, :clue_count]))
        vectors = puzzle_vectors(squares[owner], clues[owner], shown, size)
        puzzle_hashes.append(hash_words(canonical_words(vectors, perms), size))
        puzzle_codes.append(mask_rng.skip_codes(chunk[owner], attempt))
        # Skips of this chunk: before the last accepted attempt, and their puzzles.
        last = np.zeros(chunk.size, dtype=np.int64)
        np.maximum.at(last, owner, attempt)
        here = np.flatnonzero((skips[:, 0] >= chunk[0]) & (skips[:, 0] <= chunk[-1]))
        if here.size:
            local = np.searchsorted(chunk, skips[here, 0])
            late = skips[here, 1] >= last[local]
            if late.any():
                problems.append(f"size {size}: mask skips after the last accepted attempt "
                                f"{skips[here[late]][:5].tolist()}")
            skip_words = mask_rng.draw_words(db.mask_seed, skips[here, 0], skips[here, 1], size)
            skip_vectors = puzzle_vectors(squares[local], clues[local],
                                          mask_rng.words_to_bits(skip_words, length), size)
            skip_hashes[here] = hash_words(canonical_words(skip_vectors, perms), size)
        summary["squares"] += len(rows)
        summary["puzzles"] += len(rows) * quota
    recorded = {(a, b): c for a, b, c in
                db.meta.get("mask_k_histogram", {}).get("by_size", {}).get(str(size), [])}
    if recorded != histogram:
        problems.append(f"size {size}: mask (k_removed, k_shown) histogram differs from meta")
    keys = np.concatenate(square_keys) if square_keys else np.empty((0, 1), np.uint64)
    duplicate = _duplicates(keys)
    if duplicate.size:
        problems.append(f"size {size}: {duplicate.size} squares duplicate another "
                        f"modulo symmetry (ids {ids[duplicate[:5]].tolist()})")
    keys = np.concatenate(clue_keys) if clue_keys else np.empty((0, 1), np.uint64)
    duplicate = _duplicates(keys)
    if duplicate.size:
        problems.append(f"size {size}: {duplicate.size} squares have the full clue set of "
                        f"another modulo symmetry (ids {ids[duplicate[:5]].tolist()})")
    hashes = np.concatenate(puzzle_hashes) if puzzle_hashes else np.empty(0, np.uint64)
    codes = np.concatenate(puzzle_codes) if puzzle_codes else np.empty(0, np.uint64)
    problems += _exact_puzzle_duplicates(db, size, ids, hashes, perms)
    problems += _check_skips(size, skips, skip_hashes, hashes, codes)
    if log:
        log(f"  size {size}: {ids.size:,} squares and {len(skips):,} mask skips checked")
    return problems


def _check_skips(size, skips, skip_hashes, hashes, codes):
    """Every skip must repeat (by hash) a puzzle accepted earlier in id/attempt order."""
    if not len(skips):
        return []
    order = np.lexsort((codes, hashes))
    ranked, ranked_codes = hashes[order], codes[order]
    low = np.searchsorted(ranked, skip_hashes, side="left")
    found = low < ranked.size
    found[found] &= ranked[low[found]] == skip_hashes[found]
    earliest = np.where(found, ranked_codes[np.minimum(low, ranked.size - 1)], 0)
    mine = mask_rng.skip_codes(skips[:, 0], skips[:, 1])
    bad = ~found | (earliest >= mine)
    if not bad.any():
        return []
    return [f"size {size}: {int(bad.sum())} mask skips do not repeat an earlier accepted "
            f"puzzle ({skips[bad][:5].tolist()})"]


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
