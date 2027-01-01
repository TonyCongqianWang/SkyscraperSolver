"""Batched building blocks of the puzzle bank generator.

A batch holds puzzles of one size as two arrays: `full` (rows, 4n + n*n) has all
clues and cells of the solutions, and `shown` is a Boolean mask of the same
shape. Every step works on all puzzles of a batch at once, so that the solver
gets large batches.
"""
import numpy as np

from skyscraper_native import Solver, Status
from skyscraper_native.solver import Row

from skyscraper_tools.puzzle_data.format import _words, symmetry_permutations, visibility_clues
from .levels import COUNTER_WEIGHTS, CELL_POINTS

ROW = np.dtype(Row)


def full_values(squares):
    """All clues followed by all cells of (rows, n*n) solutions."""
    return np.concatenate([visibility_clues(squares), squares], axis=1)


def canonical_puzzles(squares, shown, size):
    """The orientation with the smallest solution, then with the smallest mask."""
    edges, perms = 4 * size, symmetry_permutations(size)
    turned_squares = squares[:, perms[:, edges:] - edges]
    turned_masks = shown[:, perms]
    words = _words(np.concatenate([turned_squares, turned_masks.astype(np.uint8)], axis=2))
    alive = np.ones(words.shape[:2], dtype=bool)
    for column in range(words.shape[2]):
        values = np.where(alive, words[:, :, column], np.iinfo(np.uint64).max)
        alive &= values == values.min(axis=1, keepdims=True)
    pick, rows = alive.argmax(axis=1), np.arange(len(squares))
    return turned_squares[rows, pick], turned_masks[rows, pick]


