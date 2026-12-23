"""Write a Kaggle push directory for a notebook (--kernel OWNER/SLUG, or the
KAGGLE_KERNEL environment variable) that clones the repository, checks out
COMMIT and runs COMMANDS in order within an 11.5 h budget, prefixing every
output line with the elapsed time. Each command runs as `bash -c CMD` under
`timeout`, so it may start with variable assignments (`VAR=value python3
...`) or chain steps with `&&`. --intel stops the run unless the machine
has an Intel CPU (calibrations). --repo-url (or SKYSCRAPER_REPO_URL) selects
the repository to clone, for example a fork.

    python scripts/kaggle/make_notebook.py [--intel] [--kernel OWNER/SLUG] \
        [--repo-url URL] OUT_DIR COMMIT LABEL CMD [CMD ...]
"""
import argparse
import json
import os
import shlex
from pathlib import Path

DEFAULT_REPO_URL = "https://github.com/TonyCongqianWang/SkyscraperSolver.git"

SETUP = r'''import os, shlex, subprocess, sys, time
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

sh(CLONE_COMMAND)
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
# The tuners load the interface libraries and do not build them.
sh("python3 -m skyscraper_native.build")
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
        # Through a shell, so a command may set variables (VAR=... python3 ...)
        # or chain steps; timeout alone would take VAR=... for the program.
        sh(f'timeout {{int(left)}} bash -c {{shlex.quote(cmd)}}')
        print('=== OK', f'{{time.time() - T0:.1f}}s', cmd, flush=True)
    except subprocess.CalledProcessError as error:
        print('FAILED', error.returncode, cmd, flush=True)
print('=== DONE', f'{{time.time() - T0:.1f}}s', flush=True)
'''

def metadata(kernel):
    """kernel-metadata.json of the notebook OWNER/SLUG.

    Kaggle derives a kernel's slug from its title (lower case, spaces to
    dashes), so the title is the slug with dashes as spaces.
    """
    owner, slug = parse_kernel(kernel)
    return {
        "id": f"{owner}/{slug}", "title": slug.replace("-", " ").upper(),
        "code_file": f"{slug}.ipynb",
        "language": "python", "kernel_type": "notebook", "is_private": True,
        "enable_gpu": False, "enable_tpu": False, "enable_internet": True,
        "keywords": [], "dataset_sources": [], "kernel_sources": [],
        "competition_sources": [], "model_sources": [],
    }


def parse_kernel(kernel):
    """(owner, slug) of "owner/slug"; ValueError otherwise."""
    owner, sep, slug = (kernel or "").partition("/")
    if not (owner and sep and slug) or "/" in slug:
        raise ValueError(f"kernel must be OWNER/SLUG, got {kernel!r}")
    return owner, slug


def cell(source):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": source.splitlines(keepends=True)}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--intel", action="store_true",
                        help="Stop the run unless the machine has an Intel CPU")
    parser.add_argument("--kernel", default=os.environ.get("KAGGLE_KERNEL"),
                        help="Notebook OWNER/SLUG (default: $KAGGLE_KERNEL; one is required)")
    parser.add_argument("--repo-url", default=os.environ.get("SKYSCRAPER_REPO_URL",
                                                             DEFAULT_REPO_URL),
                        help="Repository to clone (default: $SKYSCRAPER_REPO_URL, "
                             f"else {DEFAULT_REPO_URL})")
    parser.add_argument("out", type=Path, help="Push directory to write")
    parser.add_argument("commit", help="Commit to check out (pushed to the repository)")
    parser.add_argument("label", help="Label of the run")
    parser.add_argument("commands", nargs="+", help="Shell commands, run in order")
    args = parser.parse_args(argv)
    if not args.kernel:
        parser.error("name the notebook with --kernel OWNER/SLUG or KAGGLE_KERNEL")
    try:
        parse_kernel(args.kernel)
    except ValueError as error:
        parser.error(str(error))
    return args


def main(argv=None):
    args = parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    meta = metadata(args.kernel)
    gate = [cell(INTEL_GATE)] if args.intel else []
    clone = f"git clone {shlex.quote(args.repo_url)} SkyscraperSolver"
    setup = SETUP.replace("CLONE_COMMAND", repr(clone))
    notebook = {"cells": gate + [cell(setup),
                                 cell(CHECKOUT.format(commit=args.commit, label=args.label)),
                                 cell(RUN.format(label=args.label,
                                                 commands=json.dumps(args.commands, indent=1)))],
                "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python",
                                            "name": "python3"},
                             "language_info": {"name": "python"}},
                "nbformat": 4, "nbformat_minor": 4}
    (args.out / meta["code_file"]).write_text(json.dumps(notebook, indent=1))
    (args.out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
