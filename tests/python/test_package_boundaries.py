"""Import direction between the Python packages.

skyscraper_api is the dependency-free contract; the skyscraper frontend
depends only on it; backends depend on it and never on the frontend; the
reference solvers stay independent of the native solver and of the tools.
"""
import ast
from pathlib import Path
import sys
import unittest

PACKAGES = Path(__file__).resolve().parents[2] / "src" / "python"
LOCAL = {"skyscraper", "skyscraper_api", "skyscraper_native", "skyscraper_reference",
         "skyscraper_tools"}
# Repository packages each package may import (besides itself).
ALLOWED = {
    "skyscraper_api": set(),
    "skyscraper": {"skyscraper_api"},
    "skyscraper_native": {"skyscraper_api"},
    "skyscraper_reference": {"skyscraper_api"},
    "skyscraper_tools": {"skyscraper_api", "skyscraper_native", "skyscraper_reference"},
}


def imports(path):
    """Top-level names of the absolute imports in a module."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), str(path))):
        if isinstance(node, ast.Import):
            yield from (alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            yield node.module.split(".")[0]


class PackageBoundaryTests(unittest.TestCase):
    def test_every_package_has_a_rule(self):
        found = {p.name for p in PACKAGES.iterdir() if (p / "__init__.py").exists()}
        self.assertEqual(found, set(ALLOWED))

    def test_import_direction(self):
        for package, allowed in ALLOWED.items():
            for path in sorted((PACKAGES / package).rglob("*.py")):
                if "build" in path.relative_to(PACKAGES / package).parts:
                    continue
                for name in imports(path):
                    if name in LOCAL and name != package:
                        with self.subTest(module=str(path.relative_to(PACKAGES))):
                            self.assertIn(name, allowed)

    def test_contract_and_frontend_use_only_the_standard_library(self):
        for package in ("skyscraper_api", "skyscraper"):
            for path in sorted((PACKAGES / package).rglob("*.py")):
                third_party = {name for name in imports(path)
                               if name not in LOCAL and name not in sys.stdlib_module_names}
                with self.subTest(module=str(path.relative_to(PACKAGES))):
                    self.assertEqual(third_party, set())


if __name__ == "__main__":
    unittest.main()
