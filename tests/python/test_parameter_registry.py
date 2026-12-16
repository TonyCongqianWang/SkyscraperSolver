"""The canonical parameter registry and the code generated from it."""
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import re
import shutil
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from skyscraper_native import param_registry
from skyscraper_native.param_metadata import PARAM_METADATA
from skyscraper_tools.calibration import generate_work_calibration_header as work_header
from skyscraper_tools.parameters import REGISTRY, RegistryError, load, set_value, validate
from skyscraper_tools.parameters import generate
from skyscraper_tools.parameters.__main__ import main as parameters_main

ROOT = Path(__file__).resolve().parents[2]


def _data():
    return tomllib.loads(REGISTRY.read_text(encoding="utf-8"))


class RegistryTests(unittest.TestCase):
    def test_generated_files_are_current(self):
        self.assertEqual(generate.stale(), [])
        self.assertEqual(work_header.main(["--check"]), 0)

    def test_generation_is_deterministic_and_marked(self):
        first, second = generate.outputs(), generate.outputs()
        self.assertEqual(first, second)
        for path, content in first.items():
            self.assertIn("do not edit", content.lower(), path)
            # The only date is the fixed one of the 42 header.
            dates = set(re.findall(r"\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}", content))
            self.assertLessEqual(dates, {generate.STAMP}, path)

    def test_registry_order_is_the_abi_and_tuning_order(self):
        names = [entry["name"] for entry in load()["parameter"]]
        self.assertEqual(names, [row[0] for row in param_registry.PARAMETERS])
        self.assertEqual(names, [row[0] for row in PARAM_METADATA])
        table = (ROOT / generate.TABLE).read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'^    \{"(\w+)"', table, re.M), names)
        struct = (ROOT / generate.STRUCT_HEADER).read_text(encoding="utf-8")
        self.assertIn(f"# define PARAM_COUNT {len(names)}", struct)

    def test_validation_rejects_bad_entries(self):
        cases = {
            "duplicate name": lambda p: p[1].update(name=p[0]["name"]),
            "default outside bounds": lambda p: p[0].update(default=p[0]["max"] + 1),
            "float default of an int": lambda p: p[next(i for i, e in enumerate(p)
                                                        if e["type"] == "int")].update(default=1.5),
            "log scale from 0": lambda p: p[0].update(scale="log", min=0.0),
            "unknown group": lambda p: p[0].update(group="other"),
            "unknown key": lambda p: p[0].update(extra=1),
            "bad frozen": lambda p: p[0].update(frozen="yes"),
        }
        self.assertTrue(validate(_data()))
        for label, change in cases.items():
            with self.subTest(label):
                data = _data()
                change(data["parameter"])
                with self.assertRaises(RegistryError):
                    validate(data)
        data = _data()
        data["constraint"][0]["high"] = "UNKNOWN"
        with self.assertRaises(RegistryError):
            validate(data)

    def test_frozen_is_policy_not_validity(self):
        for entry in load()["parameter"]:
            if entry["frozen"]:
                self.assertLess(entry["min"], entry["max"], entry["name"])
                self.assertIn(entry["name"],
                              (ROOT / generate.TABLE).read_text(encoding="utf-8"))

    def test_set_value_edits_one_entry_and_keeps_layout(self):
        text = REGISTRY.read_text(encoding="utf-8")
        name = "SEL_PERIOD_SCALE_S8"
        default = next(e for e in tomllib.loads(text)["parameter"] if e["name"] == name)["default"]
        edited = set_value(text, name, "default", "0.5")
        edited = set_value(edited, name, "tuning_default", "0.25")
        entry = next(e for e in tomllib.loads(edited)["parameter"] if e["name"] == name)
        self.assertEqual((entry["default"], entry["tuning_default"]), (0.5, 0.25))
        self.assertEqual(set_value(set_value(edited, name, "tuning_default", None),
                                   name, "default", repr(default)), text)
        with self.assertRaises(RegistryError):
            set_value(text, "UNKNOWN", "default", "1")


