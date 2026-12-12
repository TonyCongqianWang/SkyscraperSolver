"""Generate a puzzle database for one size group.

Determinism: the Latin square streams are NumPy PCG64 Generators seeded with
SeedSequence(seed, spawn_key=(stream, ...)). Square chains are independent
tasks consumed in chain order. Masks are not stored: they are a pure function
of (seed, square_id, attempt) (masks.py), chosen in square id order in one
process, and only the attempts the reader must skip are stored. The worker
count does not change the output. With the same seed, counts, generator
sources (generator_source_sha256), SQLite version and created_at, the file
is byte-identical. The checkout commit is not stored in the file, so the
bytes do not depend on it; it goes into the report and the manifest only.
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

from . import latin, masks as mask_rng
from .format import (
    FORMAT_VERSION, GROUPS, SPLITS, canonical_words, group_bits, hash_words, pack_values,
    puzzle_vectors, symmetry_permutations, visibility_clues,
)
from .verify import VerificationError, verify

ROOT = Path(__file__).resolve().parents[4]
DATA_DIR = ROOT / "puzzle_bank" / "tuning_data"
MANIFEST = ROOT / "puzzle_bank" / "tuning_data_manifest.json"
# Schema version of the manifest itself; each entry records its database's
# FORMAT_VERSION separately.
MANIFEST_VERSION = 1
SOURCE_DIR = Path(__file__).resolve().parent
# Virtual directory of the generator sources in the hash: their historical
# location (python_scripts/puzzle_data/), kept so that moving the package
# does not by itself change generator_source_sha256.
SOURCE_PREFIX = "python_scripts/puzzle_data/"
DEFAULT_SEED = 20261210
DEFAULT_COUNTS = {"train": 100_000, "val": 10_000, "benchmark": 20_000}
DEFAULT_MASKS = 100
# Size ratio of skyscraper_tools/generation/le7.py (TRAIN_COUNTS).
LE7_WEIGHTS = {5: 10_000, 6: 50_000, 7: 200_000}
GROUP_CODE = {"le7": 7, "s8": 8, "s9": 9}
STREAM_SQUARES, STREAM_LAYOUT = 0, 1
CHUNK_SQUARES = 2048
# The stamp ignores the manifest, which generate itself rewrites between groups.
STAMP_EXCLUDES = ("puzzle_bank/tuning_data_manifest.json",)

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE squares (
    id INTEGER PRIMARY KEY,
    split TEXT NOT NULL CHECK (split IN ('train', 'val', 'benchmark')),
    size INTEGER NOT NULL,
    square BLOB NOT NULL,
    clues BLOB NOT NULL
);
CREATE TABLE mask_skips (
    square_id INTEGER NOT NULL,
    attempt INTEGER NOT NULL,
    PRIMARY KEY (square_id, attempt)
) WITHOUT ROWID;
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
    """Checkout commit, with -dirty-<diff hash> for tracked changes, or "unknown".

    Changes to the tuning data manifest are ignored: generate rewrites it
    after each group, and it does not affect the generated data.
    """
    excludes = [f":(exclude){path}" for path in STAMP_EXCLUDES]
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True, check=True, timeout=30).stdout.strip()
        diff = subprocess.run(["git", "diff", "HEAD", "--binary", "--", ".", *excludes],
                              cwd=ROOT, capture_output=True, check=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        return "unknown"
    return commit + ("-dirty-" + hashlib.sha256(diff).hexdigest()[:12] if diff else "")


def generator_sources(directory=SOURCE_DIR):
    """{repository-relative path: bytes} of the generator sources.

    These are every *.py file of this package, named under SOURCE_PREFIX: the generator, its
    sampler and mask code, the format, the reader and verify (which generate
    runs), and the CLI with its defaults. The README and the tests are not
    sources. The package imports nothing else from the repository.
    """
    return {SOURCE_PREFIX + path.name: path.read_bytes()
            for path in sorted(Path(directory).glob("*.py"))}


def generator_source_sha256(directory=SOURCE_DIR):
    """SHA-256 over the generator sources, sorted by relative path.

    Each file contributes its UTF-8 path, a NUL byte, its length as an
    8-byte little-endian integer and its bytes, so the hash depends only on
    the names and contents, not on the commit that holds them.
    """
    digest = hashlib.sha256()
    for name, data in sorted(generator_sources(directory).items()):
        digest.update(name.encode("utf-8") + b"\0")
        digest.update(len(data).to_bytes(8, "little"))
        digest.update(data)
    return digest.hexdigest()


def provenance():
    """Informational build identity for the report and the manifest (not meta)."""
    return {"generator_commit": git_commit(), "sqlite_version": sqlite3.sqlite_version,
            "numpy_version": np.__version__}


def _chain(task):
    size, seed, index, length, burn_in, gap = task
    return latin.sample_chain(size, length, rng_for(seed, STREAM_SQUARES, size, index),
                              burn_in=burn_in, gap=gap)


def unique_squares(size, total, seed, *, burn_in, gap, chain_length, pool=None, log=_print):
    """total uniform Latin squares, pairwise distinct modulo the 8 symmetries,
    whose full clue sets are also pairwise distinct modulo the 8 symmetries.

    Chains are consumed in index order. A square is rejected if its orbit was
    seen before (duplicates_rejected) or if another kept square has the same
    canonical full clue set (clue_sets_rejected). The result does not depend
    on the pool. distinct_clue_sets_without_rule counts the distinct canonical
    clue sets among the first total distinct squares, the squares the
    orbit rule alone would have kept.
    """
    perms = symmetry_permutations(size)
    cells = perms[:, 4 * size:] - 4 * size
    clue_perms = perms[:, :4 * size]
    seen, clue_sets, plain_clue_sets = set(), set(), set()
    kept = []
    chains = rejected = clue_rejected = distinct = 0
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
            clue_keys = canonical_words(visibility_clues(squares), clue_perms)
            for row, key in enumerate(keys):
                key = key.tobytes()
                if key in seen:
                    rejected += 1
                    continue
                seen.add(key)
                clue_key = clue_keys[row].tobytes()
                distinct += 1
                if distinct <= total:
                    plain_clue_sets.add(clue_key)
                if clue_key in clue_sets:
                    clue_rejected += 1
                    continue
                clue_sets.add(clue_key)
                kept.append(squares[row])
                if len(kept) == total:
                    break
            if len(kept) == total:
                break
        stale = stale + 1 if len(kept) == before else 0
        if stale >= 5:
            raise RuntimeError(f"size {size}: no new squares in five rounds")
        log(f"  size {size}: {len(kept):,}/{total:,} unique squares")
    stats = {"chains": chains, "duplicates_rejected": rejected,
             "clue_sets_rejected": clue_rejected,
             "distinct_clue_sets_without_rule": len(plain_clue_sets)}
    return np.array(kept, dtype=np.uint8).reshape(total, size * size), stats


def _first_hashes(values):
    """Bool per entry: no earlier entry has the same value."""
    order = np.argsort(values, kind="stable")
    ranked = values[order]
    out = np.ones(values.shape, dtype=bool)
    out[order[1:]] = ranked[1:] != ranked[:-1]
    return out


class MaskSelector:
    """Chooses the masks of each square in id order, keeping puzzles unique.

    Each square tries attempts 0, 1, 2, ... of the counter-based mask RNG
    (mask_rng.py). An attempt is accepted unless its puzzle, under the 8
    symmetries, equals a puzzle accepted earlier in the file (earlier square
    id, or earlier attempt of the same square). Rejections that the reader's
    local rule does not reproduce by itself (equal masks under a
    self-symmetry of the square) are recorded as mask_skips. Puzzles are
    compared by a 64-bit hash of the canonical form; a collision of different
    puzzles only adds a skip, and verify checks uniqueness exactly.
    """

    def __init__(self, seed, quota):
        self.seed = seed
        self.quota = quota
        self.seen = np.empty(0, dtype=np.uint64)
        self.perms = {}
        self.stats = {}

    def select(self, size, ids, squares, clues):
        """Returns (words (S, quota, W), skips as a list of (id, attempt))."""
        if size not in self.perms:
            self.perms[size] = symmetry_permutations(size)
        perms, quota = self.perms[size], self.quota
        stabilizer = mask_rng.stabilizers(squares, perms, size)
        budget = mask_rng.initial_budget(np.full(ids.size, quota))
        while True:
            owner, attempt = mask_rng.candidates(budget)
            words = mask_rng.draw_words(self.seed, ids[owner], attempt, size)
            bits = mask_rng.words_to_bits(words, 4 * size + size * size)
            vectors = puzzle_vectors(squares[owner], clues[owner], bits, size)
            hashes = hash_words(canonical_words(vectors, perms), size)
            alive = ~mask_rng.in_sorted(hashes, self.seen)
            while True:
                rows = np.flatnonzero(alive)
                first = np.zeros(owner.size, dtype=bool)
                first[rows] = _first_hashes(hashes[rows])
                ok = alive & first
                truncated = ok & (mask_rng._rank_within(owner, ok) >= quota)
                if not truncated.any():
                    break
                alive &= ~truncated
            count = np.bincount(owner[ok], minlength=ids.size)
            if (count == quota).all():
                break
            budget[count < quota] += quota
        accepted = ok
        last = np.zeros(ids.size, dtype=np.int64)
        np.maximum.at(last, owner[accepted], attempt[accepted])
        rejected = ~accepted & (attempt < last[owner])
        keys = mask_rng.local_keys(words, owner, stabilizer, perms, size)
        local = np.zeros(owner.size, dtype=bool)
        rejected_rows = np.flatnonzero(rejected)
        local[rejected_rows] = self._matches_accepted(owner, keys, accepted, rejected_rows)
        skipped = rejected & ~local
        check, _ = mask_rng.select(owner, attempt, keys, skipped, quota, size)
        if not np.array_equal(check, accepted):
            raise RuntimeError("mask skips do not reproduce the selection")
        stats = self.stats.setdefault(size, {"attempts": 0, "local_skips": 0, "mask_skips": 0})
        stats["attempts"] += int((last + 1).sum())
        stats["local_skips"] += int(local.sum())
        stats["mask_skips"] += int(skipped.sum())
        self.seen = np.sort(np.concatenate([self.seen, hashes[accepted]]), kind="stable")
        skips = list(zip(ids[owner[skipped]].tolist(), attempt[skipped].tolist()))
        return words[accepted].reshape(ids.size, quota, -1), skips

    @staticmethod
    def _matches_accepted(owner, keys, accepted, rows):
        """Bool per row in rows: an accepted row of the same owner has the same key."""
        combined = np.concatenate([owner.astype(np.uint64)[:, None], keys], axis=1)
        acc = np.flatnonzero(accepted)
        hashes = hash_words(combined, 0x10ca1)
        order = acc[np.argsort(hashes[acc], kind="stable")]
        ranked = hashes[order]
        out = np.zeros(rows.size, dtype=bool)
        if not order.size or not rows.size:
            return out
        low = np.searchsorted(ranked, hashes[rows], side="left")
        high = np.searchsorted(ranked, hashes[rows], side="right")
        hit = np.flatnonzero(high > low)
        same = (combined[order[low[hit]]] == combined[rows[hit]]).all(axis=1)
        out[hit[same]] = True
        # Several accepted rows sharing a hash: check them all (very rare).
        for i in hit[~same & (high[hit] - low[hit] > 1)]:
            out[i] = any(np.array_equal(combined[order[j]], combined[rows[i]])
                         for j in range(low[i], high[i]))
        return out


def _histogram(masks, size):
    removed = 4 * size - masks[..., :4 * size].sum(axis=-1)
    shown = masks[..., 4 * size:].sum(axis=-1)
    pairs, counts = np.unique(np.stack([removed.ravel(), shown.ravel()], axis=1),
                              axis=0, return_counts=True)
    return {(int(a), int(b)): int(c) for (a, b), c in zip(pairs, counts)}


def _means(histogram):
    total = sum(histogram.values())
    if not total:
        return {"k_removed": None, "k_shown": None}
    return {"k_removed": sum(a * c for (a, _), c in histogram.items()) / total,
            "k_shown": sum(b * c for (_, b), c in histogram.items()) / total}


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
        "name": mask_rng.MASK_COUNT,
        "pmf": "P(k) = p (1 - p)^k, k = 0, 1, 2, ..., p = 20 / (20 + pool), mean pool / 20 "
               "(before the cap and before deduplication)",
        "k_removed": "visibility clues hidden; pool = 4n, capped at 4n; positions uniform "
                     "without replacement",
        "k_shown": "grid cells shown as givens; pool = n*n, capped at n*n; positions "
                   "uniform without replacement",
        "sampling": "exact and integer-only: count failures, a trial succeeds when a "
                    "uniform integer in [0, 20 + pool) is below 20; trials are base-"
                    "(20 + pool) digits of one unbiased 64-bit draw (see mask_rng_spec)",
        "independent": True,
        "dedup": "an attempt whose puzzle (shown clues and givens) equals an earlier "
                 "accepted puzzle in the file modulo the 8 symmetries is skipped and the "
                 "next attempt is drawn from the same distribution; this raises the "
                 "realised means slightly (see mask_k_means)",
    }


def generate(group, output, *, seed=DEFAULT_SEED, counts=None, masks=DEFAULT_MASKS,
             workers=1, burn_in=None, gap=None, chain_length=latin.CHAIN_LENGTH,
             created_at=None, check=True, log=_print):
    """Write the database for group to output; returns the generation report.

    The database is written to <output>.tmp. With check (the default) the
    temporary file is verified first, and output is replaced only if it
    passes; otherwise the temporary file is removed, output is left as it
    was and VerificationError is raised.
    """
    if group not in GROUPS:
        raise ValueError(f"unknown group {group!r}")
    counts = dict(DEFAULT_COUNTS if counts is None else counts)
    if set(counts) != set(SPLITS) or min(counts.values()) < 0 or masks < 1:
        raise ValueError("counts need train, val and benchmark >= 0, masks >= 1")
    sizes = GROUPS[group]
    per_size = split_counts(group, counts)
    created_at = created_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    source_sha256 = generator_source_sha256()
    identity = provenance()
    sampler = {"name": "jacobson-matthews", "chain_length": chain_length,
               "burn_in": {str(n): latin.BURN_IN_CUBES * n ** 3 if burn_in is None else burn_in
                           for n in sizes},
               "gap": {str(n): latin.GAP_CUBES * n ** 3 if gap is None else gap for n in sizes},
               "start": "cyclic square", "checkpoints": "improper checkpoints are skipped",
               "uniqueness": "first occurrence of each orbit under the 8 symmetries, "
                             "across all splits",
               "clue_set_uniqueness": "a square is also rejected if its full clue set "
                                      "equals, modulo the 8 symmetries, that of a square "
                                      "kept earlier, across all splits"}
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
    temporary = output.with_name(output.name + ".tmp")
    if temporary.exists():
        temporary.unlink()
    mask_started = time.perf_counter()
    try:
        meta = _write(temporary, group, records, masks, seed, log, {
            "sampler": sampler, "generator_source_sha256": source_sha256,
            "created_at": created_at, "per_size": per_size, "counts": counts,
            "square_generation": square_stats})
        timings["masks_seconds"] = time.perf_counter() - mask_started
        if check:
            log("Verifying")
            verify_started = time.perf_counter()
            try:
                verify(temporary, log=log)
            except VerificationError as error:
                raise VerificationError(f"{error} ({output} was not replaced)") from error
            timings["verify_seconds"] = time.perf_counter() - verify_started
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    os.replace(temporary, output)
    timings["total_seconds"] = time.perf_counter() - started
    report = {
        "output": str(output),
        "group": group,
        "seed": seed,
        "created_at": created_at,
        "counts": meta["counts"],
        "masks_per_square": masks,
        "generator_source_sha256": source_sha256,
        **identity,
        "square_generation": meta["square_generation"],
        "mask_selection_stats": meta["mask_selection_stats"],
        "mask_skips": meta["mask_skips"],
        "mask_k_histogram": meta["mask_k_histogram"],
        "mask_k_means": meta["mask_k_means"],
        "workers": workers,
        "numba": latin.HAVE_NUMBA,
        "verified": bool(check),
        "timings": timings,
        "bytes": output.stat().st_size,
    }
    return report


def _write(temporary, group, records, masks, seed, log, info):
    """Write the squares, mask skips and meta to temporary; returns meta.

    info holds the sampler, generator_source_sha256, created_at, per_size
    and split counts and the square_generation statistics.
    """
    sizes, bits = GROUPS[group], group_bits(group)
    per_size, counts = info["per_size"], info["counts"]
    selector = MaskSelector(seed, masks)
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
            skips = []
            for size in sizes:
                index = [i for i, record in enumerate(chunk) if record[1] == size]
                if not index:
                    continue
                grid = np.array([chunk[i][2] for i in index], dtype=np.uint8)
                clues = visibility_clues(grid)
                words, size_skips = selector.select(
                    size, start + np.array(index, dtype=np.int64), grid, clues)
                skips += size_skips
                shown = mask_rng.words_to_bits(words.reshape(-1, words.shape[-1]),
                                               4 * size + size * size)
                _merge(histograms[size], _histogram(shown, size))
                packed_grid = pack_values(grid, bits)
                packed_clues = pack_values(clues, bits)
                for j, i in enumerate(index):
                    rows[i] = (start + i, chunk[i][0], size, packed_grid[j].tobytes(),
                               packed_clues[j].tobytes())
            connection.executemany("INSERT INTO squares VALUES (?, ?, ?, ?, ?)", rows)
            connection.executemany("INSERT INTO mask_skips VALUES (?, ?)", sorted(skips))
            done = start + len(chunk)
            if done % (CHUNK_SQUARES * 8) == 0 or done == len(records):
                log(f"  masks: {done:,}/{len(records):,} squares")
        connection.execute(INDEX)
        selection = {str(n): selector.stats.get(n, {}) for n in sizes}
        histogram = {str(n): [[a, b, c] for (a, b), c in sorted(histograms[n].items())]
                     for n in sizes}
        means = {str(n): _means(histograms[n]) for n in sizes}
        meta = {
            "format_version": FORMAT_VERSION,
            "group": group,
            "sizes": list(sizes),
            "bits_per_value": bits,
            "bits_per_value_rule": "max(1, size.bit_length()) over the group's sizes",
            "bit_order": "little",
            "masks_per_square": masks,
            "mask_layout": "bit i < 4n: visibility clue i shown; bit 4n+p: cell p shown "
                           "as a given. Masks are not stored but regenerated",
            "mask_rng": mask_rng.MASK_RNG,
            "mask_count": mask_rng.MASK_COUNT,
            "mask_rng_spec": mask_rng.SPEC,
            "mask_seed": seed,
            "mask_selection": mask_rng.SELECTION,
            "clue_order": "top, bottom, left, right; top/bottom from column 0, "
                          "left/right from row 0 (the solver/CLI order)",
            "mask_distribution": mask_distribution(),
            "latin_sampler": info["sampler"],
            "seed": seed,
            "seed_derivation": "squares: numpy PCG64(SeedSequence(seed, spawn_key=key)), "
                               "key = (0, size, chain) for chains and (1, group_code) "
                               "for the layout; masks: mask_rng with mask_seed",
            "group_code": GROUP_CODE[group],
            "generator_source_sha256": info["generator_source_sha256"],
            "created_at": info["created_at"],
            "counts": {split: {str(n): per_size[split][n] for n in sizes} for split in SPLITS},
            "split_totals": {split: counts[split] for split in SPLITS},
            "square_generation": {str(n): info["square_generation"][n] for n in sizes},
            "mask_selection_stats": selection,
            "mask_skips": sum(stat.get("mask_skips", 0) for stat in selection.values()),
            "mask_k_histogram": {"columns": ["k_removed", "k_shown", "count"],
                                 "by_size": histogram},
            "mask_k_means": means,
        }
        connection.executemany("INSERT INTO meta VALUES (?, ?)",
                               [(key, json.dumps(meta[key], sort_keys=True))
                                for key in sorted(meta)])
        connection.execute("COMMIT")
    finally:
        connection.close()
    return meta


def file_sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_manifest(manifest):
    """The manifest's data, or an empty manifest if the file does not exist.

    Raises ValueError for a manifest of another schema version.
    """
    manifest = Path(manifest)
    if not manifest.exists():
        return {"format_version": MANIFEST_VERSION, "files": {}}
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"{manifest} is not valid JSON: {error}") from error
    if not isinstance(data, dict) or data.get("format_version") != MANIFEST_VERSION \
            or not isinstance(data.get("files"), dict):
        version = data.get("format_version") if isinstance(data, dict) else None
        raise ValueError(f"{manifest} has manifest format version {version!r}; "
                         f"expected {MANIFEST_VERSION} with a files table")
    return data


def update_manifest(manifest, database, meta, *, command=None, generator_commit=None,
                    sqlite_version=None, numpy_version=None):
    """Record database in the JSON manifest, keyed by its path relative to it.

    The manifest's top-level format_version is MANIFEST_VERSION, the schema
    of the manifest itself; each entry records its database's own
    format_version. command is the generate command line that reproduces
    the file. generator_commit, sqlite_version and numpy_version are
    informational and default to this checkout and process (see provenance).
    """
    manifest = Path(manifest)
    database = Path(database).resolve()
    try:
        name = database.relative_to(manifest.parent.resolve()).as_posix()
    except ValueError:
        name = database.name
    data = read_manifest(manifest)
    data["files"][name] = {
        "group": meta["group"],
        "counts": meta["counts"],
        "masks_per_square": meta["masks_per_square"],
        "seed": meta["seed"],
        "generator_source_sha256": meta["generator_source_sha256"],
        "generator_commit": generator_commit or git_commit(),
        "sqlite_version": sqlite_version or sqlite3.sqlite_version,
        "numpy_version": numpy_version or np.__version__,
        "command": command,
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
