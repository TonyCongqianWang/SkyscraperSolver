"""The puzzle bank: levels, batched generation, collection rules and the file.

Needs the interface libraries (`python -m skyscraper_native.build`).
"""
import json
import re
import sqlite3

import pytest

np = pytest.importorskip("numpy")

from skyscraper_native import Solver
from skyscraper_tools.puzzle_bank import database, generate, levels, recipes
from skyscraper_tools.puzzle_bank.engine import Engine, canonical_puzzles, full_values
from skyscraper_tools.puzzle_data import format as fmt, latin


@pytest.fixture(scope="module")
def engine():
    return Engine(5)


def squares_of(size, count, seed=3):
    return latin.sample_chain(size, count, np.random.default_rng(seed), burn_in=2000, gap=50)


def test_levels_and_limits():
    assert len(levels.LEVELS) == 50 and len(levels.LIMITS) == 49
    names = [re.sub(r"_\d+$", "", name) for name in levels.LEVELS]
    assert [names.count(band) for band in ("easy", "medium", "hard", "extreme")] == [10, 10, 10, 20]
    assert (levels.LIMITS[0], levels.LIMITS[9], levels.LIMITS[29], levels.LIMITS[48]) == (
        500, 2580, 148769, 10322956)
    assert levels.level_index(500) == 0 and levels.level_index(501) == 1
    assert levels.level_index(10 ** 9) == 49
    points = np.array([1, 500, 501, 2580, 2581, 10322956, 10322957])
    assert recipes.levels_of(points).tolist() == [levels.level_index(p) for p in points.tolist()]


def test_rating_is_the_same_in_every_orientation(engine):
    full = full_values(squares_of(5, 40))
    shown = engine.add_givens(full, np.zeros(full.shape, dtype=bool), np.random.default_rng(1))
    points, rows = engine.rate(full, shown)
    assert (points > 0).all() and (rows["solutions_found"] == 1).all()
    for perm in fmt.symmetry_permutations(5):
        assert (engine.rate(full[:, perm], shown[:, perm])[0] == points).all()


def test_rating_refuses_ambiguous_puzzles(engine):
    full = full_values(squares_of(5, 2))
    with pytest.raises(RuntimeError, match="one solution"):
        engine.rate(full, np.zeros(full.shape, dtype=bool))


def test_minimal_puzzles_are_unique_and_irreducible(engine):
    full, shown = recipes.minimal_puzzles(engine, 60, np.random.default_rng(4))
    assert engine.unique(full, shown).all()
    rows, items = np.nonzero(shown)
    less = shown[rows]
    less[np.arange(rows.size), items] = False
    assert not engine.unique(full[rows], less).any()


def test_swap_keeps_puzzles_unique(engine):
    rng = np.random.default_rng(6)
    full, shown = recipes.minimal_puzzles(engine, 60, rng)
    before = shown.copy()
    changed = engine.swap(full, shown, rng)
    assert (shown == before).all() and (changed != shown).any()
    assert engine.unique(full, changed).all()


def test_canonical_puzzles_agree_for_all_orientations():
    squares = squares_of(4, 60)
    shown = np.random.default_rng(2).random((60, 32)) < 0.4
    expected = canonical_puzzles(squares, shown, 4)
    assert fmt.is_latin(expected[0], 4).all()
    full = full_values(squares)
    for perm in fmt.symmetry_permutations(4):
        square, mask = canonical_puzzles(full[:, perm][:, 16:], shown[:, perm], 4)
        assert (square == expected[0]).all() and (mask == expected[1]).all()


def collector(size=4, quota=10, per_solution=100):
    return generate.Collector(size, np.full((2, 50), quota), 50, per_solution)


def found(square, masks, points=100):
    masks = np.array(masks, dtype=bool)
    squares, masks = canonical_puzzles(np.repeat(square[None], len(masks), 0), masks, 4)
    return recipes.Found(squares, masks, np.full(len(masks), points), np.ones((len(masks), 3), int))


def test_collector_refuses_supersets_and_near_copies_of_a_solution():
    square = squares_of(4, 1)[0]
    base = np.zeros(32, dtype=bool)
    base[:8] = True
    more, near, other = base.copy(), base.copy(), base.copy()
    more[8:16] = True
    near[[0, 8]] = False, True
    other[:4], other[16:20] = False, True
    bank = collector()
    assert bank.add(found(square, [base])) == 1
    assert bank.add(found(square, [base])) == 0
    assert bank.add(found(square, [more])) == 0
    assert bank.add(found(square, [near])) == 0
    assert bank.add(found(square, [other])) == 1


