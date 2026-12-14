#!/usr/bin/env python3
"""Average per-seed Kaggle work models into one deployable model.

Usage: average_models.py OUT_DIR OUTPUT VERSION...

Machine factor of a seed = median, over its held-out rows, of actual runtime
divided by the mean prediction of the OTHER seeds' models. Prints them; a
seed's coefficients are divided by its factor only with --scale.
"""
import datetime
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cross_score import PREFIX, load_heldout, predict  # noqa: E402

HELD_KEYS = ("r2", "mae_seconds", "ranking_accuracy", "clear_ranking_accuracy")


def main(argv):
    scale = "--scale" in argv
    argv = [a for a in argv if a != "--scale"]
    out, output, versions = Path(argv[0]), Path(argv[1]), argv[2:]
    models, factors = {}, {}
    for v in versions:
        models[v] = json.loads((out / f"v{v}" / f"{PREFIX}.model.json").read_text())
    for v in versions:
        rows = load_heldout(out / f"v{v}")
        others = [models[o] for o in versions if o != v]
        ratios = [s["runtime_median_seconds"] /
                  statistics.fmean(predict(m, s["counters"]) for m in others) for s in rows]
        by_size = {}
        for s, r in zip(rows, ratios):
            by_size.setdefault(s["size"], []).append(r)
        factors[v] = statistics.median(ratios)
        print(f"v{v} seed {models[v]['calibration_seed']}: machine factor {factors[v]:.4f}  "
              + " ".join(f"s{k}={statistics.median(x):.3f}" for k, x in sorted(by_size.items())))
    used = {v: (factors[v] if scale else 1.0) for v in versions}
    names = set().union(*(m["seconds_per_count"] for m in models.values()))
    base = dict(models[versions[0]])
    base["seconds_per_count"] = {
        n: statistics.fmean(models[v]["seconds_per_count"].get(n, 0.0) / used[v] for v in versions)
        for n in sorted(names)}
    base["intercept_seconds"] = statistics.fmean(
        models[v]["intercept_seconds"] / used[v] for v in versions)
    base["held_out_score"] = {k: statistics.fmean(models[v]["held_out_score"][k] for v in versions)
                              for k in HELD_KEYS}
    base["averaged_calibration_seeds"] = [models[v]["calibration_seed"] for v in versions]
    base["machine_scale_factors"] = {f"kaggle_v{v}": used[v] for v in versions}
    base["source_calibration_file"] = "+".join(f"kaggle_v{v}" for v in versions)
    base["coefficient_allocation_method"] = "mean_of_seed_models"
    base["created_at_utc"] = datetime.datetime.now(datetime.timezone.utc).replace(
        microsecond=0).isoformat()
    commit = models[versions[0]]["source_git_commit"][:7]
    base["allocation_note"] = (
        f"Mean of {len(versions)} Kaggle calibrations (seeds in averaged_calibration_seeds, "
        f"commit {commit}, perturb 0.06), all on Intel Xeon @ 2.20GHz machines. "
        + ("Coefficients were divided by machine_scale_factors before averaging. " if scale else
           "Machine factors (median actual/predicted of the other seeds' mean model on each "
           "seed's held-out rows) were "
           + ", ".join(f"{factors[v]:.3f}" for v in versions)
           + "; within the fit spread, so no seed was rescaled. ")
        + f"seconds_per_count and intercept_seconds are the means; merged_group_coefficients, "
        f"merged_group_allocations, held_out_score_by_size and calibration_seed are seed "
        f"{models[versions[0]]['calibration_seed']}'s fit metadata, do not match the mean and are "
        "not used for prediction. Do not refresh this model with work_calibration_refresh.py "
        "--micro-only: it would re-allocate that one seed's merged_group_coefficients on that "
        "seed's training split and overwrite the averaged seconds_per_count.")
    base["held_out_score_note"] = (
        f"mean over the {len(versions)} seeds' Kaggle held-out splits; each split may share "
        "puzzles with other seeds' training splits")
    output.write_text(json.dumps(base, indent=2, sort_keys=False) + "\n")
    print("wrote", output)


if __name__ == "__main__":
    main(sys.argv[1:])
