"""Checkpointed training and multiplayer mode for the curated bank filler."""

from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
import gzip
import hashlib
from itertools import islice
import json
import random
import re
import sqlite3
import subprocess
import time

import numpy as np

from skyscraper_tools.solver_output import SEARCH_COUNTS
from .curate import SCORE_LEVELS, score_difficulty
from .generate_unique import published_counts, square_symmetries
from .variants import BatchVariantSampler, VariantSource

ROLES = ("training", "multiplayer")
CHECKPOINT_VERSION = 1
FRAME_END = b"--- END_OF_INSTANCE ---\n"
DIGIT_VALUES = bytes(range(10))
ASCII_DIGITS = b"0123456789"
TO_ASCII = bytes.maketrans(DIGIT_VALUES, ASCII_DIGITS)
FROM_ASCII = bytes.maketrans(ASCII_DIGITS, DIGIT_VALUES)
COUNTS = re.compile(rb"^Solutions found: (\d+)\nNodes visited: (\d+)\n"
                    rb"Clue checks: (\d+)\nCells checked: (\d+)\n", re.M)
INSERT = "INSERT INTO puzzle VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
SCHEMA = """
CREATE TABLE IF NOT EXISTS metadata (manifest TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS checkpoint (
    size INTEGER, role TEXT, draws INTEGER, timeouts INTEGER, PRIMARY KEY (size, role)
);
CREATE TABLE IF NOT EXISTS puzzle (
    id BLOB PRIMARY KEY, size INTEGER, role TEXT, tier TEXT, group_id TEXT, base_id TEXT,
    solution BLOB, variant BLOB, nodes INTEGER, clue_checks INTEGER, cells_checked INTEGER
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS by_bucket ON puzzle(role, size, tier);
"""


@dataclass
class Candidate:
    key: bytes
    group: str
    base: str
    solution: bytes | list[int]
    clues: bytes | list[int]
    givens: bytes | list[int]


def digest(value):
    return hashlib.blake2b(value, digest_size=16).digest()


def permute(values, indices):
    return bytes(values[i] for i in indices)


class PuzzleKeys:
    """Canonical keys also identify rotations and reflections of old puzzles."""

    def __init__(self, size):
        self.size = size
        cells = [list(range(i * size, (i + 1) * size)) for i in range(size)]
        cols = list(zip(*cells))
        rows = list(map(tuple, cells))
        edges = cols + [e[::-1] for e in cols] + rows + [e[::-1] for e in rows]
        index = {edge: i for i, edge in enumerate(edges)}
        self.maps = []
        self.cache = {}
        for grid in square_symmetries(cells):
            mapping = tuple(x for row in grid for x in row)
            edge_mapping = tuple(index[tuple(mapping[i] for i in e)] for e in edges)
            self.maps.append((mapping, edge_mapping))

    def transforms(self, solution):
        solution = bytes(solution)
        if solution not in self.cache:
            forms = [(permute(solution, cells), cells, edges) for cells, edges in self.maps]
            canonical = min(form[0] for form in forms)
            self.cache[solution] = (canonical, [(c, e) for s, c, e in forms if s == canonical])
        return self.cache[solution]

    def key(self, solution, clues, givens):
        canonical, mappings = self.transforms(solution)
        if len(mappings) == 1 and mappings[0] == self.maps[0]:
            variant = bytes(clues) + bytes(givens)
        else:
            variant = min(permute(clues, edges) + permute(givens, cells)
                          for cells, edges in mappings)
        return digest(bytes((self.size,)) + canonical + variant)


def solver_input(values):
    digits = bytes(values).translate(TO_ASCII)
    spaced = bytearray(b" " * (2 * len(digits) - 1))
    spaced[::2] = digits
    return bytes(spaced)


