"""Puzzle database: packing, masks, symmetry, uniqueness, determinism, reader, verify.

Generation runs at tiny counts with short chains, so these tests also run
without Numba (the kernel then runs as plain Python).
"""
import hashlib
import itertools
import json
from pathlib import Path
import shlex
import shutil
import sqlite3

import numpy as np
import pytest

from skyscraper_tools.puzzle_data import PuzzleBatch, PuzzleDatabase, pack_values, unpack_values
from skyscraper_tools.puzzle_data import format as fmt, generate as gen, latin
from skyscraper_tools.puzzle_data import masks as mask_rng, reader
from skyscraper_tools.puzzle_data.__main__ import main as cli
from skyscraper_tools.puzzle_data.verify import VerificationError, info, verify
from skyscraper_tools.symmetry import get_symmetries_flat

ROOT = Path(__file__).resolve().parents[2]
TINY = {"train": 26, "val": 5, "benchmark": 5}
SMALL = {"train": 130, "val": 13, "benchmark": 26}
FAST = {"burn_in": 300, "gap": 40, "chain_length": 20}
CREATED = "2026-01-01T00:00:00Z"


def tiny(path, group="le7", seed=5, counts=SMALL, masks=30, **options):
    settings = {**FAST, "check": False, **options}
    return gen.generate(group, path, seed=seed, counts=counts, masks=masks,
                        created_at=CREATED, log=lambda message: None, **settings)


@pytest.fixture(scope="module")
def database(tmp_path_factory):
    path = tmp_path_factory.mktemp("puzzle_data") / "le7.sqlite"
    report = tiny(path)
    return path, report


def random_square(size, seed):
    return latin.sample_chain(size, 1, np.random.default_rng(seed), burn_in=200)[0]


# Packing ---------------------------------------------------------------

@pytest.mark.parametrize("size", range(1, 10))
def test_pack_round_trip_every_size(size):
    bits = fmt.bits_for(size)
    assert bits == (3 if 4 <= size <= 7 else 4 if size >= 8 else size.bit_length())
    rng = np.random.default_rng(size)
    for count in (1, 4 * size, size * size, 4 * size + size * size):
        values = rng.integers(0, size + 1, (17, count)).astype(np.uint8)
        packed = pack_values(values, bits)
        assert packed.shape == (17, fmt.packed_length(count, bits))
        assert np.array_equal(unpack_values(packed, bits, count), values)
        assert np.array_equal(unpack_values(packed[3], bits, count), values[3])
    maximum = np.full((1, size * size), (1 << bits) - 1, dtype=np.uint8)
    assert np.array_equal(unpack_values(pack_values(maximum, bits), bits, size * size), maximum)


def test_pack_layout_is_little_endian_and_rejects_wide_values():
    assert pack_values(np.array([5, 3, 1]), 3).tolist() == [0b01011101, 0]
    assert pack_values(np.array([1, 0, 0, 0, 0, 0, 0, 0, 1]), 1).tolist() == [1, 1]
    assert pack_values(np.array([9, 2]), 4).tolist() == [0x29]
    with pytest.raises(ValueError):
        pack_values(np.array([8]), 3)
    with pytest.raises(ValueError):
        unpack_values(np.zeros(3, dtype=np.uint8), 3, 9)


# Symmetry ----------------------------------------------------------------

@pytest.mark.parametrize("size", [2, 5, 8, 9])
def test_symmetries_move_clues_with_the_grid(size):
    perms = fmt.symmetry_permutations(size)
    assert perms.shape == (8, 4 * size + size * size)
    assert np.array_equal(perms[0], np.arange(perms.shape[1]))
    assert len({perm.tobytes() for perm in perms}) == 8
    composed = {perm[other].tobytes() for perm in perms for other in perms}
    assert composed == {perm.tobytes() for perm in perms}
    square = random_square(size, size)
    clues = fmt.visibility_clues(square[None])[0]
    full = np.concatenate([clues, square])
    for perm in perms:
        moved = full[perm]
        assert fmt.is_latin(moved[None, 4 * size:], size)[0]
        assert np.array_equal(fmt.visibility_clues(moved[None, 4 * size:])[0],
                              moved[:4 * size])
    # The clue parts are exactly the eight symmetries of symmetry.py.
    sides = [list(range(i * size, (i + 1) * size)) for i in range(4)]
    expected = {tuple(sym) for sym in get_symmetries_flat(*sides)}
    assert {tuple(perm[:4 * size]) for perm in perms} == expected


def test_canonical_key_is_invariant_and_separates_orbits():
    size = 6
    perms = fmt.symmetry_permutations(size)
    square = random_square(size, 11)
    clues = fmt.visibility_clues(square[None])
    masks = mask_rng.words_to_bits(mask_rng.draw_words(3, np.zeros(50), np.arange(50), size),
                                   4 * size + size * size)
    vectors = fmt.puzzle_vectors(np.repeat(square[None], 50, 0), np.repeat(clues, 50, 0),
                                 masks, size)
    keys = fmt.canonical_words(vectors, perms)
    for perm in perms:
        assert np.array_equal(fmt.canonical_words(vectors[:, perm], perms), keys)
        assert np.array_equal(fmt.hash_words(fmt.canonical_words(vectors[:, perm], perms), 6),
                              fmt.hash_words(keys, 6))
    # Keys equal exactly when some symmetry maps one vector to the other.
    for a, b in itertools.combinations(range(20), 2):
        related = any(np.array_equal(vectors[a][perm], vectors[b]) for perm in perms)
        assert related == np.array_equal(keys[a], keys[b])
    # Lexicographic: the key is the smallest transform.
    smallest = min(tuple(vectors[0][perm]) for perm in perms)
    assert np.array_equal(keys[0], fmt._words(np.array([smallest], dtype=np.uint8))[0])


