#!/usr/bin/env python3
"""Compare fixed work models against fresh native timings; never fit a model.

Puzzles and timings come from the same interface measurement layer as
calibrate_work.py. By default the benchmark puzzles are a seeded subset of
the reference model's own calibration holdout, reconstructed from the
model's metadata (seed, sample size, holdout fraction and database
identity); --source val or benchmark draws them from a database split
instead. Training overlap is decided per model by (database, square, mask).
"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import warnings

import skyscraper_tools.calibration.calibrate_work as cal
from skyscraper_tools.tuning.tuning_work_runtime import DEFAULT_MODEL, load_model

RECONSTRUCTION_KEYS = ("calibration_seed", "calibration_puzzles_per_size",
                       "calibration_validation_fraction", "puzzle_databases",
                       "calibration_sizes")


# Sizes of a model that records neither calibration_sizes nor training_sizes:
# the CLI-era calibrations sampled sizes 7 to 9.
LEGACY_SIZES = (7, 8, 9)


def model_sizes(model):
    """The puzzle sizes a model was calibrated on.

    calibration_sizes (interface calibrations), else training_sizes (models
    such as the committed one, fitted on sizes 7 to 9), else LEGACY_SIZES.
    Never calibrate_work.DEFAULT_SIZES: that is today's calibration default,
    which may include sizes an older model never saw.
    """
    for key in ("calibration_sizes", "training_sizes"):
        if model.get(key):
            return tuple(int(size) for size in model[key])
    return LEGACY_SIZES


def resolve_seed(model, override=None):
    """Use an explicit CLI override or the reference model's saved seed."""
    value = override if override is not None else model.get("calibration_seed")
    if value is None:
        raise ValueError("Calibration seed missing; supply --seed explicitly")
    return int(value)


def check_databases(model, databases):
    """The open databases must be the ones the model was calibrated on."""
    for group, recorded in model["puzzle_databases"].items():
        db = databases.get(group)
        if db is None:
            raise ValueError(f"Database {group} of the calibration is not open")
        current = cal.database_identity(db)
        if current["sha256"] != recorded.get("sha256"):
            raise ValueError(f"Database {db.path.name} differs from the calibration's "
                             f"(sha256 {current['sha256'][:12]} vs "
                             f"{str(recorded.get('sha256'))[:12]})")


def reconstruct_calibration(model, databases, seed=None, per_size=None, fraction=None):
    """Rebuild a calibration's puzzle sample, configurations and holdout.

    Returns a dict with puzzles, arrays, blocks, configurations, the holdout
    square keys and the train/holdout puzzle lists. Raises ValueError when
    the model lacks interface calibration metadata or the databases differ.
    """
    missing = [key for key in RECONSTRUCTION_KEYS if model.get(key) is None]
    if missing:
        raise ValueError("model lacks interface calibration metadata: " + ", ".join(missing))
    check_databases(model, databases)
    seed = int(model["calibration_seed"]) if seed is None else int(seed)
    if per_size is None:
        recorded = model["calibration_puzzles_per_size"]
        per_size = ({int(size): int(n) for size, n in recorded.items()}
                    if isinstance(recorded, dict) else int(recorded))
    fraction = (float(model["calibration_validation_fraction"])
                if fraction is None else float(fraction))
    if not 0 < fraction < 1:
        raise ValueError("invalid calibration validation fraction")
    sizes = tuple(int(size) for size in model["calibration_sizes"])
    puzzles, arrays = cal.sample_puzzles(databases, sizes, per_size, seed)
    blocks = cal.make_blocks(puzzles, int(model.get("calibration_puzzles_per_pair", 1)))
    configurations = cal.variants(
        blocks, model.get("calibration_perturbations_enabled", True), seed,
        model.get("calibration_perturbation_c", cal.CALIBRATION_PERTURB),
        model.get("calibration_perturbation_radius", cal.CALIBRATION_RADIUS))
    heldout = cal.holdout_squares(puzzles, fraction, seed)
    return {"seed": seed, "sizes": sizes, "puzzles": puzzles, "arrays": arrays,
            "blocks": blocks, "configurations": configurations, "heldout_keys": heldout,
            "train": [p for p in puzzles if p["square_key"] not in heldout],
            "holdout": [p for p in puzzles if p["square_key"] in heldout]}


