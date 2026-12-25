"""Benchmark the CLI solver on the puzzle databases (puzzle_bank/tuning_data).

By default every puzzle of the `benchmark` split in le7.sqlite, s8.sqlite and
s9.sqlite runs, size by size. --size keeps some sizes, --split picks the
train or val split instead, and --db names other database files. --limit
takes the first N puzzles of each size (by square, then mask; the squares
are shuffled), --sample N a uniform random sample of N, seeded by --seed.

The solver looks for up to two solutions by default (-s 2): it finds one
and proves or refutes that it is unique. --max-solutions N changes the
limit, and --all-sols enumerates every solution (-s 0). The summary counts
the unique puzzles. Every puzzle has its generator square as a solution, so
an instance that reports no solution is a solver error: it is listed, and
the run exits with status 1.

The output file (-o) holds one tab-separated row per instance (size,
square_id, mask, seconds, solutions and the search counts), followed by
the summary with every line starting with "# ".

    python -m skyscraper_tools.benchmarking.run_benchmark [--size N ...] \
        [--split benchmark|train|val] [--db FILE ...] [--limit N | --sample N] \
        [--max-solutions N | --all-sols] [-o OUTPUT] [--time-limit 1h]

The text-file sets in puzzle_bank/archive run with
skyscraper_tools.benchmarking.legacy.run_benchmark.
"""
import argparse
import os
import shlex
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np

from skyscraper_tools.benchmarking.durations import format_time, parse_duration
from skyscraper_tools.puzzle_data import PuzzleDatabase
from skyscraper_tools.repository import ROOT
from skyscraper_tools.solver_output import SEARCH_COUNTS, read_count, read_search_counts

DATA_DIR = ROOT / "puzzle_bank" / "tuning_data"
DEFAULT_DATABASES = [DATA_DIR / f"{group}.sqlite" for group in ("le7", "s8", "s9")]
SPLIT_ALIASES = {"benchmark": "benchmark", "train": "train", "training": "train",
                 "val": "val", "validation": "val"}
END_MARKER = "--- END_OF_INSTANCE ---"
PERCENTILES = (50, 90, 99, 99.9)


def puzzle_line(clues, givens):
    """A benchmark row the CLI reads: quoted clues, then quoted givens if any."""
    clue_text = f'"{" ".join(map(str, clues))}"'
    if not np.any(givens):
        return clue_text
    return f'{clue_text} "{" ".join(map(str, givens))}"'


def puzzle_refs(db, split, size, limit=None, sample=None, seed=0):
    """The refs of split/size to run: all, the first `limit`, or `sample` random ones."""
    total = db.puzzle_count(split, size)
    if sample is not None:
        return db.sample(split, size, min(sample, total), np.random.default_rng(seed))
    return db.refs(split, size, 0, limit)


def iter_puzzles(db, refs, batch_size):
    """(square_id, mask, line) for refs, materialized batch by batch."""
    for start in range(0, len(refs), batch_size):
        batch = db.materialize(refs[start:start + batch_size])
        for ref, clues, givens in zip(batch.refs, batch.clues, batch.givens):
            yield int(ref[0]), int(ref[1]), puzzle_line(clues, givens)


def resolve_command(command):
    """The solver binary: the repository build by default, else as given or on PATH."""
    if command is None:
        built = ROOT / "skyscraper_solver"
        if built.exists():
            return str(built)
        command = "skyscraper_solver"
    found = shutil.which(command)
    if found:
        return found
    if os.path.exists(command):
        return os.path.abspath(command)
    raise FileNotFoundError(f"solver {command!r} not found (build it with make)")


class Solver:
    """Runs puzzles through the CLI: one --stdin process, or one process each."""

    def __init__(self, command, options, use_stdin):
        self.command = command
        self.options = shlex.split(options)
        self.process = None
        if use_stdin:
            args = self.options + ([] if "--stdin" in self.options else ["--stdin"])
            self.process = subprocess.Popen([command] + args, stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                            text=True, bufsize=1)

    def solve(self, line):
        """(output, seconds) of one puzzle line."""
        start = time.perf_counter()
        if self.process is None:
            done = subprocess.run([self.command] + self.options + shlex.split(line),
                                  capture_output=True, text=True)
            return done.stdout + done.stderr, time.perf_counter() - start
        try:
            self.process.stdin.write(line + "\n")
            self.process.stdin.flush()
        except BrokenPipeError:
            raise RuntimeError(f"solver exited: {self.process.stderr.read()}") from None
        out = []
        while True:
            text = self.process.stdout.readline()
            if not text:
                raise RuntimeError(f"solver exited on {line}: {self.process.stderr.read()}")
            if END_MARKER in text:
                break
            out.append(text)
        return "".join(out), time.perf_counter() - start

    def close(self):
        if self.process is not None:
            self.process.stdin.close()
            self.process.terminate()
            self.process.wait()


