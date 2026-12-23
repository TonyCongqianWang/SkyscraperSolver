#!/usr/bin/env python3
"""Average per-seed Kaggle work models into one deployable model.

Usage: average_models.py OUT_DIR OUTPUT VERSION... [--scale]

Machine factor of a seed = median, over its held-out rows, of actual runtime
divided by the mean prediction of the OTHER seeds' models. Prints them; a
seed's coefficients are divided by its factor only with --scale. A single
version has no other seeds, so it gets no factor (and --scale is an error).
"""
import argparse
import datetime
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cross_score import PREFIX, load_heldout, predict  # noqa: E402

HELD_KEYS = ("r2", "mae_seconds", "ranking_accuracy", "clear_ranking_accuracy")


def machine_factors(models, heldout):
    """{version: (factor, {size: median ratio})}; empty for a single model."""
    factors = {}
    if len(models) < 2:
        return factors
    for v, rows in heldout.items():
        others = [m for o, m in models.items() if o != v]
        ratios = [s["runtime_median_seconds"] /
                  statistics.fmean(predict(m, s["counters"]) for m in others) for s in rows]
        if not ratios:
            raise ValueError(f"v{v}: no complete held-out rows to compute a machine factor")
        by_size = {}
        for s, r in zip(rows, ratios):
            by_size.setdefault(s["size"], []).append(r)
        factors[v] = (statistics.median(ratios),
                      {k: statistics.median(x) for k, x in sorted(by_size.items())})
    return factors


def describe_values(models, key):
    """The distinct values of a metadata key over the models, as text, or None."""
    values = sorted({json.dumps(m[key], sort_keys=True) for m in models.values() if key in m})
    return ", ".join(values) if values else None


def average(models, factors, scale):
    """The averaged model (a dict) of {version: model}."""
    versions = list(models)
    used = {v: (factors[v][0] if scale else 1.0) for v in versions}
    first = models[versions[0]]
    names = set().union(*(m["seconds_per_count"] for m in models.values()))
    base = dict(first)
    base["seconds_per_count"] = {
        n: statistics.fmean(models[v]["seconds_per_count"].get(n, 0.0) / used[v] for v in versions)
        for n in sorted(names)}
    base["intercept_seconds"] = statistics.fmean(
        models[v]["intercept_seconds"] / used[v] for v in versions)
    base["held_out_score"] = {}
    for key in HELD_KEYS:
        values = [m["held_out_score"].get(key) for m in models.values()]
        base["held_out_score"][key] = None if None in values else statistics.fmean(values)
    base["averaged_calibration_seeds"] = [models[v]["calibration_seed"] for v in versions]
    base["machine_scale_factors"] = {f"kaggle_v{v}": used[v] for v in versions}
    base["source_calibration_file"] = "+".join(f"kaggle_v{v}" for v in versions)
    base["coefficient_allocation_method"] = "mean_of_seed_models"
    base["created_at_utc"] = datetime.datetime.now(datetime.timezone.utc).replace(
        microsecond=0).isoformat()
    details = ["seeds in averaged_calibration_seeds"]
    commits = sorted({str(m.get("source_git_commit"))[:7] for m in models.values()
                      if m.get("source_git_commit")})
    if commits:
        details.append(f"commit {', '.join(commits)}")
    perturb = describe_values(models, "calibration_perturbation_c")
    if perturb:
        details.append(f"perturb {perturb}")
    if not factors:
        factor_text = "A single calibration has no machine factor; nothing was rescaled. "
    elif scale:
        factor_text = ("Coefficients were divided by machine_scale_factors (median "
                       "actual/predicted of the other seeds' mean model on each seed's "
                       "held-out rows) before averaging. ")
    else:
        factor_text = ("Machine factors (median actual/predicted of the other seeds' mean model "
                       "on each seed's held-out rows) were "
                       + ", ".join(f"{factors[v][0]:.3f}" for v in versions)
                       + "; they were not applied (no --scale), so machine_scale_factors are 1. ")
    base["allocation_note"] = (
        f"Mean of {len(versions)} Kaggle calibration(s) ({'; '.join(details)}). "
        + factor_text
        + "seconds_per_count and intercept_seconds are the means; merged_group_coefficients, "
        "merged_group_allocations, held_out_score_by_size and calibration_seed are seed "
        f"{first['calibration_seed']}'s fit metadata, do not match the mean and are "
        "not used for prediction. Do not refresh this model with work_calibration_refresh.py "
        "--micro-only: it would re-allocate that one seed's merged_group_coefficients on that "
        "seed's training split and overwrite the averaged seconds_per_count.")
    base["held_out_score_note"] = (
        f"mean over the {len(versions)} seeds' Kaggle held-out splits; each split may share "
        "puzzles with other seeds' training splits. A metric is null if any seed lacks it.")
    return base


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out_dir", type=Path, help="Directory of the fetched v<VERSION>/ folders")
    parser.add_argument("output", type=Path, help="Averaged model to write")
    parser.add_argument("versions", nargs="+", help="Kaggle versions to average")
    parser.add_argument("--scale", action="store_true",
                        help="Divide each seed's coefficients by its machine factor")
    args = parser.parse_args(argv)
    if len(set(args.versions)) != len(args.versions):
        parser.error("a version is listed twice")
    if args.scale and len(args.versions) < 2:
        parser.error("--scale needs at least two versions (a machine factor compares "
                     "a seed with the others)")
    models = {v: json.loads((args.out_dir / f"v{v}" / f"{PREFIX}.model.json").read_text())
              for v in args.versions}
    heldout = ({v: load_heldout(args.out_dir / f"v{v}") for v in args.versions}
               if len(args.versions) > 1 else {})
    factors = machine_factors(models, heldout)
    for v in args.versions:
        if v in factors:
            factor, by_size = factors[v]
            print(f"v{v} seed {models[v]['calibration_seed']}: machine factor {factor:.4f}  "
                  + " ".join(f"s{k}={x:.3f}" for k, x in by_size.items()))
    args.output.write_text(json.dumps(average(models, factors, args.scale), indent=2) + "\n")
    print("wrote", args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
