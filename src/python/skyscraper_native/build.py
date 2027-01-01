"""Build the four shared solver variants using a GCC-compatible toolchain.

Nothing is read from the environment: pass the compiler and extra flags with
--cc and --cflags, or as build() arguments.
"""

import argparse
from pathlib import Path
import hashlib
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import components

BUILD_COMMAND = "python -m skyscraper_native.build"

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# SKY_MUTABLE_PARAMETERS gives a variant a replaceable configuration
# (sky_set_parameters); without it the solver reads the compiled defaults,
# a static const object.
VARIANTS = {
    "native_fixed": (),
    "native_tunable": ("SKY_MUTABLE_PARAMETERS",),
    "work_tunable": ("SKY_MUTABLE_PARAMETERS", "WORK_INSTRUMENTED"),
    "work_timing_tunable": ("SKY_MUTABLE_PARAMETERS", "WORK_INSTRUMENTED", "WORK_MICRO_TIMING"),
}
SUFFIX = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
# No fused multiply-add in the work model's sum, so that it equals
# predict_rows in the Python tools bit for bit on every machine.
WORK_MODEL_FLAGS = ("-ffp-contract=off",)


def build_advice():
    """How to get the libraries: the build command, or why it cannot work here."""
    if components.COMPONENTS_FILE.is_file():
        return f"run `{BUILD_COMMAND}`"
    return ("this installation has no C sources to build them from; install a checkout of the "
            f"repository with `pip install -e .` and run `{BUILD_COMMAND}` there")


def _sources():
    """The LIBRARY component in file-name order (the order of the former flat
    source directory)."""
    return [str(path) for path in sorted(components.sources("LIBRARY"), key=lambda path: path.name)]


def _includes():
    return [flag for directory in components.include_dirs() for flag in ("-I", str(directory))]


def git_commit():
    """Return the checkout's commit, with "-dirty-<diff hash>" for tracked changes, or "unknown"."""
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True, check=True, timeout=30).stdout.strip()
        diff = subprocess.run(["git", "diff", "HEAD", "--binary"], cwd=ROOT,
                              capture_output=True, check=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        return "unknown"
    # Tracked changes get a short hash of the diff, so different dirty
    # builds of the same commit report different identities.
    return commit + ("-dirty-" + hashlib.sha256(diff).hexdigest()[:12] if diff else "")


def _string_define(name, value):
    if not re.fullmatch(r"[0-9A-Za-z_.+-]+", value):
        raise ValueError(f"Unsupported characters in {name}")
    return f'-D{name}="{value}"'


def build(output=HERE / "build", *, cc="gcc", cflags=(), extra_cflags=(), extra_sources=(),
          extra_ldflags=(), commit=None):
    """Build every variant. cc and cflags are argument strings or sequences."""
    if not components.COMPONENTS_FILE.is_file():
        raise FileNotFoundError(f"Cannot build the solver libraries: {build_advice()}")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    compiler = shlex.split(cc) if isinstance(cc, str) else list(cc)
    if not compiler:
        raise ValueError("A compiler is required")
    commit = git_commit() if commit is None else commit
    flags = ["-std=gnu11", "-Wall", "-Wextra", "-Werror", "-O3",
             "-flto", "-fvisibility=hidden", "-funroll-loops"]
    if sys.platform != "win32":
        flags.append("-fPIC")
    flags += (shlex.split(cflags) if isinstance(cflags, str) else list(cflags)) + list(extra_cflags)
    link = ["-dynamiclib" if sys.platform == "darwin" else "-shared"]
    if sys.platform == "win32":
        link += ["-Wl,--exclude-all-symbols"]
    elif sys.platform.startswith("linux"):
        link += ["-Wl,-z,defs", "-Wl,-Bsymbolic-functions"]
    interface_sources = [str(path) for component in ("NATIVE_API", "PYTHON_ADAPTER")
                         for path in components.sources(component)]
    with TemporaryDirectory(dir=output, prefix="solver_build_") as temporary:
        staging = Path(temporary)
        for variant, defines in VARIANTS.items():
            library = output / (variant + SUFFIX)
            pending = staging / library.name
            work = "WORK_INSTRUMENTED" in defines
            identity = [_string_define("SKY_VARIANT", variant),
                        _string_define("SKY_GIT_COMMIT", commit)]
            cmd = [*compiler, *flags, *(WORK_MODEL_FLAGS if work else ()), *link,
                   *_includes(), *("-D" + flag for flag in defines), *identity, *_sources(),
                   *interface_sources, *map(str, extra_sources), *extra_ldflags,
                   "-o", str(pending)]
            print(f"Building {variant}", flush=True)
            subprocess.run(cmd, check=True, cwd=ROOT)
            pending.replace(library)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default="gcc", help="compiler command (default: gcc)")
    parser.add_argument("--cflags", default="", help="extra compiler flags, shell-quoted")
    parser.add_argument("--output", type=Path, default=HERE / "build")
    args = parser.parse_args(argv)
    try:
        build(args.output, cc=args.cc, cflags=args.cflags)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
