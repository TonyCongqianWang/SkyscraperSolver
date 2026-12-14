"""Write a Kaggle push directory for the notebook KAGGLE_KERNEL (default
tony14587/spsa-tuning) that checks out COMMIT and runs COMMANDS in order
within an 11.5 h budget, prefixing every output line with the elapsed time.
--intel stops the run unless the machine has an Intel CPU (calibrations).

    python scripts/kaggle/make_notebook.py [--intel] OUT_DIR COMMIT LABEL CMD [CMD ...]
"""
import json
import os
import sys
from pathlib import Path

SETUP = r'''import os, subprocess, sys, time
T0 = time.time()

def sh(cmd):
    proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        sys.stdout.write(f"[{time.time() - T0:9.1f}s] {line}")
        sys.stdout.flush()
    proc.wait()
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, cmd)

sh("git clone https://github.com/TonyCongqianWang/SkyscraperSolver.git")
os.chdir("SkyscraperSolver")
'''

INTEL_GATE = '''import subprocess
cpu = subprocess.run("lscpu", shell=True, capture_output=True, text=True).stdout
model = next((l.split(":", 1)[1].strip() for l in cpu.splitlines() if l.startswith("Model name")), "?")
print("CPU:", model, flush=True)
if "Intel" not in model:
    raise RuntimeError(f"NON-INTEL MACHINE ({model}): this run needs an Intel CPU; stopping")
'''

CHECKOUT = '''sh("git checkout {commit}")  # {label}
sh("git log --oneline -1")
sh("lscpu | grep 'Model name'; nproc; python3 --version")
os.environ["PYTHONPATH"] = os.path.abspath("src/python")
sh("mkdir -p scratch")
'''

RUN = '''# {label}
BUDGET = 11.5 * 3600
COMMANDS = {commands}
for cmd in COMMANDS:
    left = BUDGET - (time.time() - T0)
    if left < 600:
        print('SKIPPED (budget):', cmd, flush=True)
        continue
    print('=== RUN', f'{{time.time() - T0:.1f}}s', cmd, flush=True)
    try:
        sh(f'timeout {{int(left)}} {{cmd}}')
        print('=== OK', f'{{time.time() - T0:.1f}}s', cmd, flush=True)
    except subprocess.CalledProcessError as error:
        print('FAILED', error.returncode, cmd, flush=True)
print('=== DONE', f'{{time.time() - T0:.1f}}s', flush=True)
'''

METADATA = {
    "id": os.environ.get("KAGGLE_KERNEL", "tony14587/spsa-tuning"), "title": "SPSA TUNING", "code_file": "spsa-tuning.ipynb",
    "language": "python", "kernel_type": "notebook", "is_private": True,
    "enable_gpu": False, "enable_tpu": False, "enable_internet": True,
    "keywords": [], "dataset_sources": [], "kernel_sources": [],
    "competition_sources": [], "model_sources": [],
}


def cell(source):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": source.splitlines(keepends=True)}


def main():
    argv = sys.argv[1:]
    intel = argv[0] == "--intel"
    out, commit, label, *commands = argv[1:] if intel else argv
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    gate = [cell(INTEL_GATE)] if intel else []
    notebook = {"cells": gate + [cell(SETUP), cell(CHECKOUT.format(commit=commit, label=label)),
                          cell(RUN.format(label=label, commands=json.dumps(commands, indent=1)))],
                "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python",
                                            "name": "python3"},
                             "language_info": {"name": "python"}},
                "nbformat": 4, "nbformat_minor": 4}
    (out / "spsa-tuning.ipynb").write_text(json.dumps(notebook, indent=1))
    (out / "kernel-metadata.json").write_text(json.dumps(METADATA, indent=2))


if __name__ == "__main__":
    main()