class OverrideTests(unittest.TestCase):
    """write --set: one-off defaults in the generated files only."""

    LA_PERIODS = [f"LA_PERIOD_COEF_{kind}_{knot}" for kind in ("SCALE", "UNSET")
                  for knot in ("P00", "P1_64", "P25", "P50", "P100")]

    def setUp(self):
        (ROOT / "scratch").mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "scratch")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for path in generate.RENDERERS:
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / path, self.root / path)

    def run_main(self, *argv):
        """parameters_main writing into self.root: (exit code, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        write = lambda registry=None: generate.write(self.root, registry)  # noqa: E731
        with patch("skyscraper_tools.parameters.__main__.write", side_effect=write), \
             patch("skyscraper_tools.parameters.__main__.stale",
                   side_effect=lambda: generate.stale(self.root)), \
             redirect_stdout(out), redirect_stderr(err):
            try:
                code = parameters_main(list(argv))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def defaults(self):
        text = (self.root / generate.DEFAULTS).read_text(encoding="utf-8")
        return dict(re.findall(r"^\t\.(\w+) = ([^,]+),$", text, re.M))

    def test_glob_override_writes_only_the_generated_files(self):
        registry_text = REGISTRY.read_text(encoding="utf-8")
        before = self.defaults()
        code, out, _ = self.run_main("write", "--set", "LA_PERIOD_COEF_UNSET_*=7",
                                     "--set", "SEL_PERIOD_SCALE_S8=0.5")
        self.assertEqual(code, 0)
        after = self.defaults()
        members = {entry["name"]: entry["member"] for entry in load()["parameter"]}
        changed = {members[name] for name in self.LA_PERIODS[5:]} | {"sel_period_scale_s8"}
        self.assertEqual({m for m in after if after[m] != before[m]}, changed)
        self.assertTrue(all(after[members[n]] == "7.0" for n in self.LA_PERIODS[5:]))
        self.assertEqual(after["sel_period_scale_s8"], "0.5")
        self.assertEqual(out.count("override "), 6)
        self.assertEqual(REGISTRY.read_text(encoding="utf-8"), registry_text)
        self.assertEqual(generate.stale(), [])
        self.assertIn(generate.DEFAULTS, generate.stale(self.root))
        # A plain write restores the registry's defaults.
        self.assertEqual(self.run_main("write")[0], 0)
        self.assertEqual(generate.stale(self.root), [])

    def test_bounds_are_checked_unless_explicitly_allowed(self):
        before = self.defaults()
        code, _, err = self.run_main("write", "--set", "LA_PERIOD_COEF_*=0")
        self.assertEqual(code, 1)
        self.assertIn("LA_PERIOD_COEF_SCALE_P00: 0.0 is outside [25.0", err)
        self.assertEqual(self.defaults(), before)
        code, _, _ = self.run_main("write", "--set", "LA_PERIOD_COEF_*=0",
                                   "--allow-out-of-bounds")
        self.assertEqual(code, 0)
        members = {entry["name"]: entry["member"] for entry in load()["parameter"]}
        self.assertTrue(all(self.defaults()[members[n]] == "0.0" for n in self.LA_PERIODS))

    def test_invalid_overrides_are_errors(self):
        registry = load()
        int_name = next(e["name"] for e in registry["parameter"] if e["type"] == "int")
        for assignment, message in (
                ("UNKNOWN_PARAMETER=1", "matches no parameter"),
                ("LA_PERIOD_COEF_Z*=0", "matches no parameter"),
                ("la_period_coef_*=0", "matches no parameter"),
                ("SEL_PERIOD_SCALE_S8", "is not NAME=VALUE"),
                ("SEL_PERIOD_SCALE_S8=", "is not NAME=VALUE"),
                ("SEL_PERIOD_SCALE_S8=abc", "is not a valid double"),
                ("SEL_PERIOD_SCALE_S8=nan", "is not finite"),
                (f"{int_name}=1.5", "is not a valid int")):
            with self.subTest(assignment=assignment):
                with self.assertRaisesRegex(RegistryError, message):
                    generate.apply_overrides(registry, [assignment])
                code, _, err = self.run_main("write", "--set", assignment)
                self.assertEqual(code, 1)
                self.assertIn(message, err)
        self.assertEqual(generate.stale(self.root), [])
        # Overrides belong to write.
        self.assertEqual(self.run_main("check", "--set", "SEL_PERIOD_SCALE_S8=0.5")[0], 2)

    def test_overrides_leave_the_loaded_registry_alone(self):
        registry = load()
        copy, changes = generate.apply_overrides(registry, ["SEL_PERIOD_SCALE_S8=0.5",
                                                            "SEL_PERIOD_SCALE_S8=0.25"])
        original = next(e for e in registry["parameter"] if e["name"] == "SEL_PERIOD_SCALE_S8")
        updated = next(e for e in copy["parameter"] if e["name"] == "SEL_PERIOD_SCALE_S8")
        self.assertEqual(updated["default"], 0.25)
        self.assertNotEqual(original["default"], 0.25)
        self.assertEqual([c[2] for c in changes], [0.5, 0.25])
        self.assertEqual(generate.apply_overrides(registry, []), (registry, []))


if __name__ == "__main__":
    unittest.main()
