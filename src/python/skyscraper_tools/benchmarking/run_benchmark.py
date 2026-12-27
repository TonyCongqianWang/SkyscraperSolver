"""Benchmark the solver on the puzzle databases (puzzle_bank/tuning_data) or
on plaintext puzzle files.

Input: by default every puzzle of the `benchmark` split in le7.sqlite,
s8.sqlite and s9.sqlite runs, size by size. --size keeps some sizes, --split
picks the train or val split instead, and --db names other database files.
--plaintext-file reads plaintext files instead (one puzzle per line, quoted
clues and optionally quoted givens, like the sets in puzzle_bank/archive);
their lines run as they are, without the deduplication of the legacy runner.
--limit takes the first N puzzles of each size (of each size in each file;
database: by square, then mask, and the squares are shuffled), --sample N a
uniform random sample of N, seeded by --seed.

The solver looks for up to two solutions by default (-s 2): it finds one
and proves or refutes that it is unique. --max-solutions N changes the
limit, and --all-sols enumerates every solution (-s 0). The summary counts
the unique puzzles (not with -s 1, which cannot tell). An instance that
reports no solution or an error is listed apart from the statistics, and
the run exits with status 1: every database puzzle has its generator square
as a solution.

Engines: `native` (the default) solves batches through the Python interface
(skyscraper_native, variant native_fixed; build it with
`python -m skyscraper_native.build`), and an instance's time is the time the
solver reports for it (setup and search). `cli` sends each puzzle to the CLI
binary (one --stdin process, or one process each with --no-use-stdin), and
an instance's time is the wall time of that round trip. -c, -f and
--no-use-stdin select the cli engine.

--time-limit stops the run, also in the middle of a puzzle, and Ctrl-C does
the same; the summary then covers the instances that finished and names the
one that was cut short.

Output: stdout gets a progress line every --print-time-period (default 60s)
and the summary. The output file (-o) starts with "# " comment lines (the
solver and sizes), then a header row and one tab-separated row per instance
(size, ref, seconds, solutions and the search counts; ref is
square_id/mask or file:line), with a "# Size N" line before each input's
rows, and ends with the summary as "# " lines. --solver-output FILE saves
each instance's full solver output (counts, solution grids, and the domains
with --all-sols, as the CLI prints them) after its ref and input line; FILE
"-" prints it to stdout.

    python -m skyscraper_tools.benchmarking.run_benchmark [--size N ...] \\
        [--split benchmark|train|val] [--db FILE ... | --plaintext-file FILE ...] \\
        [--limit N | --sample N] [--max-solutions N | --all-sols] \\
        [--engine native|cli] [-o OUTPUT] [--solver-output FILE|-] [--time-limit 1h]
"""
import argparse
import ctypes
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np

from skyscraper_api.types import Puzzle
from skyscraper_tools.benchmarking.durations import format_time, parse_duration
from skyscraper_tools.puzzle_data import GROUPS, PuzzleDatabase
from skyscraper_tools.repository import ROOT
from skyscraper_tools.solver_output import SEARCH_COUNTS, read_count, read_search_counts

DATA_DIR = ROOT / "puzzle_bank" / "tuning_data"
DEFAULT_DATABASES = {group: DATA_DIR / f"{group}.sqlite" for group in ("le7", "s8", "s9")}
SPLIT_ALIASES = {"benchmark": "benchmark", "train": "train", "training": "train",
                 "val": "val", "validation": "val"}
END_MARKER = "--- END_OF_INSTANCE ---"
# The solver numbers the puzzles of its process, which are not those of the run.
START_MARKER = re.compile(r"--- INSTANCE \d+ ---\n")
ERROR_NUMBER = re.compile(r"^Error \(\d+\):")
PERCENTILES = (50, 90, 99, 99.9)
NATIVE_VARIANT = "native_fixed"
GRID_BYTES = 256 << 20   # cap on the grid buffer of one native batch (--solver-output)
POLL_SECONDS = 0.2       # how often a running native batch reports progress


class Stopped(Exception):
    """The time limit or Ctrl-C ended the run: outcomes finished before it,
    whether an instance was running then, and whether Ctrl-C did it."""

    def __init__(self, outcomes=(), running=False, interrupted=False):
        super().__init__()
        self.outcomes, self.running, self.interrupted = list(outcomes), running, interrupted