def verify_batch(solver, candidates, timeout):
    if not candidates:
        return [], 0
    data = b"".join(b'"' + solver_input(p.clues) + b'" "' + solver_input(p.givens) + b'"\n'
                    for p in candidates)
    try:
        run = subprocess.run([solver, "-s", "2", "--stdin"], input=data, capture_output=True,
                             check=True, timeout=timeout * len(candidates)**0.5)
    except subprocess.TimeoutExpired:
        if len(candidates) == 1:
            return [], 1
        mid = len(candidates) // 2
        left, left_timeouts = verify_batch(solver, candidates[:mid], timeout)
        right, right_timeouts = verify_batch(solver, candidates[mid:], timeout)
        return left + right, left_timeouts + right_timeouts
    frames = run.stdout.split(FRAME_END)
    if run.stderr or frames[-1] or len(frames) != len(candidates) + 1:
        raise RuntimeError(f"invalid solver batch output: {run.stderr[:300]!r}")
    results = []
    for puzzle, frame in zip(candidates, frames):
        match = COUNTS.search(frame)
        if not match:
            raise RuntimeError(f"missing solver counts for seed {puzzle.base}")
        solutions, *counts = map(int, match.groups())
        grid = b"".join(frame[match.end():].split()).translate(FROM_ASCII)
        if solutions != 1 or grid != bytes(puzzle.solution):
            raise RuntimeError(f"variant from seed {puzzle.base} failed solution verification")
        results.append((puzzle, dict(zip(SEARCH_COUNTS, counts))))
    return results, 0


def load_pools(source, excluded, keys, *, given_limit=None, training_percent=40):
    groups = json.loads(source.read_text())["groups"]
    families = {keys.transforms(group["canonical_solution"])[0] for group in groups}
    ordered = sorted(families, key=lambda solution: (digest(solution + b"fresh-v2"), solution))
    owners = {}
    for i, family in enumerate(ordered):
        if training_percent == 40:
            training = i % 5 < 2
        else:
            training = i * training_percent // 100 < (i + 1) * training_percent // 100
        owners[family] = "training" if training else "multiplayer"
    pools = {role: [] for role in ROLES}
    for group in groups:
        solution = group["canonical_solution"]
        family, _ = keys.transforms(solution)
        for base in group["puzzles"]:
            if given_limit is not None and sum(map(bool, base["givens"])) > given_limit:
                continue
            variants = VariantSource(solution, base["clues"], base["givens"])
            pools[owners[family]].append((group["id"], base["id"], variants))
    prior = json.loads(excluded.read_text())["difficulties"]
    seen = {keys.key(p["canonical_solution"], p["clues"], p["givens"])
            for puzzles in prior.values() for p in puzzles}
    return pools, seen


def draw_batches(pool, sampler, rng, keys, seen, workers, batch_size, given_limit=None):
    batch_rng = np.random.default_rng(rng.getrandbits(128))
    for _ in range(workers):
        pending = []
        seeds, clue_rows, given_rows = sampler.draw(batch_rng, batch_size, given_limit)
        for seed, clue_row, given_row in zip(seeds, clue_rows, given_rows):
            group, base, _ = pool[seed]
            solution = sampler.solution_bytes[seed]
            clues, givens = clue_row.tobytes(), given_row.tobytes()
            key = keys.key(solution, clues, givens)
            if key not in seen:
                seen.add(key)
                pending.append(Candidate(key, group, base, solution, clues, givens))
        yield pending


def role_batches(pool, sampler, keys, seen, seed, draws, workers, batch_size, given_limit):
    while True:
        rng = random.Random(f"{seed}:{draws}")
        yield from draw_batches(pool, sampler, rng, keys, seen, workers, batch_size, given_limit)
        draws += workers * batch_size


def verify_queued(executor, batches, solver, timeout, capacity):
    """Keep spare work queued, but deliver results in submission order."""
    batches = iter(batches)
    pending = deque()
    try:
        for batch in islice(batches, capacity):
            pending.append(executor.submit(verify_batch, solver, batch, timeout))
        while pending:
            result = pending.popleft().result()
            next_batch = next(batches, None)
            if next_batch is not None:
                pending.append(executor.submit(verify_batch, solver, next_batch, timeout))
            yield result
    finally:
        for future in pending:
            future.cancel()


