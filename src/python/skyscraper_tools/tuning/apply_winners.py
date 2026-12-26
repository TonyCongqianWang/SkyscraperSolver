#!/usr/bin/env python3
"""Apply SPSA winners to the parameter registry and regenerate its code.

Winners become the compiled defaults (`default` in config/parameters.toml),
and, unless --no-update-tune is given, also the tuning starting points.
With --no-update-tune the previous starting point is kept as the entry's
`tuning_default`. Frozen parameters are skipped. A name the registry does
not define is an error, and nothing is written. The winners file holds
`#define NAME VALUE` or `NAME = VALUE` lines (format: winners_file.py).
"""
import argparse
import os
import sys
import tomllib

from skyscraper_tools.parameters import REGISTRY, RegistryError, set_value, validate
from skyscraper_tools.parameters.generate import write
from skyscraper_tools.tuning.winners_file import read_winners, winner_value


def parse_winners(winners_path):
    """{name: value string} of a winners file (winners_file.py); exits on errors."""
    if not os.path.exists(winners_path):
        print(f"Error: Winners file '{winners_path}' not found.", file=sys.stderr)
        sys.exit(1)
    try:
        return read_winners(winners_path)
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)


def format_value(name, kind, raw):
    """The registry literal of a winner: an integer, or 15 significant digits.

    A double keeps a decimal point (16.0, not 16), so the registry, and the
    defaults generated from it, stay floats; the solver rejects an int for a
    double.
    """
    if kind == "int":
        return str(winner_value(name, int, raw))
    text = f"{winner_value(name, float, raw):.15g}"
    return text if any(c in text for c in ".eEn") else f"{text}.0"


def apply(text, winners, update_tune=True):
    """Return the registry text with winners applied, and the changes made.

    Raises RegistryError, before changing anything, if a winner names a
    parameter the registry does not define (a typo must not drop a winner) or
    has a value that does not fit its type.
    """
    entries = {entry["name"]: entry for entry in validate(tomllib.loads(text))["parameter"]}
    unknown = sorted(name for name in winners if name not in entries)
    if unknown:
        raise RegistryError(f"unknown parameter(s) in the winners file: {', '.join(unknown)}")
    changes = []
    for name, raw in winners.items():
        entry = entries[name]
        try:
            value = format_value(name, entry["type"], raw)
        except ValueError as error:
            raise RegistryError(str(error)) from None
        start = entry.get("tuning_default", entry["default"])
        text = set_value(text, name, "default", value)
        # tuning_default only records a starting point that differs.
        keep = None if update_tune else format_value(name, entry["type"], start)
        text = set_value(text, name, "tuning_default", None if keep == value else keep)
        changes.append((name, entry["default"], value))
    text = _exact_where_constrained(text, winners, changes, entries)
    validate(tomllib.loads(text))
    return text, changes


def _violations(text, winners):
    """Constraints, naming a winner, that the registry text's defaults break."""
    registry = validate(tomllib.loads(text))
    defaults = {entry["name"]: entry["default"] for entry in registry["parameter"]}
    return [c for c in registry["constraint"]
            if (c["low"] in winners or c["high"] in winners)
            and defaults[c["low"]] > defaults[c["high"]] + c["eps"]]


def _exact_where_constrained(text, winners, changes, entries):
    """Keep the constraints the winners met despite the 15-digit literals.

    A tuner can leave a pair exactly at its constraint (two warps at the
    minimum gap); rounding both to 15 digits can break it by an ulp, and the
    tuners then refuse the defaults. Such winners are written with the
    shortest exact literal instead; a winner set that breaks a constraint on
    its own is an error.
    """
    broken = _violations(text, winners)
    if not broken:
        return text
    exact = {name for c in broken for name in (c["low"], c["high"])
             if name in winners and entries[name]["type"] == "double"}
    for name in exact:
        value = repr(float(winners[name]))
        text = set_value(text, name, "default", value)
        changes[:] = [(n, old, value if n == name else new) for n, old, new in changes]
    still = _violations(text, winners)
    if still:
        pairs = ", ".join(f"{c['low']} <= {c['high']} + {c['eps']}" for c in still)
        raise RegistryError(f"winners break parameter constraint(s): {pairs}")
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("winners_file", help="Path to the winners file (e.g. scratch/ref_s9_combined.txt)")
    parser.add_argument("--no-update-tune", action="store_true",
                        help="Keep the tuning starting points (tuning_default); change only the compiled defaults.")
    parser.add_argument("--registry", type=os.path.abspath, default=str(REGISTRY),
                        help="registry to update (default: config/parameters.toml); another one "
                             "needs --no-generate, as the code is generated from the default")
    parser.add_argument("--no-generate", action="store_true",
                        help="Update the registry only; run `make generate` later.")
    args = parser.parse_args(argv)

    if not args.no_generate and not os.path.samefile(args.registry, REGISTRY):
        parser.error("--registry needs --no-generate: the code is generated from "
                     "config/parameters.toml")

    winners = parse_winners(args.winners_file)
    if not winners:
        print("No valid parameters found in the winners file.")
        sys.exit(1)
    with open(args.registry, "rb") as source:
        text = source.read().decode("utf-8")
    frozen_names = {entry["name"] for entry in validate(tomllib.loads(text))["parameter"]
                    if entry["frozen"]}
    # Frozen parameters keep their current defaults; older winner files
    # (from before they were frozen) may still list them.
    frozen = sorted(name for name in winners if name in frozen_names)
    if frozen:
        print(f"Warning: skipping frozen parameters: {', '.join(frozen)}")
        winners = {name: value for name, value in winners.items() if name not in frozen_names}
    try:
        text, changes = apply(text, winners, update_tune=not args.no_update_tune)
    except RegistryError as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
    for name, old, new in changes:
        print(f"Updated {name}: {old} -> {new}")
    with open(args.registry, "wb") as target:
        target.write(text.encode("utf-8"))
    print(f"Saved changes to {args.registry}")
    if not args.no_generate:
        for path in write():
            print(f"wrote {path.as_posix()}")


if __name__ == "__main__":
    main()