def test_collector_sees_containment_through_symmetries_of_the_solution():
    # The cyclic square is its own transpose, so mirrored masks are the same puzzle.
    square = np.array([[1 + (r + c) % 4 for c in range(4)] for r in range(4)], np.uint8).ravel()
    symmetries = generate.self_symmetries(square, 4)
    assert symmetries
    # canonical_puzzles is skipped on purpose: the rows arrive in different orientations.
    mask = np.zeros(32, dtype=bool)
    mask[[0, 1, 2, 5, 17, 18, 19, 23]] = True
    larger = mask[symmetries[0]].copy()
    larger[np.flatnonzero(~larger)[:6]] = True
    bank = collector()
    row = lambda m: recipes.Found(square[None], m[None], np.array([100]), np.ones((1, 3), int))
    assert bank.add(row(mask)) == 1
    assert bank.add(row(larger)) == 0


def test_collector_limits_levels_and_puzzles_per_solution():
    square = squares_of(4, 1)[0]
    masks = np.zeros((3, 32), dtype=bool)
    for row in range(3):
        masks[row, 8 * row:8 * row + 8] = True
    assert collector(per_solution=2).add(found(square, masks)) == 2
    full = collector(quota=1)
    assert full.add(found(square, masks)) == 1
    assert full.need()[0] == 1 and full.need().shape == (50,)  # the other role still needs one


@pytest.fixture(scope="module")
def bank_files(engine, tmp_path_factory):
    """A small bank of size 5, generated twice with different numbers of workers."""
    config = {"seed": 5, "training_percent": 50, "split_sizes": [5], "most_givens_percent": 70, "rare_puzzles": 10,
              "fewest_puzzles": 3, "sizes": {"5": {
                  "puzzles": 40, "per_solution_and_level": 4, "sample_tasks": 2,
                  "search_tasks": 1}}}
    folders = []
    for workers in (1, 2):
        folder = tmp_path_factory.mktemp("bank")
        generate.run(config, folder, [5], workers)
        folders.append(folder)
    return folders


def contents(path):
    with sqlite3.connect(path) as connection:
        rows = [connection.execute(f"SELECT * FROM {table}").fetchall()
                for table in ("squares", "puzzles")]
    connection.close()
    return rows


def test_generated_bank_verifies_and_does_not_depend_on_workers(bank_files):
    paths = [folder / "puzzle-bank-v3-training.sqlite" for folder in bank_files]
    generate.verify(paths[0], 1)
    assert contents(paths[0]) == contents(paths[1])


def test_sizes_that_are_not_split_are_public_as_a_whole(bank_files, tmp_path):
    for path in bank_files[0].glob("*.npz"):
        (tmp_path / path.name).write_bytes(path.read_bytes())  # finished sizes are kept
    name = "puzzle-bank-v3-training.sqlite"
    with database.PuzzleBank(bank_files[0] / name) as bank:
        config = bank.meta["config"]
        split = bank.solutions(5)
    generate.run({**config, "split_sizes": []}, tmp_path, [5], 1)
    generate.verify(tmp_path / name, 1)
    with database.PuzzleBank(tmp_path / name) as bank:
        assert split < bank.solutions(5)
        assert bank.solutions(5) == {row.tobytes() for row in bank.materialize(bank.refs(5))[0].solution}


