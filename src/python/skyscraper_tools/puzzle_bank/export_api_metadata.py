#!/usr/bin/env python3
"""Validate curated banks and publish shard files plus compact statistics."""
import gzip
from itertools import chain
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from .levels import LEVELS as V3_LEVELS
from .release_assets import V1_LEVELS

METRICS = ("nodes_visited", "main_nodes_visited", "clue_count", "given_count")
V3_METRICS = ("points", "nodes_visited", "clue_count", "given_count")


def distribution(values):
    if not values:
        return None
    ordered = sorted(values)
    count = len(ordered)

    def percentile(fraction):
        position = (count - 1) * fraction
        lo = int(position)
        hi = min(lo + 1, count - 1)
        return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (position - lo), 2)

    minimum, maximum = ordered[0], ordered[-1]
    bins = min(16, maximum - minimum + 1)
    histogram = [0] * bins
    for value in values:
        index = min(bins - 1, (value - minimum) * bins // (maximum - minimum + 1))
        histogram[index] += 1
    return {
        "min": minimum, "max": maximum,
        "mean": round(sum(values) / count, 2),
        "p10": percentile(.10), "p25": percentile(.25),
        "p50": percentile(.50), "p75": percentile(.75),
        "p90": percentile(.90),
        "histogram": histogram,
    }


def details(rows, metrics=METRICS):
    return {
        "count": len(rows),
        "metrics": {metric: distribution([row[metric] for row in rows]) for metric in metrics},
    }


class _Export:
    """Writes the shards of one bank, then its metadata and statistics.

    A context manager. The files are written next to the destination, and only
    finish() replaces an earlier export, so an error leaves that as it was.
    """

    def __init__(self, source, destination, version, levels, metrics, *, compress=False):
        self.compress = compress
        source, self.destination = Path(source).resolve(), Path(destination).resolve()
        if self.destination in (source, *source.parents):
            raise ValueError(f"The export to {self.destination} would delete its source {source}")
        if self.destination.exists() and not self.destination.is_dir():
            raise NotADirectoryError(f"{self.destination} is not a directory")
        self.version, self.levels, self.metrics = version, levels, metrics
        self.metadata = {"schema_version": 1, "curated_version": version,
                         "difficulties": list(levels), "sizes": {}}
        self.statistics = {"schema_version": 1, "curated_version": version,
                           "sizes": {}, "details": {"all": {}}}
        # Only the metrics are kept, not the puzzles.
        self.values = {level: [] for level in levels}

    def __enter__(self):
        self.destination.parent.mkdir(parents=True, exist_ok=True)
        self.temporary = Path(tempfile.mkdtemp(prefix=f".{self.destination.name}-",
                                               dir=self.destination.parent))
        self.folder = self.temporary / "new"
        self.folder.mkdir()
        return self

    def __exit__(self, *_):
        # Ctrl-C or an error can end finish() at any point. If the old export cannot
        # be moved back, this raises, and the temporary directory stays.
        old = self.temporary / "old"
        if old.exists() and not self.destination.exists():
            old.rename(self.destination)
        shutil.rmtree(self.temporary, ignore_errors=True)

    def add(self, size, level, puzzles, *, quota=0, source_bank, policy):
        key, count = str(size), len(puzzles)
        self.metadata["sizes"].setdefault(key, {})[level] = count
        self.statistics["sizes"].setdefault(key, {})[level] = {"selected": count, "quota": quota}
        self.statistics["details"].setdefault(key, {})[level] = details(puzzles, self.metrics)
        self.values[level].extend({metric: row[metric] for metric in self.metrics}
                                  for row in puzzles)
        if not count:
            return
        folder = self.folder / key
        folder.mkdir(exist_ok=True)
        shard = {
            "schema_version": 1, "curated_version": self.version,
            "size": size, "difficulty": level, "source_bank": source_bank,
            "difficulty_policy": policy, "puzzles": puzzles,
        }
        data = (json.dumps(shard, separators=(",", ":")) + "\n").encode()
        if self.compress:
            (folder / f"{level}.json.gz").write_bytes(gzip.compress(data, 6, mtime=0))
        else:
            (folder / f"{level}.json").write_bytes(data)

    def finish(self):
        for level, rows in self.values.items():
            self.statistics["details"]["all"][level] = details(rows, self.metrics)
        for name, payload in (("metadata", self.metadata), ("statistics", self.statistics)):
            (self.folder / f"{name}.json").write_text(
                json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
        if self.destination.exists():
            self.destination.rename(self.temporary / "old")
        self.folder.rename(self.destination)
        return self.metadata, self.statistics


def export_curated(source, destination, *, version="v1", levels=V1_LEVELS):
    """Export an archived JSON bank. Returns its metadata and statistics."""
    source = Path(source)
    with _Export(source, destination, version, levels, METRICS) as export:
        report_path = source / "statistics.json"
        report = json.loads(report_path.read_text()) if report_path.is_file() else {}
        for size in range(4, 10):
            source_file = source / f"size_{size}.json"
            bank = json.loads(source_file.read_text(encoding="utf-8"))
            if bank.get("schema_version") != 1 or bank.get("size") != size:
                raise ValueError(f"Invalid curated bank schema or size: {source_file}")
            allowed_versions = ("v1", "v2") if version == "v1" else (version,)
            if bank.get("curated_version") not in allowed_versions:
                raise ValueError(f"Incorrect curated version: {source_file}")
            groups = bank.get("difficulties")
            if not isinstance(groups, dict) or set(groups) != set(levels):
                raise ValueError(f"Incorrect difficulty buckets: {source_file}")
            for level in levels:
                puzzles = groups[level]
                if not isinstance(puzzles, list):
                    raise ValueError(f"Invalid {size}/{level} bucket")
                reported = report.get("sizes", {}).get(str(size), {}).get(level, {})
                if reported and reported.get("selected") != len(puzzles):
                    raise ValueError(f"Count mismatch: {size}/{level}")
                export.add(size, level, puzzles, quota=bank.get("quotas", {}).get(level, 0),
                           source_bank="unique/v1/minimal", policy=bank.get("difficulty_policy"))
        return export.finish()


# The values that each byte holds, by the bits per value.
_VALUES = {bits: [tuple(byte >> shift & (1 << bits) - 1 for shift in range(0, 8, bits))
                  for byte in range(256)] for bits in (1, 4)}


def _unpack(blob, bits, count):
    return list(chain.from_iterable(map(_VALUES[bits].__getitem__, blob)))[:count]


def export_bank(path, destination):
    """Export a v3 SQLite bank (see database.py). Needs only the standard library.

    The shards are compressed with gzip, which keeps the site well below the size
    limit of GitHub Pages. puzzles.js unpacks them.
    """
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"puzzle bank {path} does not exist")
    with _Export(path, destination, "v3", V3_LEVELS, V3_METRICS, compress=True) as export:
        connection = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
        try:
            meta = {key: json.loads(value) for key, value in
                    connection.execute("SELECT key, value FROM meta")}
            if (meta.get("format") != "skyscraper_puzzle_bank" or meta.get("format_version") != 1
                    or tuple(meta["levels"]) != V3_LEVELS):
                raise ValueError(f"{path} is not a v3 puzzle bank")
            if meta["split"] != "training":
                raise ValueError("only the training bank is public")
            bits = meta["bits_per_value"]
            for size in range(4, 10):
                edges, cells = 4 * size, size * size
                levels = [[] for _ in V3_LEVELS]
                for number, index, square, clues, mask, level, points, nodes, checks, checked in \
                        connection.execute(
                            "SELECT id, mask_index, square, clues, mask, level, points, nodes, "
                            "clue_checks, cells_checked FROM squares JOIN puzzles ON square_id = id "
                            "WHERE size = ? ORDER BY id, mask_index", (size,)):
                    solution = _unpack(square, bits, cells)
                    shown = _unpack(mask, 1, edges + cells)
                    levels[level].append({
                        "id": f"{number}-{index}",
                        "clues": [v * s for v, s in zip(_unpack(clues, bits, edges), shown)],
                        "givens": [v * s for v, s in zip(solution, shown[edges:])],
                        "canonical_solution": solution, "points": points,
                        "nodes_visited": nodes, "clue_checks": checks, "cells_checked": checked,
                        "clue_count": sum(shown[:edges]), "given_count": sum(shown[edges:]),
                    })
                for level, puzzles in zip(V3_LEVELS, levels):
                    export.add(size, level, puzzles, source_bank="v3", policy=meta["rating"])
        finally:
            connection.close()
        return export.finish()