def test_clues_are_the_visible_buildings_from_top_bottom_left_and_right():
    squares = latin.sample_chain(7, 30, np.random.default_rng(5), burn_in=500, gap=50)

    def visible(line):
        return sum(value > max(line[:index], default=0) for index, value in enumerate(line))

    for square, clues in zip(squares.reshape(-1, 7, 7).tolist(), fmt.visibility_clues(squares)):
        columns = [list(column) for column in zip(*square)]
        views = columns + [c[::-1] for c in columns] + square + [r[::-1] for r in square]
        assert [visible(view) for view in views] == clues.tolist()


# Latin squares -------------------------------------------------------------

def test_jacobson_matthews_samples_are_latin_and_uniform():
    squares = latin.sample_chain(3, 2400, np.random.default_rng(1), burn_in=100, gap=27)
    assert fmt.is_latin(squares, 3).all()
    _, counts = np.unique(squares, axis=0, return_counts=True)
    assert counts.size == 12
    assert ((counts - 200) ** 2 / 200).sum() < 40  # chi-square, 11 dof
    if latin.HAVE_NUMBA:
        squares = latin.sample_chain(4, 28800, np.random.default_rng(2), burn_in=500, gap=64)
        _, counts = np.unique(squares, axis=0, return_counts=True)
        assert counts.size == 576
        assert ((counts - 50) ** 2 / 50).sum() < 700  # chi-square, 575 dof


def test_kernel_is_identical_with_and_without_numba(monkeypatch):
    if not latin.HAVE_NUMBA:
        pytest.skip("numba is not installed")
    compiled = latin.sample_chain(6, 15, np.random.default_rng(9), burn_in=400, gap=30)
    monkeypatch.setattr(latin, "_walk", latin._walk.py_func)
    monkeypatch.setattr(latin, "_second", latin._second.py_func)
    plain = latin.sample_chain(6, 15, np.random.default_rng(9), burn_in=400, gap=30)
    assert np.array_equal(compiled, plain)


def test_unique_squares_reject_symmetric_duplicates():
    # Order 3 has 12 Latin squares in 3 orbits under the 8 symmetries.
    squares = np.array([np.array(p)[[(r + c * s) % 3 for r in range(3) for c in range(3)]]
                        for p in itertools.permutations((1, 2, 3)) for s in (1, 2)],
                       dtype=np.uint8)
    cells = fmt.symmetry_permutations(3)[:, 12:] - 12
    orbits = {fmt.canonical_words(sq[None], cells).tobytes() for sq in squares}
    kept, stats = gen.unique_squares(3, len(orbits), 1, burn_in=50, gap=9, chain_length=10)
    assert len({fmt.canonical_words(sq[None], cells).tobytes() for sq in kept}) == len(orbits)
    assert stats["duplicates_rejected"] > 0
    with pytest.raises(RuntimeError):
        gen.unique_squares(3, len(orbits) + 1, 1, burn_in=50, gap=9, chain_length=10)


def test_unique_squares_reject_repeated_clue_sets():
    # Order 4: 576 Latin squares in 108 orbits, but only 74 clue sets modulo symmetry.
    kept, stats = gen.unique_squares(4, 60, 2, burn_in=100, gap=16, chain_length=20,
                                     log=lambda message: None)
    perms = fmt.symmetry_permutations(4)
    clue_keys = fmt.canonical_words(fmt.visibility_clues(kept), perms[:, :16])
    square_keys = fmt.canonical_words(kept, perms[:, 16:] - 16)
    assert len({key.tobytes() for key in clue_keys}) == 60
    assert len({key.tobytes() for key in square_keys}) == 60
    assert stats["clue_sets_rejected"] > 0
    assert stats["distinct_clue_sets_without_rule"] < 60
    with pytest.raises(RuntimeError):
        gen.unique_squares(4, 75, 2, burn_in=100, gap=16, chain_length=20,
                           log=lambda message: None)


# Counts and masks ----------------------------------------------------------

def test_split_counts_use_the_le7_ratio_and_largest_remainder():
    counts = gen.split_counts("le7", gen.DEFAULT_COUNTS)
    assert counts["train"] == {5: 3846, 6: 19231, 7: 76923}
    assert counts["val"] == {5: 385, 6: 1923, 7: 7692}
    assert counts["benchmark"] == {5: 769, 6: 3846, 7: 15385}
    assert gen.split_counts("s9", gen.DEFAULT_COUNTS)["val"] == {9: 10_000}


GOLDEN = [  # mask_rng splitmix64-v2, seed 20261210, square 4321, size 9
    (0, 10, [], [35, 80, 29, 75, 74, 1, 27, 63, 53, 14]),
    (5, 0, [22, 34, 13, 12, 31], []),
    (4, 1, [9, 31, 11, 3], [15]),
    (0, 1, [], [2]),
    (1, 1, [10], [26]),
    (0, 3, [], [56, 4, 64]),
    (2, 1, [28, 22], [39]),
    (4, 0, [34, 9, 14, 35], []),
]


def test_mask_rng_golden_values():
    # SplitMix64's published first output for state 0.
    gamma = np.array([0x9E3779B97F4A7C15], dtype=np.uint64)
    assert int(mask_rng.mix64(gamma)[0]) == 0xE220A8397B1DCDAF
    assert int(mask_rng.stream_keys(20261210, [4321], [0])[0]) == 0x1467268A9DD718AC
    for attempt, expected in enumerate(GOLDEN):
        assert mask_rng.reference_mask(20261210, 4321, attempt, 9) == expected
    words = mask_rng.draw_words(20261210, [4321] * 3, [0, 1, 2], 9)
    assert [[int(w) for w in row] for row in words] == [
        [0x8004002FFFFFFFFF, 0x10C00802000082], [0xB7FBFCFFF, 0], [0x8000F7FFFF5F7, 0]]
    bits = mask_rng.words_to_bits(words, 117)
    assert np.array_equal(mask_rng.bits_to_words(bits), words)
    cells = (1, 14, 27, 29, 35, 53, 63, 74, 75, 80)
    assert np.flatnonzero(bits[0]).tolist() == list(range(36)) + [36 + c for c in cells]


