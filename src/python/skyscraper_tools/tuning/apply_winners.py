#!/usr/bin/env python3
"""Apply SPSA winners to the parameter registry and regenerate its code.

Winners become the compiled defaults (`default` in config/parameters.toml),
and, unless --no-update-tune is given, also the tuning starting points.
With --no-update-tune the previous starting point is kept as the entry's
`tuning_default`. Frozen parameters are skipped.
"""
import argparse
import os
import sys
import tomllib

from skyscraper_tools.parameters import REGISTRY, RegistryError, set_value, validate
from skyscraper_tools.parameters.generate import write


def parse_winners(winners_path):
    parsed = {}
    if not os.path.exists(winners_path):
        print(f"Error: Winners file '{winners_path}' not found.", file=sys.stderr)
        sys.exit(1)

    with open(winners_path, "r") as f:
        for line in f:
            line = line.strip()
            # Format A: Name = Val
            if "=" in line and not line.startswith("#"):
                parts = line.split("=")
                if len(parts) >= 2:
                    name = parts[0].strip()
                    val = parts[1].strip()
                    parsed[name] = val
            # Format B: #define Name Val
            elif line.startswith("#define"):
                parts = line.split()
                if len(parts) >= 3:
                    name = parts[1].strip()
                    val = parts[2].strip()
                    parsed[name] = val
    return parsed


def format_value(kind, raw):
    """The registry literal of a winner: an integer, or 15 significant digits.

    A double keeps a decimal point (16.0, not 16), so the registry, and the
    defaults generated from it, stay floats; the solver rejects an int for a
    double.
    """
    if kind == "int":
        return str(int(float(raw)))
    text = f"{float(raw):.15g}"
    return text if any(c in text for c in ".eEn") else f"{text}.0"


def apply(text, winners, update_tune=True):
    """Return the registry text with winners applied, and the changes made."""
    entries = {entry["name"]: entry for entry in validate(tomllib.loads(text))["parameter"]}
    changes = []
    for name, raw in winners.items():
        entry = entries.get(name)
        if entry is None:
            continue
        value = format_value(entry["type"], raw)
        start = entry.get("tuning_default", entry["default"])
        text = set_value(text, name, "default", value)
        # tuning_default only records a starting point that differs.
        keep = None if update_tune else format_value(entry["type"], start)
        text = set_value(text, name, "tuning_default", None if keep == value else keep)
        changes.append((name, entry["default"], value))
    validate(tomllib.loads(text))
    return text, changes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("winners_file", help="Path to the winners file (e.g. scratch/ref_s9_combined.txt)")
    parser.add_argument("--no-update-tune", action="store_true",
                        help="Keep the tuning starting points (tuning_default); change only the compiled defaults.")
    parser.add_argument("--registry", type=os.path.abspath, default=str(REGISTRY),
                        help="registry to update (default: config/parameters.toml)")
    parser.add_argument("--no-generate", action="store_true",
                        help="Update the registry only; run `make generate` later.")
    args = parser.parse_args(argv)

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