class Engine:
    """Uniqueness checks and ratings for puzzles of one size."""

    def __init__(self, size):
        self.size = size
        self.edges = 4 * size
        self.width = self.edges + size * size
        self.perms = symmetry_permutations(size)
        self._checker = Solver("native_fixed")
        self._rater = Solver("work_tunable")
        self._weights = np.array([COUNTER_WEIGHTS.get(name, 0) for name in self._rater.work_names],
                                 dtype=np.int64)

    def _solve(self, solver, full, shown, **options):
        values = np.where(shown, full, 0).astype(np.uint8)
        result = solver.solve_batch(np.ascontiguousarray(values[:, :self.edges]), size=self.size,
                                    givens=np.ascontiguousarray(values[:, self.edges:]),
                                    max_solutions=2, **options)
        rows = np.frombuffer(result.rows, dtype=ROW)
        if not np.isin(rows["status"], (Status.COMPLETE, Status.LIMIT)).all():
            raise RuntimeError("the solver did not finish every puzzle")
        return result, rows

    def unique(self, full, shown):
        if not len(shown):
            return np.zeros(0, dtype=bool)
        return self._solve(self._checker, full, shown)[1]["solutions_found"] == 1

    def _work(self, full, shown):
        if not len(shown):
            return (np.empty((0, len(self._rater.work_names)), dtype=np.int64),
                    np.empty(0, dtype=ROW))
        result, rows = self._solve(self._rater, full, shown, work=True)
        if (rows["solutions_found"] != 1).any():
            raise RuntimeError("only puzzles with one solution can be rated")
        work = np.frombuffer(result.work, dtype=np.uint64).reshape(len(shown), -1)
        return work.astype(np.int64), rows

    def _points(self, full, shown):
        work, rows = self._work(full, shown)
        points = work @ self._weights - CELL_POINTS * self.size ** 2
        return points, rows

    def quick_points(self, full, shown):
        """Points in the given orientation only."""
        return self._points(full, shown)[0]

    def rate(self, full, shown):
        """(points, solver rows): geometric mean over the eight orientations.

        The rows hold the search counts of the given orientation.
        """
        logarithms = []
        for index, perm in enumerate(self.perms):
            points, rows = self._points(full[:, perm], shown[:, perm])
            if index == 0:
                own = rows
            logarithms.append(np.log(np.maximum(points, 1)))
        # Sorted, so that all orientations of a puzzle give exactly the same sum.
        mean = np.sort(logarithms, axis=0).sum(axis=0) / len(self.perms)
        return np.rint(np.exp(mean)).astype(np.int64), own

    def scan_counts(self, full, shown):
        """Experimental operation and cell visit counts for one orientation.

        A placement scans its row and column, including their intersection
        once. Given cells require no placement. Each invalidated candidate
        touches one cell, even when several candidates leave the same cell.
        """
        work, _ = self._work(full, shown)
        counts = dict(zip(self._rater.work_names, work.T))
        placements = counts["assignment"] - np.count_nonzero(shown[:, self.edges:], axis=1)
        removals = counts["domain_invalidation"]
        operations = (counts["constraint_check_call"] + counts["selection_call"]
                      + placements + removals)
        visits = (counts["constraint_check_cell"] + counts["selection_cell"]
                  + placements * (2 * self.size - 1) + removals)
        return operations, visits

    def scan_points(self, full, shown, *, a, b):
        """Experimental a per operation plus b per cell, averaged over symmetries.

        Returns floating point scores independent of the published level limits.
        """
        if not np.isfinite([a, b]).all() or a < 0 or b < 0:
            raise ValueError("scan costs must be finite and nonnegative")
        samples = []
        for perm in self.perms:
            operations, visits = self.scan_counts(full[:, perm], shown[:, perm])
            samples.append(float(a) * operations + float(b) * visits)
        values = np.sort(samples, axis=0)
        # A completely given puzzle can have zero cost.
        logs = np.log(values, out=np.zeros_like(values), where=values > 0)
        return np.where(values[0] == 0, 0, np.exp(logs.mean(axis=0)))

    def add_givens(self, full, shown, rng):
        """Show cells in random order until each puzzle is unique.

        A puzzle stays unique when more is shown, so bisection finds the number
        of cells that adding them one by one would need.
        """
        shown = shown.copy()
        cells = self.size ** 2
        rank = np.argsort(np.argsort(rng.random((len(shown), cells)), axis=1), axis=1)
        low = np.zeros(len(shown), dtype=np.int64)
        high = np.where(self.unique(full, shown), 0, cells)
        guess = max(1, cells // 5)
        while True:
            rows = np.flatnonzero(high - low > 1)
            if not rows.size:
                break
            middle = np.where(high[rows] == cells, np.minimum(low[rows] + guess, cells - 1),
                              (high[rows] + low[rows]) // 2)
            trial = shown[rows]
            trial[:, self.edges:] |= rank[rows] < middle[:, None]
            unique = self.unique(full[rows], trial)
            high[rows[unique]] = middle[unique]
            low[rows[~unique]] = middle[~unique]
        shown[:, self.edges:] |= rank < high[:, None]
        return shown

    def minimize(self, full, shown, priority):
        """Hide whatever is not needed, in descending order of priority."""
        shown = shown.copy()
        order = np.argsort(np.where(shown, -priority, np.inf), axis=1)
        counts = shown.sum(axis=1)
        for step in range(counts.max(initial=0)):
            rows = np.flatnonzero(counts > step)
            items = order[rows, step]
            trial = shown[rows]
            trial[np.arange(rows.size), items] = False
            unique = self.unique(full[rows], trial)
            shown[rows[unique], items[unique]] = False
        return shown

    def swap(self, full, shown, rng):
        """Hide one item and repair the puzzle with others, then try to hide one more.

        Each added item excludes a second solution that the solver found. The
        hidden item comes back only if nothing else excludes it.
        """
        shown = shown.copy()
        index = np.arange(len(shown))
        dropped = np.where(shown, rng.random(shown.shape), -1.0).argmax(axis=1)
        shown[index, dropped] = False
        active = index
        while active.size:
            result, rows = self._solve(self._checker, full[active], shown[active], grids=True)
            grids = np.frombuffer(result.grids, dtype=np.uint8).reshape(len(active), 2, -1)
            open_rows = np.flatnonzero(rows["solutions_found"] == 2)
            active = active[open_rows]
            if not active.size:
                break
            grids = grids[open_rows]
            second = np.where((grids[:, 0] == full[active, self.edges:]).all(axis=1)[:, None],
                              grids[:, 1], grids[:, 0])
            weight = np.where(full_values(second) != full[active], 1 + rng.random(
                (active.size, self.width)), 0)
            weight[np.arange(active.size), dropped[active]] *= 0.1
            shown[active, weight.argmax(axis=1)] = True
        trial = shown.copy()
        trial[index, np.where(shown, rng.random(shown.shape), -1.0).argmax(axis=1)] = False
        unique = self.unique(full, trial)
        shown[unique] = trial[unique]
        return shown
