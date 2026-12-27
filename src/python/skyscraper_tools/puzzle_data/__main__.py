"""CLI: python -m skyscraper_tools.puzzle_data {generate,verify,info} --help."""

import argparse
import json
from pathlib import Path
import shlex
import sqlite3
import sys

from .format import GROUPS
from .generate import (
    DATA_DIR, DEFAULT_COUNTS, DEFAULT_MASKS, DEFAULT_SEED, MANIFEST, generate,
    read_manifest, update_manifest,
)
from .reader import PuzzleDatabase
from .verify import VerificationError, info, verify


def _parser():
    parser = argparse.ArgumentParser(prog="python -m skyscraper_tools.puzzle_data",
                                     description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate", help="generate the database of one size group")
    gen.add_argument("--group", choices=sorted(GROUPS), required=True)
    gen.add_argument("--output", type=Path, required=True,
                     help="database path, e.g. puzzle_bank/tuning_data/le7.sqlite")
    gen.add_argument("--seed", type=int, default=DEFAULT_SEED)
    for split, count in DEFAULT_COUNTS.items():
        gen.add_argument(f"--{split}", type=int, default=count,
                         help=f"{split} squares (default {count})")
    gen.add_argument("--masks", type=int, default=DEFAULT_MASKS, help="masks per square")
    gen.add_argument("--workers", type=int, default=1, help="processes for the square chains")
    gen.add_argument("--burn-in", type=int, default=None,
                     help="Markov chain burn-in steps (default 20 * n**3)")
    gen.add_argument("--gap", type=int, default=None,
                     help="steps between checkpoints (default 2 * n**3)")
    gen.add_argument("--created-at", default=None,
                     help="creation time stored in meta (default: now, UTC); pass the "
                          "recorded value to reproduce a file byte for byte")
    gen.add_argument("--manifest", type=Path, default=None,
                     help="manifest to update (default: the repository manifest when the "
                          f"output is in {DATA_DIR.name}/)")
    gen.add_argument("--no-manifest", action="store_true")
    gen.add_argument("--no-verify", action="store_true", help="skip the final verify")
    check = commands.add_parser("verify", help="re-check a database completely")
    check.add_argument("path", type=Path)
    show = commands.add_parser("info", help="print a summary of a database")
    show.add_argument("path", type=Path)
    show.add_argument("--meta", action="store_true", help="print the full meta table")
    return parser


def reproduce_command(args, created_at):
    """The generate command line with every option that affects the file spelled
    out, including the created_at actually used. --workers is kept for
    information; it does not change the output."""
    parts = ["python", "-m", "skyscraper_tools.puzzle_data", "generate",
             "--group", args.group, "--output", args.output.as_posix(),
             "--seed", str(args.seed), "--train", str(args.train), "--val", str(args.val),
             "--benchmark", str(args.benchmark), "--masks", str(args.masks)]
    if args.burn_in is not None:
        parts += ["--burn-in", str(args.burn_in)]
    if args.gap is not None:
        parts += ["--gap", str(args.gap)]
    parts += ["--workers", str(args.workers), "--created-at", created_at]
    return shlex.join(parts)


def _generate(args):
    counts = {"train": args.train, "val": args.val, "benchmark": args.benchmark}
    manifest = args.manifest
    if manifest is None and not args.no_manifest:
        if args.output.resolve().parent == DATA_DIR.resolve():
            manifest = MANIFEST
    if manifest is not None and not args.no_manifest:
        # Fail before the long generation, not after it.
        read_manifest(manifest)
    print(f"Generating {args.group} into {args.output}", flush=True)
    report = generate(args.group, args.output, seed=args.seed, counts=counts,
                      masks=args.masks, workers=args.workers, burn_in=args.burn_in,
                      gap=args.gap, created_at=args.created_at, check=not args.no_verify,
                      log=lambda message: print(message, flush=True))
    report["command"] = reproduce_command(args, report["created_at"])
    if manifest is not None and not args.no_manifest:
        with PuzzleDatabase(args.output) as db:
            report["manifest_entry"] = update_manifest(
                manifest, args.output, db.meta, command=report["command"],
                generator_commit=report["generator_commit"],
                sqlite_version=report["sqlite_version"],
                numpy_version=report["numpy_version"])
        print(f"Updated {manifest}", flush=True)
    report_path = args.output.with_name(args.output.name + ".report.json")
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    timings = report["timings"]
    print(f"Wrote {args.output} ({report['bytes']:,} bytes) in "
          f"{timings['total_seconds']:.1f} s; mask skips {report['mask_skips']:,}; "
          f"report {report_path}", flush=True)
    for size, stats in sorted(report["square_generation"].items(), key=lambda item: int(item[0])):
        print(f"  size {size}: {stats['duplicates_rejected']:,} duplicate squares and "
              f"{stats['clue_sets_rejected']:,} repeated clue sets rejected", flush=True)


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        _run(args)
    except (VerificationError, OSError, ValueError, KeyError, RuntimeError,
            sqlite3.Error) as error:
        message = error.args[0] if isinstance(error, KeyError) and error.args else error
        print(f"FAILED: {message}", file=sys.stderr)
        return 1
    return 0


def _run(args):
    if args.command == "generate":
        _generate(args)
    elif args.command == "verify":
        summary = verify(args.path, log=lambda message: print(message, flush=True))
        print(f"OK: {summary['squares']:,} squares, {summary['puzzles']:,} puzzles")
    else:
        if args.meta:
            with PuzzleDatabase(args.path) as db:
                print(json.dumps(db.meta, indent=2, sort_keys=True))
        else:
            print(json.dumps(info(args.path), indent=2, sort_keys=True))


if __name__ == "__main__":
    sys.exit(main())
