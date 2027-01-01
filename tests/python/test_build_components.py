"""The shared C build component definition (src/c/components.mk) and the
library/CLI boundary it encodes."""
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from skyscraper_native import components
from skyscraper_native.components import ComponentError, parse_components

ROOT = Path(__file__).resolve().parents[2]
C_ROOT = ROOT / "src" / "c"
# Base components and the directory holding each one's sources.
BASE = {
    "CORE": "core", "PARAMETERS": "parameters", "SEARCH_CONTROL": "search_control",
    "INSTRUMENTATION": "instrumentation", "CLI_FRONTEND": "cli", "CLI_ENTRY": "cli",
    "NATIVE_API": "interfaces/native", "PYTHON_ADAPTER": "interfaces/python",
    "WASM_ADAPTER": "interfaces/wasm",
}
# Everything that is not the CLI: the library and the adapters built on it.
REUSABLE = ("LIBRARY", "NATIVE_API", "PYTHON_ADAPTER", "WASM_ADAPTER")
CONSUMERS = ("LIBRARY", "CLI", "PYTHON", "WASM")


def test_every_c_source_belongs_to_exactly_one_base_component():
    owners = {}
    for name, directory in BASE.items():
        for path in components.sources(name):
            assert path.is_file(), path
            assert path.parent == C_ROOT / directory, (name, path)
            assert path not in owners, (path, owners.get(path), name)
            owners[path] = name
    assert set(owners) == set(C_ROOT.rglob("*.c"))


def test_consumers_are_unions_of_base_components():
    def union(*names):
        return [path for name in names for path in components.sources(name)]
    library = union("CORE", "PARAMETERS", "SEARCH_CONTROL", "INSTRUMENTATION")
    expected = {
        "LIBRARY": library,
        "CLI": library + union("CLI_FRONTEND", "CLI_ENTRY"),
        "PYTHON": library + union("NATIVE_API", "PYTHON_ADAPTER"),
        "WASM": library + union("NATIVE_API", "WASM_ADAPTER"),
    }
    for consumer in CONSUMERS:
        sources = components.sources(consumer)
        assert sources == expected[consumer], consumer
        assert len(set(sources)) == len(sources), consumer
    entry = set(components.sources("CLI_ENTRY"))
    assert {path.name for path in entry} == {"main.c"}
    cli_only = entry | set(components.sources("CLI_FRONTEND"))
    for consumer in ("LIBRARY", "PYTHON", "WASM"):
        assert not cli_only & set(components.sources(consumer)), consumer


def test_headers_live_in_the_include_directories():
    library_dirs = components.include_dirs("LIBRARY")
    assert ROOT / "include" in library_dirs
    assert C_ROOT / "cli" not in library_dirs
    assert components.include_dirs("CLI") == [*library_dirs, C_ROOT / "cli"]
    for header in C_ROOT.rglob("*.h"):
        if header.parent.parent == C_ROOT / "interfaces":
            # Adapter-private headers (e.g. the generated params_table.h)
            # sit beside the adapter source that includes them.
            assert any(f'#include "{header.name}"' in source.read_text(encoding="utf-8")
                       for source in header.parent.glob("*.c")), header
            continue
        if header.parent == C_ROOT / "core" / "vector":
            # Included as "vector/vectors.h"; see test_vectors.py.
            continue
        assert header.parent in components.include_dirs("CLI"), header
    assert sorted(path.relative_to(ROOT).as_posix()
                  for path in (ROOT / "include").rglob("*.h")) == ["include/skyscraper/solver_api.h"]


def _code(path):
    """Source text without comments and string literals."""
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)
    return re.sub(r'"(?:\\.|[^"\\\n])*"', '""', text)


def _reusable_files():
    """Library and adapter sources, and the headers they can see."""
    files = {path for name in REUSABLE for path in components.sources(name)}
    for directory in components.include_dirs("LIBRARY"):
        files.update(directory.rglob("*.h"))
    return sorted(files)


