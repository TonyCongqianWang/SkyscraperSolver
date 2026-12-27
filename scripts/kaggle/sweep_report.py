#!/usr/bin/env python3
"""Summarize a wave's sweep notebook: val gains per seed and parameter moves.

Usage: sweep_report.py VERSION_DIR

Reads the comparison logs (*_val.log, any PAR-k timeout penalty) and the
sweep winners sidecars (*sweep_winners_*.json) that status.py --fetch
downloaded.
"""
import json
import re
import sys
from pathlib import Path

LABEL = re.compile(r"(\S+ val size \d)")
TIME = re.compile(r"\*\*PAR-[^\s*]+ SGM Time\*\* \|[^|]*\|[^|]*\| ([-+0-9.]+%) \| ([^|]+)\|")
NODES = re.compile(r"\*\*SGM Nodes \(paired solved\)\*\* \|[^|]*\|[^|]*\| ([-+0-9.]+%)")
TIMEOUTS = re.compile(r"\| Timeouts \| ([^|]+)\| ([^|]+)\|")


def find(pattern, block, what, log):
    """The match of pattern in one comparison block, or a clear error."""
    match = pattern.search(block)
    if match is None:
        raise ValueError(f"{log}: no {what} row in the comparison block "
                         f"{block.splitlines()[0][:80]!r}")
    return match


def comparison_lines(log):
    """One line per comparison ("Evaluating ...") block of a val log."""
    parts = []
    for block in log.read_text().split("Evaluating ")[1:]:
        label = find(LABEL, block, "'<name> val size <n>' label", log)
        time = find(TIME, block, "PAR-k SGM Time", log)
        nodes = find(NODES, block, "SGM Nodes (paired solved)", log)
        tout = find(TIMEOUTS, block, "Timeouts", log)
        parts.append(f"{label[1].replace(' val size ', ':s')} time {time[1]} [{time[2].strip()}] "
                     f"nodes {nodes[1]} timeouts {tout[1].strip()}/{tout[2].strip()}")
    return parts


def sweep_winners(directory):
    """The winners sidecars of a version directory, without the comparison
    summaries that a sweep without --log writes beside them, and without
    sweeps that stopped before they had a result."""
    found = []
    for path in sorted(Path(directory).glob("*sweep_winners_*.json")):
        if path.name.endswith("_summary.json"):
            continue
        if "final_parameters" in json.loads(path.read_text()):
            found.append(path)
        else:
            print(f"{path}: the sweep has no result, skipped", file=sys.stderr)
    return found


def final_score(run):
    """The training score of the final values: the mean over the size groups."""
    scores = [group["score"] for group in run.get("results", {}).values()]
    return sum(scores) / len(scores) if scores else float("nan")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    d = Path(argv[0])
    try:
        for log in sorted(d.glob("*_val.log")):
            parts = comparison_lines(log)
            print(log.name.split("__")[-1].replace("_val.log", ""))
            for p in parts:
                print("   ", p)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    by_mode = {}
    for w in sweep_winners(d):
        data = json.loads(w.read_text())
        by_mode.setdefault(data["mode"], []).append(data)
    for mode, runs in by_mode.items():
        init = runs[0]["initial_parameters"]
        print(f"\n{mode}: {len(runs)} runs; score " +
              ", ".join(f"{final_score(r):.4g}" for r in runs))
        print(f"{'param':40} {'default':>10} "
              + " ".join(f"{'run' + str(i):>10}" for i in range(len(runs))))
        for k in sorted(init):
            vals = [r["final_parameters"].get(k, init[k]) for r in runs]
            if any(abs(v - init[k]) > 1e-12 for v in vals):
                print(f"{k:40} {init[k]:10.4g} " + " ".join(f"{v:10.4g}" for v in vals))
    return 0


if __name__ == "__main__":
    sys.exit(main())
