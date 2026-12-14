#!/usr/bin/env python3
"""Summarize a wave's sweep notebook: val gains per seed and parameter moves.

Usage: sweep_report.py VERSION_DIR
"""
import json
import re
import sys
from pathlib import Path

d = Path(sys.argv[1])
for log in sorted(d.glob("*_val.log")):
    text = log.read_text()
    parts = []
    for block in text.split("Evaluating ")[1:]:
        label = re.match(r"(\S+ val size \d)", block)
        time = re.search(r"\*\*PAR-4 SGM Time\*\* \|[^|]*\|[^|]*\| ([-+0-9.]+%) \| ([^|]+)\|", block)
        nodes = re.search(r"\*\*SGM Nodes \(paired solved\)\*\* \|[^|]*\|[^|]*\| ([-+0-9.]+%)", block)
        tout = re.search(r"\| Timeouts \| ([^|]+)\| ([^|]+)\|", block)
        parts.append(f"{label[1].replace(' val size ', ':s')} time {time[1]} [{time[2].strip()}] "
                     f"nodes {nodes[1]} timeouts {tout[1].strip()}/{tout[2].strip()}")
    print(log.name.split("__")[-1].replace("_val.log", ""))
    for p in parts:
        print("   ", p)

winners = sorted(d.glob("*sweep_winners_*.json"))
by_mode = {}
for w in winners:
    data = json.loads(w.read_text())
    by_mode.setdefault(data["mode"], []).append(data)
for mode, runs in by_mode.items():
    init = runs[0]["initial_parameters"]
    print(f"\n{mode}: {len(runs)} runs; score " +
          ", ".join(f"{r['history'][-1].get('score', float('nan')):.4g}"
                    if isinstance(r.get("history"), list) and r["history"] and
                    isinstance(r["history"][-1], dict) else "?" for r in runs))
    print(f"{'param':40} {'default':>10} " + " ".join(f"{'run' + str(i):>10}" for i in range(len(runs))))
    for k in sorted(init):
        vals = [r["final_parameters"].get(k, init[k]) for r in runs]
        if any(abs(v - init[k]) > 1e-12 for v in vals):
            print(f"{k:40} {init[k]:10.4g} " + " ".join(f"{v:10.4g}" for v in vals))
