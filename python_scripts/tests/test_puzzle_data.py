"""Puzzle database: packing, masks, symmetry, uniqueness, determinism, reader, verify.

Generation runs at tiny counts with short chains, so these tests also run
without Numba (the kernel then runs as plain Python).
"""
import ast
import itertools
import json
from pathlib import Path
import shutil
import sqlite3

import numpy as np
import pytest

from python_scripts.puzzle_data import PuzzleBatch, PuzzleDatabase, pack_values, unpack_values
from python_scripts.puzzle_data import format as fmt, generate as gen, latin
from python_scripts.puzzle_data.__main__ import main as cli
from python_scripts.puzzle_data.verify import VerificationError, info, verify
from symmetry import get_symmetries_flat

ROOT = Path(__file__).resolve().parents[2]
TINY = {"train": 26, "val": 5, "benchmark": 5}
FAST = {"burn_in": 300, "gap": 40, "chain_length": 20}
CREATED = "2026-01-01T00:00:00Z"


def tiny(path, group="le7", seed=7, counts=TINY, masks=12, **options):
    settings = {**FAST, **options}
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
    rng = np.random.default_rng(3)
    square = random_square(size, 11)
    clues = fmt.visibility_clues(square[None])
    masks = gen.draw_masks(rng, 50, size)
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


def test_clue_order_matches_the_legacy_generator():
    pytest.importorskip("numba")
    from python_scripts.dataset_generation.generator import extract_clues_batch
    squares = latin.sample_chain(7, 30, np.random.default_rng(5), burn_in=500, gap=50)
    expected = np.concatenate(extract_clues_batch(squares.reshape(-1, 7, 7).astype(np.int32)),
                              axis=1)
    assert np.array_equal(fmt.visibility_clues(squares), expected)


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


# Counts and masks ----------------------------------------------------------

def test_split_counts_use_the_le7_ratio_and_largest_remainder():
    tree = ast.parse((ROOT / "python_scripts/dataset_generation/le7.py").read_text())
    assign = next(node for node in tree.body if isinstance(node, ast.Assign)
                  and node.targets[0].id == "TRAIN_COUNTS")
    assert ast.literal_eval(assign.value) == gen.LE7_WEIGHTS
    counts = gen.split_counts("le7", gen.DEFAULT_COUNTS)
    assert counts["train"] == {5: 3846, 6: 19231, 7: 76923}
    assert counts["val"] == {5: 385, 6: 1923, 7: 7692}
    assert counts["benchmark"] == {5: 769, 6: 3846, 7: 15385}
    assert gen.split_counts("s9", gen.DEFAULT_COUNTS)["val"] == {9: 10_000}


def test_mask_distribution_is_geometric_with_mean_one():
    size = 7
    masks = gen.draw_masks(np.random.default_rng(4), 200_000, size)
    removed = 4 * size - masks[:, :4 * size].sum(axis=1)
    shown = masks[:, 4 * size:].sum(axis=1)
    for k in (removed, shown):
        assert abs(k.mean() - 1) < 0.02
        frequencies = np.bincount(k, minlength=4)[:4] / k.size
        assert np.allclose(frequencies, [0.5, 0.25, 0.125, 0.0625], atol=0.005)
    assert abs(np.corrcoef(removed, shown)[0, 1]) < 0.01


def test_mask_sampler_keeps_puzzles_unique_across_squares():
    size = 5
    square = random_square(size, 2)
    perms = fmt.symmetry_permutations(size)
    # The same square twice, plus its transpose: every full-clue puzzle and
    # many sparse ones collide, so masks must be redrawn.
    squares = np.stack([square, square, square[perms[4, 4 * size:] - 4 * size]])
    clues = fmt.visibility_clues(squares)
    sampler = gen.MaskSampler(np.random.default_rng(0), 40)
    masks = sampler.sample(size, squares, clues)
    assert masks.shape == (3, 40, 4 * size + size * size)
    rows = np.repeat(np.arange(3), 40)
    vectors = fmt.puzzle_vectors(squares[rows], clues[rows], masks.reshape(120, -1), size)
    keys = fmt.canonical_words(vectors, perms)
    assert len({key.tobytes() for key in keys}) == 120
    assert sampler.resampled[size] > 30
    full = (masks.reshape(120, -1)[:, :4 * size].all(axis=1)
            & ~masks.reshape(120, -1)[:, 4 * size:].any(axis=1))
    assert full.sum() == 1


