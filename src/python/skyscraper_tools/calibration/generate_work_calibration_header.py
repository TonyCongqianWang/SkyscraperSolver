#!/usr/bin/env python3
"""Generate the model-specific C header for `make INSTRUMENT=1 WORK_TIMEOUT=1`.

The header for the default model is committed
(src/c/instrumentation/work_calibration_coefficients.h), so that build needs
no Python; `make generate` rewrites it and `make check-generated` checks it.
`make ... WORK_MODEL=path` generates a header for another model into
generated/, which then takes precedence.

Tuning no longer builds a special solver: it sets the work model on the
Python interface (skyscraper_tools/tuning/tuning_work_runtime.py).
"""
import argparse
from pathlib import Path
import re
import sys

from skyscraper_tools.calibration.work_counters import COUNTER_NAMES
from skyscraper_tools.calibration.work_model import DEFAULT_MODEL, load_model
from skyscraper_tools.parameters.generate import header42

from skyscraper_tools.repository import ROOT

NAME = "work_calibration_coefficients.h"
COMMITTED = Path("src/c/instrumentation") / NAME


def render_header(model, digest):
    """Norminette-clean header: exact binary64 literals and named enum
    designators, never JSON order. No timestamps."""
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid calibration SHA-256")
    lines = [
        header42(NAME).rstrip("\n"),
        "",
        "/*",
        "** Generated from the work model by",
        "** skyscraper_tools.calibration.generate_work_calibration_header.",
        "** Do not edit: change the model and run make generate.",
        "*/",
        "",
        "#ifndef WORK_CALIBRATION_COEFFICIENTS_H",
        "# define WORK_CALIBRATION_COEFFICIENTS_H",
        '# include "work_instrumentation.h"',
        "",
        f"_Static_assert(WORK_COUNT == {len(COUNTER_NAMES)}, \"Work counter schema mismatch\");",
        "",
        "/* SHA-256 of the model file (--work-model-sha256). */",
        "static const char\tg_work_model_sha256[]",
        f'\t= "{digest[:32]}"',
        f'\t"{digest[32:]}";',
        f"static const double\tg_work_intercept = {float(model['intercept_seconds']).hex()};",
        "static const double\tg_work_coefficients[WORK_COUNT] = {",
    ]
    lines.extend(f"[WORK_{name.upper()}] = {float(model['seconds_per_count'][name]).hex()},"
                 for name in COUNTER_NAMES)
    lines += ["};", "", "#endif", ""]
    return "\n".join(lines)


def write_header(model, digest, target):
    """Write the header if its content changed (keeps the timestamp otherwise)."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    content = render_header(model, digest)
    if not target.exists() or target.read_text(encoding="utf-8") != content:
        target.write_text(content, encoding="utf-8")
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=ROOT / COMMITTED)
    parser.add_argument("--check", action="store_true",
                        help="exit 1 if --output differs from the header for --model")
    args = parser.parse_args(argv)
    model, digest = load_model(args.model)
    if args.check:
        content = render_header(model, digest)
        if not args.output.exists() or args.output.read_text(encoding="utf-8") != content:
            print(f"{args.output} is out of date with {args.model}; run `make generate`.",
                  file=sys.stderr)
            return 1
        print("Generated work-model header is up to date.")
        return 0
    write_header(model, digest, args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