def collect_role(db, size, role, pool, quotas, multiplier, keys, seen, cfg, args, executor):
    counts = Counter(dict(db.execute(
        "SELECT tier, count(*) FROM puzzle WHERE size=? AND role=? GROUP BY tier", (size, role))))
    checkpoint = db.execute(
        "SELECT draws, timeouts FROM checkpoint WHERE size=? AND role=?", (size, role)).fetchone()
    draws, timeouts = checkpoint or (0, 0)
    target = sum(quotas.values())
    collected = sum(counts.values())
    stalled = 0
    last_report = time.monotonic()
    given_percent = cfg.get("givens_cap_percent")
    given_limit = size * size * given_percent // 100 if given_percent is not None else None
    if pool and any(counts[t] < q for t, q in quotas.items()):
        sampler = BatchVariantSampler([variants for _, _, variants in pool])
        capacity = 3 * args.workers
        batches = role_batches(pool, sampler, keys, seen, f"{cfg['seed']}:{size}:{role}",
                               draws, args.workers, args.batch_size, given_limit)
        queued = verify_queued(executor, batches, args.solver, args.timeout, capacity)
        print(f"{size}x{size} {role}: {args.workers} workers, {args.batch_size} draws per batch, "
              f"up to {capacity} batches in flight", flush=True)
        # Preserve the old checkpoint boundaries and draw order. Only
        # consumed results advance the durable draw counter.
        with closing(queued):
            while stalled < args.stall_limit and any(counts[t] < q for t, q in quotas.items()):
                submitted = args.workers * args.batch_size
                draws += submitted
                stalled += submitted
                accepted = []
                for results, missed in islice(queued, args.workers):
                    timeouts += missed
                    for puzzle, search in results:
                        tier = score_difficulty(search["nodes"], search["nodes"], policy=cfg["difficulty_policy"])
                        quota = quotas.get(tier, 0)
                        if counts[tier] >= quota * multiplier:
                            continue
                        fills_quota = counts[tier] < quota
                        if collected >= target and not fills_quota:
                            continue
                        accepted.append((puzzle.key, size, role, tier, puzzle.group, puzzle.base,
                                         bytes(puzzle.solution), bytes(puzzle.clues + puzzle.givens),
                                         *search.values()))
                        counts[tier] += 1
                        collected += 1
                        if fills_quota:
                            stalled = 0
                with db:
                    db.executemany(INSERT, accepted)
                    db.execute("INSERT OR REPLACE INTO checkpoint VALUES (?, ?, ?, ?)",
                               (size, role, draws, timeouts))
                if time.monotonic() - last_report >= 20:
                    print(f"{size}x{size} {role}: {collected} collected in {draws} draws", flush=True)
                    last_report = time.monotonic()
    remaining = {t: q - counts[t] for t, q in quotas.items() if counts[t] < q}
    print(f"{size}x{size} {role}: {collected} collected in {draws} draws, "
          f"{timeouts} timeouts, unfilled quotas {remaining}", flush=True)


def selected_counts(quotas, available):
    selected = {tier: min(q, available.get(tier, 0)) for tier, q in quotas.items()}
    for _ in range(sum(quotas.values()) - sum(selected.values())):
        open_tiers = [tier for tier, n in selected.items() if n < available.get(tier, 0)]
        if not open_tiers:
            break
        tier = min(open_tiers, key=lambda t: selected[t] / quotas[t])
        selected[tier] += 1
    return selected


def export_split(db, output, cfg, *, roles=ROLES):
    report = []
    for size, role, draws, timeouts in db.execute(
            "SELECT size, role, draws, timeouts FROM checkpoint ORDER BY size, role"):
        if role not in roles:
            continue
        quotas = cfg["sizes"][str(size)][role]
        available = dict(db.execute(
            "SELECT tier, count(*) FROM puzzle WHERE size=? AND role=? GROUP BY tier", (size, role)))
        report.append(dict(size=size, role=role, draws=draws, timeouts=timeouts,
                           quotas=quotas, collected=available,
                           selected=selected_counts(quotas, available)))
    for role in roles:
        path = output / f"{role}.jsonl.gz"
        pending = path.with_suffix(".tmp")
        with gzip.open(pending, "wt", encoding="utf-8", compresslevel=3) as stream:
            for entry in report:
                if entry["role"] != role:
                    continue
                for tier, limit in entry["selected"].items():
                    rows = db.execute("SELECT * FROM puzzle WHERE role=? AND size=? AND tier=? "
                                      "ORDER BY id LIMIT ?", (role, entry["size"], tier, limit))
                    for key, n, _, _, group, base, solution, variant, *found in rows:
                        row = dict(id=f"{cfg['version']}:{key.hex()}", size=n, difficulty=tier,
                                   solution_group_id=group, minimal_puzzle_id=base,
                                   canonical_solution=list(solution), clues=list(variant[:4*n]),
                                   givens=list(variant[4*n:]),
                                   **published_counts(dict(zip(SEARCH_COUNTS, found))))
                        stream.write(json.dumps(row, separators=(",", ":")) + "\n")
        pending.replace(path)
    pending = output / "statistics.tmp"
    pending.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    pending.replace(output / "statistics.json")


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def previous_keys(path, size):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(puzzle)")}
        if "id" in columns:
            query = "SELECT id FROM puzzle WHERE size=?"
        elif "key" in columns:
            query = "SELECT key FROM puzzle WHERE size=?"
        else:
            raise ValueError(f"{path}: unrecognized collection checkpoint")
        return {row[0] for row in db.execute(query, (size,))}