def test_library_and_adapters_include_no_cli_header():
    # Quoted includes resolve next to the file or in the library include
    # directories. Generated files are committed (make generate), so they
    # resolve like any other.
    library_dirs = components.include_dirs("LIBRARY")
    include = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.M)
    for path in _reusable_files():
        for name in include.findall(path.read_text(encoding="utf-8")):
            found = [directory for directory in (path.parent, *library_dirs)
                     if (directory / name).is_file()]
            assert found and C_ROOT / "cli" not in found, (path, name)


def test_library_and_adapters_have_no_process_io():
    # argv, the environment, console output and process exits belong to the
    # CLI; the library and adapters only fill caller buffers (snprintf into
    # one is fine). Allocation is the CLI's (solution_storage_owned.c).
    forbidden = re.compile(
        r"\b(?:main|getenv|secure_getenv|printf|fprintf|vprintf|vfprintf|puts|"
        r"fputs|putchar|fputc|putc|fwrite|fflush|perror|write|exit|_exit|abort|"
        r"malloc|calloc|realloc|free)\s*\(|\b(?:argv|argc|environ|stdout|stderr)\b")
    offenders = [(path.relative_to(ROOT).as_posix(), match[0])
                 for path in _reusable_files()
                 for match in forbidden.finditer(_code(path))]
    assert offenders == []


def test_norminette_covers_the_cli_dependency_closure():
    assert components.norm_dirs() == [C_ROOT / name for name in (
        "core", "parameters", "search_control", "instrumentation", "cli")]
    closure = set(components.sources("CLI"))
    for path in closure:
        assert path.parent in components.norm_dirs(), path


def test_makefile_uses_the_component_lists():
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "include $(SRC_DIR)/components.mk" in makefile
    assert "SRCS = $(SKY_CLI_SRCS)" in makefile
    assert "wildcard" not in makefile


@pytest.mark.skipif(shutil.which("make") is None, reason="make required")
def test_make_and_python_read_the_same_lists(tmp_path):
    names = ["SKY_LIBRARY_INCLUDE_DIRS", "SKY_CLI_INCLUDE_DIRS", "SKY_NORM_DIRS",
             *(f"SKY_{name}_SRCS" for name in (*BASE, *CONSUMERS))]
    probe = tmp_path / "probe.mk"
    probe.write_text("include src/c/components.mk\n"
                     + "".join(f"$(info {name}=$({name}))\n" for name in names)
                     + "all: ;\n", encoding="utf-8")
    output = subprocess.run(["make", "--no-print-directory", "-s", "-f", str(probe)],
                            cwd=ROOT, capture_output=True, text=True, check=True).stdout
    from_make = dict(line.split("=", 1) for line in output.splitlines())
    for name in names:
        assert from_make[name].split() == [path.relative_to(ROOT).as_posix()
                                           for path in components.variable(name)], name


def test_parser_rejects_what_it_cannot_read():
    assert parse_components("A = x \\\n\ty\nB = $(A) z\n") == {"A": ["x", "y"], "B": ["x", "y", "z"]}
    for text in ("A = $(B)\n", "A = x\nA = y\n", "A += x\n", "A = $(wildcard *.c)\n",
                 "A = src/*.c\n", "A = x \\\n"):
        with pytest.raises(ComponentError):
            parse_components(text)


@pytest.mark.skipif(shutil.which("make") is None, reason="make required")
def test_build_variants_are_separate_and_keep_their_flags():
    # -B -n: print the commands of a full build without running them.
    normal, debug, both = (
        subprocess.run(["make", "-B", "-n", *arguments, "CFLAGS=-O1"], cwd=ROOT, check=True,
                       capture_output=True, text=True).stdout
        for arguments in ((), ("DEBUG=1",), ("DEBUG=1", "INSTRUMENT=1")))
    assert "-fsanitize" not in normal and "-o obj/core/bit_ops.o" in normal
    assert "-fsanitize" in debug and "-o obj_debug/core/bit_ops.o" in debug
    assert "-o skyscraper_solver_debug" in debug
    assert "-fsanitize" in both and "-DWORK_INSTRUMENTED" in both
    assert "-o obj_instrumented_debug/core/bit_ops.o" in both
    assert "-o skyscraper_solver_work_debug" in both
