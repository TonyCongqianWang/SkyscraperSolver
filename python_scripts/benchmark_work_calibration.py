#!/usr/bin/env python3
"""Compare fixed work models against fresh native timings; never fit a model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics
import tempfile
import warnings

import calibrate_work as cal
from tuning_work_runtime import DEFAULT_MODEL, load_model


def collect(puzzles, configurations, cc, timeout, cpu_limits, modes,
            native_repeats=2, counters_only=False):
    from spsa_tune import get_default_theta, get_physical_params, project_constraints
    defaults = get_physical_params(project_constraints(get_default_theta()))
    by_id = {}
    for config in configurations:
        by_id.setdefault(config["puzzle_identity"], []).append(config)
    rows = []
    with tempfile.TemporaryDirectory(prefix="sky_work_validate_") as folder:
        fixed = {"name": "validation", "parameters": {}}
        instr, _ = cal.build(Path(folder), fixed, True, cc, [])
        native = None if counters_only else cal.build(Path(folder), fixed, False, cc, [])[0]
        for puzzle in puzzles:
            for config in by_id[puzzle["identity"]]:
                env = dict(os.environ, **{k: str(v) for k, v in defaults.items()})
                env.update({k: str(v) for k, v in config["parameters"].items()})
                mode = modes[str(puzzle["size"])]
                def run(kind, repeat, binary, include_micro=False,
                        cpu_limit=None, checkpoint=None):
                    return cal.execute(binary, puzzle, mode, timeout,
                        env=cal.checkpoint_environment(env, cpu_limit, checkpoint),
                        return_status=True)
                if counters_only:
                    first = run("instrumented", 0, instr, cpu_limit=cpu_limits[puzzle["size"]])
                    rows.append({"counters": first[3]})
                    continue
                first, times, _, _, status = cal.measure_checkpoint_observation(
                    run, instr, native, None, 1, native_repeats, cpu_limits[puzzle["size"]])
                rows.append({"size": puzzle["size"], "identity": puzzle["identity"],
                    "configuration": config["name"], "max_solutions": mode,
                    "counters": first[3], "native_times_seconds": times,
                    "runtime_median_seconds": statistics.median(times), **status})
    return rows


def original_split(seed, count, fraction, datasets=cal.DEFAULT_DATASETS):
    puzzles = cal.read_puzzles(datasets, count, seed)
    if any(sum(p["size"] == n for p in puzzles) != count for n in (7, 8, 9)):
        raise ValueError("Cannot reproduce requested puzzle population")
    return cal.split(puzzles, fraction, seed)


def resolve_seed(model, override=None):
    """Use an explicit CLI override or the reference model's saved seed."""
    value = override if override is not None else model.get("calibration_seed")
    if value is None:
        raise ValueError("Calibration seed missing; supply --seed explicitly")
    return int(value)