def _ref(puzzle):
    return (puzzle["database"], puzzle["square"], puzzle["mask"])


def training_overlap(model, puzzles, databases):
    """Exact (database, square, mask) overlap with a model's training puzzles.

    A multi-seed model was trained on the union of its seeds' training
    samples. Models without interface metadata report "unknown".
    """
    seeds = (model.get("pooled_calibration_seeds") or model.get("averaged_calibration_seeds")
             or [model.get("calibration_seed")])
    trained = set()
    try:
        for seed in seeds:
            if seed is None:
                raise ValueError("missing metadata: calibration_seed")
            trained |= {_ref(p) for p in
                        reconstruct_calibration(model, databases, seed)["train"]}
    except (ValueError, TypeError, OSError, KeyError) as exc:
        return {"status": "unknown", "reason": str(exc),
                "training_puzzles": None, "nontraining_puzzles": None}, None
    selected = {_ref(p) for p in puzzles}
    overlap = selected & trained
    return {"status": "overlap" if overlap else "disjoint",
            "training_puzzles": len(overlap),
            "nontraining_puzzles": len(selected - overlap),
            "training_puzzle_ids": sorted(f"{d}:{s}:{m}" for d, s, m in overlap)}, \
        selected - overlap


def collect(blocks, configurations, arrays, runners, options):
    """Fit-style rows (counters and native timings) without a journal."""
    return cal.measure(blocks, configurations, arrays, runners, options, cal.Journal())