def puzzle_line(clues, givens):
    """A benchmark row the CLI reads: quoted clues, then quoted givens if any."""
    clue_text = f'"{" ".join(map(str, clues))}"'
    if givens is None or not np.any(givens):
        return clue_text
    return f'{clue_text} "{" ".join(map(str, givens))}"'


@dataclass
class Chunk:
    """Puzzles of one size: refs, clues (N, 4n) and givens (N, n*n), uint8."""
    refs: list
    clues: np.ndarray
    givens: np.ndarray

    def part(self, start, stop):
        return Chunk(self.refs[start:stop], self.clues[start:stop], self.givens[start:stop])


def pick(count, limit, sample, seed):
    """Indices to run out of count: all, the first `limit`, or `sample` random ones."""
    if sample is not None:
        return np.random.default_rng(seed).choice(count, size=min(sample, count), replace=False)
    return np.arange(count if limit is None else min(limit, count))


class DatabaseSource:
    def __init__(self, path, db, split, size, limit, sample, seed):
        self.path, self.db, self.split, self.size = path, db, split, size
        total = db.puzzle_count(split, size)
        if sample is not None:
            self.refs = db.sample(split, size, min(sample, total), np.random.default_rng(seed))
        else:
            self.refs = db.refs(split, size, 0, limit)
        self.description = f"{len(self.refs)} of {total} puzzles of the {split} split in {path}"

    def __len__(self):
        return len(self.refs)

    def chunks(self, batch_size):
        for start in range(0, len(self.refs), batch_size):
            batch = self.db.materialize(self.refs[start:start + batch_size])
            yield Chunk([f"{s}/{m}" for s, m in batch.refs.tolist()], batch.clues, batch.givens)


class FileSource:
    def __init__(self, path, name, size, rows, limit, sample, seed):
        self.path, self.name, self.size = path, name, size
        chosen = pick(len(rows), limit, sample, seed)
        self.rows = [rows[i] for i in chosen]
        self.description = f"{len(self.rows)} of {len(rows)} puzzles in {path}"

    def __len__(self):
        return len(self.rows)

    def chunks(self, batch_size):
        for start in range(0, len(self.rows), batch_size):
            rows = self.rows[start:start + batch_size]
            yield Chunk([f"{self.name}:{line}" for line, _ in rows],
                        np.array([p.clues for _, p in rows], dtype=np.uint8),
                        np.array([p.givens for _, p in rows], dtype=np.uint8))


def read_puzzle_file(path):
    """{size: [(line number, Puzzle)]} of a plaintext puzzle file."""
    by_size = {}
    with open(path) as handle:
        for number, text in enumerate(handle, start=1):
            if text.strip():
                try:
                    puzzle = Puzzle.from_line(text)
                except ValueError as error:
                    raise ValueError(f"{path}:{number}: {error}") from None
                by_size.setdefault(puzzle.size, []).append((number, puzzle))
    return by_size


def file_names(paths):
    """The name of each file in refs: its basename, or the path if basenames repeat."""
    names = [Path(p).name for p in paths]
    return [n if names.count(n) == 1 else str(p) for n, p in zip(names, paths)]


def default_databases(sizes):
    """The default database files that hold the requested sizes; error if one is missing."""
    paths = [path for group, path in DEFAULT_DATABASES.items()
             if sizes is None or set(GROUPS[group]) & sizes]
    missing = [str(path) for path in paths if not path.exists()]
    if missing:
        raise FileNotFoundError(f"missing puzzle database {', '.join(missing)} (pass --db, or "
                                "--size to skip it)")
    return paths