def test_finished_sizes_of_other_runs_are_refused(bank_files, tmp_path, monkeypatch):
    public = bank_files[0] / "puzzle-bank-v3-training.sqlite"
    with database.PuzzleBank(public) as bank:
        config = bank.meta["config"]
    for path in bank_files[0].glob("*.npz"):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    generate.run_private(config, public, tmp_path, [5], 1, seed=1)
    private = tmp_path / "size_5_private.npz"
    with np.load(private) as arrays:
        assert "seed" not in json.loads(str(arrays["made_from"]))
    before = private.read_bytes()
    generate.run_private(config, public, tmp_path, [5], 1, seed=2)  # another seed is fine
    assert private.read_bytes() == before

    other_public = tmp_path / "other.sqlite"
    other_public.write_bytes(public.read_bytes())
    with sqlite3.connect(other_public) as connection:
        connection.execute("DELETE FROM squares WHERE id = 1")
    connection.close()
    changed = {**config, "most_givens_percent": 60}
    with pytest.raises(ValueError, match="another output folder"):
        generate.run({**config, "seed": 6}, tmp_path, [5], 1)
    with pytest.raises(ValueError, match="another output folder"):
        generate.run_private(changed, public, tmp_path, [5], 1)
    with pytest.raises(ValueError, match="another output folder"):
        generate.run_private(config, other_public, tmp_path, [5], 1)
    with pytest.raises(FileNotFoundError):
        generate.run_private(config, tmp_path / "missing.sqlite", tmp_path, [5], 1)
    with monkeypatch.context() as patch:
        patch.setattr(generate, "solver_build", lambda: {"commit": "other"})
        with pytest.raises(ValueError, match="another output folder"):
            generate.run(config, tmp_path, [5], 1)
        with pytest.raises(ValueError, match="another output folder"):
            generate.run_private(config, public, tmp_path, [5], 1)
    with np.load(private) as arrays:
        old = [arrays[name] for name in arrays.files if name != "made_from"]
    np.savez_compressed(private, *old)  # without a record
    with pytest.raises(ValueError, match="another output folder"):
        generate.run_private(config, public, tmp_path, [5], 1)


def test_sizes_without_puzzles_are_reported(bank_files, tmp_path):
    public = bank_files[0] / "puzzle-bank-v3-training.sqlite"
    with database.PuzzleBank(public) as bank:
        assert bank.solutions(6) == set()
        config = bank.meta["config"]
    with pytest.raises(ValueError, match="has no puzzles of size 6"):
        generate.run_private(config, public, tmp_path, [5, 6], 1)
    strict = {**config, "fewest_puzzles": 1000}
    with pytest.raises(ValueError, match="size 5: no puzzle is kept"):
        generate.run(strict, tmp_path, [5], 1)
    with pytest.raises(ValueError, match="size 5: no puzzle is kept"):
        generate.run_private(strict, public, tmp_path, [5], 1)


def test_sample_can_find_no_wanted_puzzle():
    result = recipes.sample(4, [1], np.zeros(50), 11)
    assert result.squares.shape == (0, 16) and result.shown.shape == (0, 32)
    assert result.points.shape == (0,) and result.counts.shape == (0, 3)
    assert collector().add(result) == 0


def test_private_bank_shares_no_solution_and_keeps_its_seed_secret(bank_files, tmp_path):
    public = bank_files[0] / "puzzle-bank-v3-training.sqlite"
    with database.PuzzleBank(public) as bank:
        config = bank.meta["config"]
    # The seed of the public bank would give its solutions again.
    generate.run_private(config, public, tmp_path, [5], 1, seed=config["seed"])
    private = tmp_path / "puzzle-bank-v3-multiplayer.sqlite"
    generate.verify(private, 1, public=public)
    with database.PuzzleBank(private) as bank:
        assert bank.meta["split"] == "multiplayer" and "seed" not in bank.meta["config"]
        assert max(bank.counts()[5].values()) == 20
    with pytest.raises(ValueError, match="is also in"):
        generate.verify(public, 1, public=public)
    empty = tmp_path / "empty.sqlite"
    empty.write_bytes(public.read_bytes())
    with sqlite3.connect(empty) as connection:
        for table in ("puzzles", "squares"):
            connection.execute(f"DELETE FROM {table}")
    connection.close()
    with pytest.raises(ValueError, match="empty.sqlite has no puzzles of size 5"):
        generate.verify(private, 1, public=empty)


def test_bank_reader(bank_files):
    with database.PuzzleBank(bank_files[0] / "puzzle-bank-v3-training.sqlite") as bank:
        counts = bank.counts()[5]
        level = max(counts, key=counts.get)
        refs = bank.refs(5, level)
        assert len(refs) == counts[level] and len(bank.refs(5)) == sum(counts.values())
        picked = bank.sample(5, 5, np.random.default_rng(1), level)[::-1]
        batch, ratings = bank.materialize(picked)
        assert (batch.refs == picked).all()
        assert (ratings["level"] == levels.LEVELS.index(level)).all()
        assert (batch.shown_clues >= 5).all() and (batch.shown_givens <= 17).all()
        result = Solver().solve_batch(batch.clues, size=5, givens=batch.givens, max_solutions=2,
                                      grids=True)
        grids = np.frombuffer(result.grids, np.uint8).reshape(5, 2, 25)
        assert (grids[:, 0] == batch.solution).all()
        with pytest.raises(KeyError):
            bank.materialize([[10 ** 6, 0]])