# Generated database ------------------------------------------------------

def test_database_meta_and_counts(database):
    path, report = database
    with PuzzleDatabase(path) as db:
        assert db.group == "le7" and db.sizes == [5, 6, 7]
        assert db.masks_per_square == 12
        meta = db.meta
        assert meta["format_version"] == 1 and meta["bits_per_value"] == 3
        assert meta["seed"] == 7 and meta["created_at"] == CREATED
        assert meta["mask_distribution"]["p"] == 0.5
        assert meta["mask_resamples"] == report["mask_resamples"]
        assert meta["mask_resamples"]["total"] > 0
        assert meta["counts"] == {"train": {"5": 1, "6": 5, "7": 20},
                                  "val": {"5": 0, "6": 1, "7": 4},
                                  "benchmark": {"5": 0, "6": 1, "7": 4}}
        assert db.count("train") == 26 and db.count("val", 7) == 4
        assert db.count("val", 5) == 0
        assert db.puzzle_count("train", 6) == 60 and db.puzzle_count("benchmark") == 60
        histogram = sum(c for _, _, c in meta["mask_k_histogram"]["by_size"]["7"])
        assert histogram == 28 * 12
        with pytest.raises(ValueError):
            db.count("test")
    assert info(path)["squares"]["train"] == {"5": 1, "6": 5, "7": 20}


def test_reader_refs_sample_and_materialize(database):
    path, _ = database
    with PuzzleDatabase(path) as db:
        refs = db.refs("train", 7)
        assert refs.dtype == np.int64 and refs.shape == (240, 2)
        ids = refs[::12, 0]
        assert np.all(np.diff(ids) > 0)
        assert np.array_equal(refs[:12, 1], np.arange(12))
        assert np.array_equal(db.refs("train", 7, 5, 30), refs[5:30])
        assert np.array_equal(db.refs("train", 7, -3), refs[-3:])
        sample = db.sample("train", 7, 240, np.random.default_rng(0))
        assert sample.dtype == np.int64 and sample.shape == (240, 2)
        assert {tuple(r) for r in sample.tolist()} == {tuple(r) for r in refs.tolist()}
        again = db.sample("train", 7, 50, np.random.default_rng(1))
        assert len({tuple(r) for r in again.tolist()}) == 50
        with pytest.raises(ValueError):
            db.sample("train", 7, 241, np.random.default_rng(0))
        batch = db.materialize(sample)
        assert isinstance(batch, PuzzleBatch) and batch.size == 7 and len(batch) == 240
        assert np.array_equal(batch.refs, sample)
        for name, width in (("clues", 28), ("givens", 49), ("solution", 49)):
            array = getattr(batch, name)
            assert array.dtype == np.uint8 and array.shape == (240, width)
            assert array.flags.c_contiguous
        assert batch.shown_clues.dtype == np.uint8 and batch.shown_givens.dtype == np.uint8
        assert np.array_equal(batch.shown_clues, (batch.clues > 0).sum(axis=1))
        assert np.array_equal(batch.shown_givens, (batch.givens > 0).sum(axis=1))
        mixed = np.concatenate([db.refs("train", 6, 0, 1), db.refs("train", 7, 0, 1)])
        with pytest.raises(ValueError):
            db.materialize(mixed)
        with pytest.raises(ValueError):
            db.materialize(np.array([[refs[0, 0], 12]]))
        with pytest.raises(KeyError):
            db.materialize(np.array([[10 ** 9, 0]]))
        batches = list(db.iter_batches("val", 7, 7))
        assert [len(b) for b in batches] == [7] * 6 + [6]
        assert np.array_equal(np.concatenate([b.refs for b in batches]), db.refs("val", 7))
    with pytest.raises(sqlite3.OperationalError):
        PuzzleDatabase(path)._connection.execute("DELETE FROM meta")