def collect_split(cfg, args):
    output = args.output.resolve()
    excluded = args.exclude.resolve()
    if output == excluded or excluded in output.parents:
        raise ValueError("split output must be outside the excluded bank directory")
    multiplier = cfg.get("hard_cap_multiplier", 3)
    if type(multiplier) is not int or multiplier < 1:
        raise ValueError("hard_cap_multiplier must be a positive integer")
    training_percent = cfg.get("training_family_percent", 40)
    if type(training_percent) is not int or not 1 <= training_percent < 100:
        raise ValueError("training_family_percent must be an integer from 1 to 99")
    given_percent = cfg.get("givens_cap_percent")
    if given_percent is not None and (type(given_percent) is not int or not 0 <= given_percent < 100):
        raise ValueError("givens_cap_percent must be an integer from 0 to 99")
    for size, quotas in cfg["sizes"].items():
        if set(quotas) != set(ROLES):
            raise ValueError(f"{size}: expected training and multiplayer quotas")
        for tiers in quotas.values():
            if set(tiers) - set(SCORE_LEVELS) or any(type(n) is not int or n <= 0 for n in tiers.values()):
                raise ValueError(f"{size}: each specified tier must have a positive integer quota")
    if set(map(str, args.sizes)) - set(cfg["sizes"]):
        raise ValueError("missing quotas for a requested size")
    args.solver = args.solver.resolve(strict=True)
    inputs = {n: (args.source / f"size_{n}.json", excluded / f"size_{n}.json")
              for n in cfg["sizes"]}
    exclude_checkpoint = args.exclude_checkpoint
    provenance = dict(config=cfg, solver=file_digest(args.solver), policy=cfg["difficulty_policy"],
                      workers=args.workers, batch_size=args.batch_size,
                      sources={n: [file_digest(p) for p in paths] for n, paths in inputs.items()})
    if exclude_checkpoint:
        provenance["previous_checkpoint"] = file_digest(exclude_checkpoint)
    manifest = json.dumps(provenance, sort_keys=True)
    checkpoint = output / "collection.sqlite"
    if not checkpoint.exists() and any((output / name).exists() for name in
                                       ("training.jsonl.gz", "multiplayer.jsonl.gz", "statistics.json")):
        raise ValueError("use a fresh output directory for this split collection")
    output.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(checkpoint)) as db, \
            ThreadPoolExecutor(max_workers=args.workers) as executor:
        schema_version = db.execute("PRAGMA user_version").fetchone()[0]
        if schema_version != CHECKPOINT_VERSION and (
            schema_version or db.execute("SELECT 1 FROM sqlite_schema WHERE type='table'").fetchone()
        ):
            raise ValueError("unrecognized split checkpoint, use a fresh output directory")
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(f"BEGIN IMMEDIATE;{SCHEMA}PRAGMA user_version={CHECKPOINT_VERSION};COMMIT;")
        with db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT manifest FROM metadata").fetchone()
            if existing and existing[0] != manifest:
                raise ValueError("split checkpoint uses a different config, solver, or source bank")
            db.execute("INSERT OR IGNORE INTO metadata VALUES (?)", (manifest,))
        for size in args.sizes:
            keys = PuzzleKeys(size)
            given_limit = size * size * given_percent // 100 if given_percent is not None else None
            pools, seen = load_pools(*inputs[str(size)], keys, given_limit=given_limit,
                                     training_percent=training_percent)
            if exclude_checkpoint:
                seen.update(previous_keys(exclude_checkpoint, size))
            seen.update(row[0] for row in db.execute("SELECT id FROM puzzle WHERE size=?", (size,)))
            for role in ROLES:
                quotas = cfg["sizes"][str(size)][role]
                with db:
                    db.execute("INSERT OR IGNORE INTO checkpoint VALUES (?, ?, 0, 0)", (size, role))
                collect_role(db, size, role, pools[role], quotas, multiplier, keys, seen, cfg, args,
                             executor)
        export_split(db, output, cfg)
