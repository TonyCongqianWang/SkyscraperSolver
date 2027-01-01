"""Shared native builds for C harness tests.

Each harness used to recompile every solver source with -flto, which made
the C-harness tests dominate the Python test time. Solver sources are now
compiled to object files once per test process and flag set, in parallel,
and each harness is linked against them. LTO coverage of the real binary
stays with `make` in the native CI jobs.
"""
import atexit
import concurrent.futures
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import threading

from skyscraper_native import components

ROOT = Path(__file__).resolve().parents[2]
# The CLI component (src/c/components.mk); harnesses replace its main.c.
SOURCES = components.sources("CLI")
INCLUDES = tuple(components.include_flags("CLI"))
CC = os.environ.get("CC", "gcc")
BASE_FLAGS = ("-Wall", "-Wextra", "-Werror", "-O2")
# Solver objects with a writable configuration, for harnesses that set
# parameters.
MUTABLE = ("-DSKY_MUTABLE_PARAMETERS",)


def _has_avx2():
    try:
        return " avx2 " in Path("/proc/cpuinfo").read_text()
    except OSError:
        return False


# Flags for each version of src/c/core/vector: the one that the compiler gets by
# itself, the others that work on every processor, and AVX2.
VECTOR_FLAGS = {
    "default": (),
    "scalar": ("-DSKY_VECTORS=VECTORS_NONE",),
    "any": ("-DSKY_VECTORS=VECTORS_ANY",),
}
if _has_avx2():
    VECTOR_FLAGS["AVX2"] = ("-march=x86-64-v3",)

_lock = threading.Lock()
_objects = {}
_workdir = None


class NativeBuildError(RuntimeError):
    """A solver source failed to compile; the message carries stderr."""


def _scratch_dir():
    global _workdir
    if _workdir is None:
        (ROOT / "scratch").mkdir(exist_ok=True)
        _workdir = tempfile.TemporaryDirectory(
            dir=ROOT / "scratch", prefix="native_objects_")
        atexit.register(_workdir.cleanup)
    return Path(_workdir.name)


def _compile_one(source, output_dir, flags):
    obj = output_dir / (source.stem + ".o")
    result = subprocess.run(
        [CC, *BASE_FLAGS, *flags, *INCLUDES, "-c", str(source),
         "-o", str(obj)], capture_output=True, text=True)
    if result.returncode != 0:
        raise NativeBuildError(f"{source.name}:\n{result.stderr}")
    return source.name, obj


def source_path(name):
    """The CLI source file with this file name, e.g. source_path("main.c")."""
    matches = [path for path in SOURCES if path.name == name]
    if len(matches) != 1:
        raise KeyError(name)
    return matches[0]


def solver_objects(flags=()):
    """Return {source file name: object path} for every CLI source."""
    key = tuple(flags)
    with _lock:
        if key not in _objects:
            digest = hashlib.sha256(repr(key).encode()).hexdigest()[:12]
            output_dir = _scratch_dir() / digest
            output_dir.mkdir()
            sources = sorted(SOURCES, key=lambda path: path.name)
            workers = max(1, os.cpu_count() or 1)
            with concurrent.futures.ThreadPoolExecutor(workers) as pool:
                _objects[key] = dict(pool.map(
                    lambda source: _compile_one(source, output_dir, key),
                    sources))
        return _objects[key]


def link_harness(harness, binary, *, flags=(), harness_flags=(),
                 exclude=("main.c",), extra_sources=(), link_flags=()):
    """Compile `harness` (plus `extra_sources`) and link it with the solver.

    `flags` apply to the solver objects and the harness; `harness_flags`
    only to the harness and `extra_sources`. `exclude` names CLI source files left
    out of the link, e.g. a configuration file replaced by one in
    `extra_sources`. Returns the CompletedProcess of the final step.
    """
    objects = [str(path) for name, path in solver_objects(flags).items()
               if name not in exclude]
    command = [CC, *BASE_FLAGS, *flags, *harness_flags, *INCLUDES,
               str(harness),
               *map(str, extra_sources), *objects, "-o", str(binary),
               *link_flags]
    return subprocess.run(command, capture_output=True, text=True)