@pytest.mark.parametrize("statement, message", [
    ("UPDATE puzzles SET points = points + 1 WHERE rowid_test", "rating differs|does not fit"),
    ("UPDATE puzzles SET level = level + 1 WHERE rowid_test", "level does not fit"),
    ("UPDATE puzzles SET mask = zeroblob(length(mask)) WHERE rowid_test", "fewer than 5 clues"),
])
def test_verify_finds_damage(bank_files, tmp_path, statement, message):
    path = tmp_path / "damaged.sqlite"
    path.write_bytes((bank_files[0] / "puzzle-bank-v3-training.sqlite").read_bytes())
    with sqlite3.connect(path) as connection:
        connection.execute(statement.replace(
            "rowid_test", "square_id = (SELECT min(square_id) FROM puzzles) AND mask_index = 0"))
    connection.close()
    with pytest.raises(ValueError, match=message):
        generate.verify(path, 1)


def test_verify_finds_too_many_givens(bank_files, tmp_path):
    path = tmp_path / "strict.sqlite"
    path.write_bytes((bank_files[0] / "puzzle-bank-v3-training.sqlite").read_bytes())
    with database.PuzzleBank(path) as bank:
        config = bank.meta["config"]
        most = bank.materialize(bank.refs(5))[0].shown_givens.max()
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE meta SET value = ? WHERE key = 'config'",
                           [json.dumps({**config, "most_givens_percent": int(most) * 4 - 4})])
    connection.close()
    with pytest.raises(ValueError, match=f"more than {most - 1} givens"):
        generate.verify(path, 1)


@pytest.mark.parametrize("turned", [False, True])
def test_verify_finds_near_copies(tmp_path, turned):
    square = np.array([[1 + (r + c) % 4 for c in range(4)] for r in range(4)], np.uint8).ravel()
    mask = np.zeros(32, dtype=bool)
    mask[[0, 1, 2, 5, 17, 18, 19, 23]] = True
    near = mask.copy()
    near[[0, 3]] = False, True
    if turned:  # the solution is its own mirror image
        near = near[generate.self_symmetries(square, 4)[0]]
        assert (near != mask).sum() >= 4
    path = tmp_path / "near.sqlite"
    database.write_database(path, "training", {4: (
        square[None], np.zeros(2, int), np.array([mask, near]), np.full(2, 100),
        np.ones((2, 3), int))}, {})
    with pytest.raises(ValueError, match="differ in fewer than 4"):
        generate.verify_solutions(path)


def test_configuration_lists_every_size():
    config = json.loads(generate.CONFIG.read_text())
    assert sorted(config["sizes"]) == [str(size) for size in range(4, 10)]
    for size in config["sizes"].values():
        assert generate.level_quotas(size, config["training_percent"]).sum() == 50 * size["puzzles"]


def test_scan_points(engine):
    full = full_values(squares_of(5, 2))
    shown = np.zeros_like(full, dtype=bool)
    shown[:, engine.edges:] = True
    shown[1, -1] = False
    operations, visits = engine.scan_counts(full, shown)
    assert operations.tolist() == [0, 1]
    assert visits.tolist() == [0, 9]
    assert engine.scan_points(full, shown, a=2, b=3) == pytest.approx([0, 29])
    assert engine.scan_points(full[:0], shown[:0], a=1, b=1).size == 0
    with pytest.raises(ValueError):
        engine.scan_points(full, shown, a=-1, b=1)


def test_scan_points_symmetry(engine):
    full = full_values(squares_of(5, 12))
    shown = engine.add_givens(full, np.zeros_like(full, dtype=bool), np.random.default_rng(42))
    expected = engine.scan_points(full, shown, a=1, b=2)
    for perm in engine.perms:
        assert np.array_equal(engine.scan_points(full[:, perm], shown[:, perm], a=1, b=2),
                              expected)


@pytest.mark.parametrize("size", [4, 9])
def test_scan_width_scales_with_size(size):
    engine = Engine(size)
    full = full_values(squares_of(size, 1))
    shown = np.zeros_like(full, dtype=bool)
    shown[:, engine.edges:-1] = True
    assert engine.scan_points(full, shown, a=0, b=1) == pytest.approx([2 * size - 1])