def plan_sources(args, sizes):
    """The sources to run, in size order (inputs in the order given within a size)."""
    sources = []
    try:
        if args.plaintext_file:
            for path, name in zip(args.plaintext_file, file_names(args.plaintext_file)):
                for size, rows in sorted(read_puzzle_file(path).items()):
                    if sizes is None or size in sizes:
                        sources.append(FileSource(path, name, size, rows,
                                                  args.limit, args.sample, args.seed))
        else:
            for path in args.db or default_databases(sizes):
                db = PuzzleDatabase(path)
                wanted = [n for n in db.sizes if sizes is None or n in sizes]
                if not wanted:
                    db.close()
                sources += [DatabaseSource(path, db, args.split, n, args.limit, args.sample,
                                           args.seed) for n in wanted]
        sources.sort(key=lambda source: source.size)
        found = {source.size for source in sources}
        if sizes is not None and sizes - found:
            raise ValueError(f"no input holds size {sorted(sizes - found)}")
        if not sum(len(source) for source in sources):
            raise ValueError("no puzzles to run")
    except BaseException:
        close_sources(sources)
        raise
    return sources


def close_sources(sources):
    for db in {id(s.db): s.db for s in sources if isinstance(s, DatabaseSource)}.values():
        db.close()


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


@dataclass
class Outcome:
    """One instance: seconds, solutions found, search counts (None when the
    instance failed), whether it failed, and (when kept) the solver output."""
    seconds: float
    solutions: int
    counts: dict
    error: bool
    output: str = None


class CliEngine:
    """Runs puzzles through the CLI: one --stdin process, or one process each."""

    def __init__(self, command, options, use_stdin, keep_output=False):
        self.keep_output = keep_output
        self.command = command
        self.options = shlex.split(options)
        self.use_stdin = use_stdin
        self.description = " ".join([command] + self.options)
        self.process = None
        self.killed = False
        self.reported = False  # the first exit during a puzzle was printed
        if use_stdin:
            self._start()

    def _start(self):
        args = self.options + ([] if "--stdin" in self.options else ["--stdin"])
        # stderr joins stdout: an unread stderr pipe fills up and blocks the solver.
        self.process = subprocess.Popen([self.command] + args, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, bufsize=1)
        self.killed = False

    def _kill(self):
        self.killed = True
        self.process.kill()

    def _solve_line(self, line, deadline):
        """(output, seconds, crashed) of one puzzle; Stopped at the deadline."""
        left = None if deadline is None else max(deadline - time.time(), 0.001)
        start = time.perf_counter()
        if not self.use_stdin:
            try:
                done = subprocess.run([self.command] + self.options + shlex.split(line),
                                      stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                      timeout=left)
            except subprocess.TimeoutExpired:
                raise Stopped(running=True) from None
            except KeyboardInterrupt:
                raise Stopped(running=True, interrupted=True) from None
            return done.stdout + done.stderr, time.perf_counter() - start, False
        timer = None if left is None else threading.Timer(left, self._kill)
        if timer:
            timer.start()
        out = []
        try:
            self.process.stdin.write(line + "\n")
            self.process.stdin.flush()
            while True:
                text = self.process.stdout.readline()
                if not text or END_MARKER in text:
                    break
                if not START_MARKER.fullmatch(text):
                    out.append(ERROR_NUMBER.sub("Error:", text))
        except KeyboardInterrupt:
            self._kill()
            raise Stopped(running=True, interrupted=True) from None
        except BrokenPipeError:
            self.killed = self.killed or deadline is not None and time.time() >= deadline
            out.append(self.process.stdout.read())  # why it exited
            text = ""
        finally:
            if timer:
                timer.cancel()
        seconds = time.perf_counter() - start
        if text:
            return "".join(out), seconds, False
        self.process.wait()
        if self.killed:
            raise Stopped(running=True)
        if self.process.returncode == -signal.SIGINT:   # Ctrl-C reached the solver first
            raise Stopped(running=True, interrupted=True)
        # The solver died on this puzzle: report it and start a new process.
        code = self.process.returncode
        self._close_process()
        self._start()
        if not self.reported:
            self.reported = True
            print(f"Error: the solver exited with status {code}\n{''.join(out)}".rstrip(),
                  file=sys.stderr)
        return "".join(out) + f"Error: solver exited with status {code}\n", seconds, True

    def solve(self, chunk, deadline, tick):
        """Outcomes of the chunk's puzzles in order; Stopped at the deadline or Ctrl-C."""
        outcomes = []
        for clues, givens in zip(chunk.clues, chunk.givens):
            if deadline is not None and time.time() >= deadline:
                raise Stopped(outcomes)
            try:
                output, seconds, crashed = self._solve_line(puzzle_line(clues, givens), deadline)
            except Stopped as stop:
                raise Stopped(outcomes, stop.running, stop.interrupted) from None
            solutions = read_count(output, "Solutions found")
            error = crashed or not solutions
            outcomes.append(Outcome(seconds, solutions or 0,
                                    {n: None for n in SEARCH_COUNTS} if error
                                    else read_search_counts(output),
                                    error, output if self.keep_output else None))
            tick(len(outcomes))
        return outcomes

    def _close_process(self):
        for stream in (self.process.stdin, self.process.stdout):
            try:
                stream.close()
            except OSError:
                pass

    def close(self):
        if self.process is not None:
            self._close_process()
            self.process.terminate()
            self.process.wait()


