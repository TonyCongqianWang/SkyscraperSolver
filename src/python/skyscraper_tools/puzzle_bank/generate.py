"""Generate the puzzle bank and verify it.

    python -m skyscraper_tools.puzzle_bank.generate run --output scratch/bank
    python -m skyscraper_tools.puzzle_bank.generate private --output scratch/bank \\
        --public scratch/bank/puzzle-bank-v3-training.sqlite
    python -m skyscraper_tools.puzzle_bank.generate verify scratch/bank/puzzle-bank-v3-training.sqlite
"""
import argparse
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import secrets
import time
import zipfile

import numpy as np

from skyscraper_native import Solver
from skyscraper_tools.puzzle_data.format import (
    is_latin, symmetry_permutations, visibility_clues,
)
from skyscraper_tools.repository import ROOT
from . import recipes
from .database import BANK_VERSION, COUNTS, PuzzleBank, write_database
from .engine import Engine, canonical_puzzles, full_values
from .levels import LEVELS, LIMITS

ROLES = ("training", "multiplayer")
CONFIG = ROOT / "puzzle_bank/bank_v3.json"
# Tasks that are planned before the results of earlier ones are known. The
# number is fixed, so that the bank does not depend on the number of workers.
PLANNED = 8


def as_integers(shown):
    return [int.from_bytes(row.tobytes(), "little")
            for row in np.packbits(shown, axis=1, bitorder="little")]


def self_symmetries(square, size):
    """Masks' index arrays of the symmetries that map the solution onto itself."""
    edges = 4 * size
    return [perm for perm in symmetry_permutations(size)[1:]
            if (square[perm[edges:] - edges] == square).all()]


@dataclass
class Solution:
    role: int
    symmetries: list
    masks: list = field(default_factory=list)
    levels: Counter = field(default_factory=Counter)


class Collector:
    """Accepts puzzles of one size while their level needs them.

    Two puzzles of the same solution differ in at least `size` shown items, and
    neither shows everything that the other one shows. No puzzle has one of the
    `excluded` solutions.
    """

    def __init__(self, size, quotas, training_percent, per_solution, excluded=frozenset()):
        self.size = size
        self.quotas = np.array(quotas)
        self.training_percent = training_percent
        self.per_solution = per_solution
        self.excluded = excluded
        self.solutions = {}
        self.counts = np.zeros((len(ROLES), len(LEVELS)), dtype=np.int64)
        self.rows = []

    def role(self, key):
        value = int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "little")
        return 0 if value % 100 < self.training_percent else 1

    def need(self):
        """Missing share of each level, the larger one of the two roles."""
        missing = np.maximum(self.quotas - self.counts, 0) / np.maximum(self.quotas, 1)
        return missing.max(axis=0)

    def add(self, found):
        shown = found.shown
        levels = np.searchsorted(LIMITS, found.points)
        added = 0
        for row, (square, mask, level) in enumerate(zip(found.squares, as_integers(shown),
                                                        levels.tolist())):
            key = square.tobytes()
            if key in self.excluded:
                continue
            entry = self.solutions.get(key)
            role = entry.role if entry else self.role(key)
            if self.counts[role, level] >= self.quotas[role, level]:
                continue
            if entry is None:
                entry = Solution(role, self_symmetries(square, self.size))
            elif entry.levels[level] >= self.per_solution:
                continue
            images = [mask, *as_integers(shown[row][np.array(entry.symmetries)])] \
                if entry.symmetries else [mask]
            if any(image & other in (image, other) or (image ^ other).bit_count() < self.size
                   for image in images for other in entry.masks):
                continue
            self.solutions[key] = entry
            entry.masks.append(mask)
            entry.levels[level] += 1
            self.counts[role, level] += 1
            self.rows.append((key, role, shown[row], int(found.points[row]), found.counts[row]))
            added += 1
        return added

    def result(self, role, smallest):
        """(squares, owner, shown, points, counts) of a role.

        Levels with fewer than `smallest` puzzles in both roles together are left out.
        """
        kept = self.counts.sum(axis=0) >= smallest
        rows = [row for row in self.rows
                if row[1] == role and kept[np.searchsorted(LIMITS, row[3])]]
        keys = sorted({row[0] for row in rows}, key=lambda key: hashlib.blake2b(key).digest())
        index = {key: position for position, key in enumerate(keys)}
        cells = self.size ** 2
        return (np.frombuffer(b"".join(keys), dtype=np.uint8).reshape(-1, cells),
                np.array([index[row[0]] for row in rows], dtype=np.int64),
                np.array([row[2] for row in rows], dtype=bool).reshape(-1, 4 * self.size + cells),
                np.array([row[3] for row in rows], dtype=np.int64),
                np.array([row[4] for row in rows], dtype=np.int64).reshape(-1, len(COUNTS)))


