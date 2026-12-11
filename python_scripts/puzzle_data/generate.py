"""Generate a puzzle database for one size group.

Determinism: every random stream is a NumPy PCG64 Generator seeded with
SeedSequence(seed, spawn_key=(stream, ...)). Square chains are independent
tasks consumed in chain order, and masks are drawn and deduplicated in
square id order in one process, so the worker count does not change the
output. With the same seed, code, SQLite version and created_at, the file is
byte-identical.
"""

from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import math
import multiprocessing
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import time

import numpy as np

from . import latin
from .format import (
    FORMAT_VERSION, GROUPS, SPLITS, canonical_words, group_bits, hash_words, mask_bytes,
    pack_values, puzzle_vectors, symmetry_permutations, visibility_clues,
)

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "puzzle_bank" / "tuning_data"
MANIFEST = ROOT / "puzzle_bank" / "tuning_data_manifest.json"
DEFAULT_SEED = 20261210
DEFAULT_COUNTS = {"train": 100_000, "val": 10_000, "benchmark": 20_000}
DEFAULT_MASKS = 100
# Size ratio of python_scripts/dataset_generation/le7.py (TRAIN_COUNTS).
LE7_WEIGHTS = {5: 10_000, 6: 50_000, 7: 200_000}
GROUP_CODE = {"le7": 7, "s8": 8, "s9": 9}
STREAM_SQUARES, STREAM_LAYOUT, STREAM_MASKS = 0, 1, 2
GEOMETRIC_P = 0.5
CHUNK_SQUARES = 2048
MAX_MASK_ROUNDS = 1000

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE squares (
    id INTEGER PRIMARY KEY,
    split TEXT NOT NULL CHECK (split IN ('train', 'val', 'benchmark')),
    size INTEGER NOT NULL,
    square BLOB NOT NULL,
    clues BLOB NOT NULL,
    masks BLOB NOT NULL
);
"""
INDEX = "CREATE INDEX squares_split_size ON squares (split, size);"


def _print(message):
    print(message, flush=True)


def rng_for(seed, *key):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed, spawn_key=key)))


def largest_remainder(total, weights):
    """Split total by weights ({key: weight}); ties go to the earlier key."""
    keys = list(weights)
    scale = sum(weights.values())
    quotas = [total * weights[key] / scale for key in keys]
    counts = [math.floor(quota) for quota in quotas]
    order = sorted(range(len(keys)), key=lambda i: (counts[i] - quotas[i], i))
    for i in order[:total - sum(counts)]:
        counts[i] += 1
    return dict(zip(keys, counts))


def split_counts(group, counts):
    """{split: {size: squares}} for a group and per-split totals."""
    weights = LE7_WEIGHTS if group == "le7" else {GROUPS[group][0]: 1}
    return {split: largest_remainder(counts[split], weights) for split in SPLITS}


def git_commit():
    """Checkout commit, with -dirty-<diff hash> for tracked changes, or "unknown"."""
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True, check=True, timeout=30).stdout.strip()
        diff = subprocess.run(["git", "diff", "HEAD", "--binary"], cwd=ROOT,
                              capture_output=True, check=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        return "unknown"
    return commit + ("-dirty-" + hashlib.sha256(diff).hexdigest()[:12] if diff else "")


def _chain(task):
    size, seed, index, length, burn_in, gap = task
    return latin.sample_chain(size, length, rng_for(seed, STREAM_SQUARES, size, index),
                              burn_in=burn_in, gap=gap)


def unique_squares(size, total, seed, *, burn_in, gap, chain_length, pool=None, log=_print):
    """total uniform Latin squares, pairwise distinct modulo the 8 symmetries.

    Chains are consumed in index order and the first occurrence of each orbit
    is kept, so the result does not depend on the pool.
    """
    cells = symmetry_permutations(size)[:, 4 * size:] - 4 * size
    seen = set()
    kept = []
    chains = rejected = 0
    stale = 0
    while len(kept) < total:
        missing = total - len(kept)
        batch = max(1, math.ceil(missing * 1.05 / chain_length))
        tasks = [(size, seed, chains + i, chain_length, burn_in, gap) for i in range(batch)]
        results = pool.map(_chain, tasks, chunksize=4) if pool else map(_chain, tasks)
        before = len(kept)
        for squares in results:
            chains += 1
            keys = canonical_words(squares, cells)
            for row, key in enumerate(keys):
                key = key.tobytes()
                if key in seen:
                    rejected += 1
                    continue
                seen.add(key)
                kept.append(squares[row])
                if len(kept) == total:
                    break
            if len(kept) == total:
                break
        stale = stale + 1 if len(kept) == before else 0
        if stale >= 5:
            raise RuntimeError(f"size {size}: no new squares in five rounds")
        log(f"  size {size}: {len(kept):,}/{total:,} unique squares")
    stats = {"chains": chains, "duplicates_rejected": rejected}
    return np.array(kept, dtype=np.uint8).reshape(total, size * size), stats


def draw_masks(rng, count, size):
    """(count, 4n + n*n) bool masks (True = shown) and the drawn k values."""
    clues, cells = 4 * size, size * size
    removed = np.minimum(rng.geometric(GEOMETRIC_P, count) - 1, clues)
    shown = np.minimum(rng.geometric(GEOMETRIC_P, count) - 1, cells)
    hidden = np.zeros((count, clues), dtype=bool)
    order = np.argsort(rng.random((count, clues)), axis=1)
    np.put_along_axis(hidden, order, np.arange(clues) < removed[:, None], axis=1)
    given = np.zeros((count, cells), dtype=bool)
    order = np.argsort(rng.random((count, cells)), axis=1)
    np.put_along_axis(given, order, np.arange(cells) < shown[:, None], axis=1)
    return np.concatenate([~hidden, given], axis=1)


def _member(values, sorted_values):
    if not sorted_values.size:
        return np.zeros(values.shape, dtype=bool)
    where = np.minimum(np.searchsorted(sorted_values, values), sorted_values.size - 1)
    return sorted_values[where] == values


def _later_duplicates(values):
    order = np.argsort(values, kind="stable")
    ranked = values[order]
    out = np.zeros(values.shape, dtype=bool)
    out[order[1:]] = ranked[1:] == ranked[:-1]
    return out


class MaskSampler:
    """Draws masks for squares in order, keeping every puzzle unique.

    A puzzle's key is a 64-bit hash of its canonical form under the 8
    symmetries. A hash already taken, in the file or earlier in the same
    draw, triggers a fresh mask, so equal puzzles are never kept. A hash
    collision of different puzzles only costs an extra draw; `verify`
    re-checks uniqueness on the exact canonical forms.
    """

    def __init__(self, rng, masks_per_square):
        self.rng = rng
        self.masks = masks_per_square
        self.seen = np.empty(0, dtype=np.uint64)
        self.resampled = {}
        self.perms = {}

    def sample(self, size, squares, clues):
        if size not in self.perms:
            self.perms[size] = symmetry_permutations(size)
        rows = np.repeat(np.arange(squares.shape[0]), self.masks)
        out = np.zeros((rows.size, 4 * size + size * size), dtype=bool)
        pending = np.arange(rows.size)
        accepted = np.empty(0, dtype=np.uint64)
        for _ in range(MAX_MASK_ROUNDS):
            masks = draw_masks(self.rng, pending.size, size)
            vectors = puzzle_vectors(squares[rows[pending]], clues[rows[pending]], masks, size)
            keys = hash_words(canonical_words(vectors, self.perms[size]), size)
            bad = (_member(keys, self.seen) | _member(keys, accepted)
                   | _later_duplicates(keys))
            out[pending[~bad]] = masks[~bad]
            accepted = np.sort(np.concatenate([accepted, keys[~bad]]))
            self.resampled[size] = self.resampled.get(size, 0) + int(bad.sum())
            pending = pending[bad]
            if not pending.size:
                break
        else:
            raise RuntimeError(f"size {size}: could not find unique masks")
        self.seen = np.sort(np.concatenate([self.seen, accepted]), kind="stable")
        return out.reshape(squares.shape[0], self.masks, -1)


def _histogram(masks, size):
    removed = 4 * size - masks[..., :4 * size].sum(axis=-1)
    shown = masks[..., 4 * size:].sum(axis=-1)
    pairs, counts = np.unique(np.stack([removed.ravel(), shown.ravel()], axis=1),
                              axis=0, return_counts=True)
    return {(int(a), int(b)): int(c) for (a, b), c in zip(pairs, counts)}


def _merge(total, part):
    for key, value in part.items():
        total[key] = total.get(key, 0) + value


def _layout(group, squares, counts, seed):
    """Shuffle each size, cut the splits, then shuffle sizes within each split."""
    rng = rng_for(seed, STREAM_LAYOUT, GROUP_CODE[group])
    parts = {split: [] for split in SPLITS}
    for size in GROUPS[group]:
        pool = squares[size][rng.permutation(len(squares[size]))]
        start = 0
        for split in SPLITS:
            take = counts[split][size]
            parts[split].extend((size, square) for square in pool[start:start + take])
            start += take
    records = []
    for split in SPLITS:
        order = rng.permutation(len(parts[split]))
        records.extend((split, *parts[split][i]) for i in order)
    return records


def mask_distribution():
    return {
        "name": "geometric",
        "pmf": "P(k) = 2^-(k+1), k = 0, 1, 2, ... (mean 1)",
        "p": GEOMETRIC_P,
        "k_removed": "visibility clues hidden, capped at 4n, positions uniform without replacement",
        "k_shown": "grid cells shown as givens, capped at n*n, positions uniform without replacement",
        "independent": True,
        "dedup": "a mask whose puzzle (shown clues and givens) equals another puzzle in the "
                 "file modulo the 8 symmetries is redrawn from the same distribution",
    }


def generate(group, output, *, seed=DEFAULT_SEED, counts=None, masks=DEFAULT_MASKS,
             workers=1, burn_in=None, gap=None, chain_length=latin.CHAIN_LENGTH,
             created_at=None, log=_print):
    """Write the database for group to output; returns the generation report."""
    if group not in GROUPS:
        raise ValueError(f"unknown group {group!r}")
    counts = dict(DEFAULT_COUNTS if counts is None else counts)
    if set(counts) != set(SPLITS) or min(counts.values()) < 0 or masks < 1:
        raise ValueError("counts need train, val and benchmark >= 0, masks >= 1")
    sizes = GROUPS[group]
    per_size = split_counts(group, counts)
    created_at = created_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sampler = {"name": "jacobson-matthews", "chain_length": chain_length,
               "burn_in": {str(n): latin.BURN_IN_CUBES * n ** 3 if burn_in is None else burn_in
                           for n in sizes},
               "gap": {str(n): latin.GAP_CUBES * n ** 3 if gap is None else gap for n in sizes},
               "start": "cyclic square", "checkpoints": "improper checkpoints are skipped",
               "uniqueness": "first occurrence of each orbit under the 8 symmetries, "
                             "across all splits"}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    timings = {}

    squares, square_stats = {}, {}
    context = multiprocessing.get_context("spawn")
    pool = ProcessPoolExecutor(workers, mp_context=context) if workers > 1 else None
    try:
        for size in sizes:
            total = sum(per_size[split][size] for split in SPLITS)
            squares[size], square_stats[size] = unique_squares(
                size, total, seed, burn_in=int(sampler["burn_in"][str(size)]),
                gap=int(sampler["gap"][str(size)]), chain_length=chain_length,
                pool=pool, log=log)
    finally:
        if pool:
            pool.shutdown()
    timings["squares_seconds"] = time.perf_counter() - started

    records = _layout(group, squares, per_size, seed)
    bits = group_bits(group)
    temporary = output.with_name(output.name + ".tmp")
    if temporary.exists():
        temporary.unlink()
    mask_started = time.perf_counter()
    masks_sampler = MaskSampler(rng_for(seed, STREAM_MASKS, GROUP_CODE[group]), masks)
    histograms = {size: {} for size in sizes}
    connection = sqlite3.connect(temporary, isolation_level=None)
    try:
        connection.execute("PRAGMA journal_mode = OFF")
        connection.execute("PRAGMA synchronous = OFF")
        connection.executescript(SCHEMA)
        connection.execute("BEGIN")
        for start in range(0, len(records), CHUNK_SQUARES):
            chunk = records[start:start + CHUNK_SQUARES]
            rows = [None] * len(chunk)
            for size in sizes:
                index = [i for i, record in enumerate(chunk) if record[1] == size]
                if not index:
                    continue
                grid = np.array([chunk[i][2] for i in index], dtype=np.uint8)
                clues = visibility_clues(grid)
                drawn = masks_sampler.sample(size, grid, clues)
                _merge(histograms[size], _histogram(drawn, size))
                packed_masks = pack_values(drawn.reshape(-1, drawn.shape[-1]), 1).reshape(
                    len(index), -1)
                packed_grid = pack_values(grid, bits)
                packed_clues = pack_values(clues, bits)
                for j, i in enumerate(index):
                    rows[i] = (start + i, chunk[i][0], size, packed_grid[j].tobytes(),
                               packed_clues[j].tobytes(), packed_masks[j].tobytes())
            connection.executemany("INSERT INTO squares VALUES (?, ?, ?, ?, ?, ?)", rows)
            done = start + len(chunk)
            if done % (CHUNK_SQUARES * 8) == 0 or done == len(records):
                log(f"  masks: {done:,}/{len(records):,} squares")
        connection.execute(INDEX)
        timings["masks_seconds"] = time.perf_counter() - mask_started
        resampled = {str(n): masks_sampler.resampled.get(n, 0) for n in sizes}
        histogram = {str(n): [[a, b, c] for (a, b), c in sorted(histograms[n].items())]
                     for n in sizes}
        meta = {
            "format_version": FORMAT_VERSION,
            "group": group,
            "sizes": list(sizes),
            "bits_per_value": bits,
            "bits_per_value_rule": "max(1, size.bit_length()) over the group's sizes",
            "bit_order": "little",
            "masks_per_square": masks,
            "mask_bytes": {str(n): mask_bytes(n) for n in sizes},
            "mask_layout": "bits 0..4n-1 = visibility clue shown, bits 4n..4n+n*n-1 = "
                           "grid cell shown as a given; masks concatenated per square",
            "clue_order": "top, bottom, left, right; top/bottom from column 0, "
                          "left/right from row 0 (the solver/CLI order)",
            "mask_distribution": mask_distribution(),
            "latin_sampler": sampler,
            "seed": seed,
            "seed_derivation": "numpy PCG64(SeedSequence(seed, spawn_key=key)); key = "
                               "(0, size, chain) for squares, (1, group_code) for the "
                               "layout, (2, group_code) for masks",
            "group_code": GROUP_CODE[group],
            "generator_commit": git_commit(),
            "created_at": created_at,
            "counts": {split: {str(n): per_size[split][n] for n in sizes} for split in SPLITS},
            "split_totals": {split: counts[split] for split in SPLITS},
            "square_generation": {str(n): square_stats[n] for n in sizes},
            "mask_resamples": {"total": sum(resampled.values()), "by_size": resampled},
            "mask_k_histogram": {"columns": ["k_removed", "k_shown", "count"],
                                 "by_size": histogram},
        }
        connection.executemany("INSERT INTO meta VALUES (?, ?)",
                               [(key, json.dumps(meta[key], sort_keys=True))
                                for key in sorted(meta)])
        connection.execute("COMMIT")
    finally:
        connection.close()
    os.replace(temporary, output)
    timings["total_seconds"] = time.perf_counter() - started
    report = {
        "output": str(output),
        "group": group,
        "seed": seed,
        "created_at": created_at,
        "counts": meta["counts"],
        "masks_per_square": masks,
        "square_generation": meta["square_generation"],
        "mask_resamples": meta["mask_resamples"],
        "mask_k_histogram": meta["mask_k_histogram"],
        "workers": workers,
        "numba": latin.HAVE_NUMBA,
        "timings": timings,
        "bytes": output.stat().st_size,
    }
    return report


def file_sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def update_manifest(manifest, database, meta):
    """Record database in the JSON manifest, keyed by its path relative to it."""
    manifest = Path(manifest)
    database = Path(database).resolve()
    try:
        name = database.relative_to(manifest.parent.resolve()).as_posix()
    except ValueError:
        name = database.name
    data = {"format_version": FORMAT_VERSION, "files": {}}
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8"))
    data["files"][name] = {
        "group": meta["group"],
        "counts": meta["counts"],
        "masks_per_square": meta["masks_per_square"],
        "seed": meta["seed"],
        "generator_commit": meta["generator_commit"],
        "created_at": meta["created_at"],
        "format_version": meta["format_version"],
        "sha256": file_sha256(database),
        "bytes": database.stat().st_size,
    }
    data["files"] = dict(sorted(data["files"].items()))
    temporary = manifest.with_name(manifest.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(manifest)
    return data["files"][name]
