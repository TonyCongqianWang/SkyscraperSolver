#!/usr/bin/env python3
"""Cross-score work models on every seed's held-out calibration rows.

Usage: cross_score.py OUT_DIR VERSION... [--deployed MODEL]

For each version directory OUT_DIR/v<N>/ it loads the per-seed model and the
detailed report's validation samples. Every model (each seed, the mean of the
seeds and the deployed model) is scored on every seed's validation rows:
R^2, MAE, plus/minus ranking accuracy within each puzzle and the median
actual/predicted ratio of each size (one column per size in the rows). It also prints the cross-seed spread of each
counter's seconds_per_count, weighted by the counter's share of predicted time.
"""
import json
import statistics
import sys
from pathlib import Path

PREFIX = "SkyscraperSolver__scratch__work_calibration"


def predict(model, counters):
    spc = model["seconds_per_count"]
    return model.get("intercept_seconds", 0.0) + sum(
        spc.get(name, 0.0) * value for name, value in counters.items())


SLIM_KEYS = ("size", "identity", "block", "configuration", "split", "complete",
             "native_times_seconds", "nodes",
             "runtime_median_seconds", "counters")


def load_heldout(d):
    """Complete held-out rows: the slim .heldout.jsonl.gz written on Kaggle
    (see SLIM_COMMAND), else the full report."""
    import gzip
    slim = d / f"{PREFIX}.heldout.jsonl.gz"
    if slim.exists():
        with gzip.open(slim, "rt") as handle:
            return [s for s in map(json.loads, handle) if s.get("complete", True)]
    report = json.loads((d / f"{PREFIX}.json").read_text())
    return [s for s in report["samples"] if s["split"] != "train" and s.get("complete", True)]


# Run on Kaggle after calibrate_work: the held-out rows for averaging and
# cross-scoring, the full report gzipped, the resume journal removed.
SLIM_COMMAND = (
    "python3 -c \"import json, gzip; r = json.load(open('scratch/work_calibration.json')); "
    "f = gzip.open('scratch/work_calibration.heldout.jsonl.gz', 'wt'); "
    f"keys = {SLIM_KEYS!r}; "
    "[f.write(json.dumps({k: s[k] for k in keys if k in s}) + chr(10)) "
    "for s in r['samples'] if s['split'] != 'train']; f.close()\" "
    "&& gzip -f scratch/work_calibration.json && rm -f scratch/work_calibration.raw.jsonl*")


def score(model, samples):
    actual = [s["runtime_median_seconds"] for s in samples]
    pred = [predict(model, s["counters"]) for s in samples]
    mean = statistics.fmean(actual)
    ss_tot = sum((a - mean) ** 2 for a in actual)
    ss_res = sum((a - p) ** 2 for a, p in zip(actual, pred))
    by_size = {}
    for s, a, p in zip(samples, actual, pred):
        by_size.setdefault(s["size"], []).append(a / p if p > 0 else float("inf"))
    pairs = {}
    for s, a, p in zip(samples, actual, pred):
        pairs.setdefault((s["identity"], s["block"]), []).append((s, a, p))
    agree = total = 0
    for rows in pairs.values():
        if len(rows) != 2:
            continue
        (s1, a1, p1), (s2, a2, p2) = rows
        # Skip near ties and, as work_ranking.py, identical searches.
        if abs(a1 - a2) < 0.1 * max(a1, a2) or s1["counters"] == s2["counters"]:
            continue
        total += 1
        # As in work_ranking.py, a tied prediction has no correct direction.
        agree += (a1 - a2) * (p1 - p2) > 0
    return {"r2": 1 - ss_res / ss_tot,
            "mae_ms": 1000 * statistics.fmean(abs(a - p) for a, p in zip(actual, pred)),
            "ratio": {k: statistics.median(v) for k, v in sorted(by_size.items())},
            "rank": agree / total if total else float("nan")}


def mean_model(models):
    names = set().union(*(m["seconds_per_count"] for m in models))
    return {"intercept_seconds": statistics.fmean(m["intercept_seconds"] for m in models),
            "seconds_per_count": {n: statistics.fmean(m["seconds_per_count"].get(n, 0.0)
                                                      for m in models) for n in names}}


def main(argv):
    deployed_path = None
    if "--deployed" in argv:
        i = argv.index("--deployed")
        deployed_path = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    out = Path(argv[0])
    versions = argv[1:]
    models, validation = {}, {}
    for v in versions:
        d = out / f"v{v}"
        models[v] = json.loads((d / f"{PREFIX}.model.json").read_text())
        validation[v] = load_heldout(d)
    candidates = {f"seed{models[v]['calibration_seed']}": models[v] for v in versions}
    candidates["mean"] = mean_model(list(models.values()))
    if deployed_path:
        candidates["deployed"] = json.loads(deployed_path.read_text())
    sizes = sorted({s["size"] for v in versions for s in validation[v]})
    # actual/predicted median ratio per puzzle size, one column per size present
    print(f"{'model':14} {'on':>6} {'r2':>8} {'mae_us':>8} {'rank':>6}  "
          + " ".join(f"{'s' + str(k):>5}" for k in sizes))
    for name, model in candidates.items():
        for v in versions:
            r = score(model, validation[v])
            ratios = " ".join(f"{r['ratio'][k]:5.3f}" if k in r["ratio"] else f"{'-':>5}"
                              for k in sizes)
            print(f"{name:14} {'v' + v:>6} {r['r2']:8.4f} {r['mae_ms'] * 1e3:8.3f} {r['rank']:6.4f}  "
                  f"{ratios}")
    # Coefficient spread weighted by share of predicted time on all validation rows.
    rows = [s for v in versions for s in validation[v]]
    mm = candidates["mean"]
    share = {n: sum(mm["seconds_per_count"][n] * s["counters"].get(n, 0) for s in rows)
             for n in mm["seconds_per_count"]}
    total = sum(share.values())
    print("\ncounter                        share   cv_across_seeds  vs_deployed")
    dep = candidates.get("deployed", {}).get("seconds_per_count", {})
    for n in sorted(share, key=lambda n: -abs(share[n])):
        vals = [m["seconds_per_count"].get(n, 0.0) for m in models.values()]
        mu = statistics.fmean(vals)
        cv = statistics.pstdev(vals) / abs(mu) if mu else float("nan")
        rel = mu / dep[n] if dep.get(n) else float("nan")
        if abs(share[n]) / total >= 0.002:
            print(f"{n:30} {share[n] / total:6.3f}  {cv:6.3f}           {rel:6.3f}")


if __name__ == "__main__":
    main(sys.argv[1:])