def training_overlap(model, puzzles):
    """Report exact puzzle overlap when the original training split is reconstructable."""
    required = ("calibration_seed", "calibration_puzzles_per_size",
                "calibration_validation_fraction", "dataset_sha256")
    missing = [key for key in required if model.get(key) is None]
    if missing:
        return {"status": "unknown", "reason": "missing metadata: " + ", ".join(missing),
                "training_puzzles": None, "nontraining_puzzles": None}, None
    # An averaged model was trained on the union of its seeds' training splits;
    # its calibration_seed names only one of them.
    seeds = model.get("averaged_calibration_seeds") or [model["calibration_seed"]]
    trained = set()
    try:
        count = int(model["calibration_puzzles_per_size"])
        fraction = float(model["calibration_validation_fraction"])
        if not 0 < fraction < 1:
            raise ValueError("invalid calibration validation fraction")
        for seed in seeds:
            train, holdout = original_split(int(seed), count, fraction,
                                            tuple(model["dataset_sha256"]))
            if any(model["dataset_sha256"].get(p["dataset"]) != p["dataset_sha256"]
                   for p in train + holdout):
                raise ValueError("dataset checksum mismatch")
            trained |= {(p["size"], p["identity"]) for p in train}
    except (ValueError, TypeError, OSError, KeyError) as exc:
        return {"status": "unknown", "reason": str(exc),
                "training_puzzles": None, "nontraining_puzzles": None}, None
    selected = {(p["size"], p["identity"]) for p in puzzles}
    overlap = selected & trained
    return {"status": "overlap" if overlap else "disjoint",
            "training_puzzles": len(overlap),
            "nontraining_puzzles": len(selected - overlap),
            "training_puzzle_ids": sorted(identity for _, identity in overlap)}, selected - overlap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, action="append")
    parser.add_argument("--seed", type=int, help="Override the first model\'s calibration seed")
    parser.add_argument("--population-per-size", type=int)
    parser.add_argument("--puzzles-per-size", type=int, default=100)
    parser.add_argument("--validation-fraction", type=float)
    parser.add_argument("--native-repeats", type=int, default=3)
    parser.add_argument("--cc", default=os.environ.get("CC", "gcc"))
    parser.add_argument("--output", type=Path, default=cal.ROOT / "scratch/work_validation.json")
    args = parser.parse_args()
    if args.puzzles_per_size < 1 or args.native_repeats < 2:
        parser.error("Positive puzzle count and at least two native repeats required")
    models = {str(p): load_model(p) for p in (args.model or [DEFAULT_MODEL])}
    reference = next(iter(models.values()))[0]
    try:
        args.seed = resolve_seed(reference, args.seed)
    except ValueError as exc:
        parser.error(str(exc))
    args.population_per_size = (args.population_per_size if args.population_per_size is not None
                                else reference.get("calibration_puzzles_per_size", 6000))
    args.validation_fraction = (args.validation_fraction if args.validation_fraction is not None
                                else reference.get("calibration_validation_fraction", .25))
    train, holdout = original_split(args.seed, args.population_per_size, args.validation_fraction,
                                    tuple(reference.get("dataset_sha256") or cal.DEFAULT_DATASETS))
    for puzzle in train + holdout:
        if reference.get("dataset_sha256") and reference["dataset_sha256"].get(puzzle["dataset"]) != puzzle["dataset_sha256"]:
            raise ValueError("Dataset checksum differs from reference model")
    print(f"Validation seed: {args.seed}", flush=True)
    puzzles = [p for n in (7, 8, 9) for p in
               sorted((p for p in holdout if p["size"] == n), key=lambda p:
                      hashlib.sha256(f"{args.seed}:{p['identity']}".encode()).hexdigest())
               [:args.puzzles_per_size]]
    overlaps = {name: training_overlap(model, puzzles)
                for name, (model, _) in models.items()}
    for name, (overlap, _) in overlaps.items():
        if overlap["status"] != "disjoint":
            detail = (overlap.get("reason") or
                      f"{overlap['training_puzzles']} training puzzles overlap")
            warnings.warn(f"{name}: benchmark training overlap {overlap['status']} ({detail}); "
                          "all-puzzle scores are not an independent holdout estimate",
                          RuntimeWarning)
    configs = cal.variants(puzzles, True, args.seed)
    rows = collect(puzzles, configs, args.cc, cal.DEFAULT_HARD_TIMEOUT,
                   cal.DEFAULT_CPU_LIMITS, {"7": 0, "8": 1, "9": 1}, args.native_repeats)
    scores = {name: {"sha256": digest, "all": cal.diagnostics(rows, model),
              "by_size": {str(n): cal.diagnostics([r for r in rows if r["size"] == n], model)
                          for n in (7, 8, 9)}}
              for name, (model, digest) in models.items()}
    for name, (overlap, independent) in overlaps.items():
        scores[name]["training_overlap"] = overlap
        scores[name]["nontraining"] = (None if independent is None else cal.diagnostics(
            [r for r in rows if (r["size"], r["identity"]) in independent], models[name][0]))
    common = None
    if all(ids is not None for _, ids in overlaps.values()):
        common = set.intersection(*(ids for _, ids in overlaps.values()))
    common_rows = [] if common is None else [
        r for r in rows if (r["size"], r["identity"]) in common]
    report = {"seed": str(args.seed), "population_per_size": args.population_per_size,
              "validation_fraction": args.validation_fraction,
              "basis": "fresh_native_timings_on_reference_split",
              "benchmark_puzzles": [{k: p[k] for k in ("size", "identity", "dataset", "dataset_sha256")}
                                    for p in puzzles],
              "common_nontraining_puzzles": None if common is None else len(common),
              "common_nontraining_scores": (None if common is None else
                  {name: cal.diagnostics(common_rows, model)
                   for name, (model, _) in models.items()}),
              "scores": scores, "samples": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(scores, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