@pytest.mark.parametrize("size", [1, 2, 5, 9])
def test_vectorised_masks_match_the_scalar_reference(size):
    ids = np.repeat(np.arange(40), 25) * 7919
    attempts = np.tile(np.arange(25), 40)
    bits = mask_rng.words_to_bits(mask_rng.draw_words(99, ids, attempts, size),
                                  4 * size + size * size)
    for row in range(ids.size):
        removed, shown, hidden, cells = mask_rng.reference_mask(99, int(ids[row]),
                                                                int(attempts[row]), size)
        expected = np.zeros(4 * size + size * size, dtype=bool)
        expected[:4 * size] = True
        expected[hidden] = False
        expected[[4 * size + cell for cell in cells]] = True
        assert np.array_equal(bits[row], expected)
        assert len(set(hidden)) == removed and len(set(cells)) == shown


@pytest.mark.parametrize("size", [5, 7, 9])
def test_mask_counts_are_geometric_with_mean_pool_over_20(size):
    count = 200_000
    words = mask_rng.draw_words(4, np.arange(count) // 100, np.arange(count) % 100, size)
    masks = mask_rng.words_to_bits(words, 4 * size + size * size)
    removed = 4 * size - masks[:, :4 * size].sum(axis=1)
    shown = masks[:, 4 * size:].sum(axis=1)
    for k, pool in ((removed, 4 * size), (shown, size * size)):
        mean = pool / 20
        p = 20 / (20 + pool)
        # The cap at pool removes a negligible tail (P(K > pool) < 1e-9 here).
        assert abs(k.mean() - mean) < 4 * np.sqrt(mean * (1 + mean) / count)
        frequencies = np.bincount(k, minlength=4)[:4] / k.size
        assert np.allclose(frequencies, [p * (1 - p) ** i for i in range(4)], atol=0.005)
    assert abs(np.corrcoef(removed, shown)[0, 1]) < 0.01
    # Positions are uniform: every clue is hidden and every cell shown about equally.
    hidden = (~masks[:, :4 * size]).sum(axis=0)
    assert hidden.min() > 0.9 * hidden.mean() and hidden.max() < 1.1 * hidden.mean()
    given = masks[:, 4 * size:].sum(axis=0)
    assert given.min() > 0.9 * given.mean() and given.max() < 1.1 * given.mean()


def test_mask_counts_respect_the_cap():
    # With pool 1 the geometric count is capped at 1: P(0) = 20/21, P(1) = 1/21.
    words = mask_rng.draw_words(5, np.arange(100_000), np.zeros(100_000), 1)
    masks = mask_rng.words_to_bits(words, 5)
    removed = 4 - masks[:, :4].sum(axis=1)
    shown = masks[:, 4]
    assert removed.max() <= 4 and set(np.unique(shown)) <= {0, 1}
    assert abs(shown.mean() - 1 / 21) < 0.003


def test_mask_selector_keeps_puzzles_unique_and_skips_reproduce_it():
    size = 5
    square = random_square(size, 2)
    perms = fmt.symmetry_permutations(size)
    # The same square twice, plus its transpose: their full-clue puzzles and
    # many sparse ones collide, so attempts must be skipped.
    squares = np.stack([square, square, square[perms[4, 4 * size:] - 4 * size]])
    clues = fmt.visibility_clues(squares)
    ids = np.array([3, 4, 5])
    selector = gen.MaskSelector(17, 40)
    words, skips = selector.select(size, ids, squares, clues)
    assert words.shape == (3, 40, 1)
    shown = mask_rng.words_to_bits(words.reshape(120, -1), 4 * size + size * size)
    rows = np.repeat(np.arange(3), 40)
    vectors = fmt.puzzle_vectors(squares[rows], clues[rows], shown, size)
    keys = fmt.canonical_words(vectors, perms)
    assert len({key.tobytes() for key in keys}) == 120
    stats = selector.stats[size]
    assert stats["mask_skips"] == len(skips) > 10 and stats["local_skips"] > 5
    full = shown[:, :4 * size].all(axis=1) & ~shown[:, 4 * size:].any(axis=1)
    assert full.sum() == 1
    # The reader's rule with the recorded skips gives the same masks.
    codes = np.sort(mask_rng.skip_codes(*zip(*skips)))
    owner, index, _, again = mask_rng.accepted_masks(17, ids, squares, size,
                                                     np.full(3, 40), codes, 40, perms)
    assert np.array_equal(again, words.reshape(120, -1))
    assert np.array_equal(index, np.tile(np.arange(40), 3))


def test_self_symmetric_squares_skip_equivalent_masks():
    # The cyclic square of order 5 is symmetric under the transpose.
    size = 5
    square = ((np.arange(5)[:, None] + np.arange(5)) % 5 + 1).ravel().astype(np.uint8)
    perms = fmt.symmetry_permutations(size)
    stabilizer = mask_rng.stabilizers(square[None], perms, size)[0]
    assert stabilizer[0] and stabilizer.sum() >= 2
    owner, index, attempt, words = mask_rng.accepted_masks(
        5, [0], square[None], size, [100], np.empty(0, np.uint64), 100, perms)
    shown = mask_rng.words_to_bits(words, 45)
    vectors = fmt.puzzle_vectors(np.repeat(square[None], 100, 0),
                                 np.repeat(fmt.visibility_clues(square[None]), 100, 0),
                                 shown, size)
    keys = fmt.canonical_words(vectors, perms)
    assert len({key.tobytes() for key in keys}) == 100


# Generated database ------------------------------------------------------

def test_database_meta_and_counts(database):
    path, report = database
    with PuzzleDatabase(path) as db:
        assert db.group == "le7" and db.sizes == [5, 6, 7]
        assert db.masks_per_square == 30
        meta = db.meta
        assert meta["format_version"] == 3 and meta["bits_per_value"] == 3
        assert meta["seed"] == 5 and meta["created_at"] == CREATED
        assert "generator_commit" not in meta
        assert meta["generator_source_sha256"] == gen.generator_source_sha256()
        assert report["generator_source_sha256"] == meta["generator_source_sha256"]
        for key in ("generator_commit", "sqlite_version", "numpy_version"):
            assert report[key] and key not in meta
        assert meta["mask_rng"] == "splitmix64-v2" and meta["mask_seed"] == 5
        assert meta["mask_count"] == "geometric pool/20"
        assert "20 + pool" in meta["mask_rng_spec"] and "mask_skips" in meta["mask_selection"]
        assert meta["mask_distribution"]["name"] == "geometric pool/20"
        assert "clue set" in meta["latin_sampler"]["clue_set_uniqueness"]
        for size in ("5", "6", "7"):
            stats = meta["square_generation"][size]
            assert stats == report["square_generation"][size]
            assert stats["clue_sets_rejected"] >= 0
            assert stats["distinct_clue_sets_without_rule"] <= sum(
                meta["counts"][split][size] for split in meta["counts"])
        assert meta["mask_skips"] == report["mask_skips"] == db.skip_count == 1
        assert meta["counts"] == {"train": {"5": 5, "6": 25, "7": 100},
                                  "val": {"5": 1, "6": 2, "7": 10},
                                  "benchmark": {"5": 1, "6": 5, "7": 20}}
        assert db.count("train") == 130 and db.count("val", 7) == 10
        assert db.puzzle_count("train", 6) == 750 and db.puzzle_count("benchmark") == 780
        histogram = sum(c for _, _, c in meta["mask_k_histogram"]["by_size"]["7"])
        assert histogram == 130 * 30
        for size in (5, 6, 7):
            means = meta["mask_k_means"][str(size)]
            assert 0.9 < means["k_removed"] / (4 * size / 20) < 1.4
            assert 0.9 < means["k_shown"] / (size * size / 20) < 1.4
        with pytest.raises(ValueError):
            db.count("test")
    summary = info(path)
    assert summary["squares"]["train"] == {"5": 5, "6": 25, "7": 100}
    assert summary["mask_skips"] == 1
    storage = summary["storage"]
    assert storage["square_blob_bytes"] == 7 * 10 + 32 * 14 + 130 * 19
    assert storage["clue_blob_bytes"] == 7 * 8 + 32 * 9 + 130 * 11


def test_reader_refs_sample_and_materialize(database):
    path, _ = database
    with PuzzleDatabase(path) as db:
        refs = db.refs("train", 7)
        assert refs.dtype == np.int64 and refs.shape == (3000, 2)
        ids = refs[::30, 0]
        assert np.all(np.diff(ids) > 0)
        assert np.array_equal(refs[:30, 1], np.arange(30))
        assert np.array_equal(db.refs("train", 7, 5, 30), refs[5:30])
        assert np.array_equal(db.refs("train", 7, -3), refs[-3:])
        sample = db.sample("train", 7, 3000, np.random.default_rng(0))
        assert sample.dtype == np.int64 and sample.shape == (3000, 2)
        assert {tuple(r) for r in sample.tolist()} == {tuple(r) for r in refs.tolist()}
        again = db.sample("train", 7, 50, np.random.default_rng(1))
        assert len({tuple(r) for r in again.tolist()}) == 50
        with pytest.raises(ValueError):
            db.sample("train", 7, 3001, np.random.default_rng(0))
        batch = db.materialize(sample)
        assert isinstance(batch, PuzzleBatch) and batch.size == 7 and len(batch) == 3000
        assert np.array_equal(batch.refs, sample)
        for name, width in (("clues", 28), ("givens", 49), ("solution", 49)):
            array = getattr(batch, name)
            assert array.dtype == np.uint8 and array.shape == (3000, width)
            assert array.flags.c_contiguous
        assert batch.shown_clues.dtype == np.uint8 and batch.shown_givens.dtype == np.uint8
        assert np.array_equal(batch.shown_clues, (batch.clues > 0).sum(axis=1))
        assert np.array_equal(batch.shown_givens, (batch.givens > 0).sum(axis=1))
        mixed = np.concatenate([db.refs("train", 6, 0, 1), db.refs("train", 7, 0, 1)])
        with pytest.raises(ValueError):
            db.materialize(mixed)
        with pytest.raises(ValueError):
            db.materialize(np.array([[refs[0, 0], 30]]))
        with pytest.raises(KeyError):
            db.materialize(np.array([[10 ** 9, 0]]))
        batches = list(db.iter_batches("val", 7, 7))
        assert [len(b) for b in batches] == [7] * 42 + [6]
        # Any subset materializes like the full pass.
        whole = db.materialize(db.refs("val", 7))
        part = db.materialize(db.refs("val", 7)[[5, 299, 31]])
        assert np.array_equal(part.clues, whole.clues[[5, 299, 31]])
        assert np.array_equal(part.givens, whole.givens[[5, 299, 31]])
        assert np.array_equal(np.concatenate([b.refs for b in batches]), db.refs("val", 7))
    with pytest.raises(sqlite3.OperationalError):
        PuzzleDatabase(path)._connection.execute("DELETE FROM meta")


def test_masks_follow_the_documented_rule(database):
    """Rebuild every mask from reference_mask, the skips and the selection rule."""
    path, _ = database
    with PuzzleDatabase(path) as db:
        skips = set(sqlite3.connect(path).execute(
            "SELECT square_id, attempt FROM mask_skips").fetchall())
        assert len(skips) == 1
        for size in db.sizes:
            refs = np.concatenate([db.refs(split, size) for split in fmt.SPLITS])
            batch = db.materialize(refs)
            perms = db.perms(size)
            length = 4 * size + size * size
            for start in range(0, len(refs), db.masks_per_square):
                square_id = int(refs[start, 0])
                square = batch.solution[start]
                clues = fmt.visibility_clues(square[None])[0]
                fixing = [perm for perm in perms
                          if np.array_equal(square[perm[4 * size:] - 4 * size], square)]
                accepted, attempt = [], 0
                while len(accepted) < db.masks_per_square:
                    removed, shown, hidden, cells = mask_rng.reference_mask(
                        db.mask_seed, square_id, attempt, size)
                    mask = np.zeros(length, dtype=bool)
                    mask[:4 * size] = True
                    mask[hidden] = False
                    mask[[4 * size + cell for cell in cells]] = True
                    repeat = any(np.array_equal(mask[perm], other)
                                 for other in accepted for perm in fixing)
                    if (square_id, attempt) not in skips and not repeat:
                        accepted.append(mask)
                    attempt += 1
                for index, mask in enumerate(accepted):
                    row = start + index
                    assert refs[row, 1] == index
                    assert np.array_equal(batch.clues[row], np.where(mask[:4 * size], clues, 0))
                    assert np.array_equal(batch.givens[row],
                                          np.where(mask[4 * size:], square, 0))


def test_squares_and_puzzles_are_unique(database):
    path, _ = database
    with PuzzleDatabase(path) as db:
        for size in db.sizes:
            perms = fmt.symmetry_permutations(size)
            refs = np.concatenate([db.refs(split, size) for split in fmt.SPLITS])
            batch = db.materialize(refs)
            keys = fmt.canonical_words(np.concatenate([batch.clues, batch.givens], 1), perms)
            assert len({key.tobytes() for key in keys}) == len(refs)
            squares = batch.solution[::db.masks_per_square]
            cells = perms[:, 4 * size:] - 4 * size
            assert len({fmt.canonical_words(sq[None], cells).tobytes()
                        for sq in squares}) == len(squares)
    assert verify(path)["puzzles"] == 169 * 30


def test_generation_is_deterministic(tmp_path, database):
    path, _ = database
    again = tmp_path / "again.sqlite"
    tiny(again, workers=2)
    assert again.read_bytes() == path.read_bytes()
    other = tmp_path / "other.sqlite"
    tiny(other, seed=9)
    assert other.read_bytes() != path.read_bytes()


def test_generation_is_identical_without_numba(tmp_path, database, monkeypatch):
    if not latin.HAVE_NUMBA:
        pytest.skip("numba is not installed")
    path, _ = database
    monkeypatch.setattr(latin, "_walk", latin._walk.py_func)
    monkeypatch.setattr(latin, "_second", latin._second.py_func)
    plain = tmp_path / "plain.sqlite"
    tiny(plain)
    assert plain.read_bytes() == path.read_bytes()


def test_old_format_is_rejected_clearly(tmp_path, database):
    path, _ = database
    old = tmp_path / "old.sqlite"
    shutil.copy(path, old)
    connection = sqlite3.connect(old)
    connection.execute("UPDATE meta SET value = '1' WHERE key = 'format_version'")
    connection.commit()
    connection.close()
    with pytest.raises(ValueError, match="format version 1; this reader supports only "
                                         "version 3"):
        PuzzleDatabase(old)


def test_verify_catches_corruption(tmp_path, database):
    path, _ = database

    def corrupt(name, match, statement, parameters=()):
        target = tmp_path / name
        shutil.copy(path, target)
        connection = sqlite3.connect(target)
        connection.execute(statement, parameters)
        connection.commit()
        connection.close()
        with pytest.raises(VerificationError, match=match):
            verify(target)
        assert cli(["verify", str(target)]) == 1

    first = sqlite3.connect(path).execute(
        "SELECT id, square, clues FROM squares WHERE size = 7 ORDER BY id LIMIT 2"
    ).fetchall()
    square = unpack_values(np.frombuffer(first[0][1], np.uint8), 3, 49)
    swapped = square.copy()
    swapped[[0, 1]] = swapped[[1, 0]]
    corrupt("cells.sqlite", "not Latin", "UPDATE squares SET square = ? WHERE id = ?",
            (pack_values(swapped, 3).tobytes(), first[0][0]))
    transposed = square.reshape(7, 7).T.ravel()
    corrupt("duplicate_square.sqlite", "squares duplicate",
            "UPDATE squares SET square = ?, clues = ? WHERE id = ?",
            (pack_values(transposed, 3).tobytes(),
             pack_values(fmt.visibility_clues(transposed[None])[0], 3).tobytes(),
             first[1][0]))
    # Two squares in different orbits with the same full clues (an intercalate swap).
    pair = ([[4, 3, 1, 5, 2], [2, 1, 5, 3, 4], [1, 4, 3, 2, 5], [5, 2, 4, 1, 3], [3, 5, 2, 4, 1]],
            [[4, 2, 1, 5, 3], [2, 1, 5, 3, 4], [1, 4, 3, 2, 5], [5, 3, 4, 1, 2], [3, 5, 2, 4, 1]])
    fives = [row[0] for row in sqlite3.connect(path).execute(
        "SELECT id FROM squares WHERE size = 5 ORDER BY id LIMIT 2")]
    target = tmp_path / "clue_set.sqlite"
    shutil.copy(path, target)
    connection = sqlite3.connect(target)
    for square_id, grid in zip(fives, pair):
        grid = np.array(grid, dtype=np.uint8).ravel()
        connection.execute("UPDATE squares SET square = ?, clues = ? WHERE id = ?",
                           (pack_values(grid, 3).tobytes(),
                            pack_values(fmt.visibility_clues(grid[None])[0], 3).tobytes(),
                            square_id))
    connection.commit()
    connection.close()
    with pytest.raises(VerificationError, match="full clue set of another"):
        verify(target)
    corrupt("count.sqlite", "meta says", "DELETE FROM squares WHERE id = ?", (first[0][0],))
    skipped = sqlite3.connect(path).execute("SELECT square_id FROM mask_skips").fetchone()[0]
    corrupt("missing_skip.sqlite", "puzzles duplicate",
            "DELETE FROM mask_skips WHERE square_id = ?", (skipped,))
    corrupt("extra_skip.sqlite", "do not repeat",
            "INSERT INTO mask_skips VALUES (?, 0)", (first[0][0],))
    corrupt("orphan_skip.sqlite", "unknown squares",
            "INSERT INTO mask_skips VALUES (?, 0)", (10 ** 6,))


CLI_S8 = ["--group", "s8", "--seed", "3", "--train", "3", "--val", "1", "--benchmark", "1",
          "--masks", "4", "--burn-in", "300", "--gap", "60", "--created-at", CREATED]


def test_cli_generate_info_and_manifest(tmp_path, capsys):
    output = tmp_path / "s8.sqlite"
    manifest = tmp_path / "manifest.json"
    assert cli(["generate", "--output", str(output), *CLI_S8,
                "--manifest", str(manifest)]) == 0
    data = json.loads(manifest.read_text())
    assert data["format_version"] == gen.MANIFEST_VERSION == 1
    entry = data["files"]["s8.sqlite"]
    assert entry["group"] == "s8" and entry["seed"] == 3
    assert entry["format_version"] == fmt.FORMAT_VERSION == 3
    assert entry["counts"] == {"train": {"8": 3}, "val": {"8": 1}, "benchmark": {"8": 1}}
    assert entry["bytes"] == output.stat().st_size
    assert entry["sha256"] == gen.file_sha256(output)
    assert entry["generator_source_sha256"] == gen.generator_source_sha256()
    assert entry["sqlite_version"] == sqlite3.sqlite_version
    assert entry["numpy_version"] == np.__version__
    assert entry["generator_commit"]
    report = json.loads((tmp_path / "s8.sqlite.report.json").read_text())
    assert report["mask_skips"] >= 0 and "mask_k_means" in report
    assert report["verified"] and "verify_seconds" in report["timings"]
    assert report["command"] == entry["command"]
    for key in ("generator_source_sha256", "generator_commit", "sqlite_version",
                "numpy_version"):
        assert report[key] == entry[key]
    capsys.readouterr()
    assert cli(["info", str(output)]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["bits_per_value"] == 4
    assert shown["generator_source_sha256"] == entry["generator_source_sha256"]
    assert cli(["verify", str(output)]) == 0

    # The recorded command, run as recorded, reproduces the file byte for byte.
    words = shlex.split(entry["command"])
    assert words[:4] == ["python", "-m", "skyscraper_tools.puzzle_data", "generate"]
    assert words[words.index("--created-at") + 1] == CREATED
    assert words[words.index("--output") + 1] == output.as_posix()
    shutil.move(output, tmp_path / "first.sqlite")
    assert cli([*words[3:], "--no-manifest", "--no-verify"]) == 0
    assert gen.file_sha256(output) == entry["sha256"]


def test_file_bytes_do_not_depend_on_the_commit(tmp_path, database, monkeypatch):
    path, _ = database
    monkeypatch.setattr(gen, "git_commit", lambda: "0" * 40)
    again = tmp_path / "again.sqlite"
    report = tiny(again)
    assert report["generator_commit"] == "0" * 40
    assert again.read_bytes() == path.read_bytes()


def test_generator_source_hash_covers_exactly_the_package_sources(tmp_path):
    # Sources are named under the historical virtual prefix, wherever the
    # package lives (src/python/skyscraper_tools/puzzle_data since #111).
    package = Path(gen.__file__).resolve().parent
    copy = tmp_path / "puzzle_data"
    shutil.copytree(package, copy, ignore=shutil.ignore_patterns("__pycache__"))
    names = sorted(gen.generator_sources(copy))
    assert names == sorted(f"python_scripts/puzzle_data/{p.name}" for p in package.glob("*.py"))
    assert {"python_scripts/puzzle_data/generate.py", "python_scripts/puzzle_data/latin.py",
            "python_scripts/puzzle_data/masks.py",
            "python_scripts/puzzle_data/format.py"} <= set(names)
    reference = gen.generator_source_sha256()
    assert gen.generator_source_sha256(copy) == reference
    # The README and other non-source files do not count.
    (copy / "README.md").write_text("changed\n")
    (copy / "notes.txt").write_text("x\n")
    assert gen.generator_source_sha256(copy) == reference
    # Any source change, a new source file or a rename does.
    masks_py = copy / "masks.py"
    original = masks_py.read_bytes()
    masks_py.write_bytes(original + b"\n")
    assert gen.generator_source_sha256(copy) != reference
    masks_py.write_bytes(original)
    (copy / "extra.py").write_text("")
    assert gen.generator_source_sha256(copy) != reference
    (copy / "extra.py").unlink()
    masks_py.rename(copy / "masks2.py")
    assert gen.generator_source_sha256(copy) != reference


def _fail_verify(path, log=None):
    raise VerificationError("injected failure")


def test_failed_verify_keeps_the_old_file_and_manifest(tmp_path, monkeypatch, capsys):
    output = tmp_path / "s8.sqlite"
    manifest = tmp_path / "manifest.json"
    assert cli(["generate", "--output", str(output), *CLI_S8, "--manifest",
                str(manifest), "--no-verify"]) == 0
    old_file, old_manifest = output.read_bytes(), manifest.read_bytes()
    report = tmp_path / "s8.sqlite.report.json"
    report.unlink()
    monkeypatch.setattr(gen, "verify", _fail_verify)
    capsys.readouterr()
    # A different seed would change the file if it were replaced.
    assert cli(["generate", "--output", str(output), *CLI_S8, "--seed", "4",
                "--manifest", str(manifest)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("FAILED: injected failure") and "was not replaced" in err
    assert output.read_bytes() == old_file and manifest.read_bytes() == old_manifest
    assert not report.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["manifest.json", "s8.sqlite"]
    # The library call raises and also leaves the file alone.
    with pytest.raises(VerificationError, match="injected failure"):
        tiny(output, group="s8", counts={"train": 2, "val": 1, "benchmark": 1}, masks=3,
             check=True)
    assert output.read_bytes() == old_file
    assert not (tmp_path / "s8.sqlite.tmp").exists()


def test_update_manifest_writes_its_own_version(tmp_path, database):
    path, _ = database
    manifest = tmp_path / "manifest.json"
    with PuzzleDatabase(path) as db:
        entry = gen.update_manifest(manifest, path, db.meta, command="cmd",
                                    generator_commit="abc", sqlite_version="1.2.3",
                                    numpy_version="4.5.6")
        data = json.loads(manifest.read_text())
        assert data["format_version"] == gen.MANIFEST_VERSION == 1
        assert gen.MANIFEST_VERSION != fmt.FORMAT_VERSION
        assert data["files"][path.name] == entry
        assert entry["format_version"] == fmt.FORMAT_VERSION
        assert (entry["command"], entry["generator_commit"], entry["sqlite_version"],
                entry["numpy_version"]) == ("cmd", "abc", "1.2.3", "4.5.6")
        # A second entry keeps the manifest version.
        other = tmp_path / "other.sqlite"
        shutil.copy(path, other)
        gen.update_manifest(manifest, other, db.meta)
        data = json.loads(manifest.read_text())
        assert data["format_version"] == 1 and sorted(data["files"]) == [
            "le7.sqlite", "other.sqlite"]
        assert data["files"]["other.sqlite"]["sqlite_version"] == sqlite3.sqlite_version
        manifest.write_text(json.dumps({"format_version": 3, "files": {}}))
        with pytest.raises(ValueError, match="manifest format version 3"):
            gen.update_manifest(manifest, path, db.meta)


def test_cli_reports_when_a_size_runs_out_of_squares(tmp_path, monkeypatch, capsys):
    monkeypatch.setitem(gen.GROUPS, "s8", (4,))  # only 576 squares of size 4 exist
    output = tmp_path / "s8.sqlite"
    assert cli(["generate", "--group", "s8", "--output", str(output), "--train", "600",
                "--val", "0", "--benchmark", "0", "--masks", "1"]) == 1
    assert capsys.readouterr().err == "FAILED: size 4: no new squares in five rounds\n"
    assert not list(tmp_path.iterdir())


def test_cli_rejects_a_bad_manifest_before_generating(tmp_path, capsys):
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{not json")
    output = tmp_path / "s8.sqlite"
    assert cli(["generate", "--output", str(output), *CLI_S8,
                "--manifest", str(manifest)]) == 1
    assert capsys.readouterr().err.startswith("FAILED:")
    assert not output.exists()


@pytest.fixture
def connections(monkeypatch):
    """Every connection PuzzleDatabase opens."""
    opened, connect = [], sqlite3.connect

    def tracking(*args, **kwargs):
        opened.append(connect(*args, **kwargs))
        return opened[-1]
    monkeypatch.setattr(reader.sqlite3, "connect", tracking)
    return opened


def _closed(connection):
    try:
        connection.execute("SELECT 1")
    except sqlite3.ProgrammingError:
        return True
    return False


def test_reader_errors_are_clear_and_close_the_connection(tmp_path, database, connections,
                                                          capsys):
    path, _ = database
    with pytest.raises(FileNotFoundError, match="does not exist"):
        PuzzleDatabase(tmp_path / "missing.sqlite")
    with pytest.raises(FileNotFoundError, match="is not a file"):
        PuzzleDatabase(tmp_path)
    assert not connections

    def broken(name, *statements, data=None):
        target = tmp_path / name
        if data is not None:
            target.write_bytes(data)
            return target
        shutil.copy(path, target)
        connection = sqlite3.connect(target)
        for statement in statements:
            connection.execute(statement)
        connection.commit()
        connection.close()
        return target

    cases = [
        (broken("garbage.sqlite", data=b"this is not a database" * 100),
         "not a readable puzzle database"),
        (broken("empty.sqlite", data=b""), "not a readable puzzle database.*meta"),
        (broken("no_meta.sqlite", "DROP TABLE meta"), "not a readable puzzle database"),
        (broken("no_skips.sqlite", "DROP TABLE mask_skips"),
         "not a readable puzzle database.*mask_skips"),
        (broken("no_key.sqlite", "DELETE FROM meta WHERE key = 'mask_seed'"),
         "meta lacks mask_seed"),
        (broken("bad_json.sqlite", "UPDATE meta SET value = '{' WHERE key = 'group'"),
         "meta value of 'group' is not JSON"),
        (broken("bad_value.sqlite",
                "UPDATE meta SET value = '\"x\"' WHERE key = 'masks_per_square'"),
         "malformed meta value"),
        (broken("version.sqlite", "UPDATE meta SET value = '2' WHERE key = 'format_version'"),
         "format version 2"),
        (broken("rng.sqlite", "UPDATE meta SET value = '\"other\"' WHERE key = 'mask_rng'"),
         "unsupported mask generator"),
    ]
    for target, match in cases:
        before = len(connections)
        with pytest.raises(ValueError, match=match):
            PuzzleDatabase(target)
        assert len(connections) == before + 1 and _closed(connections[-1]), target.name
        for command in (["info", str(target)], ["info", "--meta", str(target)],
                        ["verify", str(target)]):
            capsys.readouterr()
            assert cli(command) == 1, (target.name, command)
            assert capsys.readouterr().err.startswith("FAILED: "), (target.name, command)
    capsys.readouterr()
    assert cli(["info", str(tmp_path / "missing.sqlite")]) == 1
    assert "does not exist" in capsys.readouterr().err
    with PuzzleDatabase(path) as db:
        assert not _closed(connections[-1])
    assert _closed(connections[-1]) and db.group == "le7"


def test_materialize_duplicate_and_mixed_split_refs(database):
    path, _ = database
    with PuzzleDatabase(path) as db:
        whole = {split: db.materialize(db.refs(split, 6)) for split in fmt.SPLITS}
        position = {}
        for split, batch in whole.items():
            for row, ref in enumerate(batch.refs.tolist()):
                position[tuple(ref)] = (split, row)
        rng = np.random.default_rng(3)
        picks = np.concatenate([db.sample(split, 6, 40, rng) for split in fmt.SPLITS])
        refs = np.concatenate([picks, picks[::3], picks[:5]])  # duplicates
        refs = refs[rng.permutation(len(refs))]               # arbitrary order
        assert len({split for split, _ in (position[tuple(r)] for r in refs.tolist())}) == 3
        assert len({tuple(r) for r in refs.tolist()}) < len(refs)
        batch = db.materialize(refs)
        assert np.array_equal(batch.refs, refs) and len(batch) == len(refs)
        for row, ref in enumerate(refs.tolist()):
            split, index = position[tuple(ref)]
            for name in ("clues", "givens", "solution", "shown_clues", "shown_givens"):
                assert np.array_equal(getattr(batch, name)[row],
                                      getattr(whole[split], name)[index]), (ref, name)
        # The same ref repeated many times, with nothing else.
        same = db.materialize(np.repeat(refs[:1], 7, axis=0))
        assert len(same) == 7 and (same.clues == same.clues[0]).all()


# --- the committed databases -------------------------------------------------

COMMITTED_MANIFEST = ROOT / "puzzle_bank" / "tuning_data_manifest.json"
RELOCATION_RECORD = ROOT / "puzzle_bank" / "tuning_data_generator_relocation.json"


def _hash_sources(sources):
    """generate.generator_source_sha256 over {file name: bytes}."""
    digest = hashlib.sha256()
    for name, data in sorted((gen.SOURCE_PREFIX + name, data) for name, data in sources.items()):
        digest.update(name.encode("utf-8") + b"\0")
        digest.update(len(data).to_bytes(8, "little"))
        digest.update(data)
    return digest.hexdigest()


def _relocated_hashes():
    """{historical generator_source_sha256: current one} from the relocation
    record, after checking that undoing its documented edits in the current
    sources reproduces the historical hash exactly."""
    record = json.loads(RELOCATION_RECORD.read_text())
    package = Path(gen.__file__).resolve().parent
    current = {path.name: path.read_bytes().decode("utf-8") for path in package.glob("*.py")}
    assert record["current"]["generator_source_sha256"] == gen.generator_source_sha256(), (
        "skyscraper_tools/puzzle_data sources changed after the relocation record: "
        "regenerate the databases with the recorded commands or revert the change")
    historical = dict(current)
    for edit in record["edits"]:
        text = historical[edit["file"]]
        assert text.count(edit["current"]) == 1, edit
        historical[edit["file"]] = text.replace(edit["current"], edit["historical"])
    sources = {name: text.encode("utf-8") for name, text in historical.items()}
    assert _hash_sources(sources) == record["historical"]["generator_source_sha256"]
    return {record["historical"]["generator_source_sha256"]:
            record["current"]["generator_source_sha256"]}


def test_relocation_record_reproduces_the_historical_generator_hash():
    assert _hash_sources({path.name: path.read_bytes() for path in
                          Path(gen.__file__).resolve().parent.glob("*.py")}) \
        == gen.generator_source_sha256()
    relocated = _relocated_hashes()
    entries = json.loads(COMMITTED_MANIFEST.read_text())["files"].values()
    assert {entry["generator_source_sha256"] for entry in entries} <= relocated.keys()


@pytest.mark.parametrize("group", sorted(gen.GROUPS))
def test_committed_database_matches_the_manifest(group):
    """The committed file is the one the manifest records, made by these sources.

    A change to any skyscraper_tools/puzzle_data/*.py changes
    generator_source_sha256: regenerate the databases with the recorded
    commands (README, "Generating and checking the files") or revert it.
    """
    entry = json.loads(COMMITTED_MANIFEST.read_text())["files"][f"tuning_data/{group}.sqlite"]
    path = ROOT / "puzzle_bank" / "tuning_data" / f"{group}.sqlite"
    assert path.is_file(), f"{path} is not committed"
    assert path.stat().st_size == entry["bytes"]
    assert gen.file_sha256(path) == entry["sha256"], (
        f"{path.name} differs from the manifest; regenerate it with the recorded command")
    with PuzzleDatabase(path) as db:
        assert db.meta["generator_source_sha256"] == entry["generator_source_sha256"]
        assert db.meta["format_version"] == entry["format_version"] == fmt.FORMAT_VERSION
        assert db.meta["seed"] == entry["seed"] and db.meta["created_at"] == entry["created_at"]
        assert "generator_commit" not in db.meta
    # The generator moved in #111; its recorded edits are checked against the
    # historical hash in _relocated_hashes. Any other change fails here.
    expected = _relocated_hashes().get(entry["generator_source_sha256"],
                                       entry["generator_source_sha256"])
    assert gen.generator_source_sha256() == expected, (
        "skyscraper_tools/puzzle_data/*.py changed since the databases were generated; "
        "regenerate them with the recorded commands or revert the change")
    assert f"--created-at {entry['created_at']}" in entry["command"]
