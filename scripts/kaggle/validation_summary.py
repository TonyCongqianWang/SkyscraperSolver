"""Summarize a benchmark_work_calibration report: how well the work model
predicts fresh native timings, per size.

    python scripts/kaggle/validation_summary.py scratch/work_validation.json \
        [--model calibration/work_calibration.model.json] [--json OUT]

Per size: rows, R², clear-ranking accuracy and coverage (from the report),
then the ratio predicted/measured over complete rows: its geometric mean
(bias), the median absolute log ratio, the 10th/90th percentiles, the slope
of log predicted on log measured (1 = scale-free), and the bias of the
slowest 5% of rows, selected by measured and by predicted time (tail
calibration; each selection is biased its own way, the truth lies between). The last column is
the held-out R² recorded in the model at calibration time.
"""
import argparse
import json
import math
from pathlib import Path

import skyscraper_tools.calibration.calibrate_work as cal
from skyscraper_tools.tuning.tuning_work_runtime import DEFAULT_MODEL, load_model


def quantile(values, q):
    values = sorted(values)
    pos = q * (len(values) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def ratio_stats(rows, model):
    pairs = [(cal.predict(r, model), r["runtime_median_seconds"]) for r in rows
             if r.get("complete", True) and r["runtime_median_seconds"] > 0]
    pairs = [(p, m) for p, m in pairs if p > 0]
    if len(pairs) < 3:
        return {"rows": len(pairs)}
    logs = [math.log(p / m) for p, m in pairs]
    lx = [math.log(m) for _, m in pairs]
    ly = [math.log(p) for p, _ in pairs]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    sxx = sum((x - mx) ** 2 for x in lx)
    slope = sum((x - mx) * (y - my) for x, y in zip(lx, ly)) / sxx if sxx else float("nan")
    def tail_bias(key):
        ranked = sorted(pairs, key=key)
        tail = ranked[int(0.95 * len(ranked)):]
        return math.exp(sum(math.log(p / m) for p, m in tail) / len(tail))
    return {"rows": len(pairs),
            "bias": math.exp(sum(logs) / len(logs)),
            "median_abs_log": quantile([abs(v) for v in logs], 0.5),
            "p10": math.exp(quantile(logs, 0.1)), "p90": math.exp(quantile(logs, 0.9)),
            "slope": slope,
            # Selecting on either side favours the rows whose error made that
            # side large, so the true tail bias lies between the two.
            "tail_bias_by_measured": tail_bias(lambda pm: pm[1]),
            "tail_bias_by_predicted": tail_bias(lambda pm: pm[0])}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("report", type=Path)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    model = load_model(args.model)[0]
    scores = report["scores"][next(iter(report["scores"]))]
    recorded = model.get("held_out_score_by_size", {})
    rows = report["samples"]
    sizes = sorted({r["size"] for r in rows})
    out = {"source": report.get("source"), "seed": report.get("seed"),
           "excluded_timeouts": report.get("excluded_timeouts"), "sizes": {}}
    print(f"source={report.get('source')} seed={report.get('seed')} "
          f"overlap={scores.get('training_overlap', {}).get('status')}")
    print("| size | rows | R² | clear acc | coverage | bias | med abs log | p10 | p90 "
          "| slope | top-5% bias (by measured / predicted) | R² at calibration |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for size in sizes:
        s = scores["by_size"][str(size)]
        r = ratio_stats([row for row in rows if row["size"] == size], model)
        cal_r2 = recorded.get(f"size{size}", {}).get("r2")
        out["sizes"][size] = {"scores": s, "ratios": r, "calibration_r2": cal_r2}
        if r.get("bias") is None:
            print(f"| {size} | {r['rows']} | (too few rows) |")
            continue
        print(f"| {size} | {r['rows']} | {s.get('r2', float('nan')):.4f} "
              f"| {s.get('clear_ranking_accuracy') or float('nan'):.4f} "
              f"| {s.get('clear_ranking_coverage') or float('nan'):.3f} "
              f"| {r['bias']:.3f} | {r['median_abs_log']:.3f} | {r['p10']:.3f} | {r['p90']:.3f} "
              f"| {r['slope']:.3f} | {r['tail_bias_by_measured']:.3f} / {r['tail_bias_by_predicted']:.3f} "
              f"| {cal_r2 if cal_r2 is None else format(cal_r2, '.4f')} |")
    overall = scores["all"]
    print(f"all: R² {overall.get('r2')}, clear acc {overall.get('clear_ranking_accuracy')}, "
          f"recorded held-out {model.get('held_out_score', {})}")
    if args.json:
        args.json.write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