def benchmark_puzzles(args, reference, databases):
    """(puzzles, arrays) of the benchmark: per size, a seeded subset."""
    if args.source != "holdout":
        sizes = model_sizes(reference)
        return cal.sample_puzzles(databases, sizes, args.puzzles_per_size,
                                  args.seed, args.source)
    try:
        sample = reconstruct_calibration(reference, databases, args.seed,
                                         args.population_per_size, args.validation_fraction)
    except ValueError as exc:
        raise ValueError(f"Cannot rebuild the reference calibration holdout ({exc}); "
                         "use --source val or --source benchmark") from exc
    chosen = []
    for size in sample["sizes"]:
        ranked = sorted((p for p in sample["holdout"] if p["size"] == size),
                        key=lambda p: hashlib.sha256(
                            f"{args.seed}:{p['identity']}".encode()).hexdigest())
        chosen.extend(ranked[:args.puzzles_per_size])
    return chosen, sample["arrays"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", type=Path, action="append",
                        help="Model to score (repeat; default: the committed model)")
    parser.add_argument("--seed", type=int, help="Override the first model's calibration seed")
    parser.add_argument("--data-dir", type=Path, default=cal.DEFAULT_DATA_DIR)
    parser.add_argument("--source", choices=("holdout", "val", "benchmark"), default="holdout",
                        help="holdout: the first model's calibration holdout (default); "
                             "val/benchmark: that database split")
    parser.add_argument("--population-per-size", type=int,
                        help="Override the calibration's puzzles per size")
    parser.add_argument("--validation-fraction", type=float,
                        help="Override the calibration's holdout fraction")
    parser.add_argument("--puzzles-per-size", type=int, default=100)
    parser.add_argument("--puzzles-per-pair", type=int, default=1)
    parser.add_argument("--native-repeats", type=int, default=3)
    parser.add_argument("--max-solutions", type=int, choices=(0, 1, 2),
                        help="Default: the first model's max_solutions, else 2")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--pin-cpus", action="store_true")
    parser.add_argument("--library-dir", type=Path, default=None)
    for size, limit in cal.DEFAULT_ROW_TIMEOUTS.items():
        parser.add_argument(f"--row-timeout-size{size}", type=float, default=None,
                            help=f"Wall-clock row timeout for size {size} (default: the "
                                 f"first model's calibration budget, else {limit:g}s)")
    parser.add_argument("--output", type=Path, default=cal.ROOT / "scratch/work_validation.json")
    args = parser.parse_args(argv)
    if args.puzzles_per_size < 1 or args.native_repeats < 2 or args.puzzles_per_pair < 1:
        parser.error("Positive puzzle counts and at least two native repeats required")
    models = {str(p): load_model(p) for p in (args.model or [DEFAULT_MODEL])}
    reference = next(iter(models.values()))[0]
    if args.seed is None:
        try:
            args.seed = resolve_seed(reference)
        except ValueError as exc:
            parser.error(str(exc))
    if args.max_solutions is None:
        args.max_solutions = int(reference.get("max_solutions", cal.DEFAULT_MAX_SOLUTIONS))
    print(f"Validation seed: {args.seed}", flush=True)
    sizes = model_sizes(reference)
    databases = cal.open_databases(args.data_dir, sizes)
    try:
        identities = {group: cal.database_identity(db) for group, db in databases.items()}
        puzzles, arrays = benchmark_puzzles(args, reference, databases)
        overlaps = {name: training_overlap(model, puzzles, databases)
                    for name, (model, _) in models.items()}
    finally:
        cal.close_databases(databases)
    for name, (overlap, _) in overlaps.items():
        if overlap["status"] != "disjoint":
            detail = (overlap.get("reason") or
                      f"{overlap['training_puzzles']} training puzzles overlap")
            warnings.warn(f"{name}: benchmark training overlap {overlap['status']} ({detail}); "
                          "all-puzzle scores are not an independent holdout estimate",
                          RuntimeWarning)
    blocks = cal.make_blocks(puzzles, args.puzzles_per_pair)
    configurations = cal.variants(blocks, True, args.seed)
    try:
        limits = cal.row_timeouts(args, reference)
    except ValueError as exc:
        parser.error(str(exc))
    options = {"max_solutions": args.max_solutions, "native_repeats": args.native_repeats,
               "row_timeouts": limits}
    print(f"Row timeouts: {options['row_timeouts']}", flush=True)
    with cal.CalibrationRunners(args.workers, pin_cpus=args.pin_cpus,
                                library_dir=args.library_dir, micro=False) as runners:
        build = runners.build_identity()
        rows, exclusions = collect(blocks, configurations, arrays, runners, options)
    scores = {name: {"sha256": digest, "all": cal.diagnostics(rows, model),
                     "by_size": {str(n): cal.diagnostics([r for r in rows if r["size"] == n], model)
                                 for n in sizes}}
              for name, (model, digest) in models.items()}
    for name, (overlap, independent) in overlaps.items():
        scores[name]["training_overlap"] = overlap
        scores[name]["nontraining"] = (None if independent is None else cal.diagnostics(
            [r for r in rows if _ref(r) in independent], models[name][0]))
    common = None
    if all(ids is not None for _, ids in overlaps.values()):
        common = set.intersection(*(ids for _, ids in overlaps.values()))
    common_rows = [] if common is None else [r for r in rows if _ref(r) in common]
    report = {"seed": str(args.seed), "source": args.source,
              "population_per_size": args.population_per_size,
              "validation_fraction": args.validation_fraction,
              "max_solutions": args.max_solutions,
              "native_repeats": args.native_repeats,
              "row_timeouts_by_size": {str(size): options["row_timeouts"][size] for size in sizes},
              "basis": "fresh_native_timings_on_interface",
              "runtime_measure": cal.RUNTIME_MEASURE,
              "puzzle_databases": identities, "build_info": build,
              "benchmark_puzzles": [{k: p[k] for k in ("size", "database", "square", "mask")}
                                    for p in puzzles],
              "excluded_timeouts": cal.summarize_exclusions(exclusions, sizes, 2),
              "excluded_puzzles": exclusions,
              "common_nontraining_puzzles": None if common is None else len(common),
              "common_nontraining_scores": (None if common is None else
                  {name: cal.diagnostics(common_rows, model)
                   for name, (model, _) in models.items()}),
              "scores": scores, "samples": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(scores, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
        raise SystemExit(f"Benchmark failed: {exc}")
