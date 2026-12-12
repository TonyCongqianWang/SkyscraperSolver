"""The canonical parameter registry and the code generated from it."""
from pathlib import Path
import re
import tomllib
import unittest

from skyscraper_native import param_registry
from skyscraper_native.param_metadata import PARAM_METADATA
from skyscraper_tools.calibration import generate_work_calibration_header as work_header
from skyscraper_tools.parameters import REGISTRY, RegistryError, load, set_value, validate
from skyscraper_tools.parameters import generate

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


if __name__ == "__main__":
    unittest.main()
