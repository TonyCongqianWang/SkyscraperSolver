"""Ways to make puzzles, run in worker processes. Each task depends only on its arguments."""
from dataclasses import dataclass

import numpy as np

from skyscraper_tools.puzzle_data.latin import sample_chain
from .engine import Engine, canonical_puzzles, full_values
from .levels import LIMITS

# Numbers of hidden items that are shown again to make a minimal puzzle easier.
ADDITIONS = (0, 1, 2, 3, 4, 6, 8, 12, 18, 27)
SAMPLES = {4: 2000, 5: 2000, 6: 2000, 7: 1500, 8: 1000, 9: 500}
# Candidates and climbers of a search, and its rounds.
SEARCHES = {4: (4000, 100, 200), 5: (4000, 100, 300), 6: (6000, 100, 400), 7: (6000, 80, 400),
            8: (6000, 60, 500), 9: (3000, 30, 250)}
# A worse puzzle is accepted if ln(points) falls by less than an exponential
# variable with this mean.
TEMPERATURE = 0.1

_ENGINES = {}


@dataclass
class Found:
    """Rated puzzles of one size in canonical orientation."""
    squares: np.ndarray
    shown: np.ndarray
    points: np.ndarray
    counts: np.ndarray


def engine_for(size):
    if size not in _ENGINES:
        _ENGINES[size] = Engine(size)
    return _ENGINES[size]


def levels_of(points):
    return np.searchsorted(LIMITS, points)


def _found(engine, full, shown):
    squares, shown = canonical_puzzles(full[:, engine.edges:], shown, engine.size)
    full = full_values(squares)
    points, rows = engine.rate(full, shown)
    counts = np.stack([rows[name] for name in ("nodes", "clue_checks", "cells_checked")], axis=1)
    return Found(squares, shown, points, counts.astype(np.int64))


def _joined(parts):
    return Found(*(np.concatenate([getattr(part, name) for part in parts])
                   for name in ("squares", "shown", "points", "counts")))


def minimal_puzzles(engine, count, rng, all_clues=False):
    """Random solutions and irreducible puzzles of them.

    Half of the puzzles start from all clues, the others from a random share of
    them. Most hide givens before clues, which gives harder puzzles.
    """
    full = full_values(sample_chain(engine.size, count, rng))
    share = np.where(all_clues | (rng.random(count) < 0.5), 1.0, rng.uniform(0.1, 1.0, count))
    shown = np.zeros(full.shape, dtype=bool)
    shown[:, :engine.edges] = rng.random((count, engine.edges)) < share[:, None]
    shown = engine.add_givens(full, shown, rng)
    priority = rng.random(shown.shape)
    priority[:, engine.edges:] += np.where(all_clues | (rng.random(count) < 0.8), 1.0, 0.0)[:, None]
    return full, engine.minimize(full, shown, priority)


def sample(size, seed, need, most_givens):
    """One puzzle per random solution with at least `size` clues, made easier where easier levels need puzzles.

    need holds a weight per level. Of the candidates for a solution, which show
    more and more of it, one is drawn by the weights of their levels.
    """
    engine, rng = engine_for(size), np.random.default_rng(seed)
    full, base = minimal_puzzles(engine, SAMPLES[size], rng)
    # Without clues it would be a plain Latin square puzzle.
    order = np.argsort(np.where(base, -1.0, rng.random(base.shape))[:, :engine.edges], axis=1)
    base[:, :engine.edges] |= np.argsort(order, axis=1) < size
    rows = np.arange(len(full))
    keys = np.where(base, np.inf, rng.random(base.shape))
    # For half of the puzzles only cells are added. More clues mean more checks.
    keys[:, :engine.edges] += (rng.random(len(full)) < 0.5)[:, None] * 10.0
    rank = np.argsort(np.argsort(keys, axis=1), axis=1)
    best, chosen = np.full(len(full), -np.inf), base.copy()
    for added in ADDITIONS:
        shown = base | (rank < added)
        weight = need[levels_of(engine.quick_points(full, shown))]
        with np.errstate(divide="ignore"):
            score = np.log(weight) + rng.gumbel(size=len(full))
        score[shown[:, engine.edges:].sum(axis=1) > most_givens] = -np.inf
        better = score > best
        chosen[better], best[better] = shown[better], score[better]
    keep = rows[np.isfinite(best)]
    return _found(engine, full[keep], chosen[keep])


def search(size, seed, need, most_givens):
    """Change the hardest of many minimal puzzles step by step to harder ones."""
    engine, rng = engine_for(size), np.random.default_rng(seed)
    candidates, climbers, rounds = SEARCHES[size]
    parts = [minimal_puzzles(engine, min(500, candidates), rng, all_clues=True)
             for _ in range(-(-candidates // 500))]
    full, shown = (np.concatenate(arrays) for arrays in zip(*parts))
    enough = shown[:, :engine.edges].sum(axis=1) >= size
    full, shown = full[enough], shown[enough]
    # At small sizes solutions repeat, so several climbers can share one.
    order = np.argsort(-engine.quick_points(full, shown))[:climbers]
    full, shown = full[order], shown[order]
    current = _found(engine, full, shown)
    points, found = current.points.copy(), [current]
    for _ in range(rounds):
        trial = engine.swap(full, shown, rng)
        rows = np.flatnonzero((trial != shown).any(axis=1)
                              & (trial[:, :engine.edges].sum(axis=1) >= size)
                              & (trial[:, engine.edges:].sum(axis=1) <= most_givens)
                              & (engine.quick_points(full, trial) > points // 2))
        if not rows.size:
            continue
        result = _found(engine, full[rows], trial[rows])
        accepted = result.points >= points[rows] * np.exp(
            -TEMPERATURE * rng.exponential(size=rows.size))
        rows = rows[accepted]
        shown[rows], points[rows] = trial[rows], result.points[accepted]
        wanted = accepted & (need[levels_of(result.points)] > 0)
        found.append(Found(*(array[wanted] for array in (
            result.squares, result.shown, result.points, result.counts))))
    return _joined(found)


