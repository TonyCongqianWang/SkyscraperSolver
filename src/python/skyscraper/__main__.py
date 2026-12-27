"""Command line for the backend-agnostic frontend.

    python -m skyscraper --list
    python -m skyscraper -b NAME [-s N] [CLUES [GIVENS] | --stdin]

Each puzzle prints "<status> <solution count>" and then one line of
row-major values per returned solution. With -s 0 these are the last solution
found and, after it, the domains of all solutions: "domains" and, per cell in
row-major order, its values separated by commas. --stdin reads benchmark
rows: the clues and optional givens, each in quotes.
"""

import argparse
import os
import sys

from . import (BackendError, Puzzle, PuzzleFormatError, Status, describe_backends,
               get_backend, solve_many)


def _list_backends(out):
    infos = describe_backends()
    if not infos:
        print("No backends are registered.", file=out)
    for info in infos:
        state = "usable" if info.usable else "unusable"
        line = f"{info.name}\t{state}\t{', '.join(info.targets)}"
        print(line + (f"\t{info.reason}" if info.reason else ""), file=out)
    return 0


def _run(argv, out):
    parser = argparse.ArgumentParser(prog="python -m skyscraper", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("puzzle", nargs="*", metavar="TEXT",
                        help="clue text, then optional given text")
    parser.add_argument("-b", "--backend", help="registered backend name")
    parser.add_argument("-s", "--max-solutions", type=int, default=1,
                        help="stop after N solutions; 0 counts all (default 1)")
    parser.add_argument("--stdin", action="store_true", help="read benchmark rows from stdin")
    parser.add_argument("--list", action="store_true", help="list registered backends")
    args = parser.parse_args(argv)
    if args.list:
        return _list_backends(out)
    if not args.backend:
        parser.error("--backend is required (see --list)")
    if args.stdin == bool(args.puzzle) or len(args.puzzle) > 2:
        parser.error("give clue text and optional given text, or --stdin")
    try:
        if args.stdin:
            puzzles = []
            for number, line in enumerate(sys.stdin, 1):
                if line.strip():
                    try:
                        puzzles.append(Puzzle.from_line(line))
                    except PuzzleFormatError as error:
                        raise PuzzleFormatError(f"line {number}: {error}") from None
        else:
            puzzles = [Puzzle.parse(*args.puzzle)]
        backend = get_backend(args.backend)
        results = solve_many(puzzles, backend=backend, max_solutions=args.max_solutions)
    except (BackendError, PuzzleFormatError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except MemoryError:
        print("Error: not enough memory", file=sys.stderr)
        return 1
    failed = False
    for result in results:
        print(f"{result.status.value} {result.solution_count}", file=out)
        for grid in result.solutions:
            print(" ".join(map(str, grid)), file=out)
        if result.domains is not None and result.solution_count:
            print("domains", *(",".join(map(str, cell)) for cell in result.domains), file=out)
        if result.status is Status.ERROR:
            failed = True
            print(f"Error: {result.details.get('reason', 'the backend failed')}", file=sys.stderr)
    return int(failed)


def main(argv=None, out=None):
    out = sys.stdout if out is None else out
    try:
        status = _run(argv, out)
        if out is not None:  # stdout is closed
            out.flush()
        return status
    except KeyboardInterrupt:
        print("Interrupted: the search is not complete.", file=sys.stderr)
        return 130
    except OSError as error:
        # The reader may be gone (| head) or the disk full.
        if not isinstance(error, BrokenPipeError):
            print(f"Error: {error}", file=sys.stderr)
        if out is sys.stdout:  # Python would fail again when it flushes at the end
            os.dup2(os.open(os.devnull, os.O_WRONLY), out.fileno())
        return 1


if __name__ == "__main__":
    sys.exit(main())