@dataclass
class SizeStats:
    """What one size's instances took."""
    times: list = field(default_factory=list)
    counts: dict = field(default_factory=lambda: {name: [] for name in SEARCH_COUNTS})
    slowest: list = field(default_factory=list)   # (seconds, square_id, mask, line)
    unsolved: list = field(default_factory=list)  # (square_id, mask, line)
    planned: int = 0
    unique: int = 0     # instances that report exactly one solution

    def add(self, seconds, counts, square_id, mask, line, keep):
        self.times.append(seconds)
        for name, value in counts.items():
            if value is not None:
                self.counts[name].append(value)
        if keep > 0:
            self.slowest.append((seconds, square_id, mask, line))
            if len(self.slowest) > 4 * keep:
                self.slowest = sorted(self.slowest, reverse=True)[:keep]


def merge(stats):
    total = SizeStats()
    for one in stats:
        total.times += one.times
        for name in SEARCH_COUNTS:
            total.counts[name] += one.counts[name]
        total.slowest += one.slowest
        total.unsolved += one.unsolved
        total.planned += one.planned
        total.unique += one.unique
    return total


def show_count(value):
    return str(int(value)) if float(value).is_integer() else f"{value:.2f}"


def distribution(values, show):
    values = np.asarray(values, dtype=float)
    cells = [("Mean", values.mean()), ("Median", np.median(values))]
    cells += [(f"p{p:g}", np.percentile(values, p)) for p in PERCENTILES[1:]]
    cells += [("Max", values.max()), ("Total", values.sum())]
    return " | ".join(f"{name}: {show(value)}" for name, value in cells)


def summary_lines(title, stats, keep):
    lines = [f"== {title}: {len(stats.times)} / {stats.planned} instances =="]
    if not stats.times:
        return lines
    lines.append(f"Unique: {stats.unique} | more than one: "
                 f"{len(stats.times) - stats.unique - len(stats.unsolved)} | "
                 f"none: {len(stats.unsolved)}")
    lines.append("Time (ms): " + distribution(np.asarray(stats.times) * 1e3, lambda v: f"{v:.3f}"))
    for name, label in SEARCH_COUNTS.items():
        if stats.counts[name]:
            lines.append(f"{label}: " + distribution(stats.counts[name], show_count))
    if stats.unsolved:
        lines.append(f"NO SOLUTION (solver error): {len(stats.unsolved)} instances")
        lines += [f"  square {s} mask {m}: {line}" for s, m, line in stats.unsolved[:20]]
    if keep > 0:
        lines.append(f"Slowest {min(keep, len(stats.times))}:")
        for seconds, square_id, mask, line in sorted(stats.slowest, reverse=True)[:keep]:
            lines.append(f"  {seconds * 1e3:10.3f} ms  square {square_id} mask {mask}: {line}")
    return lines


def open_databases(paths, sizes):
    """[(path, db, size)] for the requested sizes, in size order; ValueError if one is missing."""
    plan = []
    for path in paths:
        db = PuzzleDatabase(path)
        wanted = [n for n in db.sizes if sizes is None or n in sizes]
        if not wanted:
            db.close()
            continue
        plan += [(path, db, n) for n in wanted]
    found = {n for _, _, n in plan}
    if sizes is not None and set(sizes) - found:
        raise ValueError(f"no database holds size {sorted(set(sizes) - found)}")
    return sorted(plan, key=lambda item: item[2])


