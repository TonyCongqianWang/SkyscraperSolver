#!/usr/bin/env python3
"""Reproducible issue #72 work-counter calibration on the Python interface.

Puzzles come from the train split of the binary puzzle databases
(skyscraper_tools.puzzle_data). Every puzzle is measured under the same
parameter configurations with three library variants of the interface
(skyscraper_native.runner):

- native_tunable, timing=True: native runtime (setup_ns + solve_ns);
- work_tunable, work=True: the deterministic work counters;
- work_timing_tunable, micro=True: the same counters plus sampled section
  timing, for one configuration of each antithetic pair.

The pooled and per-size models are then fitted and exported in the compact
model format. No subprocesses, no CLI text and no environment variables are
involved. See docs/work-calibration.md.
"""
import argparse
import hashlib
import json
import math
import platform
import os
import random
import sqlite3
import statistics
import sys
import time
from pathlib import Path

import numpy as np

from skyscraper_tools.repository import ROOT
from skyscraper_tools.solver_output import SEARCH_COUNTS, result_counts

from skyscraper_tools.calibration.work_collinearity import analyze_and_merge, collapse_row  # noqa: E402
from skyscraper_tools.calibration.work_ranking import (  # noqa: E402
    DEFAULT_MIN_DELTA_SECONDS, ranking_diagnostics)
from skyscraper_tools.calibration.work_model_export import export_compact_model, export_collinearity  # noqa: E402
from skyscraper_native.param_metadata import (  # noqa: E402
    PARAM_METADATA, from_unit, get_active_param_names, project_theta,
    require_feasible, to_unit)
from skyscraper_tools.calibration.work_section_plausibility import (  # noqa: E402
    micro_sections_from_array, summarize_plausibility)

from skyscraper_tools.calibration.work_counters import COUNTER_NAMES, SCHEMA  # noqa: E402,F401  (re-exported)
CALIBRATION_PERTURB = 0.03
# Rows are weighted by 1/runtime (floored here, in seconds) so the fit
# minimizes relative error: an absolute-error fit is dominated by the
# longest solves and misranked about 2% of the clearly separated
# configuration pairs on sizes 7 to 9 (December 2026), against 0.1-0.6%.
FIT_WEIGHTINGS = ("relative", "absolute")
RELATIVE_WEIGHT_FLOOR_SECONDS = 1e-6
CALIBRATION_RADIUS = 4.0
# Sizes and the database group that holds each. Sizes 5 and 6 (in le7)
# joined in December 2026: tuning moved their searches to a few nodes each,
# where fixed per-solve costs that sizes 7 to 9 cannot pin down dominate.
SIZE_GROUPS = {5: "le7", 6: "le7", 7: "le7", 8: "s8", 9: "s9"}
DEFAULT_SIZES = (5, 6, 7, 8, 9)
DEFAULT_DATA_DIR = ROOT / "puzzle_bank" / "tuning_data"
# Per-row wall-clock timeouts (seconds) of every solve; a row that runs out
# reports TIMEOUT and its puzzle is excluded from the fit.
ROW_TIMEOUT_KEYS = ("calibration_row_timeouts_by_size",
                    "calibration_cpu_seconds_by_size")  # as older models recorded them
DEFAULT_ROW_TIMEOUTS = {5: 2.0, 6: 2.0, 7: 2.0, 8: 2.0, 9: 5.0}
# Train-split puzzles sampled per size: 6000 of size 9, doubled for every
# smaller size, which costs a fraction of a size-9 puzzle to measure and has
# timings close to the per-solve overheads the extra rows pin down.
DEFAULT_PUZZLE_COUNTS = {5: 96000, 6: 48000, 7: 24000, 8: 12000, 9: 6000}
DEFAULT_MAX_SOLUTIONS = 2
# Native rows of puzzles whose counter runs needed at most this many nodes
# get a discarded warm-up solve of the same row first (cold caches and
# branch predictors); for heavier rows that cost is negligible next to the
# solve. The parameter-change cost is handled separately by NATIVE_PRIMER.
WARMUP_MAX_NODES = 20000
# Before the timed rows of every native call, after its parameters are
# applied, each worker solves a trivial full-grid puzzle of the call's size
# and discards it (see prime_native).
NATIVE_PRIMER = "one_discarded_full_grid_solve_per_worker_after_applying_the_parameters"
# 3: the run plan records puzzles_per_size per size ({"7": n7, ...}) instead
# of one int for every size (2), as the default counts differ by size.
# 4: events record clue_checks and cells_checked instead of main_nodes.
JOURNAL_VERSION = 4
# Statuses of a finished search (skyscraper_native.Status names).
FINISHED = ("COMPLETE", "LIMIT")
RUNTIME_MEASURE = ("setup_ns + solve_ns of the native_tunable interface: elapsed "
                   "monotonic-clock nanoseconds (CLOCK_MONOTONIC) around "
                   "native reset, initialization and search, without Python or "
                   "output-copy overhead")
TIMEOUT_POLICY = (
    "Every solve has a wall-clock row timeout (row_timeout). A puzzle with a "
    "TIMEOUT in any configuration or run is excluded from the fit for all of its "
    "configurations, since the fit needs complete searches, and is counted in "
    "sample_counts.excluded_timeouts. Native runs are skipped for puzzles whose "
    "counter run already timed out.")


# --- puzzle data -------------------------------------------------------------

def database_path(data_dir, size):
    return Path(data_dir) / f"{SIZE_GROUPS[size]}.sqlite"


def file_sha256(path, chunk=1 << 22):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def database_identity(db):
    """What identifies a database file: its meta identity plus the file SHA-256."""
    meta = db.meta
    return {
        "group": db.group,
        "file": db.path.name,
        "format_version": meta.get("format_version"),
        "seed": meta.get("seed"),
        "generator_source_sha256": meta.get("generator_source_sha256"),
        "created_at": meta.get("created_at"),
        "masks_per_square": db.masks_per_square,
        "counts": meta.get("counts"),
        "sha256": file_sha256(db.path),
    }


def open_databases(data_dir, sizes):
    """{group: PuzzleDatabase} for the groups that hold the requested sizes."""
    from skyscraper_tools.puzzle_data import PuzzleDatabase
    databases = {}
    for size in sizes:
        group = SIZE_GROUPS[size]
        if group in databases:
            continue
        path = database_path(data_dir, size)
        if not path.is_file():
            raise FileNotFoundError(
                f"Puzzle database missing: {path}. Generate it with "
                f"python -m skyscraper_tools.puzzle_data generate --group {group} "
                f"--output {path} (see src/python/skyscraper_tools/puzzle_data/README.md), "
                "or pass --data-dir")
        databases[group] = PuzzleDatabase(path)
        if size not in databases[group].sizes:
            raise ValueError(f"{path} holds no size-{size} puzzles")
    return databases


def close_databases(databases):
    for db in databases.values():
        db.close()


def _row_text(values):
    return " ".join(str(int(v)) for v in values)


def sample_puzzles(databases, sizes, per_size, seed, split_name="train"):
    """A seeded uniform sample of per_size puzzles of each size from one split.

    per_size is one count for every size or a {size: count} mapping.

    A puzzle is a (square, mask) of a database; several masks of one square
    may be drawn. Its "square_key" is what holdouts split on. Returns
    (puzzles, arrays) where arrays[size] = (clues, givens) holds the puzzles
    of that size in order and puzzle["index"] is the row within them.
    """
    counts = per_size if isinstance(per_size, dict) else dict.fromkeys(sizes, per_size)
    if any(int(counts[size]) < 1 for size in sizes):
        raise ValueError("puzzles per size must be positive")
    puzzles, arrays = [], {}
    for size in sizes:
        per_size = int(counts[size])
        db = databases[SIZE_GROUPS[size]]
        available = db.puzzle_count(split_name, size)
        if available < per_size:
            raise ValueError(
                f"Only {available} size-{size} puzzles in the {split_name} split of "
                f"{db.path.name}; requested {per_size}. Coverage is never silently "
                "reduced: use a larger database or lower the per-size count.")
        rng = np.random.default_rng([int(seed), size, 72])
        refs = db.sample(split_name, size, per_size, rng)
        batch = db.materialize(refs)
        arrays[size] = (batch.clues, batch.givens)
        for index, (square, mask) in enumerate(refs.tolist()):
            puzzles.append({
                "database": db.group, "size": size, "square": int(square),
                "mask": int(mask), "index": index,
                "identity": f"{db.group}:{square}:{mask}",
                "square_key": f"{db.group}:{square}",
                "clues": _row_text(batch.clues[index]),
                "givens": _row_text(batch.givens[index]),
            })
    return puzzles, arrays


def holdout_squares(puzzles, validation_fraction, seed):
    """Square keys of the seeded, size-stratified holdout of a puzzle sample.

    Computed on the whole sample before any exclusion, so it can be
    reconstructed from the seed alone. All masks of a square, and every
    configuration of a puzzle, fall on the same side.
    """
    _, heldout = split(puzzles, validation_fraction, seed)
    return {puzzle["square_key"] for puzzle in heldout}


# --- parameter configurations ------------------------------------------------

def make_blocks(puzzles, puzzles_per_pair):
    """Consecutive groups of same-size puzzles that share one configuration pair.

    The puzzles of a size are in random sample order, so blocks are random.
    With puzzles_per_pair=1 every puzzle has its own antithetic pair.
    """
    if puzzles_per_pair < 1:
        raise ValueError("puzzles-per-pair must be positive")
    blocks = []
    by_size = {}
    for puzzle in puzzles:
        by_size.setdefault(puzzle["size"], []).append(puzzle)
    for size in sorted(by_size):
        members = by_size[size]
        for number, start in enumerate(range(0, len(members), puzzles_per_pair)):
            blocks.append({"name": f"s{size}_b{number:05d}", "size": size,
                           "puzzles": members[start:start + puzzles_per_pair]})
    return blocks


