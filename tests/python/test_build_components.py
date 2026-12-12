"""The shared C build component definition (src/c/components.mk)."""
from pathlib import Path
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
    "PYTHON_ADAPTER": "interfaces/python", "WASM_ADAPTER": "interfaces/wasm",
}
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
        "PYTHON": library + union("PYTHON_ADAPTER"),
        "WASM": library + union("CLI_FRONTEND", "WASM_ADAPTER"),
    }
    for consumer in CONSUMERS:
        sources = components.sources(consumer)
        assert sources == expected[consumer], consumer
        assert len(set(sources)) == len(sources), consumer
    entry = set(components.sources("CLI_ENTRY"))
    assert {path.name for path in entry} == {"main.c", "cli_env.c"}
    assert not entry & set(components.sources("WASM"))
    assert not set(components.sources("CLI_FRONTEND")) & set(components.sources("PYTHON"))


def test_headers_live_in_the_include_directories():
    include_dirs = set(components.include_dirs())
    assert ROOT / "include" in include_dirs
    for header in C_ROOT.rglob("*.h"):
        assert header.parent in include_dirs, header
    assert sorted(path.relative_to(ROOT).as_posix()
                  for path in (ROOT / "include").rglob("*.h")) == ["include/skyscraper/solver_api.h"]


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
    names = ["SKY_INCLUDE_DIRS", "SKY_NORM_DIRS",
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