def test_mask_semantics_match_the_stored_bits(database):
    path, _ = database
    with PuzzleDatabase(path) as db:
        refs = db.refs("train", 6)
        batch = db.materialize(refs)
        connection = sqlite3.connect(path)
        rows = dict(((i, (s, c, m)) for i, s, c, m in connection.execute(
            "SELECT id, square, clues, masks FROM squares WHERE size = 6")))
        connection.close()
    width = fmt.mask_bytes(6)
    assert width == 8
    for k, (square_id, mask_index) in enumerate(refs.tolist()):
        square, clues, masks = rows[square_id]
        square = unpack_values(np.frombuffer(square, np.uint8), 3, 36)
        clues = unpack_values(np.frombuffer(clues, np.uint8), 3, 24)
        raw = masks[mask_index * width:(mask_index + 1) * width]
        bits = [(raw[i // 8] >> (i % 8)) & 1 for i in range(60)]
        assert np.array_equal(batch.solution[k], square)
        assert np.array_equal(clues, fmt.visibility_clues(square[None])[0])
        for i in range(24):
            assert batch.clues[k, i] == (clues[i] if bits[i] else 0)
        for i in range(36):
            assert batch.givens[k, i] == (square[i] if bits[24 + i] else 0)
        assert all(b == 0 for b in [(raw[-1] >> j) & 1 for j in range(60 % 8, 8)])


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
    assert verify(path)["puzzles"] == 36 * 12


def test_generation_is_deterministic(tmp_path, database):
    path, _ = database
    again = tmp_path / "again.sqlite"
    tiny(again, workers=2)
    assert again.read_bytes() == path.read_bytes()
    other = tmp_path / "other.sqlite"
    tiny(other, seed=8)
    assert other.read_bytes() != path.read_bytes()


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
        "SELECT id, square, clues, masks FROM squares WHERE size = 7 ORDER BY id LIMIT 2"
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
    masks = bytearray(first[0][3])
    masks[10:20] = masks[0:10]
    corrupt("duplicate_puzzle.sqlite", "puzzles duplicate", "UPDATE squares SET masks = ? WHERE id = ?",
            (bytes(masks), first[0][0]))
    corrupt("count.sqlite", "meta says", "DELETE FROM squares WHERE id = ?", (first[0][0],))
    corrupt("padding.sqlite", "stray padding", "UPDATE squares SET masks = ? WHERE id = ?",
            (first[0][3][:9] + bytes([first[0][3][9] | 0x80]) + first[0][3][10:],
             first[0][0]))


def test_cli_generate_info_and_manifest(tmp_path, capsys):
    output = tmp_path / "s8.sqlite"
    manifest = tmp_path / "manifest.json"
    assert cli(["generate", "--group", "s8", "--output", str(output), "--seed", "3",
                "--train", "3", "--val", "1", "--benchmark", "1", "--masks", "4",
                "--burn-in", "300", "--gap", "60", "--created-at", CREATED,
                "--manifest", str(manifest)]) == 0
    entry = json.loads(manifest.read_text())["files"]["s8.sqlite"]
    assert entry["group"] == "s8" and entry["seed"] == 3
    assert entry["counts"] == {"train": {"8": 3}, "val": {"8": 1}, "benchmark": {"8": 1}}
    assert entry["bytes"] == output.stat().st_size
    assert entry["sha256"] == gen.file_sha256(output)
    report = json.loads((tmp_path / "s8.sqlite.report.json").read_text())
    assert report["mask_resamples"]["total"] >= 0
    capsys.readouterr()
    assert cli(["info", str(output)]) == 0
    assert json.loads(capsys.readouterr().out)["bits_per_value"] == 4
    assert cli(["verify", str(output)]) == 0