def run_tasks(executor, recipe, collector, size, seed, tasks, most_givens, *, stage):
    """Run up to `tasks` tasks of a recipe and stop once no level needs puzzles."""
    pending, started, report = deque(), 0, time.monotonic()
    done = 0
    while True:
        while started < tasks and len(pending) < PLANNED and collector.need().any():
            pending.append(executor.submit(recipe, size, [seed, size, stage, started],
                                           collector.need(), most_givens))
            started += 1
        if not pending:
            return done
        collector.add(pending.popleft().result())
        done += 1
        if time.monotonic() - report > 60:
            report = time.monotonic()
            print(f"  {recipe.__name__}: {done}/{tasks} tasks, {len(collector.rows):,} puzzles, "
                  f"{int((collector.need() > 0).sum())} levels open", flush=True)


def level_quotas(settings, percent):
    """Wanted puzzles per role and level."""
    training = settings["puzzles"] * percent // 100
    quotas = np.array([training, settings["puzzles"] - training], dtype=np.int64)
    return np.repeat(quotas[:, None], len(LEVELS), axis=1)


def generate_size(executor, size, config, excluded=frozenset()):
    settings = config["sizes"][str(size)]
    percent = config["training_percent"]
    quotas = level_quotas(settings, percent)
    most_givens = size * size * config["most_givens_percent"] // 100
    collector = Collector(size, quotas, percent, settings["per_solution_and_level"], excluded)
    start = time.monotonic()
    sampled = run_tasks(executor, recipes.sample, collector, size, config["seed"],
                        settings["sample_tasks"], most_givens, stage=0)
    # The rarest levels need a search. It aims for fewer puzzles.
    rare = config["rare_puzzles"]
    goal = np.array([rare * percent // 100, rare - rare * percent // 100])[:, None]
    collector.quotas = np.minimum(quotas, np.maximum(goal, collector.counts))
    searched = run_tasks(executor, recipes.search, collector, size, config["seed"],
                         settings["search_tasks"], most_givens, stage=1)
    print(f"size {size}: {len(collector.rows):,} puzzles of {len(collector.solutions):,} solutions "
          f"after {sampled} + {searched} tasks, {time.monotonic() - start:.0f} s", flush=True)
    for band in range(0, len(LEVELS), 10):
        both = collector.counts[:, band:band + 10].sum(axis=0)
        if both.any():
            print(f"  {LEVELS[band]:>11}+ {' '.join(f'{count:>6}' for count in both)}", flush=True)
    return collector


def solver_build():
    build = Solver("work_tunable").build_info()
    return {key: build[key] for key in ("commit", "compiler", "abi")}


def origin(size, config, solver, **more):
    """Text that names all that the puzzles of a size depend on."""
    # split_sizes only selects among finished puzzles.
    settings = {key: value for key, value in config.items() if key not in ("sizes", "split_sizes")}
    return json.dumps({**settings, "size": config["sizes"][str(size)], "solver": solver, **more},
                      sort_keys=True)


def save_arrays(path, arrays, made_from):
    pending = path.with_suffix(".tmp.npz")
    np.savez_compressed(pending, *arrays, made_from=made_from)
    pending.replace(path)


def load_arrays(path, made_from):
    try:
        with np.load(path) as arrays:
            stored = str(arrays["made_from"])
            result = tuple(arrays[name] for name in arrays.files if name != "made_from")
    except (KeyError, ValueError, OSError, EOFError, zipfile.BadZipFile):
        stored = None
    if stored != made_from:
        raise ValueError(f"{path} was made with other settings, another solver or another public "
                         "bank, or is not readable; use another output folder")
    return result


def load_finished(files, made_from):
    """The arrays of the files of a size, or None if one is missing."""
    loaded = [load_arrays(path, made_from) for path in files if path.is_file()]
    return loaded if len(loaded) == len(files) else None


def require_puzzles(size, part):
    if not len(part[1]):
        raise ValueError(f"size {size}: no puzzle is kept; change its settings or leave it out")


def joined(first, second):
    """The arrays of two sets of puzzles that share no solution."""
    squares, owner, *rest = second
    parts = zip(first, (squares, owner + len(first[0]), *rest))
    return tuple(np.concatenate(pair) for pair in parts)


def write_bank(output, split, sizes, config):
    path = output / f"puzzle-bank-{BANK_VERSION}-{split}.sqlite"
    write_database(path, split, sizes, {"config": config, "solver": solver_build()})
    with PuzzleBank(path) as bank:
        counts = bank.counts()
    path.with_suffix(".counts.json").write_text(json.dumps(counts, indent=1) + "\n")
    print(f"{path.name}: {sum(sum(c.values()) for c in counts.values()):,} puzzles", flush=True)


def run(config, output, sizes, workers):
    """Generate the public bank.

    At the sizes in `split_sizes` the multiplayer solutions are left to a private bank.
    """
    output.mkdir(parents=True, exist_ok=True)
    solver = solver_build()
    made_from = {size: origin(size, config, solver) for size in sizes}
    files = {size: [output / f"size_{size}_{role}.npz" for role in ROLES] for size in sizes}
    # All files are checked before the first size is generated.
    finished = {size: load_finished(files[size], made_from[size]) for size in sizes}
    parts = {}
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(workers, mp_context=context) as executor:
        for size, results in finished.items():
            new = results is None
            if new:
                collector = generate_size(executor, size, config)
                results = [collector.result(index, config["fewest_puzzles"])
                           for index in range(len(ROLES))]
            parts[size] = results[0] if size in config["split_sizes"] else joined(*results)
            require_puzzles(size, parts[size])
            if new:
                for path, arrays in zip(files[size], results):
                    save_arrays(path, arrays, made_from[size])
    write_bank(output, ROLES[0], parts, config)


def solutions_hash(solutions):
    return hashlib.blake2b(b"".join(sorted(solutions)), digest_size=16).hexdigest()


def require_sizes(bank, sizes):
    missing = sorted(set(sizes) - set(bank.sizes))
    if missing:
        raise ValueError(f"{bank.path.name} has no puzzles of size "
                         f"{', '.join(map(str, missing))}")


def run_private(config, public, output, sizes, workers, seed=None):
    """Generate a multiplayer bank without any solution of the public one.

    The seed is random and not stored, as the bank could be made again with it.
    """
    output.mkdir(parents=True, exist_ok=True)
    stored = {key: value for key, value in config.items() if key != "seed"}
    with PuzzleBank(public) as bank:
        require_sizes(bank, sizes)
        excluded = {size: bank.solutions(size) for size in sizes}
    # The seed is left out, as it must stay secret.
    solver = solver_build()
    made_from = {size: origin(size, stored, solver, public=solutions_hash(excluded[size]))
                 for size in sizes}
    files = {size: output / f"size_{size}_private.npz" for size in sizes}
    finished = {size: load_finished([files[size]], made_from[size]) for size in sizes}
    config = {**config, "seed": secrets.randbits(64) if seed is None else seed,
              "training_percent": 0}
    share = 100 - stored["training_percent"]
    config["sizes"] = {size: {**settings, "puzzles": settings["puzzles"] * share // 100}
                       for size, settings in config["sizes"].items()}
    for name in ("rare_puzzles", "fewest_puzzles"):
        config[name] = config[name] * share // 100
    parts = {}
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(workers, mp_context=context) as executor:
        for size, results in finished.items():
            if results is None:
                collector = generate_size(executor, size, config, excluded[size])
                results = [collector.result(1, config["fewest_puzzles"])]
                require_puzzles(size, results[0])
                save_arrays(files[size], results[0], made_from[size])
            parts[size] = results[0]
    write_bank(output, ROLES[1], parts, stored)


def verify_part(path, size, start, stop, rate):
    """Check puzzles start to stop of a size against the solver. Returns their number."""
    with PuzzleBank(path) as bank:
        refs = bank.refs(size)[start:stop]
        batch, stored = bank.materialize(refs)
        most_givens = size * size * bank.meta["config"]["most_givens_percent"] // 100
    squares, edges = batch.solution, 4 * size
    if batch.shown_clues.min() < size:
        raise ValueError(f"size {size}: a puzzle has fewer than {size} clues")
    if batch.shown_givens.max() > most_givens:
        raise ValueError(f"size {size}: a puzzle has more than {most_givens} givens")
    full = full_values(squares)
    shown = np.concatenate([batch.clues, batch.givens], axis=1) > 0
    if not is_latin(squares, size).all():
        raise ValueError(f"size {size}: a solution is not a Latin square")
    if ((batch.clues != 0) & (batch.clues != visibility_clues(squares))).any():
        raise ValueError(f"size {size}: a clue does not fit its solution")
    if (np.searchsorted(LIMITS, stored["points"]) != stored["level"]).any():
        raise ValueError(f"size {size}: a level does not fit its points")
    engine = Engine(size)
    # One solution that exists is this one: all shown values come from it.
    if not engine.unique(full, shown).all():
        raise ValueError(f"size {size}: a puzzle has several solutions")
    if rate:
        points, rows = engine.rate(full, shown)
        if (points != stored["points"]).any() or any(
                (rows[name] != stored[name]).any() for name in COUNTS):
            raise ValueError(f"size {size}: a stored rating differs")
    turned, masks = canonical_puzzles(squares, shown, size)
    if (turned != squares).any() or (masks != shown).any():
        raise ValueError(f"size {size}: a puzzle is not in its canonical orientation")
    return len(refs)


def verify_solutions(path):
    """No solution appears twice, and its puzzles differ as the Collector demands."""
    with PuzzleBank(path) as bank:
        for size in bank.sizes:
            seen, squares, masks = {}, {}, {}
            refs = bank.refs(size)
            for start in range(0, len(refs), 20000):
                batch, _ = bank.materialize(refs[start:start + 20000])
                shown = np.concatenate([batch.clues, batch.givens], axis=1) > 0
                for number, square, mask, row in zip(batch.refs[:, 0].tolist(), batch.solution,
                                                     as_integers(shown), shown):
                    key = square.tobytes()
                    if seen.setdefault(key, number) != number:
                        raise ValueError(f"size {size}: a solution is stored twice")
                    if number not in squares:
                        squares[number] = self_symmetries(square, size)
                        masks[number] = []
                    images = [mask] + [as_integers(row[None, perm])[0] for perm in squares[number]]
                    if any(image & other in (image, other)
                           for image in images for other in masks[number]):
                        raise ValueError(f"size {size}: a puzzle contains another one")
                    if any((image ^ other).bit_count() < size
                           for image in images for other in masks[number]):
                        raise ValueError(f"size {size}: two puzzles of a solution differ in "
                                         f"fewer than {size} shown items")
                    masks[number].append(mask)


def verify(path, workers, rate=True, public=None):
    with PuzzleBank(path) as bank:
        totals = {size: len(bank.refs(size)) for size in bank.sizes}
        if public is not None:
            with PuzzleBank(public) as other:
                require_sizes(other, bank.sizes)
                for size in bank.sizes:
                    if bank.solutions(size) & other.solutions(size):
                        raise ValueError(f"size {size}: a solution is also in {other.path.name}")
    tasks = [(path, size, start, start + 2000, rate)
             for size, total in totals.items() for start in range(0, total, 2000)]
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(workers, mp_context=context) as executor:
        solutions = executor.submit(verify_solutions, path)
        checked = sum(executor.map(verify_part, *zip(*tasks)))
        solutions.result()
    print(f"{path.name}: {checked:,} puzzles verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("run", help="generate the public bank")
    private = commands.add_parser("private", help="generate a multiplayer bank with a secret seed")
    private.add_argument("--public", type=Path, required=True,
                         help="public bank, whose solutions are not used")
    for command in (make, private):
        command.add_argument("--config", type=Path, default=CONFIG)
        command.add_argument("--output", type=Path, required=True, help="finished sizes are kept")
        command.add_argument("--sizes", type=int, nargs="+", choices=range(4, 10),
                             default=range(4, 10),
                             help="the file will contain only these sizes (default: all)")
    check = commands.add_parser("verify", help="solve and rate every puzzle of a bank again")
    check.add_argument("bank", type=Path)
    check.add_argument("--no-ratings", action="store_true", help="only check that they are unique")
    check.add_argument("--public", type=Path, help="also check that no solution is in this bank")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.command == "run":
        run(json.loads(args.config.read_text()), args.output, args.sizes, args.workers)
    elif args.command == "private":
        run_private(json.loads(args.config.read_text()), args.public, args.output, args.sizes,
                    args.workers)
    else:
        verify(args.bank, args.workers, not args.no_ratings, args.public)


if __name__ == "__main__":
    main()
