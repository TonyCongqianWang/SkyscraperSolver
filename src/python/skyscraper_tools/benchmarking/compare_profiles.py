#!/usr/bin/env python3
"""Compare the CLI's compiler profiles (``make PROFILE=...``).

Each profile is built into its own object directory by the Makefile. Every
binary then solves the same fixed workloads in ``--stdin`` mode, and the
tool records, per profile:

- a correctness signature (solutions and nodes of every instance), checked
  against the first profile, which should be ``baseline``;
- with ``--control``, the same for ``control``, a byte-identical copy of the
  first profile's binary: its differences are measurement noise;
- user CPU time per workload, from interleaved rounds (the profile order
  rotates every round; --pin fixes the CPU), as the median and as per-round
  ratios to the reference;
- CPU time per search node;
- parallel throughput: ``--parallel`` copies of the representative workload
  at once, in separate rounds after the single-process ones;
- with ``--cachegrind``, simulated instruction counts and cache misses on a
  small workload (valgrind, with a fixed cache geometry);
- binary size and an IPA summary: clone symbols and the instructions that
  still read the static default parameter object.

With ``--library``, it also times the Python interface's native_fixed
(compiled default parameters) and native_tunable (instance-owned parameter
copy) libraries on the same workloads, split into setup and solve time
(timing=True). The reference set ("baseline", default flags) and each
``--library-build NAME=FLAGS`` set (extra compiler flags) are built into
their own directories under the work directory.

The workloads use only even lines of benchmarkSet7 and benchmarkSet8 (the
odd lines stay free for training, for example for profile-guided
optimisation) and odd lines of benchmarkSet9.

    python -m skyscraper_tools.benchmarking.compare_profiles \\
        --profiles baseline,x86-64-v3 --control --rounds 5 --pin 1,0,2,3 \\
        --output scratch/profiles.json

Measurement takes roughly 20 seconds per profile and round on a current
x86-64 machine, plus a few seconds per profile and round with --parallel;
cachegrind adds a few seconds per profile.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import time

from skyscraper_tools.repository import ROOT

SETS = ROOT / "benchmark_sets"
NAME = "skyscraper_solver"
# Enumeration puzzles: benchmarkSet8_subset30 entries on even lines of
# benchmarkSet8 that each take under 2 s.
ENUM_LINES = (3004, 7390, 5956, 2388, 2540, 5518, 6574, 7098, 7660, 4906)
CLONE = re.compile(r"\.(constprop|isra|part|cold|lto_priv)\.")


def _lines(name):
    return [line for line in (SETS / name).read_text().splitlines() if line.strip()]


def _every_other(lines, odd):
    """1-based odd (odd=True) or even lines."""
    return lines[0::2] if odd else lines[1::2]


def workloads():
    """name -> (max_solutions, lines)."""
    set7, set8 = _lines("benchmarkSet7.txt"), _lines("benchmarkSet8.txt")
    easy = (_lines("benchmarkSet7_easy500.txt") * 10 + _lines("benchmarkSetInfeasible7.txt")
            + _lines("benchmarkSetInfeasible8.txt"))
    return {
        "representative": (2, _every_other(set7, False) + _every_other(set8, False)),
        "heldout9": (2, _every_other(_lines("benchmarkSet9.txt"), True)),
        "enumerate": (0, [set8[i - 1] for i in ENUM_LINES]),
        "easy": (2, easy),
    }


CONTROL = "control"
_control_path = None  # the --control copy


def binary(profile):
    if profile == CONTROL:
        return _control_path
    return ROOT / f"{NAME}_{profile}"


def make(*args):
    subprocess.run(["make", "-s", "--no-print-directory", *args], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL)


def build(profiles, jobs):
    for profile in profiles:
        make(f"-j{jobs}", f"PROFILE={profile}")


def parse(output):
    """[(solutions, nodes)] per instance."""
    rows, solutions, nodes = [], None, None
    for line in output.splitlines():
        if line.startswith("Solutions found:"):
            solutions = int(line.split(":")[1])
        elif line.startswith("Nodes visited:"):
            nodes = int(line.split(":")[1])
        elif line.startswith("--- END_OF_INSTANCE"):
            rows.append((solutions, nodes))
            solutions = nodes = None
    return rows


PIN_CPUS = None  # set by --pin: CPUs for the timed processes


def _pin(index):
    """preexec_fn pinning a child to one CPU of PIN_CPUS, or None."""
    if not PIN_CPUS:
        return None
    cpu = PIN_CPUS[index % len(PIN_CPUS)]
    return lambda: os.sched_setaffinity(0, {cpu})


def run(path, stdin_path, max_solutions):
    """(user CPU seconds, wall seconds, rows) of one --stdin run."""
    with open(stdin_path, "rb") as stdin:
        start = time.perf_counter()
        proc = subprocess.Popen([str(path), "--stdin", "-s", str(max_solutions)],
                                stdin=stdin, stdout=subprocess.PIPE, preexec_fn=_pin(0))
        output = proc.stdout.read()
        _, status, usage = os.wait4(proc.pid, 0)
        wall = time.perf_counter() - start
        proc.returncode = os.waitstatus_to_exitcode(status)
    if proc.returncode:
        raise RuntimeError(f"{path} exited with {proc.returncode}")
    return usage.ru_utime, wall, parse(output.decode())


def signature(rows):
    digest = hashlib.sha256(repr(rows).encode()).hexdigest()[:16]
    return f"{len(rows)}:{sum(s for s, _ in rows)}:{sum(n for _, n in rows)}:{digest}"


def parallel(path, stdin_path, max_solutions, copies):
    """Puzzles per wall second with `copies` processes on the same input."""
    start = time.perf_counter()
    procs = []
    for index in range(copies):
        stdin = open(stdin_path, "rb")
        procs.append((subprocess.Popen([str(path), "--stdin", "-s", str(max_solutions)],
                                       stdin=stdin, stdout=subprocess.DEVNULL,
                                       preexec_fn=_pin(index)), stdin))
    for proc, stdin in procs:
        if proc.wait():
            raise RuntimeError(f"{path} exited with {proc.returncode}")
        stdin.close()
    return time.perf_counter() - start


CACHEGRIND = {
    "I refs": "instructions", "I1  misses": "i1_misses", "LLi misses": "lli_misses",
    "D refs": "data_refs", "D1  misses": "d1_misses", "LLd misses": "lld_misses",
}


# A fixed simulated cache (32 KiB 8-way L1s, 8 MiB 16-way last level):
# valgrind otherwise copies the host's caches, which change with the machine
# a cloud VM runs on, and with them the miss counts.
CACHE_GEOMETRY = ("--I1=32768,8,64", "--D1=32768,8,64", "--LL=8388608,16,64")


def cachegrind(path, stdin_path, max_solutions):
    with open(stdin_path, "rb") as stdin:
        proc = subprocess.run(["valgrind", "--tool=cachegrind", "--cache-sim=yes",
                               *CACHE_GEOMETRY, "--cachegrind-out-file=/dev/null", str(path),
                               "--stdin",
                               "-s", str(max_solutions)], stdin=stdin,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
    result = {}
    for line in proc.stderr.decode().splitlines():
        body = line.split("==", 2)[-1].strip()
        for label, key in CACHEGRIND.items():
            if body.startswith(label + ":"):
                result[key] = int(body.split(":")[1].split()[0].replace(",", ""))
    return result


def static_summary(path):
    """Binary sizes, clone symbols and reads of g_default_params."""
    text, data, bss = map(int, subprocess.run(["size", str(path)], capture_output=True, text=True,
                                              check=True).stdout.splitlines()[1].split()[:3])
    symbols = subprocess.run(["nm", "-S", str(path)], capture_output=True, text=True,
                             check=True).stdout.splitlines()
    functions = [line.split()[-1] for line in symbols if line.split()[-2:-1] in (["t"], ["T"])]
    params = next((line.split() for line in symbols if line.endswith(" g_default_params")), None)
    reads = None
    if params:
        low, size = int(params[0], 16), int(params[1], 16)
        disassembly = subprocess.run(["objdump", "-d", "--no-show-raw-insn", str(path)],
                                     capture_output=True, text=True, check=True).stdout
        reads = 0
        for match in re.finditer(r"# ([0-9a-f]+) <", disassembly):
            if low <= int(match.group(1), 16) < low + size:
                reads += 1
    return {"file_bytes": path.stat().st_size, "text": text, "data": data, "bss": bss,
            "functions": len(functions), "clones": sum(bool(CLONE.search(f)) for f in functions),
            "default_param_reads": reads}


def _rotated(profiles, round_index):
    shift = round_index % len(profiles)
    return profiles[shift:] + profiles[:shift]


def measure(profiles, work_dir, loads, rounds, copies, use_cachegrind):
    """Single-process rounds first, then the parallel rounds: a parallel run
    slows the single-process run that follows it, so mixing them biases
    whichever profile comes next."""
    results = {p: {"static": static_summary(binary(p)), "cpu": {}, "wall": {}, "signature": {},
                   "nodes": {}} for p in profiles}
    for round_index in range(rounds):
        for profile in _rotated(profiles, round_index):
            for name, (max_solutions, _) in loads.items():
                cpu, wall, rows = run(binary(profile), work_dir / f"{name}.txt", max_solutions)
                entry = results[profile]
                entry["cpu"].setdefault(name, []).append(cpu)
                entry["wall"].setdefault(name, []).append(wall)
                if entry["signature"].setdefault(name, signature(rows)) != signature(rows):
                    raise RuntimeError(f"{profile} changed its results on {name}")
                entry["nodes"][name] = sum(n for _, n in rows)
        print(f"round {round_index + 1}/{rounds} done", file=sys.stderr, flush=True)
    for round_index in range(rounds if copies > 1 else 0):
        for profile in _rotated(profiles, round_index):
            wall = parallel(binary(profile), work_dir / "representative.txt",
                            loads["representative"][0], copies)
            results[profile].setdefault("parallel_wall", []).append(wall)
        print(f"parallel round {round_index + 1}/{rounds} done", file=sys.stderr, flush=True)
    if use_cachegrind:
        for profile in profiles:
            results[profile]["cachegrind"] = cachegrind(binary(profile), work_dir / "tiny.txt", 2)
            print(f"cachegrind {profile} done", file=sys.stderr, flush=True)
    return results


LIBRARY_VARIANTS = ("native_fixed", "native_tunable")
LIBRARY_BUILD_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")


def _batches(lines):
    """{size: uint8 clue array} from CLI puzzle lines (clues only)."""
    import numpy as np
    by_size = {}
    for line in lines:
        values = [int(v) for v in line.strip().strip('"').split()]
        by_size.setdefault(len(values) // 4, []).append(values)
    return {size: np.array(rows, dtype=np.uint8) for size, rows in by_size.items()}


def library_timing(library_dirs, loads, rounds):
    """{build/variant: {workload: {setup_ns, solve_ns, signature}}}, medians over rounds."""
    from skyscraper_native import Solver
    batches = {name: (limit, _batches(lines)) for name, (limit, lines) in loads.items()}
    solvers = {f"{build}/{variant}": Solver(variant, library_dir=directory)
               for build, directory in library_dirs.items() for variant in LIBRARY_VARIANTS}
    samples = {key: {} for key in solvers}
    keys = list(solvers)
    for round_index in range(rounds):
        for key in keys[round_index % len(keys):] + keys[:round_index % len(keys)]:
            for name, (limit, by_size) in batches.items():
                setup = solve = 0
                rows = []
                for size, clues in sorted(by_size.items()):
                    result = solvers[key].solve_batch(clues, size=size, max_solutions=limit,
                                                      timing=True)
                    for row in result.rows:
                        setup += row.setup_ns
                        solve += row.solve_ns
                        rows.append((row.solutions_found, row.nodes))
                entry = samples[key].setdefault(name, {"setup_ns": [], "solve_ns": []})
                entry["setup_ns"].append(setup)
                entry["solve_ns"].append(solve)
                current = signature(rows)
                if entry.setdefault("signature", current) != current:
                    raise RuntimeError(f"{key} changed its results on {name}")
        print(f"library round {round_index + 1}/{rounds} done", file=sys.stderr, flush=True)
    return {key: {name: {"setup_ns": statistics.median(entry["setup_ns"]),
                         "solve_ns": statistics.median(entry["solve_ns"]),
                         "signature": entry["signature"]} for name, entry in loads_.items()}
            for key, loads_ in samples.items()}


def library_report(timings):
    keys = list(timings)
    base = timings[keys[0]]
    names = list(base)
    print("| library | " + " | ".join(f"{n} setup ms / solve ms (solve vs first)" for n in names)
          + " | signatures |")
    print("|---" * (len(names) + 2) + "|")
    for key, entry in timings.items():
        cells = [f"{entry[n]['setup_ns'] / 1e6:.1f} / {entry[n]['solve_ns'] / 1e6:.1f}"
                 f" ({entry[n]['solve_ns'] / base[n]['solve_ns'] - 1:+.1%})" for n in names]
        same = all(entry[n]["signature"] == base[n]["signature"] for n in names)
        print(f"| {key} | " + " | ".join(cells) + " | " + ("same" if same else "DIFFERENT") + " |")


def paired_report(results, loads):
    """Per-round time ratios against the reference profile of the same round.

    Every round runs all profiles, so a ratio compares runs minutes apart at
    most; the spread over rounds shows how far a profile's difference is
    resolved. Parallel ratios compare throughput (higher is better)."""
    profiles = list(results)
    base = results[profiles[0]]
    names = list(loads) + (["parallel"] if "parallel_wall" in base else [])

    def series(entry, name):
        return entry["parallel_wall"] if name == "parallel" else entry["cpu"][name]

    print("| profile | " + " | ".join(f"{n}: median ratio [min, max]" for n in names) + " |")
    print("|---" * (len(names) + 1) + "|")
    for profile in profiles[1:]:
        cells = []
        for name in names:
            ratios = [b / c if name == "parallel" else c / b
                      for c, b in zip(series(results[profile], name), series(base, name))]
            cells.append(f"{statistics.median(ratios) - 1:+.1%} [{min(ratios) - 1:+.1%}, "
                         f"{max(ratios) - 1:+.1%}]")
        print(f"| {profile} | " + " | ".join(cells) + " |")


def report(results, loads, copies, tiny_nodes):
    profiles = list(results)
    base = results[profiles[0]]
    names = list(loads)
    print("| profile | " + " | ".join(f"{n} CPU s (vs base)" for n in names)
          + " | ns/node (repr.) | signatures |")
    print("|---" * (len(names) + 3) + "|")
    for profile, entry in results.items():
        cells = []
        for name in names:
            median = statistics.median(entry["cpu"][name])
            ratio = median / statistics.median(base["cpu"][name])
            cells.append(f"{median:.3f} ({ratio - 1:+.1%})")
        per_node = 1e9 * statistics.median(entry["cpu"]["representative"]) / entry["nodes"]["representative"]
        same = all(entry["signature"][n] == base["signature"][n] for n in names)
        print(f"| {profile} | " + " | ".join(cells) + f" | {per_node:.1f} | "
              + ("same" if same else "DIFFERENT") + " |")
    print()
    print(f"| profile | text bytes | file bytes | functions | clones | default-param reads"
          f" | {copies}x parallel puzzles/s | Ir/node | D1 miss/node | I1 miss/node |")
    print("|---" * 10 + "|")
    count = len(loads["representative"][1])
    for profile, entry in results.items():
        static = entry["static"]
        rate = (copies * count / statistics.median(entry["parallel_wall"])
                if "parallel_wall" in entry else float("nan"))
        grind = entry.get("cachegrind", {})
        per = (lambda key: f"{grind[key] / tiny_nodes:.1f}") if grind else (lambda key: "-")
        print(f"| {profile} | {static['text']} | {static['file_bytes']} | {static['functions']}"
              f" | {static['clones']} | {static['default_param_reads']} | {rate:.0f}"
              f" | {per('instructions')} | {per('d1_misses')} | {per('i1_misses')} |")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profiles", default="baseline,x86-64-v3",
                        help="comma-separated Makefile profiles; the first is the reference")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--parallel", type=int, default=os.cpu_count() or 1,
                        help="copies for the throughput run (1 disables it)")
    parser.add_argument("--control", action="store_true",
                        help="also time a byte-identical copy of the first profile")
    parser.add_argument("--cachegrind", action="store_true", help="also run valgrind cachegrind")
    parser.add_argument("--no-build", action="store_true", help="use the existing binaries")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--work-dir", type=Path, default=ROOT / "scratch" / "profiles")
    parser.add_argument("--output", type=Path, help="write the raw results as JSON")
    parser.add_argument("--pin", help="comma-separated CPUs: pin the single-process runs to the "
                        "first and the parallel copies to one each")
    parser.add_argument("--workloads", help="comma-separated subset of the workloads to time")
    parser.add_argument("--library", action="store_true",
                        help="time the Python interface's fixed and tunable libraries")
    parser.add_argument("--library-build", action="append", default=[], metavar="NAME=FLAGS",
                        help="also build and time libraries with these extra flags")
    parser.add_argument("--library-only", action="store_true", help="skip the CLI profiles")
    args = parser.parse_args(argv)
    profiles = [p for p in args.profiles.split(",") if p]
    if CONTROL in profiles:
        parser.error(f"{CONTROL!r} is reserved for --control")
    global PIN_CPUS
    PIN_CPUS = [int(cpu) for cpu in args.pin.split(",")] if args.pin else None
    if args.cachegrind and not shutil.which("valgrind"):
        parser.error("--cachegrind needs valgrind")
    args.work_dir.mkdir(parents=True, exist_ok=True)
    loads = workloads()
    for name, (_, lines) in loads.items():
        (args.work_dir / f"{name}.txt").write_text("\n".join(lines) + "\n")
    tiny = loads["representative"][1][:400]
    (args.work_dir / "tiny.txt").write_text("\n".join(tiny) + "\n")
    if args.workloads:
        keep = args.workloads.split(",")
        unknown = set(keep) - set(loads)
        if unknown or "representative" not in keep:
            parser.error(f"--workloads must include representative; unknown: {sorted(unknown)}")
        loads = {name: loads[name] for name in keep}
    if args.library or args.library_build or args.library_only:
        from skyscraper_native import build as native_build
        # Every library set, the baseline included, is built into its own
        # directory under the work directory: the package's shared build
        # directory may be missing or hold libraries built with other flags.
        builds = {"baseline": ""}
        for spec in args.library_build:
            name, _, flags = spec.partition("=")
            # A plain file-name component, so the name selects exactly one
            # directory (no separators, "..", or other path syntax).
            if not LIBRARY_BUILD_NAME.fullmatch(name) or name in builds:
                parser.error("--library-build needs a new NAME of letters, digits, '.', '_', "
                             f"'+' or '-', other than baseline: {spec!r}")
            builds[name] = flags
        library_dirs = {name: args.work_dir / f"lib_{name}" for name in builds}
        # Different names could still share a directory on a case-insensitive
        # file system; never let one set overwrite another.
        resolved = {}
        for name, directory in library_dirs.items():
            key = os.path.normcase(str(directory.resolve()))
            if key in resolved:
                parser.error(f"--library-build names {resolved[key]!r} and {name!r} "
                             "share an output directory")
            resolved[key] = name
        for name, flags in builds.items():
            if not args.no_build:
                native_build.build(library_dirs[name], cflags=flags)
            elif not all((library_dirs[name] / (variant + native_build.SUFFIX)).exists()
                         for variant in LIBRARY_VARIANTS):
                parser.error(f"--no-build: no {name} libraries in {library_dirs[name]}")
        timings = library_timing(library_dirs, loads, args.rounds)
        if args.output:
            library_output = args.output.with_name(args.output.stem + "_library.json")
            library_output.write_text(json.dumps(timings, indent=1))
        library_report(timings)
        print()
        if args.library_only:
            return
    if not args.no_build:
        build(profiles, args.jobs)
    if args.control:
        global _control_path
        _control_path = args.work_dir / f"{NAME}_{CONTROL}"
        shutil.copy2(binary(profiles[0]), _control_path)
        profiles.insert(1, CONTROL)
    tiny_nodes = sum(n for _, n in run(binary(profiles[0]), args.work_dir / "tiny.txt", 2)[2])
    results = measure(profiles, args.work_dir, loads, args.rounds, args.parallel, args.cachegrind)
    if args.output:
        args.output.write_text(json.dumps({"profiles": results, "tiny_nodes": tiny_nodes,
                                           "parallel": args.parallel}, indent=1))
    report(results, loads, args.parallel, tiny_nodes)
    if args.rounds > 1 and len(profiles) > 1:
        print()
        paired_report(results, loads)


if __name__ == "__main__":
    main()