class NativeEngine:
    """Solves batches through the Python interface; times are the solver's own."""

    def __init__(self, max_solutions, keep_output=False, variant=NATIVE_VARIANT):
        from skyscraper_native import Solver
        from skyscraper_native.runner import BUILD_COMMAND
        try:
            self.solver = Solver(variant)
        except OSError as error:
            raise RuntimeError(f"cannot load the {variant} library ({error}); "
                               f"build it with {BUILD_COMMAND}") from None
        self.max_solutions = max_solutions
        self.keep_output = keep_output
        self.description = f"skyscraper_native {variant} (Python interface), -s {max_solutions}"

    def solve(self, chunk, deadline, tick):
        """Outcomes of the chunk's puzzles in order; Stopped at the deadline or Ctrl-C."""
        rows = len(chunk.refs)
        if self.keep_output:  # the grid buffer holds max(1, s) grids per row
            size = chunk.clues.shape[1] // 4
            rows = max(1, min(rows, GRID_BYTES // (max(1, self.max_solutions) * size * size)))
        outcomes = []
        for start in range(0, len(chunk.refs), rows):
            done, running, interrupted = self._solve_part(
                chunk.part(start, start + rows), deadline, lambda n: tick(len(outcomes) + n))
            outcomes += done
            if interrupted or len(done) < min(rows, len(chunk.refs) - start):
                raise Stopped(outcomes, running, interrupted)
        return outcomes

    def _solve_part(self, chunk, deadline, tick):
        from skyscraper_native import Cancellation, Status
        if deadline is not None and time.time() >= deadline:
            return [], False, False
        token, progress, box = Cancellation(), ctypes.c_size_t(), {}
        interrupted = False
        keep = self.keep_output
        givens = chunk.givens if chunk.givens.any() else None

        def work():
            try:
                box["result"] = self.solver.solve_batch(
                    chunk.clues, givens=givens, max_solutions=self.max_solutions, timing=True,
                    cancellation=token, progress=progress, grids=keep,
                    domains=keep and self.max_solutions == 0)
            except BaseException as error:   # re-raised in the calling thread
                box["error"] = error

        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        try:
            while worker.is_alive():
                worker.join(POLL_SECONDS if deadline is None
                            else max(0.0, min(POLL_SECONDS, deadline - time.time())))
                if deadline is not None and time.time() >= deadline:
                    token.request_stop()
                tick(progress.value)
        except KeyboardInterrupt:
            interrupted = True
            token.request_stop()
            worker.join()
        if "error" in box:
            raise box["error"]
        result = box["result"]
        outcomes, running = [], False
        for index, row in enumerate(result.rows[:result.processed]):
            if row.status == Status.CANCELLED:
                running = True
                break
            ok = row.status in (Status.COMPLETE, Status.LIMIT) and row.solutions_found > 0
            output = None
            if keep:
                output = (cli_output(result, index, self.max_solutions) if ok
                          else f"Error: status {Status(row.status).name}, "
                               f"{row.solutions_found} solutions\n")
            outcomes.append(Outcome(
                (row.setup_ns + row.solve_ns) / 1e9, row.solutions_found,
                {name: getattr(row, name) if ok else None for name in SEARCH_COUNTS},
                not ok, output))
        tick(len(outcomes))
        return outcomes, running, interrupted

    def close(self):
        pass


def cli_output(result, index, max_solutions):
    """One native result row as the CLI prints it (print_solver_result)."""
    row, size = result.rows[index], result.size
    lines = [f"Max solutions: {max_solutions}", f"Solutions found: {row.solutions_found}",
             f"Nodes visited: {row.nodes}", f"Clue checks: {row.clue_checks}",
             f"Cells checked: {row.cells_checked}"]
    grids = result.solution_grids(index)
    cells, found = size * size, row.solutions_found
    shown = 0
    while shown < min(found, row.stored) and (shown < max_solutions or shown == 0):
        grid = grids[shown * cells:(shown + 1) * cells]
        lines += [" ".join(str(v) for v in grid[r * size:(r + 1) * size]) for r in range(size)]
        if shown < found - 1 and shown + 1 < max_solutions:
            lines.append("")
        shown += 1
    if max_solutions == 0 and found > 0:
        masks = result.solution_domains(index)
        lines += ["", "Domains:"]
        for r in range(size):
            lines.append("".join(
                " " + "".join(str(d + 1) if masks[r * size + c] >> d & 1 else "."
                              for d in range(size))
                for c in range(size)))
    return "\n".join(lines) + "\n"


@dataclass
class SizeStats:
    """What one size's instances took. Failed instances stay out of the
    time and count distributions."""
    ran: int = 0
    times: list = field(default_factory=list)
    counts: dict = field(default_factory=lambda: {name: [] for name in SEARCH_COUNTS})
    slowest: list = field(default_factory=list)   # (seconds, ref, line)
    failed: list = field(default_factory=list)    # (ref, line)
    planned: int = 0
    unique: int = 0     # instances that report exactly one solution

    def add(self, outcome, ref, clues, givens, keep):
        self.ran += 1
        if outcome.error:
            self.failed.append((ref, puzzle_line(clues, givens)))
            return
        self.times.append(outcome.seconds)
        for name, value in outcome.counts.items():
            if value is not None:
                self.counts[name].append(value)
        if outcome.solutions == 1:
            self.unique += 1
        if keep > 0 and (len(self.slowest) < keep or outcome.seconds > self.slowest[-1][0]):
            self.slowest.append((outcome.seconds, ref, puzzle_line(clues, givens)))
            self.slowest = sorted(self.slowest, reverse=True)[:keep]


def merge(stats):
    total = SizeStats()
    for one in stats:
        total.ran += one.ran
        total.times += one.times
        for name in SEARCH_COUNTS:
            total.counts[name] += one.counts[name]
        total.slowest += one.slowest
        total.failed += one.failed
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


def summary_lines(title, stats, keep, max_solutions):
    lines = [f"== {title}: {stats.ran} / {stats.planned} instances =="]
    if not stats.ran:
        return lines
    solved = len(stats.times)
    if max_solutions == 1:  # one solution says nothing about uniqueness
        lines.append(f"Solved: {solved} | none or error: {len(stats.failed)}")
    else:
        lines.append(f"Unique: {stats.unique} | more than one: {solved - stats.unique} | "
                     f"none or error: {len(stats.failed)}")
    if stats.times:
        lines.append("Time (ms): "
                     + distribution(np.asarray(stats.times) * 1e3, lambda v: f"{v:.3f}"))
    for name, label in SEARCH_COUNTS.items():
        if stats.counts[name]:
            lines.append(f"{label}: " + distribution(stats.counts[name], show_count))
    if stats.failed:
        lines.append(f"NO SOLUTION OR ERROR: {len(stats.failed)} instances")
        lines += [f"  {ref}: {line}" for ref, line in stats.failed[:20]]
    if keep > 0 and stats.times:
        lines.append(f"Slowest {min(keep, len(stats.times))}:")
        for seconds, ref, line in sorted(stats.slowest, reverse=True)[:keep]:
            lines.append(f"  {seconds * 1e3:10.3f} ms  {ref}: {line}")
    return lines


def solution_limit(args):
    return 0 if args.all_sols else args.max_solutions


def make_engine(args):
    limit = solution_limit(args)
    keep = args.solver_output is not None
    if args.engine == "native":
        return NativeEngine(limit, keep)
    options = f"-s {limit} {args.options}".strip()
    return CliEngine(resolve_command(args.command), options, args.use_stdin, keep)


def run(args):
    sizes = set(args.size) if args.size else None
    for path in (args.output, args.solver_output):
        if path and path != "-" and os.path.exists(path):
            raise FileExistsError(f"output file {path} already exists")
    time_limit = parse_duration(args.time_limit)
    print_period = parse_duration(args.print_time_period)
    sources = plan_sources(args, sizes)
    engine = out = solver_out = None
    try:
        engine = make_engine(args)
        out = open(args.output, "w") if args.output else None
        if args.solver_output == "-":
            solver_out = sys.stdout
        elif args.solver_output:
            solver_out = open(args.solver_output, "w")
        return benchmark(args, sources, engine, out, solver_out, time_limit, print_period)
    finally:
        if engine is not None:
            engine.close()
        for handle in (out, solver_out):
            if handle not in (None, sys.stdout):
                handle.close()
        close_sources(sources)


def benchmark(args, sources, engine, out, solver_out, time_limit, print_period):
    def emit(text):
        if out:
            out.write("".join(f"# {line}\n" for line in text.splitlines()) if text else "#\n")
            out.flush()
        print(text, flush=True)

    def record(size, current, chunk, outcomes):
        for i, outcome in enumerate(outcomes):
            ref = chunk.refs[i]
            current.add(outcome, ref, chunk.clues[i], chunk.givens[i], args.print_limit_summary)
            if solver_out:
                solver_out.write(f"Instance: {ref}\n"
                                 f"Input: {puzzle_line(chunk.clues[i], chunk.givens[i])}\n"
                                 f"{outcome.output}"
                                 f"Elapsed: {outcome.seconds * 1e3:.3f} ms\n\n")
            if out:
                out.write(f"{size}\t{ref}\t{outcome.seconds:.9f}\t{outcome.solutions}\t"
                          + "\t".join("" if outcome.counts.get(n) is None
                                      else str(outcome.counts[n]) for n in SEARCH_COUNTS)
                          + "\n")

    emit(f"Solver: {engine.description}")
    emit("Sizes: " + ", ".join(str(n) for n in sorted({source.size for source in sources})))
    if out:
        out.write("size\tref\tseconds\tsolutions\t" + "\t".join(SEARCH_COUNTS) + "\n")

    start_time, start_stamp = time.time(), datetime.now().strftime("%H:%M:%S")
    deadline = None if time_limit is None else start_time + time_limit
    progress = {"last": start_time}
    stats = {}
    for source in sources:
        stats.setdefault(source.size, SizeStats()).planned += len(source)
    stopped, cut = None, None
    try:
        for source in sources:
            current = stats[source.size]
            emit(f"Size {source.size}: {source.description}")
            for chunk in source.chunks(args.batch_size):
                base = current.ran

                def tick(done, size=source.size, current=current, base=base):
                    now = time.time()
                    if print_period and print_period > 0 and now - progress["last"] >= print_period:
                        progress["last"] = now
                        print(f"[{datetime.now():%H:%M:%S}] size {size}: {base + done}/"
                              f"{current.planned} | elapsed {format_time(now - start_time)}",
                              flush=True)

                try:
                    outcomes = engine.solve(chunk, deadline, tick)
                except Stopped as stop:
                    record(source.size, current, chunk, stop.outcomes)
                    stopped = stop
                    if stop.running:
                        cut = chunk.refs[len(stop.outcomes)]
                    break
                record(source.size, current, chunk, outcomes)
            if stopped:
                break
    except KeyboardInterrupt:   # between instances
        stopped = Stopped(interrupted=True)

    emit("")
    emit(f"Start: {start_stamp} | End: {datetime.now():%H:%M:%S} | "
         f"wall {format_time(time.time() - start_time)}")
    if stopped:
        reason = ("Interrupted" if stopped.interrupted
                  else f"Time limit reached ({format_time(time_limit)})")
        emit(f"*** {reason}: statistics cover only the instances that finished"
             + (f"; cut short: {cut}" if cut else "") + " ***")
    for size, one in stats.items():
        emit("\n".join(summary_lines(f"Size {size}", one, args.print_limit_summary,
                                     solution_limit(args))))
    if len(stats) > 1:
        emit("\n".join(summary_lines("All sizes", merge(stats.values()), args.print_limit_summary,
                                     solution_limit(args))))
    return 1 if any(one.failed for one in stats.values()) else 0


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--db", nargs="+", type=Path,
                        help="Puzzle database files (default: le7, s8 and s9 in "
                             "puzzle_bank/tuning_data)")
    source.add_argument("--plaintext-file", nargs="+", type=Path,
                        help="Plaintext puzzle files (one quoted puzzle per line) instead of "
                             "databases")
    parser.add_argument("--split", choices=sorted(SPLIT_ALIASES),
                        help="Database split to run (default: benchmark)")
    parser.add_argument("--size", nargs="+", type=int,
                        help="Sizes to run (default: every size in the input)")
    picking = parser.add_mutually_exclusive_group()
    picking.add_argument("--limit", type=int,
                         help="Run the first N puzzles of each size (in each file)")
    picking.add_argument("--sample", type=int,
                         help="Run N puzzles of each size (in each file), drawn uniformly "
                              "without replacement")
    parser.add_argument("--seed", type=int, default=0, help="Seed of --sample (default: 0)")
    limit = parser.add_mutually_exclusive_group()
    limit.add_argument("--max-solutions", "-s", type=int, default=2,
                       help="Solutions to look for (default: 2, which finds one and proves or "
                            "refutes uniqueness)")
    limit.add_argument("--all-sols", action="store_true",
                       help="Enumerate all solutions (-s 0)")
    parser.add_argument("--engine", choices=("native", "cli"), default=None,
                        help="native: batches through the Python interface (default); "
                             "cli: the CLI binary (the default when -c, -f or --no-use-stdin "
                             "is given)")
    parser.add_argument("-f", "--options", default="",
                        help="Extra arguments for another solver binary given with -c "
                             "(cli; not -s or --stdin). This CLI has no further options")
    parser.add_argument("-c", "--command", default=None,
                        help="CLI solver binary (cli; default: the repository's skyscraper_solver)")
    parser.add_argument("--no-use-stdin", action="store_false", dest="use_stdin",
                        help="Start one CLI process per instance instead of one --stdin "
                             "process (cli)")
    parser.add_argument("-o", "--output", help="Write per-instance rows and the summary here")
    parser.add_argument("--solver-output", metavar="FILE",
                        help="Save every instance's full solver output here ('-': stdout)")
    parser.add_argument("--time-limit", default=None,
                        help="Stop after this duration (e.g. 10m, 2h, 01:30:00)")
    parser.add_argument("--print-time-period", default="60s",
                        help="Progress line interval (default: 60s; 0 turns it off)")
    parser.add_argument("--print-limit-summary", default=10, type=int,
                        help="Slowest instances listed per size (default: 10)")
    parser.add_argument("--batch-size", default=10000, type=int,
                        help="Puzzles read and solved at a time")
    args = parser.parse_args(argv)
    cli_only = args.command is not None or args.options or not args.use_stdin
    if args.engine is None:
        args.engine = "cli" if cli_only else "native"
    elif args.engine == "native" and cli_only:
        parser.error("-c, -f and --no-use-stdin need --engine cli")
    if {"-s", "--stdin"} & set(shlex.split(args.options)):
        parser.error("set the solution limit with -s/--all-sols, not in -f")
    if args.plaintext_file and args.split:
        parser.error("--split applies to databases, not to --plaintext-file")
    args.split = SPLIT_ALIASES[args.split or "benchmark"]
    if args.max_solutions < 0:
        parser.error("--max-solutions must not be negative")
    for name in ("limit", "sample"):
        value = getattr(args, name)
        if value is not None and value < 1:
            parser.error(f"--{name} must be positive")
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    if args.output and args.solver_output and args.output == args.solver_output:
        parser.error("-o and --solver-output need different files")
    try:
        time_limit = parse_duration(args.time_limit)
        parse_duration(args.print_time_period)
    except ValueError as error:
        parser.error(str(error))
    if time_limit is not None and time_limit < 0:
        parser.error("--time-limit must not be negative")
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except (MemoryError, OverflowError):
        print("Error: not enough memory for this many solutions per puzzle; lower -s or use "
              "--engine cli"
              + (" and a new output file" if args.output or args.solver_output else ""),
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