def project_constraints(theta, movable=None):
    """Project tuning coordinates onto the bounds and PARAM_CONSTRAINTS (the SPSA
    rule); movable (a set of indices), if given, is all the projection moves."""
    return project_theta(theta, movable)


def default_theta():
    return project_constraints([to_unit(row, row[3]) for row in PARAM_METADATA])


def movable_indices(size):
    """The coordinates a block of this size perturbs and sends: its active
    parameters with a nonempty range. The others keep the library defaults,
    so the projection must not move them either."""
    active_names = get_active_param_names(size)
    return [i for i, (name, low, high, *_) in enumerate(PARAM_METADATA)
            if name in active_names and high > low]


def require_feasible_sizes(sizes, perturb):
    """Fail before any work if a size's movable parameters cannot satisfy the
    bounds and constraints with the others at their defaults."""
    if not perturb:
        return
    default = default_theta()
    for size in sizes:
        require_feasible(default, set(movable_indices(size)),
                         f"calibration, size {size}")


def variants(blocks, perturb, seed=0, c=CALIBRATION_PERTURB,
             radius=CALIBRATION_RADIUS):
    """One independently sampled antithetic ellipsoid pair for each block.

    Every parameter active for the block's size is perturbed in tuning
    coordinates (param_metadata.to_unit/from_unit, so log-scaled parameters
    move multiplicatively); frozen and other-size parameters keep the library
    defaults. Without perturbation each block has one baseline configuration.
    """
    default = default_theta()
    configs = []
    for block in blocks:
        size = block["size"]
        if not perturb:
            configs.append({"name": block["name"] + "_baseline",
                            "block": block["name"], "parameters": {}})
            continue
        indices = movable_indices(size)
        if not indices:
            raise ValueError(f"No active parameters for size {size}")
        rng = random.Random(f"{seed}:ellipsoid:{block['name']}")
        direction = [rng.gauss(0.0, 1.0) for _ in indices]
        norm = math.sqrt(sum(x * x for x in direction))
        if norm <= 0:
            raise ValueError("Failed to sample an ellipsoid direction")
        radial = rng.random() ** (1.0 / len(indices))
        # sqrt(d) maintains a roughly 4c marginal scale per coordinate.
        factor = radius * c * math.sqrt(len(indices)) * radial / norm
        for label, sign in (("plus", 1), ("minus", -1)):
            theta = list(default)
            for delta, idx in zip(direction, indices):
                scale = PARAM_METADATA[idx][5]
                theta[idx] = max(0.0, min(1.0, theta[idx] + sign * factor * scale * delta))
            theta = project_constraints(theta, set(indices))
            configs.append({
                "name": block["name"] + "_" + label,
                "block": block["name"],
                "parameters": {PARAM_METADATA[idx][0]: from_unit(PARAM_METADATA[idx], theta[idx])
                               for idx in indices},
            })
    return configs


def configurations_by_block(configurations):
    grouped = {}
    for config in configurations:
        grouped.setdefault(config["block"], []).append(config)
    return grouped


# --- schedules and workload --------------------------------------------------