def run(args):
    split = SPLIT_ALIASES[args.split]
    sizes = set(args.size) if args.size else None
    databases = args.db or [p for p in DEFAULT_DATABASES if p.exists()]
    if args.output and os.path.exists(args.output):
        print(f"Error: output file {args.output} already exists.", file=sys.stderr)
        return 2
    time_limit = parse_duration(args.time_limit)
    print_period = parse_duration(args.print_time_period)
    limit = 0 if args.all_sols else args.max_solutions
    options = f"-s {limit} {args.options}".strip()
    command = resolve_command(args.command)
    plan = open_databases(databases, sizes)

    out = open(args.output, "w") if args.output else None

    def emit(text, to_stdout=True):
        if out:
            out.write("".join(f"# {line}\n" for line in text.splitlines()) if text else "#\n")
            out.flush()
        if to_stdout:
            print(text, flush=True)

    emit(f"Solver: {command} {options}".rstrip())
    emit(f"Split: {split} | sizes: {', '.join(str(n) for _, _, n in plan)} | "
         f"databases: {', '.join(sorted({str(p) for p, _, _ in plan}))}")
    if out:
        out.write("size\tsquare_id\tmask\tseconds\tsolutions\t"
                  + "\t".join(SEARCH_COUNTS) + "\n")

    solver = Solver(command, options, args.use_stdin)
    start_time, start_stamp = time.time(), datetime.now().strftime("%H:%M:%S")
    last_print = start_time
    stats = {}
    stopped = False
    try:
        for path, db, size in plan:
            refs = puzzle_refs(db, split, size, args.limit, args.sample, args.seed)
            current = stats[size] = SizeStats(planned=len(refs))
            emit(f"Size {size}: {len(refs)} of {db.puzzle_count(split, size)} puzzles "
                 f"in {path}")
            for square_id, mask, line in iter_puzzles(db, refs, args.batch_size):
                if time_limit is not None and time.time() - start_time >= time_limit:
                    stopped = True
                    break
                output, seconds = solver.solve(line)
                counts = read_search_counts(output)
                solutions = read_count(output, "Solutions found")
                current.add(seconds, counts, square_id, mask, line, args.print_limit_summary)
                if not solutions:
                    current.unsolved.append((square_id, mask, line))
                elif solutions == 1:
                    current.unique += 1
                if out:
                    out.write(f"{size}\t{square_id}\t{mask}\t{seconds:.6f}\t{solutions}\t"
                              + "\t".join("" if counts[n] is None else str(counts[n])
                                          for n in SEARCH_COUNTS) + "\n")
                now = time.time()
                if print_period is not None and print_period > 0 and now - last_print >= print_period:
                    last_print = now
                    print(f"[{datetime.now():%H:%M:%S}] size {size}: {len(current.times)}/"
                          f"{current.planned} | elapsed {format_time(now - start_time)}",
                          flush=True)
            if stopped:
                break
    finally:
        solver.close()
        for db in {id(db): db for _, db, _ in plan}.values():
            db.close()

    emit("")
    emit(f"Start: {start_stamp} | End: {datetime.now():%H:%M:%S} | "
         f"wall {format_time(time.time() - start_time)}")
    if stopped:
        emit(f"*** Time limit reached ({format_time(time_limit)}): statistics cover only the "
             "instances that ran ***")
    for size, one in stats.items():
        emit("\n".join(summary_lines(f"Size {size}", one, args.print_limit_summary)))
    if len(stats) > 1:
        emit("\n".join(summary_lines("All sizes", merge(stats.values()), args.print_limit_summary)))
    if out:
        out.close()
    return 1 if any(one.unsolved for one in stats.values()) else 0


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", nargs="+", type=Path,
                        help="Puzzle database files (default: le7, s8 and s9 in "
                             "puzzle_bank/tuning_data)")
    parser.add_argument("--split", default="benchmark", choices=sorted(SPLIT_ALIASES),
                        help="Split to run (default: benchmark)")
    parser.add_argument("--size", nargs="+", type=int,
                        help="Sizes to run (default: every size in the databases)")
    pick = parser.add_mutually_exclusive_group()
    pick.add_argument("--limit", type=int, help="Run the first N puzzles of each size")
    pick.add_argument("--sample", type=int,
                      help="Run N puzzles of each size, drawn uniformly without replacement")
    parser.add_argument("--seed", type=int, default=0, help="Seed of --sample (default: 0)")
    limit = parser.add_mutually_exclusive_group()
    limit.add_argument("--max-solutions", "-s", type=int, default=2,
                       help="Solutions to look for (default: 2, which finds one and proves or "
                            "refutes uniqueness)")
    limit.add_argument("--all-sols", action="store_true",
                       help="Enumerate all solutions (-s 0)")
    parser.add_argument("-f", "--options", default="", help="Extra solver arguments")
    parser.add_argument("-c", "--command", default=None,
                        help="Solver binary (default: the repository's skyscraper_solver)")
    parser.add_argument("-o", "--output", help="Write per-instance rows and the summary here")
    parser.add_argument("--time-limit", default=None,
                        help="Stop after this duration (e.g. 10m, 2h, 01:30:00)")
    parser.add_argument("--print-time-period", default="60s",
                        help="Progress line interval (default: 60s; 0 turns it off)")
    parser.add_argument("--print-limit-summary", default=10, type=int,
                        help="Slowest instances listed per size (default: 10)")
    parser.add_argument("--no-use-stdin", action="store_false", dest="use_stdin",
                        help="Start one solver process per instance instead of one --stdin process")
    parser.add_argument("--batch-size", default=10000, type=int,
                        help="Puzzles materialized from the database at a time")
    args = parser.parse_args(argv)
    if args.max_solutions < 0:
        parser.error("--max-solutions must not be negative")
    for name in ("limit", "sample"):
        value = getattr(args, name)
        if value is not None and value < 1:
            parser.error(f"--{name} must be positive")
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    try:
        parse_duration(args.time_limit)
        parse_duration(args.print_time_period)
    except ValueError as error:
        parser.error(str(error))
    return args


def main(argv=None):
    return run(parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
