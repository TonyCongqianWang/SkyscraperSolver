"""python -m skyscraper_tools.parameters {write,check}

write: regenerate the C and Python parameter code from config/parameters.toml.
check: exit 1 if any generated file differs from the registry (CI drift check).

write --set NAME=VALUE (repeatable) generates the files with the default of
NAME replaced by VALUE, for a one-off build such as a CI configuration;
config/parameters.toml is not changed, so `check` then reports the files as
out of date. NAME may be a glob ('SEL_CANDIDATE_WEIGHT_*=1'); it must match a
parameter, and VALUE must be a valid number within the parameter's bounds
unless --allow-out-of-bounds is given.
"""
import argparse
import sys

from skyscraper_tools.parameters import RegistryError, load
from skyscraper_tools.parameters.generate import apply_overrides, stale, write


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m skyscraper_tools.parameters",
                                     description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("write", "check"))
    parser.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                        help="override a default in the generated files (write only)")
    parser.add_argument("--allow-out-of-bounds", action="store_true",
                        help="accept --set values outside the registry bounds")
    args = parser.parse_args(argv)
    if args.command != "write" and (args.set or args.allow_out_of_bounds):
        parser.error("--set and --allow-out-of-bounds apply to write only")
    try:
        if args.command == "write":
            registry, changes = apply_overrides(load(), args.set, args.allow_out_of_bounds)
            for name, old, new in changes:
                print(f"override {name} = {new!r} (registry {old!r})")
            for path in write(registry=registry):
                print(f"wrote {path.as_posix()}")
            return 0
        outdated = stale()
    except RegistryError as error:
        print(f"Invalid parameter registry: {error}", file=sys.stderr)
        return 1
    for path in outdated:
        print(f"{path.as_posix()} is out of date with config/parameters.toml", file=sys.stderr)
    if outdated:
        print("Run `make generate` (python -m skyscraper_tools.parameters write).",
              file=sys.stderr)
        return 1
    print("Generated parameter files are up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
