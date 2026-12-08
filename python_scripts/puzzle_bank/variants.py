"""Sample additional clues and givens from a minimal puzzle's solution."""

from dataclasses import dataclass, field

import numpy as np

from .generate_unique import clues_for


@dataclass
class VariantSource:
    solution: list[int]
    clues: list[int]
    givens: list[int]
    full_clues: list[int] = field(init=False)
    missing_clues: list[int] = field(init=False)
    empty_cells: list[int] = field(init=False)

    def __post_init__(self):
        size = len(self.clues) // 4
        grid = [self.solution[i:i + size] for i in range(0, size * size, size)]
        self.full_clues = clues_for(grid)
        self.missing_clues = [i for i, value in enumerate(self.clues) if not value]
        self.empty_cells = [i for i, value in enumerate(self.givens) if not value]

    def draw(self, rng, given_limit):
        extra_clues = rng.randrange(len(self.missing_clues) + 1)
        given_count = len(self.givens) - len(self.empty_cells)
        max_extra = min(len(self.empty_cells), max(0, given_limit - given_count))
        extra_givens = rng.randrange(max_extra + 1)
        clues = self.clues[:]
        givens = self.givens[:]
        for i in rng.sample(self.missing_clues, extra_clues):
            clues[i] = self.full_clues[i]
        for i in rng.sample(self.empty_cells, extra_givens):
            givens[i] = self.solution[i]
        return clues, givens


class BatchVariantSampler:
    """Draw independent perturbations of randomly selected seeds in arrays."""

    def __init__(self, sources):
        self.clues = np.asarray([p.clues for p in sources], dtype=np.uint8)
        self.full_clues = np.asarray([p.full_clues for p in sources], dtype=np.uint8)
        self.givens = np.asarray([p.givens for p in sources], dtype=np.uint8)
        self.solutions = np.asarray([p.solution for p in sources], dtype=np.uint8)
        self.solution_bytes = tuple(row.tobytes() for row in self.solutions)
        self.given_counts = np.count_nonzero(self.givens, axis=1)
        self.positions = np.arange(self.givens.shape[1])

    def draw(self, rng, count, given_limit):
        seeds = rng.integers(len(self.clues), size=count)
        clues = self.clues[seeds]
        givens = self.givens[seeds]

        # A uniformly random inclusion probability makes the number of
        # added clues uniform. Conditional on the count, subsets are uniform.
        probability = rng.random((count, 1))
        add_clues = (clues == 0) & (rng.random(clues.shape) < probability)
        clues[add_clues] = self.full_clues[seeds][add_clues]

        area = len(self.positions)
        cap = given_limit
        if cap is None:
            cap = np.where(rng.integers(5, size=count) == 0, area, area // 3)
        already_given = self.given_counts[seeds]
        limit = np.clip(cap - already_given, 0, area - already_given)
        extra_count = rng.integers(limit + 1)

        # Shuffle all positions independently per puzzle, skip occupied
        # cells, and take a uniformly chosen number of the remaining cells.
        order = rng.permuted(np.broadcast_to(self.positions, givens.shape), axis=1)
        empty = np.take_along_axis(givens, order, axis=1) == 0
        chosen = empty & (np.cumsum(empty, axis=1) <= extra_count[:, None])
        rows, offsets = np.nonzero(chosen)
        cells = order[rows, offsets]
        givens[rows, cells] = self.solutions[seeds[rows], cells]
        return seeds, clues, givens
