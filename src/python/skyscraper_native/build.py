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
from .param_metadata import PARAMETER_MAPPING, PARAM_METADATA

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VARIANTS = {
    "native_fixed": (),
    "native_tunable": ("PYTHON_TUNABLE",),
    "work_tunable": ("PYTHON_TUNABLE", "WORK_INSTRUMENTED"),
    "work_timing_tunable": ("PYTHON_TUNABLE", "WORK_INSTRUMENTED", "WORK_MICRO_TIMING"),
}
SUFFIX = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
# Library-only timeout backends: thread CPU time for CPU budgets in every
# variant, and the runtime work model in the work variants. The work model
# sum is built with -ffp-contract=off like the CLI's WORK_TIMEOUT build.
LIBRARY_DEFINES = ("SEARCH_TIMEOUT_THREAD_CPU",)
WORK_MODEL_DEFINES = ("SEARCH_TIMEOUT_RUNTIME_MODEL",)
WORK_MODEL_FLAGS = ("-ffp-contract=off",)


def parameter_registry():
    names = {row[0] for row in PARAM_METADATA}
    if names != PARAMETER_MAPPING.keys() or len(names) != len(PARAM_METADATA):
        raise ValueError("Parameter metadata and C mapping differ")
    files = {}
    symbols = set()
    rows = []
    for name, low, high, _, kind, _ in PARAM_METADATA:
        path, symbol, c_type = PARAMETER_MAPPING[name]
        if path not in files:
            files[path] = (ROOT / path).read_text(encoding="utf-8")
        if (kind not in (int, float) or c_type != ("int" if kind is int else "double")
                or symbol in symbols
                or not re.search(rf"^{c_type}\s+{symbol}\s*=", files[path], re.M)):
            raise ValueError(f"Incorrect C mapping for {name}")
        symbols.add(symbol)
        rows.append(f'PARAM({c_type}, {symbol}, "{name}", {low}, {high})\n')
    return "".join(rows), symbols


def _library_files():
    """Library sources and every header of the include directories."""
    files = set(components.sources("LIBRARY"))
    for directory in components.include_dirs():
        files.update(path for path in directory.rglob("*") if path.suffix in (".c", ".h"))
    return sorted(files)


def _fixed_sources(directory, symbols):
    # Keep the CLI/SPSA source declarations compatible with their override
    # tools. For this variant both definitions and declarations are read-only.
    # Files keep their repository-relative paths below `directory`.
    declarations = re.compile(
        r"^(extern\s+)?(int|double)([ \t]+)(g_\w+)(?=\s*[=;])", re.M
    )
    for source in _library_files():
        def qualify(match):
            return ((match[1] or "") + "const " + match[2] + match[3] + match[4]
                    if match[4] in symbols else match[0])
        contents = declarations.sub(qualify, source.read_text(encoding="utf-8"))
        target = directory / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents, encoding="utf-8")


def _sources(root):
    """The LIBRARY component below `root`, in file-name order (the order of
    the former flat source directory)."""
    return [str(root / path.relative_to(ROOT))
            for path in sorted(components.sources("LIBRARY"), key=lambda path: path.name)]


def _includes(root):
    return [flag for directory in components.include_dirs()
            for flag in ("-I", str(root / directory.relative_to(ROOT)))]


def _accepts(compiler, flag):
    """Probe an optional flag: older or non-GCC-compatible drivers reject it."""
    try:
        result = subprocess.run([*compiler, flag, "-x", "c", "-E", "-"], input="",
                                capture_output=True, text=True)
    except OSError:
        return False
    return result.returncode == 0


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
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    registry_source, symbols = parameter_registry()
    compiler = shlex.split(cc) if isinstance(cc, str) else list(cc)
    if not compiler:
        raise ValueError("A compiler is required")
    commit = git_commit() if commit is None else commit
    flags = ["-std=gnu11", "-Wall", "-Wextra", "-Werror", "-O2", "-flto",
             "-fvisibility=hidden"]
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
        (staging / "parameters.inc").write_text(registry_source, encoding="utf-8")
        fixed_sources = staging / "fixed_sources"
        fixed_sources.mkdir()
        _fixed_sources(fixed_sources, symbols)
        # __FILE__ in assert() would embed the random staging path.
        remap = f"-ffile-prefix-map={staging}=staging"
        remap = [remap] if _accepts(compiler, remap) else []
        for variant, defines in VARIANTS.items():
            source_root = ROOT if defines else fixed_sources
            library = output / (variant + SUFFIX)
            pending = staging / library.name
            work = "WORK_INSTRUMENTED" in defines
            defines = (*defines, *LIBRARY_DEFINES, *(WORK_MODEL_DEFINES if work else ()))
            identity = [_string_define("SKY_VARIANT", variant),
                        _string_define("SKY_GIT_COMMIT", commit)]
            cmd = [*compiler, *flags, *(WORK_MODEL_FLAGS if work else ()), *remap, *link,
                   *_includes(source_root), "-I", str(staging),
                   *("-D" + flag for flag in defines), *identity, *_sources(source_root),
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
    build(args.output, cc=args.cc, cflags=args.cflags)


if __name__ == "__main__":
    main()
