"""Puzzle databases end to end with the Python solver interface.

Builds the interface libraries into a temporary directory (a few seconds)
and solves materialized batches with native_fixed.
"""
import numpy as np
import pytest

from skyscraper_native import Solver, Status
from skyscraper_native.build import build
from skyscraper_tools.puzzle_data import PuzzleDatabase
from skyscraper_tools.puzzle_data import format as fmt, generate as gen

COUNTS = {"train": 26, "val": 5, "benchmark": 5}


@pytest.fixture(scope="module")
def solver(tmp_path_factory):
    directory = tmp_path_factory.mktemp("interface")
    build(directory)
    return Solver("native_fixed", library_dir=directory)


@pytest.fixture(scope="module")
def databases(tmp_path_factory):
    root = tmp_path_factory.mktemp("puzzle_data_solver")
    paths = []
    for group, counts in (("le7", COUNTS), ("s8", {"train": 4, "val": 1, "benchmark": 1}),
                          ("s9", {"train": 3, "val": 1, "benchmark": 1})):
        path = root / f"{group}.sqlite"
        gen.generate(group, path, seed=11, counts=counts, masks=10, burn_in=400, gap=60,
                     chain_length=20, created_at="2026-01-01T00:00:00Z",
                     log=lambda message: None)
        paths.append(path)
    return paths


def test_every_puzzle_has_its_square_as_a_solution(solver, databases):
    unique = 0
    for path in databases:
        with PuzzleDatabase(path) as db:
            for size in db.sizes:
                for split in fmt.SPLITS:
                    if not db.count(split, size):
                        continue
                    batch = db.materialize(db.refs(split, size))
                    result = solver.solve_batch(batch.clues, givens=batch.givens,
                                                max_solutions=2, grids=True)
                    assert result.processed == len(batch)
                    for row, outcome in enumerate(result.rows):
                        assert outcome.status in (Status.COMPLETE, Status.LIMIT)
                        assert outcome.solutions_found >= 1
                        if outcome.solutions_found == 1:
                            assert outcome.status == Status.COMPLETE
                            grid = np.frombuffer(bytes(result.solution_grids(row)), np.uint8)
                            assert np.array_equal(grid, batch.solution[row])
                            unique += 1
    assert unique > 0


def test_symmetric_puzzles_solve_consistently(solver, databases):
    with PuzzleDatabase(databases[0]) as db:
        for size in (5, 6):
            batch = db.materialize(db.refs("train", size))
            perms = fmt.symmetry_permutations(size)
            vectors = np.concatenate([batch.clues, batch.givens], axis=1)
            counts = None
            for perm in perms:
                moved = vectors[:, perm]
                result = solver.solve_batch(np.ascontiguousarray(moved[:, :4 * size]),
                                            givens=np.ascontiguousarray(moved[:, 4 * size:]),
                                            max_solutions=1000, grids=True)
                # A rare mask hides many clues; such puzzles may hit the limit.
                assert all(row.status in (Status.COMPLETE, Status.LIMIT) for row in result.rows)
                found = [(row.status, row.solutions_found) for row in result.rows]
                counts = found if counts is None else counts
                assert found == counts
                assert sum(row.status == Status.COMPLETE for row in result.rows) > len(batch) // 2
                # The transformed generator square is one of the solutions.
                cells = perm[4 * size:] - 4 * size
                for row in range(len(batch)):
                    if result.rows[row].status != Status.COMPLETE:
                        continue
                    grids = np.frombuffer(bytes(result.solution_grids(row)), np.uint8)
                    grids = grids.reshape(-1, size * size)
                    assert (grids == batch.solution[row][cells]).all(axis=1).any()