def section_timing_schedule(blocks, configurations, section_timing, seed):
    """Names of the configurations whose counters come from the micro-timed run.

    One member of each antithetic pair, chosen by a seeded hash. Blocks with
    a single configuration (--no-perturb) are timed for half of the blocks of
    each size, rounded up.
    """
    timed = set()
    if not section_timing:
        return timed
    grouped = configurations_by_block(configurations)
    singles = {}
    for block in blocks:
        ranked = sorted(
            (hashlib.sha256(repr((seed, "section-pair-v2", config["name"]))
                            .encode("utf-8")).digest(), config["name"])
            for config in grouped.get(block["name"], []))
        if len(ranked) == 1:
            singles.setdefault(block["size"], []).append(ranked[0])
        else:
            timed.update(name for _, name in ranked[:len(ranked) // 2])
    for observations in singles.values():
        timed.update(name for _, name in sorted(observations)[:(len(observations) + 1) // 2])
    return timed


def calibration_workload_plan(blocks, configurations, native_repeats, timed):
    """Count puzzle-configuration observations and solver rows before running."""
    grouped = configurations_by_block(configurations)
    by_size = {}
    observations = micro = 0
    for block in blocks:
        count = len(block["puzzles"])
        by_size[block["size"]] = by_size.get(block["size"], 0) + count
        configs = grouped.get(block["name"], [])
        observations += count * len(configs)
        micro += count * sum(config["name"] in timed for config in configs)
    native = observations * native_repeats
    return {
        "puzzles_by_size": {str(size): count for size, count in sorted(by_size.items())},
        "distinct_puzzles": sum(by_size.values()),
        "configuration_pairs": len(blocks),
        "configurations": len(configurations),
        "puzzle_configuration_evaluations": observations,
        "counter_rows_work_tunable": observations - micro,
        "counter_rows_work_timing_tunable": micro,
        "native_timed_rows": native,
        "native_warmup_rows_at_most": native,
        "native_primer_calls_at_most": len(configurations) * native_repeats,
        "total_solver_rows": observations + 2 * native,
        "upper_bound": "rows of puzzles that time out are skipped in later runs; "
                       "each native primer call adds one trivial solve per worker "
                       "(2 per worker with several workers), not counted here",
    }


def calibration_run_plan(args, sizes, timed_count):
    """Everything that decides which runs exist; a resumed journal must match."""
    return {
        "journal_version": JOURNAL_VERSION,
        "seed": str(args.seed),
        "sizes": list(sizes),
        "puzzles_per_size": {str(size): args.puzzle_counts[size] for size in sizes},
        "puzzles_per_pair": args.puzzles_per_pair,
        "perturbations": not args.no_perturb,
        "perturbation_c": args.perturb,
        "perturbation_radius_multiplier": args.perturb_radius,
        "native_repeats": args.native_repeats,
        "native_order": "ABBA",
        "native_warmup": f"one_discarded_solve_of_the_same_row_if_nodes<={WARMUP_MAX_NODES}",
        "native_primer": NATIVE_PRIMER,
        "section_timing": not args.no_section_timing,
        "section_timed_configurations": timed_count,
        "max_solutions": args.max_solutions,
        "row_timeouts_by_size": {str(size): args.row_timeouts[size] for size in sizes},
        "data_split": "train",
        "sampling": "PuzzleDatabase.sample per size, rng [seed, size, 72]",
    }


# --- interface runners -------------------------------------------------------

COUNTER_KINDS = ("work", "micro")
RUN_KINDS = ("work", "micro", "native")
VARIANT_OF_KIND = {"native": "native_tunable", "work": "work_tunable",
                   "micro": "work_timing_tunable"}


class CalibrationRunners:
    """The interface runners of one measurement: native timing, counters and
    micro-timed counters. native, work and micro choose which are started;
    only the native runner is pinned."""

    def __init__(self, workers=1, *, pin_cpus=False, library_dir=None,
                 native=True, work=True, micro=True):
        from skyscraper_native.runner import InterfaceRunner
        self.workers = workers
        self.runners = {}
        wanted = {"native": native, "work": work, "micro": micro}
        try:
            for kind in RUN_KINDS:
                if not wanted[kind]:
                    continue
                self.runners[kind] = InterfaceRunner(
                    VARIANT_OF_KIND[kind], workers=workers, library_dir=library_dir,
                    pin_cpus=pin_cpus and kind == "native")
                names = self.runners[kind].work_names
                if kind != "native" and tuple(names) != COUNTER_NAMES:
                    raise RuntimeError(
                        f"{VARIANT_OF_KIND[kind]} reports counters {names}, not the "
                        f"WORK_COUNTERS {SCHEMA} schema of calibrate_work.COUNTER_NAMES")
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        for runner in self.runners.values():
            runner.close()

    def __getitem__(self, kind):
        if kind not in self.runners:
            raise ValueError(f"No {kind} runner in this measurement")
        return self.runners[kind]

    @property
    def pinned_cpus(self):
        runner = self.runners.get("native")
        return list(runner.pinned_cpus) if runner is not None else []

    def build_identity(self):
        """Per variant: build_info without the live state, plus the library
        file's SHA-256 (which also covers the compiler flags)."""
        from skyscraper_native.build import SUFFIX
        identity = {}
        for kind, runner in self.runners.items():
            info = {key: value for key, value in runner.build_info.items()
                    if key not in ("parameters", "work_model_sha256")}
            library = Path(runner.library_dir) / (runner.variant + SUFFIX)
            info["library_sha256"] = file_sha256(library)
            identity[runner.variant] = info
        return identity


def cpu_model():
    """The CPU model name (/proc/cpuinfo on Linux, else platform.processor())."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as source:
            for line in source:
                key, _, value = line.partition(":")
                if key.strip() in ("model name", "Hardware", "cpu model"):
                    return value.strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def machine_identity():
    """What a resumed journal must share with the original run.

    Only what decides native timing: the CPU model, the logical CPU count,
    the architecture and the operating system. The hostname and the kernel
    version are left out on purpose: container and cloud hosts get a new
    name on restart, and a kernel update does not change the measured
    native code, so neither should make an interrupted calibration
    unresumable. host_details() records them in the report instead.
    """
    return {"cpu_model": cpu_model(), "logical_cpus": os.cpu_count(),
            "architecture": platform.machine(), "system": platform.system()}


def host_details():
    """Host information recorded in the report but not bound by resume."""
    return {"hostname": platform.node(), "platform": platform.platform(),
            "python": platform.python_version()}


# --- raw journal --------------------------------------------------------------

def journal_key(event):
    """Identity of one solver row: database, square, mask, configuration,
    kind and repeat. The database and build identities are pinned by the
    journal manifest."""
    return (event["database"], event["square"], event["mask"],
            event["configuration"], event["kind"], event["repeat"])


class Journal:
    """Append-only JSONL record of every solver row, used to resume.

    ``completed`` holds validated events of an earlier run; ``take`` hands
    each out once. ``path=None`` keeps nothing (benchmarks, refresh).
    """

    def __init__(self, path=None, completed=None):
        self.path = path
        self.completed = dict(completed or {})
        self.reused = 0
        self.written = 0
        self._file = None

    def open(self, mode):
        if self.path is not None:
            self._file = self.path.open(mode, encoding="utf-8", buffering=1)
        return self

    def close(self):
        if self._file is not None:
            self._file.close()
            self._file = None

    def take(self, key):
        event = self.completed.pop(key, None)
        if event is not None:
            self.reused += 1
        return event

    def record(self, events):
        if self._file is not None:
            self._file.write("".join(json.dumps(event, sort_keys=True) + "\n"
                                     for event in events))
            self._file.flush()
        self.written += len(events)


def journal_manifest(build, databases, run_plan):
    return {"journal_version": JOURNAL_VERSION, "build": build,
            "databases": databases, "run_plan": run_plan,
            "machine": machine_identity()}


def bind_journal(raw_path, manifest, resume):
    """Write the journal manifest, or check it on resume (fail closed)."""
    path = raw_path.with_suffix(".build.json")
    if resume:
        if not path.is_file():
            raise ValueError(
                f"Journal {raw_path} has no manifest {path.name}: it predates the "
                "interface calibration (or is not a calibration journal) and cannot "
                "be resumed. Preserve it and use a new --output path, or --fresh.")
        stored = json.loads(path.read_text(encoding="utf-8"))
        version = stored.get("journal_version") if isinstance(stored, dict) else None
        if version != JOURNAL_VERSION:
            raise ValueError(
                f"Journal {raw_path} has journal version {version}; this calibration "
                f"writes and resumes version {JOURNAL_VERSION} only (its run "
                "plan or its events record other fields). Preserve it and use a new "
                "--output path, or --fresh.")
        if stored != manifest:
            differing = sorted(key for key in set(stored) | set(manifest)
                               if stored.get(key) != manifest.get(key))
            raise ValueError(
                f"Calibration journal manifest mismatch ({', '.join(differing)}): {path}. "
                "Resume with the original seed, options, databases, libraries and "
                "machine, or use a new --output path.")
        return
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def repair_journal_tail(path):
    """Drop a final line cut off by an interruption mid-write; True if cut."""
    data = path.read_bytes()
    if not data or data.endswith(b"\n"):
        return False
    with path.open("r+b") as handle:
        handle.truncate(data.rfind(b"\n") + 1)
    return True


def load_journal(path, blocks, configurations, timed, native_repeats, max_solutions):
    """Validated events of a raw journal, keyed by journal_key.

    Fails closed on any event that does not belong to this exact workload:
    unknown puzzles or configurations, changed parameters, unscheduled runs,
    a different max_solutions or counter schema, or duplicates.
    """
    from skyscraper_native import Status
    by_name = {config["name"]: config for config in configurations}
    members = {block["name"]: {(p["database"], p["square"], p["mask"]) for p in block["puzzles"]}
               for block in blocks}
    statuses = {status.name for status in Status}
    completed = {}
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
                if event.get("journal_version") != JOURNAL_VERSION:
                    raise ValueError("journal version")
                config = by_name[event["configuration"]]
                key = journal_key(event)
                kind, repeat = event["kind"], event["repeat"]
                if (event["database"], event["square"], event["mask"]) not in members[config["block"]]:
                    raise ValueError("puzzle is not in the configuration's block")
                if event["parameters"] != config["parameters"]:
                    raise ValueError("changed parameters")
                if event["max_solutions"] != max_solutions:
                    raise ValueError("different max_solutions")
                if event["status"] not in statuses:
                    raise ValueError("unknown status")
                if kind == "native":
                    if type(repeat) is not int or not 0 <= repeat < native_repeats:
                        raise ValueError("unscheduled native repeat")
                    if any(type(event[name]) is not int or event[name] < 0
                           for name in ("setup_ns", "solve_ns")):
                        raise ValueError("invalid timing")
                elif kind in COUNTER_KINDS:
                    if repeat != 0 or (kind == "micro") != (config["name"] in timed):
                        raise ValueError("unscheduled counter run")
                    counters = event["counters"]
                    if (not isinstance(counters, dict) or set(counters) != set(COUNTER_NAMES)
                            or any(type(v) is not int or v < 0 for v in counters.values())):
                        raise ValueError("incompatible work counter schema")
                    if (kind == "micro") != isinstance(event.get("micro_sections"), list):
                        raise ValueError("malformed micro sections")
                else:
                    raise ValueError("unknown run kind")
                if any(type(event[name]) is not int or event[name] < 0
                       for name in ("solutions", *SEARCH_COUNTS)):
                    raise ValueError("invalid solver counts")
                if key in completed:
                    raise ValueError("duplicate solver row")
                completed[key] = event
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(
                    f"Cannot resume {path}, line {line_number}: {exc}. "
                    "Preserve the raw file; use the original seed and options.") from exc
    return completed


# --- measurement --------------------------------------------------------------

def _status_name(code):
    from skyscraper_native import Status
    return Status(int(code)).name


def _event(puzzle, config, kind, repeat, max_solutions, result, j):
    event = {
        "journal_version": JOURNAL_VERSION,
        "database": puzzle["database"], "square": puzzle["square"],
        "mask": puzzle["mask"], "size": puzzle["size"],
        "identity": puzzle["identity"],
        "configuration": config["name"], "parameters": config["parameters"],
        "kind": kind, "repeat": repeat, "max_solutions": max_solutions,
        "status": _status_name(result.status[j]),
        "solutions": int(result.solutions_found[j]), **result_counts(result, j),
        "worker": int(result.worker[j]),
    }
    if kind in COUNTER_KINDS:
        event["counters"] = {name: int(value) for name, value in
                             zip(COUNTER_NAMES, result.work[j].tolist())}
    if kind == "micro":
        event["micro_sections"] = micro_sections_from_array(
            result.micro[j], COUNTER_NAMES, result.micro_ticks_per_second)
    if kind == "native":
        event["setup_ns"] = int(result.setup_ns[j])
        event["solve_ns"] = int(result.solve_ns[j])
    return event


def _check_status(event):
    if event["status"] not in FINISHED and event["status"] != "TIMEOUT":
        raise RuntimeError(
            f"Solver returned {event['status']} for {event['identity']} "
            f"({event['configuration']}, {event['kind']} run {event['repeat']})")
    return event["status"] in FINISHED


def primer_puzzle(size):
    """(clues, givens) of a trivial puzzle: no clues and every cell given
    (a cyclic Latin square). Solving it is one node."""
    clues = np.zeros((1, 4 * size), dtype=np.uint8)
    givens = np.array([[(row + col) % size + 1 for row in range(size)
                        for col in range(size)]], dtype=np.uint8)
    return clues, givens


def prime_native(runner, size, common, attempts=3):
    """Run a discarded trivial solve of this size on every worker of runner.

    Setting parameters that differ from a worker's current ones invalidates
    the solver's depth-schedule tables, and the next solve of a size rebuilds
    them inside its setup_ns: about 0.25 ms at size 7 and 0.75 ms at size 9,
    with no trace in the work counters. Under the ABBA order every native
    call changes the parameters, so without this the first timed row of each
    worker would carry that cost (light rows hid it in their warm-up solve,
    heavy rows did not). The primer runs with the call's parameters
    (common), so the timed rows that follow do not change them again; it
    does not rely on the runner warming up its workers. Costs one setup per
    worker.
    """
    from skyscraper_native.runner import PIPELINE_DEPTH
    workers = max(1, runner.workers)
    # With chunk_size=1 and PIPELINE_DEPTH rows per worker, the first
    # dispatch gives each worker its share; result.worker checks it.
    count = 1 if runner.workers <= 1 else workers * PIPELINE_DEPTH
    clues, givens = primer_puzzle(size)
    clues, givens = np.repeat(clues, count, axis=0), np.repeat(givens, count, axis=0)
    for _ in range(attempts):
        result = runner.run(clues, givens=givens, timing=True, chunk_size=1, **common)
        if result.cancelled:
            raise RuntimeError("Calibration run cancelled")
        statuses = sorted({_status_name(code) for code in result.status})
        if not set(statuses) <= set(FINISHED):
            raise RuntimeError(f"The native primer solve returned {', '.join(statuses)}")
        if set(range(workers)) <= set(int(w) for w in result.worker):
            return result
    raise RuntimeError("The native primer solve did not reach every runner worker")


def _run_rows(runners, kind, block, positions, config, repeat, arrays, options, journal,
              warmup=()):
    """Events for block puzzles at positions (reused from the journal or run).

    warmup holds the block positions whose native solves get a warm-up.
    """
    positions = list(positions)
    puzzles = [block["puzzles"][i] for i in positions]
    events = [journal.take((p["database"], p["square"], p["mask"], config["name"], kind, repeat))
              for p in puzzles]
    missing = [i for i, event in enumerate(events) if event is None]
    if missing:
        clues, givens = arrays[block["size"]]
        rows = np.array([puzzles[i]["index"] for i in missing], dtype=np.int64)
        runner = runners[kind]
        common = {"max_solutions": options["max_solutions"],
                  "parameters": config["parameters"] or None,
                  "row_timeout": options["row_timeouts"][block["size"]]}
        if kind == "native":
            # Two discarded solves keep cold-start costs out of the timed
            # rows. 1. prime_native: applying this configuration's parameters
            # makes the next solve of each worker rebuild the depth-schedule
            # tables inside setup_ns (0.25-0.8 ms), so every worker first
            # solves a trivial puzzle with these parameters. 2. A light timed
            # row also follows a discarded solve of the same row on the same
            # worker: the first solve of a puzzle after another one runs
            # slower (cold caches and branch predictors). Heavy rows skip
            # that warm-up; there the cache effect is negligible. Warm pairs
            # come first and chunks have an even size, so pairs stay together.
            from skyscraper_native.runner import default_chunk_size
            prime_native(runner, block["size"], common)
            warm = [n for n, i in enumerate(missing) if positions[i] in warmup]
            cold = [n for n, i in enumerate(missing) if positions[i] not in warmup]
            order = np.concatenate([np.repeat(rows[warm], 2), rows[cold]]).astype(np.int64)
            measured = {n: 2 * k + 1 for k, n in enumerate(warm)}
            measured_after_warmup = set(warm)
            measured.update({n: 2 * len(warm) + k for k, n in enumerate(cold)})
            chunk = 2 * default_chunk_size(len(rows), max(1, runner.workers))
            result = runner.run(clues[order], givens=givens[order], timing=True,
                                chunk_size=chunk, **common)
            for n, i in enumerate(missing):
                j = measured[n]
                event = _event(puzzles[i], config, kind, repeat, options["max_solutions"],
                               result, j)
                if n in measured_after_warmup:
                    event["warmup_ns"] = int(result.setup_ns[j - 1] + result.solve_ns[j - 1])
                    event["warmup_status"] = _status_name(result.status[j - 1])
                else:
                    event["warmup_ns"] = None
                    event["warmup_status"] = None
                events[i] = event
        else:
            result = runner.run(clues[rows], givens=givens[rows], work=True,
                                micro=kind == "micro", **common)
            for n, i in enumerate(missing):
                events[i] = _event(puzzles[i], config, kind, repeat,
                                   options["max_solutions"], result, n)
        if result.cancelled:
            raise RuntimeError("Calibration run cancelled")
        journal.record([events[i] for i in missing])
    for event in events:
        _check_status(event)
    return events


def measure_block(block, configs, arrays, runners, options, journal, timed=()):
    """Measure every puzzle of a block under each of its configurations.

    1. One counter run per configuration: work_timing_tunable (micro=True)
       for a timed configuration, else work_tunable. Counters are
       deterministic, so one run is exact.
    2. Puzzles with a TIMEOUT in any counter run are excluded.
    3. native_repeats native runs per configuration, in ABBA order across
       repeats. A timed row of a puzzle with at most WARMUP_MAX_NODES nodes
       is preceded by a discarded warm-up solve of the same row.
       Puzzles that time out drop out of later runs and are excluded.
    4. Native and counter runs must agree on status, solutions and nodes.

    Returns (rows, exclusions): one fit row per included puzzle and
    configuration, and one record per excluded puzzle.
    """
    puzzles = block["puzzles"]
    everything = list(range(len(puzzles)))
    counted = {}
    for config in configs:
        kind = "micro" if config["name"] in timed else "work"
        counted[config["name"]] = (kind, _run_rows(
            runners, kind, block, everything, config, 0, arrays, options, journal))
    exclusions = {}
    for i, puzzle in enumerate(puzzles):
        failed = [name for name, (_, events) in counted.items()
                  if events[i]["status"] not in FINISHED]
        if failed:
            exclusions[i] = {"identity": puzzle["identity"], "size": puzzle["size"],
                             "reason": "counter_timeout", "configurations": failed}
    warmup = {i for i in everything if i not in exclusions and max(
        events[i]["nodes"] for _, events in counted.values()) <= WARMUP_MAX_NODES}
    natives = {config["name"]: {} for config in configs}
    for repeat in range(options["native_repeats"]):
        order = configs if repeat % 2 == 0 else configs[::-1]
        for config in order:
            active = [i for i in everything if i not in exclusions]
            if not active:
                break
            events = _run_rows(runners, "native", block, active, config, repeat,
                               arrays, options, journal, warmup)
            for i, event in zip(active, events):
                natives[config["name"]].setdefault(i, []).append(event)
                if event["status"] not in FINISHED:
                    exclusions[i] = {"identity": puzzles[i]["identity"],
                                     "size": puzzles[i]["size"], "reason": "native_timeout",
                                     "configurations": [config["name"]], "repeat": repeat}
    rows = []
    for i, puzzle in enumerate(puzzles):
        if i in exclusions:
            continue
        for config in configs:
            kind, events = counted[config["name"]]
            leader = events[i]
            measured = natives[config["name"]][i]
            for event in measured:
                if any(event[field] != leader[field] for field in
                       ("status", "solutions", *SEARCH_COUNTS)):
                    raise RuntimeError(
                        f"Native and {kind} runs differ for {puzzle['identity']} "
                        f"({config['name']}): the variants must search identically")
            times = [(event["setup_ns"] + event["solve_ns"]) / 1e9 for event in measured]
            mean = statistics.mean(times)
            rows.append({
                "configuration": config["name"], "block": block["name"], "database": puzzle["database"],
                "square": puzzle["square"], "mask": puzzle["mask"],
                "square_key": puzzle["square_key"], "identity": puzzle["identity"],
                "size": puzzle["size"], "clues": puzzle["clues"], "givens": puzzle["givens"],
                "max_solutions": options["max_solutions"],
                "status": leader["status"], "solutions": leader["solutions"],
                **{name: leader[name] for name in SEARCH_COUNTS},
                "complete": True,
                "counters": leader["counters"],
                "counter_source": kind,
                "micro_sections": leader.get("micro_sections", []),
                "native_times_seconds": times,
                "native_workers": [event["worker"] for event in measured],
                "runtime_median_seconds": statistics.median(times),
                "native_pair_spread_seconds": max(times) - min(times),
                "native_pair_relative_spread": (max(times) - min(times)) / mean if mean > 0 else None,
            })
    return rows, [exclusions[i] for i in sorted(exclusions)]


def summarize_exclusions(exclusions, sizes, configurations_per_puzzle):
    """Timeout counts per size; every excluded puzzle is counted."""
    summary = {}
    for size in sizes:
        mine = [e for e in exclusions if e["size"] == size]
        summary[str(size)] = {
            "puzzles": len(mine),
            "observations": len(mine) * configurations_per_puzzle,
            "counter_timeouts": sum(e["reason"] == "counter_timeout" for e in mine),
            "native_timeouts": sum(e["reason"] == "native_timeout" for e in mine),
        }
    summary["total_puzzles"] = len(exclusions)
    summary["policy"] = TIMEOUT_POLICY
    return summary


def measure(blocks, configurations, arrays, runners, options, journal,
            timed=(), log=None):
    """Measure all blocks in order; returns (rows, exclusions)."""
    grouped = configurations_by_block(configurations)
    rows, exclusions = [], []
    start = time.monotonic()
    done = {}
    totals = {}
    for block in blocks:
        configs = grouped.get(block["name"])
        if not configs:
            raise ValueError(f"No configurations for block {block['name']}")
        block_rows, block_exclusions = measure_block(
            block, configs, arrays, runners, options, journal, timed)
        rows.extend(block_rows)
        exclusions.extend(block_exclusions)
        size = block["size"]
        done[size] = done.get(size, 0) + len(block["puzzles"])
        totals.setdefault(size, sum(len(b["puzzles"]) for b in blocks if b["size"] == size))
        if log is not None and (block is blocks[-1] or done[size] == totals[size]
                                or done[size] % 256 < len(block["puzzles"])):
            excluded = sum(e["size"] == size for e in exclusions)
            log(f"Size {size}: {done[size]}/{totals[size]} puzzles | "
                f"elapsed {time.monotonic() - start:.1f}s | timeouts excluded {excluded} | "
                f"rows reused {journal.reused}, run {journal.written}")
    return rows, exclusions


def measure_counters(blocks, configurations, arrays, runners, options):
    """Work counters only (work_tunable), e.g. to regenerate training counters.

    As in measure_block, a puzzle with a TIMEOUT in any configuration is
    excluded for all of its configurations. Returns (rows, exclusions): a
    row per included puzzle and configuration, and one counter_timeout
    record per excluded puzzle.
    """
    grouped = configurations_by_block(configurations)
    rows, exclusions = [], []
    journal = Journal()
    for block in blocks:
        configs = grouped[block["name"]]
        puzzles = block["puzzles"]
        counted = [(config, _run_rows(runners, "work", block, range(len(puzzles)),
                                      config, 0, arrays, options, journal))
                   for config in configs]
        for i, puzzle in enumerate(puzzles):
            failed = [config["name"] for config, events in counted
                      if events[i]["status"] not in FINISHED]
            if failed:
                exclusions.append({"identity": puzzle["identity"], "size": puzzle["size"],
                                   "reason": "counter_timeout", "configurations": failed})
                continue
            rows.extend({"identity": puzzle["identity"],
                         "square_key": puzzle["square_key"], "size": puzzle["size"],
                         "configuration": config["name"], "counters": events[i]["counters"]}
                        for config, events in counted)
    return rows, exclusions


# --- fitting (unchanged by the interface move) --------------------------------

def fit_nonnegative(samples, names, max_iterations=4000, ridge_alpha=0.0,
                    contrast_weight=0.0, weighting="relative"):
    """Nonnegative ridge regression on RMS-scaled counters.

    Minimize the weighted MSE + contrast_weight * weighted within-puzzle
    centered MSE + ridge_alpha * sum(scaled_weight**2). With weighting
    "relative" a row's squared error is weighted by 1/runtime**2 and a
    puzzle's centered errors by 1/mean_runtime**2 (relative errors),
    normalized to a mean squared row weight of 1; "absolute" weights every
    row equally. The intercept is nonnegative and unregularized. All
    scaling is learned on the fit rows only.
    """
    if weighting not in FIT_WEIGHTINGS:
        raise ValueError(f"weighting must be one of {FIT_WEIGHTINGS}")
    if not samples:
        raise ValueError("Cannot fit empty training rows")
    if not math.isfinite(ridge_alpha) or ridge_alpha < 0:
        raise ValueError("ridge_alpha must be a finite nonnegative number")
    if not math.isfinite(contrast_weight) or contrast_weight < 0:
        raise ValueError("contrast_weight must be a finite nonnegative number")
    names = list(names)
    # Optimize in milliseconds for a better-scaled absolute stop tolerance.
    # Public predictions, fitted coefficients, and artifacts remain seconds.
    target_scale = 1000.0
    targets = [target_scale * float(s["runtime_median_seconds"])
               for s in samples]
    count = len(samples)
    if weighting == "relative":
        floor = RELATIVE_WEIGHT_FLOOR_SECONDS * target_scale
        squared = [1.0 / max(t, floor) ** 2 for t in targets]
        norm = sum(squared) / count
        row_weights = [w / norm for w in squared]
    else:
        floor = norm = None
        row_weights = [1.0] * count
    scales = [
        math.sqrt(sum(float(s["counters"][n]) ** 2
                      for s in samples) / count) or 1.0
        for n in names
    ]
    x = [[float(s["counters"][n]) / scales[j]
          for j, n in enumerate(names)] + [1.0]
         for s in samples]
    dimension = len(names) + 1
    gram = [[0.0] * dimension for _ in range(dimension)]
    rhs = [0.0] * dimension
    for row, target, weight in zip(x, targets, row_weights):
        for j, value in enumerate(row):
            rhs[j] += weight * value * target
            for k in range(j + 1):
                gram[j][k] += weight * value * row[k]
    if contrast_weight:
        # Mean-center observations within each puzzle identity to make
        # small configuration-to-configuration differences matter.
        groups = {}
        for row, sample, target in zip(x, samples, targets):
            if not sample.get('complete', True):
                continue
            key = sample.get("identity",
                             (sample.get("dataset"), sample.get("line"),
                              id(sample)))
            groups.setdefault(key, []).append((row, target))
        for group in groups.values():
            length = len(group)
            center_x = [sum(entry[0][j] for entry in group) / length
                        for j in range(dimension)]
            center_y = sum(entry[1] for entry in group) / length
            weight = contrast_weight * (1.0 / (max(center_y, floor) ** 2 * norm)
                                        if weighting == "relative" else 1.0)
            for entry, target in group:
                centered = [entry[j] - center_x[j] for j in range(dimension)]
                for j, value in enumerate(centered):
                    rhs[j] += weight * value * (target - center_y)
                    for k in range(j + 1):
                        gram[j][k] += weight * value * centered[k]
    for j in range(dimension):
        for k in range(j):
            gram[k][j] = gram[j][k]
    # Sum-of-squares form of a mean-squared-error penalty. Do not penalize b.
    for j in range(len(names)):
        gram[j][j] += count * ridge_alpha
    coeff = [0.0] * dimension
    coeff[-1] = max(0.0, min(targets))
    for iteration in range(max_iterations):
        change = 0.0
        for j in range(dimension):
            if gram[j][j] <= 1e-30:
                continue
            gradient = rhs[j] - sum(gram[j][k] * coeff[k]
                                    for k in range(dimension))
            new = max(0.0, coeff[j] + gradient / gram[j][j])
            change = max(change, abs(new - coeff[j]))
            coeff[j] = new
        if change < 1e-12:
            break
    return {"intercept_seconds": coeff[-1] / target_scale,
            "seconds_per_count": {
                name: coeff[j] / (scales[j] * target_scale)
                for j, name in enumerate(names)},
            "ridge_alpha": ridge_alpha,
            "contrast_weight": contrast_weight,
            "weighting": weighting,
            "feature_scale": "root_mean_square_of_training_count",
            "optimizer_target_unit": "milliseconds",
            "objective": ("weighted MSE + contrast_weight * weighted centered_puzzle_MSE"
                          " + ridge_alpha * sum(scaled_coefficients^2)"),
            "row_weight": ("1/max(runtime, %g s)^2, mean 1" % RELATIVE_WEIGHT_FLOOR_SECONDS
                           if weighting == "relative" else "1"),
            "iterations": iteration + 1}


def fit_with_merging(train, correlation_threshold, dependency_tolerance,
                     ridge_alpha=0.0, contrast_weight=0.0, weighting="relative"):
    """Determine feature groups using training data only, then NNLS fit."""
    analysis = analyze_and_merge(
        train, COUNTER_NAMES, correlation_threshold, dependency_tolerance)
    groups = analysis["groups"]
    collapsed = [dict(collapse_row(row, groups), complete=row.get('complete', True),
                      identity=row.get("identity", (row.get("dataset"), row.get("line"))))
                 for row in train]
    result = fit_nonnegative(collapsed, [g["name"] for g in groups],
                             ridge_alpha=ridge_alpha,
                             contrast_weight=contrast_weight,
                             weighting=weighting)
    result["collinearity"] = analysis
    return result


def predict(row, model):
    groups = model.get("collinearity", {}).get("groups")
    if groups is None:
        counts = row["counters"]
    else:
        counts = collapse_row(row, groups)["counters"]
    return model["intercept_seconds"] + sum(
        counts[name] * weight
        for name, weight in model["seconds_per_count"].items())


def agreement(rows, pooled, sized):
    if not rows:
        return {"samples": 0}
    a = [predict(r, pooled) for r in rows]
    b = [predict(r, sized) for r in rows]
    return {
        "samples": len(rows),
        "mean_absolute_prediction_difference_seconds":
            statistics.mean(abs(x - y) for x, y in zip(a, b)),
        "mean_signed_difference_seconds":
            statistics.mean(x - y for x, y in zip(a, b)),
        "pooled_mae_seconds": diagnostics(rows, pooled)["mae_seconds"],
        "size_mae_seconds": diagnostics(rows, sized)["mae_seconds"],
    }


def diagnostics(rows, model, noise_z=2.0, min_delta_seconds=DEFAULT_MIN_DELTA_SECONDS):
    if not rows:
        return {"samples": 0}
    errors = [predict(r, model) - r["runtime_median_seconds"] for r in rows]
    mae = statistics.mean(abs(e) for e in errors)
    ys = [r["runtime_median_seconds"] for r in rows]
    mean = statistics.mean(ys)
    ss_tot = sum((y - mean) ** 2 for y in ys)
    r2 = 1.0 - sum(e * e for e in errors) / ss_tot if ss_tot else None
    complete = [r for r in rows if r.get('complete', True)]
    ranking = ranking_diagnostics(
        complete, lambda row: predict(row, model),
        noise_z=noise_z, min_delta_seconds=min_delta_seconds)
    return {"samples": len(rows), "mae_seconds": mae, "r2": r2,
            "partial_samples": len(rows) - len(complete),
            "complete_samples": len(complete),
            "complete_mae_seconds": (statistics.mean(abs(predict(r, model) - r["runtime_median_seconds"]) for r in complete) if complete else None),
            "error_basis": "matched complete and partial search prefixes", **ranking}



def _split_key(row):
    """Holdout unit: the database square, so all masks of a square stay on
    one side. Rows without one fall back to the puzzle identity."""
    if row.get("square_key") is not None:
        return row["square_key"]
    return row.get("identity", (row.get("dataset"), row.get("line")))


def split(rows, validation_fraction, seed):
    """Split squares (or puzzle IDs) separately in each size stratum."""
    rng = random.Random(seed)
    validation = set()
    for size in sorted({r["size"] for r in rows}):
        keys = sorted({_split_key(r) for r in rows if r["size"] == size}, key=str)
        rng.shuffle(keys)
        n = min(len(keys) - 1, max(1, round(len(keys) * validation_fraction)))
        if len(keys) > 1:
            validation.update((size, key) for key in keys[:n])
    def in_holdout(row):
        return (row["size"], _split_key(row)) in validation
    return ([r for r in rows if not in_holdout(r)],
            [r for r in rows if in_holdout(r)])


def choose_regularization(train, correlation_threshold,
                          dependency_tolerance, ridge_grid, contrast_grid,
                          seed=72, noise_z=2.0, min_delta_seconds=DEFAULT_MIN_DELTA_SECONDS,
                          weighting="relative"):
    """Select hyperparameters on an inner puzzle-level holdout ONLY.

    Feature collinearity groups are learned on inner-training observations.
    The outer calibration validation set is never used for selection.
    """
    inner_train, inner_val = split(train, 0.2, seed + 1009)
    if not inner_train or not inner_val:
        return {"ridge_alpha": 0.0, "contrast_weight": 0.0,
                "reason": "insufficient_inner_puzzles", "candidates": []}
    analysis = analyze_and_merge(inner_train, COUNTER_NAMES,
                                 correlation_threshold, dependency_tolerance)
    groups = analysis["groups"]
    reduced = [dict(collapse_row(row, groups), complete=row.get('complete', True),
                    identity=row.get("identity",
                                     (row.get("dataset"), row.get("line"))))
               for row in inner_train]
    names = [group["name"] for group in groups]
    candidates = []
    best = None
    best_score = None
    for ridge_alpha in ridge_grid:
        for contrast_weight in contrast_grid:
            model = fit_nonnegative(
                reduced, names, ridge_alpha=ridge_alpha,
                contrast_weight=contrast_weight, weighting=weighting)
            model["collinearity"] = analysis
            metrics = diagnostics(
                inner_val, model, noise_z, min_delta_seconds)
            clear_pairs = metrics.get("clear_ranking_pairs", 0)
            all_pairs = metrics.get("ranking_pairs", 0)
            enough_clear = clear_pairs >= max(20, all_pairs // 10)
            # Compare robust rankings if measurable; otherwise compare
            # centered errors rather than global R2 between puzzles.
            score = ((metrics["clear_ranking_accuracy"] or 0.0)
                     if enough_clear else
                     -(metrics["within_puzzle_mae_seconds"] or 0.0))
            tie = -metrics["within_puzzle_mae_seconds"] if (
                metrics["within_puzzle_mae_seconds"] is not None) else 0.0
            preference = (score, tie, -metrics["mae_seconds"],
                          -ridge_alpha, -contrast_weight)
            item = {
                "ridge_alpha": ridge_alpha,
                "contrast_weight": contrast_weight,
                "selection_metric": "clear_ranking_accuracy"
                    if enough_clear else "negative_within_puzzle_mae",
                "selection_score": score,
                "inner_validation": metrics,
            }
            candidates.append(item)
            if best_score is None or preference > best_score:
                best_score = preference
                best = item
    return {
        "ridge_alpha": best["ridge_alpha"],
        "contrast_weight": best["contrast_weight"],
        "reason": best["selection_metric"],
        "inner_training_samples": len(inner_train),
        "inner_validation_samples": len(inner_val),
        "candidates": candidates,
    }


def fit_four_models(train, validation, correlation_threshold,
                    dependency_tolerance, ridge_grid=(0.0, 1e-6, 1e-4, 1e-2),
                    contrast_grid=(0.0, 1.0, 4.0, 16.0),
                    seed=72, noise_z=2.0, min_delta_seconds=DEFAULT_MIN_DELTA_SECONDS,
                    weighting="relative"):
    """Fit each size independently and a pooled model; compare predictions."""
    fits = {}
    sizes = sorted({r["size"] for r in train} | {r["size"] for r in validation})
    for name, size in [("size" + str(n), n) for n in sizes] + [("all", None)]:
        training = [r for r in train if size is None or r["size"] == size]
        holdout = [r for r in validation if size is None or r["size"] == size]
        if not training:
            fits[name] = {"status": "unavailable", "reason": "no training observations"}
            continue
        chosen = choose_regularization(
            training, correlation_threshold, dependency_tolerance,
            ridge_grid, contrast_grid, seed, noise_z, min_delta_seconds,
            weighting)
        model = fit_with_merging(
            training, correlation_threshold, dependency_tolerance,
            ridge_alpha=chosen["ridge_alpha"],
            contrast_weight=chosen["contrast_weight"], weighting=weighting)
        baseline = (model if not chosen["ridge_alpha"]
                    and not chosen["contrast_weight"] else
                    fit_with_merging(training, correlation_threshold,
                                     dependency_tolerance, weighting=weighting))
        fits[name] = {"status": "fitted", "coefficients": model,
                      "hyperparameter_selection": chosen,
                      "unregularized_validation":
                          diagnostics(holdout, baseline, noise_z, min_delta_seconds),
                      "train": diagnostics(training, model, noise_z, min_delta_seconds),
                      "validation": diagnostics(holdout, model, noise_z, min_delta_seconds),
                      "training_puzzles": len(set(r["identity"] for r in training)),
                      "validation_puzzles": len(set(r["identity"] for r in holdout))}
    pooled = fits["all"]
    comparisons = {}
    if pooled["status"] == "fitted":
        for size in sizes:
            name = "size" + str(size)
            if fits[name]["status"] == "fitted":
                relevant = [r for r in validation if r["size"] == size]
                comparisons[name] = agreement(
                    relevant, pooled["coefficients"], fits[name]["coefficients"])
    return fits, comparisons




# --- command line -----------------------------------------------------------------

def _float_grid(text):
    values = tuple(float(x) for x in text.split(","))
    if not values or any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Empty, negative or nonfinite hyperparameter")
    return values


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    data = parser.add_argument_group("data")
    data.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR,
                      help="Folder with le7.sqlite, s8.sqlite and s9.sqlite "
                           "(default: puzzle_bank/tuning_data)")
    data.add_argument("--sizes", type=int, nargs="+", choices=DEFAULT_SIZES,
                      default=list(DEFAULT_SIZES), help="Puzzle sizes (default: 5 6 7 8 9)")
    data.add_argument("--puzzles-per-size", type=int, default=None,
                      help="Train-split puzzles sampled of every size (default: "
                           "the per-size counts below)")
    for size, count in DEFAULT_PUZZLE_COUNTS.items():
        data.add_argument(f"--puzzles-size{size}", dest=f"puzzles_size{size}",
                          type=int, default=None,
                          help=f"Train-split size-{size} puzzles (default "
                               f"--puzzles-per-size, else {count})")
    data.add_argument("--validation-fraction", type=float, default=0.25,
                      help="Seeded square-level holdout per size (default 0.25)")
    data.add_argument("--seed", type=int, default=None,
                      help="Random by default; pass an integer to reproduce puzzle "
                           "sampling, holdout and perturbations")
    run = parser.add_argument_group("measurement")
    run.add_argument("--max-solutions", type=int, choices=(0, 1, 2),
                     default=DEFAULT_MAX_SOLUTIONS,
                     help="Solutions to search for: 2 finds one and proves uniqueness "
                          "(default, the tuning objective), 1 stops at the first, "
                          "0 enumerates all")
    run.add_argument("--native-repeats", type=int, default=2,
                     help="Timed native solves per puzzle and configuration (default 2, minimum 2)")
    run.add_argument("--workers", type=int, default=1,
                     help="Worker processes per interface runner (default 1; 0 runs "
                          "in this process). Rows of one call share a configuration, so "
                          "more workers only help with --puzzles-per-pair > 1")
    run.add_argument("--pin-cpus", action="store_true",
                     help="Pin native timing worker i to the i-th available CPU")
    run.add_argument("--library-dir", type=Path, default=None,
                     help="Interface libraries (default: src/python/skyscraper_native/build)")
    for size, limit in DEFAULT_ROW_TIMEOUTS.items():
        run.add_argument(f"--row-timeout-size{size}",
                         dest=f"row_timeout_size{size}", type=float, default=None,
                         help=f"Wall-clock row timeout of every size-{size} solve "
                              f"(default {limit:g}s; with --micro-only, the model's "
                              "recorded budget); a TIMEOUT excludes the puzzle")
    run.add_argument("--no-section-timing", action="store_true",
                     help="Take every counter from work_tunable; skip the micro-timed "
                          "runs and the section plausibility check")
    run.add_argument("--resume", action="store_true",
                     help="Reuse validated rows from the existing raw JSONL journal")
    run.add_argument("--fresh", action="store_true",
                     help="Explicitly overwrite an existing raw journal and start over")
    perturb = parser.add_argument_group("parameter configurations")
    perturb.add_argument("--puzzles-per-pair", type=int, default=1,
                         help="Puzzles that share one antithetic configuration pair "
                              "(default 1: an independent pair per puzzle)")
    perturb.add_argument("--perturb", type=float, default=CALIBRATION_PERTURB,
                         help="SPSA-normalized perturbation c (default 0.03)")
    perturb.add_argument("--perturb-radius", type=float, default=CALIBRATION_RADIUS,
                         help="Ellipsoid axis multiplier relative to c (default 4)")
    perturb.add_argument("--no-perturb", action="store_true",
                         help="One baseline configuration (library defaults) per puzzle")
    fit = parser.add_argument_group("fit")
    fit.add_argument("--ridge-grid", default="0,1e-6,1e-4,1e-2",
                     help="Comma-separated nonnegative ridge penalties")
    fit.add_argument("--contrast-grid", default="0,1,4,16",
                     help="Comma-separated within-puzzle contrast weights")
    fit.add_argument("--fit-weighting", choices=FIT_WEIGHTINGS, default="relative",
                     help="Weight rows by 1/runtime (relative error, default) or "
                          "equally (absolute error, the fit before December 2026)")
    fit.add_argument("--ranking-noise-z", type=float, default=2.0)
    fit.add_argument("--ranking-min-delta-seconds", type=float,
                     default=DEFAULT_MIN_DELTA_SECONDS,
                     help="Pairs of configurations closer than this are not clear (default: %(default)s)")
    fit.add_argument("--correlation-threshold", type=float, default=0.995)
    fit.add_argument("--dependency-tolerance", type=float, default=1e-3)
    micro = parser.add_argument_group("timing allocation and verification")
    micro.add_argument("--no-micro-verify", action="store_true",
                       help="Skip the independent micro verification on the val split")
    micro.add_argument("--micro-puzzles-per-size", type=int, default=32,
                       help="Val-split puzzles per size in the independent micro check")
    micro.add_argument("--micro-repeats", type=int, default=400000,
                       help="Repeated real C operations per controlled micro point")
    micro.add_argument("--micro-max-repeats", type=int, default=4000000,
                       help="Adaptive controlled timing repetition ceiling")
    micro.add_argument("--micro-rounds", type=int, default=5,
                       help="Independent controlled timing rounds; must be >=3")
    micro.add_argument("--cc", default="gcc",
                       help="C compiler of the controlled microbenchmark harness (default gcc)")
    micro.add_argument("--micro-only", type=Path, metavar="REPORT_OR_MODEL",
                       help="Refresh timing allocation without regression or native runs")
    out = parser.add_argument_group("output")
    out.add_argument("--output", type=Path, default=ROOT / "scratch" / "work_calibration.json")
    out.add_argument("--model-output", type=Path,
                     help="Compact pooled model path (default: output.model.json)")
    out.add_argument("--collinearity-output", type=Path,
                     help="Pooled collinearity path (default: output.collinearity.json)")
    return parser


def check_arguments(parser, args):
    if args.resume and args.fresh:
        parser.error("--resume and --fresh cannot be combined")
    if args.resume and args.seed is None:
        parser.error("--resume requires the original --seed")
    try:
        args.row_timeouts = row_timeouts(args)
    except ValueError as exc:
        parser.error(str(exc))
    if args.micro_puzzles_per_size < 1:
        parser.error("micro-puzzles-per-size must be >= 1")
    if (not 1000 <= args.micro_repeats <= args.micro_max_repeats <= 4000000
            or args.micro_rounds < 3):
        parser.error("1000 <= micro-repeats <= micro-max-repeats <= 4000000 and micro-rounds >= 3 required")
    args.puzzle_counts = puzzle_counts(args)
    if (min(args.puzzle_counts.values()) < 1 or args.native_repeats < 2
            or args.puzzles_per_pair < 1):
        parser.error("puzzle counts and puzzles-per-pair must be >= 1, native-repeats >= 2")
    if args.workers < 0:
        parser.error("--workers cannot be negative")
    if (not math.isfinite(args.ranking_noise_z) or args.ranking_noise_z < 0
            or not math.isfinite(args.ranking_min_delta_seconds)
            or args.ranking_min_delta_seconds < 0):
        parser.error("Ranking noise and minimum delta must be nonnegative")
    try:
        args.ridge_values = _float_grid(args.ridge_grid)
        args.contrast_values = _float_grid(args.contrast_grid)
    except ValueError as exc:
        parser.error(f"Invalid regularization grid: {exc}")
    if not math.isfinite(args.perturb) or args.perturb <= 0:
        parser.error("--perturb must be finite and positive")
    if not math.isfinite(args.perturb_radius) or args.perturb_radius <= 0:
        parser.error("--perturb-radius must be finite and positive")
    if not 0 < args.validation_fraction < 1:
        parser.error("validation-fraction must be between zero and one")
    args.sizes = tuple(sorted(set(args.sizes)))


def write_json_report(path, payload):
    """Stream indented JSON to path. json.dumps with indent runs the pure-Python
    encoder and joins every chunk in memory, several times the size of a
    multi-gigabyte report; json.dump writes the chunks as they come."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(temporary, path)


def puzzle_counts(args):
    """Per-size sample counts: --puzzles-sizeN, else --puzzles-per-size,
    else DEFAULT_PUZZLE_COUNTS."""
    counts = {}
    for size, default in DEFAULT_PUZZLE_COUNTS.items():
        value = getattr(args, f"puzzles_size{size}", None)
        if value is None:
            value = getattr(args, "puzzles_per_size", None)
        counts[size] = int(default if value is None else value)
    return counts


def row_timeouts(args, model=None):
    """Per-size row timeouts: explicit --row-timeout-sizeN options, else
    the model's recorded calibration_row_timeouts_by_size, else
    DEFAULT_ROW_TIMEOUTS (models exported before the budgets were recorded)."""
    recorded = next((model[key] for key in ROW_TIMEOUT_KEYS if (model or {}).get(key)), {})
    limits = {}
    for size, default in DEFAULT_ROW_TIMEOUTS.items():
        value = getattr(args, f"row_timeout_size{size}", None)
        if value is None:
            value = recorded.get(str(size), default)
        value = float(value)
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"The size-{size} row timeout must be finite and positive")
        limits[size] = value
    return limits


def _print(message):
    print(message, flush=True)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.micro_only:
        from skyscraper_tools.calibration.work_calibration_refresh import refresh
        refresh(args)
        return None
    check_arguments(parser, args)
    require_feasible_sizes(args.sizes, not args.no_perturb)
    if args.seed is None:
        args.seed = random.SystemRandom().getrandbits(64)
    _print(f"Calibration seed: {args.seed}")
    sizes = args.sizes
    databases = open_databases(args.data_dir, sizes)
    try:
        identities = {group: database_identity(db) for group, db in databases.items()}
        puzzles, arrays = sample_puzzles(databases, sizes, args.puzzle_counts, args.seed)
    finally:
        close_databases(databases)
    counts = {size: sum(p["size"] == size for p in puzzles) for size in sizes}
    blocks = make_blocks(puzzles, args.puzzles_per_pair)
    configurations = variants(blocks, not args.no_perturb, args.seed,
                              args.perturb, args.perturb_radius)
    timed = section_timing_schedule(blocks, configurations,
                                    not args.no_section_timing, args.seed)
    plan = calibration_workload_plan(blocks, configurations, args.native_repeats, timed)
    _print("Calibration workload plan (distinct puzzles vs evaluations):\n"
           + "\n".join(f"  {key}: {value}" for key, value in plan.items()))
    heldout_keys = holdout_squares(puzzles, args.validation_fraction, args.seed)
    run_plan = calibration_run_plan(args, sizes, len(timed))
    _print(f"Row timeouts: { {s: args.row_timeouts[s] for s in sizes} }; "
           f"max_solutions={args.max_solutions}; workers={args.workers}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    raw_path = args.output.with_suffix(".raw.jsonl")
    if not args.resume and raw_path.exists() and not args.fresh:
        raise FileExistsError(
            f"Existing calibration journal: {raw_path}. Use --resume with its "
            "original --seed to preserve completed work, or --fresh to explicitly "
            "overwrite it.")
    if args.resume and not raw_path.is_file():
        raise FileNotFoundError(f"No raw journal to resume: {raw_path}")
    options = {"max_solutions": args.max_solutions, "row_timeouts": args.row_timeouts,
               "native_repeats": args.native_repeats}
    with CalibrationRunners(args.workers, pin_cpus=args.pin_cpus,
                            library_dir=args.library_dir, micro=bool(timed)) as runners:
        build_identity = runners.build_identity()
        pinned = runners.pinned_cpus
        manifest = journal_manifest(build_identity, identities, run_plan)
        completed = {}
        if args.resume:
            bind_journal(raw_path, manifest, True)
            if repair_journal_tail(raw_path):
                _print(f"Dropped an incomplete last line of {raw_path}")
            completed = load_journal(raw_path, blocks, configurations, timed,
                                     args.native_repeats, args.max_solutions)
            _print(f"Resuming with {len(completed)} journaled solver rows from {raw_path}")
        else:
            bind_journal(raw_path, manifest, False)
        journal = Journal(raw_path, completed).open("a" if args.resume else "w")
        try:
            rows, exclusions = measure(blocks, configurations, arrays, runners, options,
                                       journal, timed, log=_print)
        finally:
            journal.close()
    if journal.completed:
        raise ValueError(f"{len(journal.completed)} unused journaled solver rows; "
                         "preserve the raw journal and verify the options")
    native_info = build_identity["native_tunable"]
    provenance = {
        "git_commit": native_info.get("commit"),
        "compiler": native_info.get("compiler"),
        "build_info": build_identity,
        "machine": manifest["machine"],
        "host": host_details(),
        "schema": SCHEMA,
        # Recorded label, unchanged by the move to skyscraper_native.runner so
        # that reports stay comparable with earlier calibration runs.
        "measurement": "python_interface via interface_runner",
        "runtime_measure": RUNTIME_MEASURE,
        "configurations": configurations,
        "datasets": sorted((identity["file"], identity["sha256"])
                           for identity in identities.values()),
        "puzzle_databases": identities,
        "data_split": "train",
        "run_plan": run_plan,
        "native_repeats": args.native_repeats,
        "native_order": run_plan["native_order"],
        "native_warmup": run_plan["native_warmup"],
        "counter_source": ("work_tunable" if args.no_section_timing
                           else "paired_work_timing_tunable_and_work_tunable"),
        "section_timing": not args.no_section_timing,
        "section_timer": "sampled monotonic ticks (work_timing_tunable micro=True)",
        "micro_verification_enabled": not args.no_micro_verify,
        "row_timeouts_by_size": run_plan["row_timeouts_by_size"],
        "timeout_policy": TIMEOUT_POLICY,
        "workers": args.workers,
        "pin_cpus": args.pin_cpus,
        "pinned_cpus": pinned,
        "resumed_from_raw": args.resume,
        "micro_validation_puzzles_per_size": args.micro_puzzles_per_size,
        "controlled_micro_repeats": args.micro_repeats,
        "controlled_micro_max_repeats": args.micro_max_repeats,
        "controlled_micro_rounds": args.micro_rounds,
        "ridge_grid": args.ridge_values,
        "contrast_grid": args.contrast_values,
        "ranking_noise_z": args.ranking_noise_z,
        "ranking_min_delta_seconds": args.ranking_min_delta_seconds,
        "fit_weighting": args.fit_weighting,
        "max_solutions": args.max_solutions,
        "max_solutions_by_size": {str(size): args.max_solutions for size in sizes},
        "sizes": list(sizes),
        "puzzles_per_size": {str(size): count for size, count in counts.items()},
        "puzzles_per_pair": args.puzzles_per_pair,
        "workload_plan": plan,
        "seed": args.seed, "validation_fraction": args.validation_fraction,
        "holdout": "seeded square-level split per size, on the full sample before timeouts",
        "sampling_strategy": "uniform_train_split_puzzles_per_size",
        "perturbation_strategy": "one_antithetic_ellipsoid_pair_per_block_all_active_parameters",
        "perturbation_c": args.perturb,
        "perturbation_radius_multiplier": args.perturb_radius,
        "active_parameters_by_size": {
            str(size): sorted(get_active_param_names(size)) for size in sizes},
        "counter_schema": list(COUNTER_NAMES),
        "perturbations_enabled": not args.no_perturb,
    }
    return finish_calibration(args, rows, exclusions, heldout_keys, provenance, raw_path)


def finish_calibration(args, rows, exclusions, heldout_keys, provenance, raw_path):
    """Fit, allocate, export and verify; writes every report file."""
    sizes = args.sizes
    if not rows:
        raise ValueError("Every sampled puzzle timed out; nothing to fit")
    heldout = [row for row in rows if row["square_key"] in heldout_keys]
    train = [row for row in rows if row["square_key"] not in heldout_keys]
    if not train:
        raise ValueError("No training rows remain after timeout exclusion")
    fits, agreement_metrics = fit_four_models(
        train, heldout, args.correlation_threshold, args.dependency_tolerance,
        args.ridge_values, args.contrast_values, args.seed, args.ranking_noise_z,
        args.ranking_min_delta_seconds, args.fit_weighting)
    if fits["all"]["status"] != "fitted":
        raise ValueError("The pooled fit has no training observations")
    for row in rows:
        row["split"] = "validation" if row["square_key"] in heldout_keys else "train"
        row["predictions_seconds"] = {
            name: predict(row, fit["coefficients"])
            for name, fit in fits.items() if fit["status"] == "fitted"
            and (name == "all" or name == "size" + str(row["size"]))
        }
    pooled_metrics = {}
    for size in DEFAULT_SIZES:
        pooled_metrics["size" + str(size)] = diagnostics(
            [row for row in heldout if row["size"] == size],
            fits["all"]["coefficients"],
            args.ranking_noise_z, args.ranking_min_delta_seconds)
    plausibility = None
    if not args.no_section_timing:
        timed_train = [row for row in train if row["counter_source"] == "micro"]
        timed_heldout = [row for row in heldout if row["counter_source"] == "micro"]
        plausibility = {
            "train": summarize_plausibility(
                timed_train, fits["all"]["coefficients"], COUNTER_NAMES),
            "validation": summarize_plausibility(
                timed_heldout, fits["all"]["coefficients"], COUNTER_NAMES),
            "validation_by_size": {
                "size" + str(n): summarize_plausibility(
                    [row for row in timed_heldout if row["size"] == n],
                    fits["all"]["coefficients"], COUNTER_NAMES)
                for n in DEFAULT_SIZES
            },
        }
    # The pooled regression is complete; uncertain timing is not fatal.
    warning_list = []

    def warn(message):
        warning_list.append(message)
        print(f"WARNING: {message}", file=sys.stderr, flush=True)

    import subprocess
    from skyscraper_tools.calibration.work_micro_probe import controlled_microbench
    from skyscraper_tools.calibration.work_micro_constraints import allocate_merged_coefficients
    pooled_model = fits["all"]["coefficients"]
    required_names = {name for group in pooled_model["collinearity"]["groups"]
                      if len(group["members"]) > 1
                      and pooled_model["seconds_per_count"][group["name"]] > 0
                      for name in group["members"]}
    try:
        controlled = controlled_microbench(
            args.cc, args.micro_repeats, args.micro_rounds,
            max_repeats=args.micro_max_repeats, required_names=required_names)
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as exc:
        warn(f"Controlled microbenchmark unavailable: {exc}")
        controlled = {
            "status": "failed", "error": str(exc),
            "rounds": 0, "raw_measurements": [], "sections": {},
            "repeats_per_point": args.micro_repeats,
            "requested_rounds": args.micro_rounds,
        }
    timing_training = plausibility["train"] if plausibility else {"sections": {}}
    allocation = allocate_merged_coefficients(
        pooled_model, train, controlled, timing_training)
    for message in allocation["warnings"]:
        warn(message)
    if allocation["all_merged_groups_resolved"]:
        flat_weights = allocation["seconds_per_count"]
        allocated_model = {
            "intercept_seconds": pooled_model["intercept_seconds"],
            "seconds_per_count": {
                name: flat_weights.get(name, 0.0) for name in COUNTER_NAMES}}
        allocation["held_out_validation"] = diagnostics(
            heldout, allocated_model, args.ranking_noise_z,
            args.ranking_min_delta_seconds)
        allocation["held_out_validation_by_size"] = {
            str(n): diagnostics(
                [row for row in heldout if row["size"] == n], allocated_model,
                args.ranking_noise_z, args.ranking_min_delta_seconds)
            for n in DEFAULT_SIZES}
        for row in rows:
            row["predictions_seconds"]["pooled_allocated"] = (
                pooled_model["intercept_seconds"] + sum(
                    flat_weights.get(name, 0.0) * row["counters"][name]
                    for name in COUNTER_NAMES))
    else:
        allocation["held_out_validation"] = None
        allocation["held_out_validation_by_size"] = {}
        for row in rows:
            row["predictions_seconds"]["pooled_allocated"] = None
    allocation["regression_fits_changed"] = False
    configurations_per_puzzle = 1 if not provenance["perturbations_enabled"] else 2
    payload = {
        "version": 2, "provenance": provenance,
        "status": "partial" if warning_list else "complete",
        "warnings": warning_list,
        "section_timing_plausibility": plausibility,
        "controlled_microbenchmark": controlled,
        "pooled_unmerging": allocation,
        "primary_fit": "all",
        "pooled_validation_by_size": pooled_metrics,
        "fits": fits, "agreement": agreement_metrics,
        "sample_counts": {
            "train": len(train), "validation": len(heldout),
            "excluded_timeouts": summarize_exclusions(
                exclusions, sizes, configurations_per_puzzle),
            "train_by_size": {str(n): sum(r["size"] == n for r in train)
                              for n in DEFAULT_SIZES},
            "validation_by_size": {str(n): sum(r["size"] == n for r in heldout)
                                   for n in DEFAULT_SIZES},
        },
        "excluded_puzzles": exclusions,
        "raw_jsonl": str(raw_path),
        "samples": rows,
        "objective": "predicted_seconds",
    }
    write_json_report(args.output, payload)
    model_path = args.model_output or args.output.with_suffix(".model.json")
    collinearity_path = (args.collinearity_output
                         or args.output.with_suffix(".collinearity.json"))
    from datetime import datetime, timezone
    creation_time = datetime.now(timezone.utc).isoformat()
    export_compact_model(payload, model_path, args.output, creation_time)
    export_collinearity(payload, collinearity_path, args.output, creation_time)
    _print(f"Saved pooled model to {model_path}")
    _print(f"Saved pooled collinearity to {collinearity_path}")
    # Always validate independently, including when individual allocations
    # are unresolved, with the fitted pooled predictor as a diagnostic
    # projection; it is never exported as a replacement for missing weights.
    micro_path = args.output.with_suffix(".micro.json")
    from skyscraper_tools.calibration.work_micro_probe import run_verification
    from skyscraper_tools.calibration.work_model_export import pooled_validation_projection
    if args.no_micro_verify:
        micro_report = {
            "status": "skipped_by_request",
            "warnings": ["Independent micro verification disabled by --no-micro-verify"],
            "controlled_microbenchmark": controlled,
        }
    else:
        unresolved = [g["group"] for g in allocation["unresolved_groups"]]
        verification_options = {}
        if unresolved:
            verification_options = {
                "diagnostic_model": pooled_validation_projection(payload),
                "unresolved_groups": unresolved,
            }
            warn("Independent validation will use the fitted pooled regression "
                 "while unresolved per-counter cost ratios remain unverified")
        try:
            micro_report = run_verification(
                model_path, collinearity_path, micro_path, data_dir=args.data_dir,
                sizes=sizes, puzzles_per_size=args.micro_puzzles_per_size,
                seed=args.seed + 1009, max_solutions=args.max_solutions,
                row_timeouts=args.row_timeouts, workers=args.workers,
                library_dir=args.library_dir, cc=args.cc,
                controlled_result=controlled, **verification_options)
            _print(f"Micro split assessment: {micro_report['split_verification']}")
        except (ValueError, RuntimeError, OSError) as exc:
            warn(f"Independent validation failed, retaining other results: {exc}")
            micro_report = {
                "status": "failed", "warnings": [str(exc)],
                "validation_basis": ("pooled_merged_regression_projection"
                                     if unresolved else "allocated_per_counter_model"),
                "unresolved_groups": unresolved,
                "controlled_microbenchmark": controlled,
            }
    if args.no_micro_verify or micro_report.get("status") == "failed":
        micro_path.parent.mkdir(parents=True, exist_ok=True)
        micro_path.write_text(
            json.dumps(micro_report, indent=2, sort_keys=True,
                       allow_nan=False) + "\n", encoding="utf-8")
    payload["micro_verification_status"] = micro_report.get("status", "complete")
    payload["status"] = "partial" if warning_list else "complete"
    payload["warnings"] = warning_list
    write_json_report(args.output, payload)
    _print(f"Saved micro verification report to {micro_path}")
    _print(f"Saved {len(rows)} samples to {args.output}")
    _print(f"Saved each raw solver row to {raw_path}")
    print(json.dumps({
        "sample_counts": payload["sample_counts"],
        "validation": {name: fit.get("validation") for name, fit in fits.items()},
        "selected_penalties": {
            name: {"ridge_alpha": fit["coefficients"]["ridge_alpha"],
                   "contrast_weight": fit["coefficients"]["contrast_weight"]}
            for name, fit in fits.items() if fit["status"] == "fitted"},
        "agreement": agreement_metrics,
        "section_timing_plausibility": (
            plausibility["validation"] if plausibility else None),
    }, indent=2))
    return payload


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
        sys.exit(f"Calibration failed: {exc}")
