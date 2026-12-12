"""python -m skyscraper_tools.parameters {write,check}

write: regenerate the C and Python parameter code from config/parameters.toml.
check: exit 1 if any generated file differs from the registry (CI drift check).
"""
import argparse
import sys

from skyscraper_tools.parameters import RegistryError
from skyscraper_tools.parameters.generate import stale, write


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m skyscraper_tools.parameters",
                                     description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("write", "check"))
    args = parser.parse_args(argv)
    try:
        if args.command == "write":
            for path in write():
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
