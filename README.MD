# Solver for the Skyscraper puzzle game

Originally created for the Rush01 project during the C Piscine at 42 Heilbronn, this C solver now focuses on constraint propagation, search heuristics, and performance optimization.

## Release v2.0.0

The solver core is rewritten. Checking whether a puzzle has a unique solution is
about 45 (size 5) to 150 times (size 9) as fast as in v1.0.0 for puzzles that have
one, and 55 to 860 times for random puzzles. Enumerating all
solutions also returns the values each cell can take. New are a Python package
with a common interface to this solver, Z3 and CP-SAT, and a native Python
interface that solves in batches. See the [release highlights](HISTORY.md#v200)
for all changes, including removed options and renamed counts.

## Play online

- [Play the Skyscrapers web game](https://tonycongqianwang.github.io/SkyscraperGameWeb/)
- [Try the C solver in your browser](https://tonycongqianwang.github.io/SkyscraperSolver/demo/) (WebAssembly)
- [Explore curated puzzles](https://tonycongqianwang.github.io/SkyscraperSolver/curated/)

An earlier [C#/.NET version](https://github.com/TonyCongqianWang/SkyscraperGame) is also available.

## Compilation and usage

Build with `make`:

```sh
make
```

Or compile directly (the CLI is every C file in these five directories; the
component lists are in [src/c/components.mk](src/c/components.mk)):

```sh
dirs="core parameters search_control instrumentation cli"
cc -Wall -Wextra -Werror -O3 -Iinclude $(for d in $dirs; do printf ' -Isrc/c/%s' "$d"; done) \
  -o skyscraper_solver $(for d in $dirs; do printf ' src/c/%s/*.c' "$d"; done)
```

Building the C solver needs only a C compiler and `make`, not Python.
`make norm` runs Norminette on the CLI's sources, and `make wasm` builds the
browser solver with Emscripten.
`make PROFILE=x86-64-v3` builds a faster, non-portable CLI for x86-64 CPUs
with AVX2 and BMI2 (2013 onwards) into its own object directory and binary;
the default flags are unchanged. See [docs/performance.md](docs/performance.md).

After every assignment the solver checks the clued lines it touched and removes
the candidates their clues rule out ([docs/line-support.md](docs/line-support.md)).

CI verifies all 20 puzzles in each Python solver dataset, including exhaustive and
finite-limit counts. `make test` runs the default verification suite.

`PYTHONPATH=src/python python -m skyscraper_tools.parameters write --set NAME=VALUE`
(`--set` is repeatable) generates the parameter files with the default of `NAME`
replaced, without changing `config/parameters.toml`; `make` then builds with it, and `make check-generated` reports the files as out of
date until `make generate` restores them. `NAME` may be a glob such as
`'SEL_FAILURE_WEIGHT_*'`. An unknown name, a glob without a match, an invalid
number and a value outside the parameter's `[min, max]` are errors; only
`--allow-out-of-bounds` admits the last.

Run the solver with a space-separated list of clues:

```sh
./skyscraper_solver "5 2 3 2 2 1 4 1 3 3 3 4 2 2 3 3 4 2 2 2 1 2 3 2 4 3 1 3"
```

Grids up to 9×9 are supported. Clues are ordered top (left to right), bottom (left to right), left (top to bottom), and right (top to bottom). Use `0` for an unspecified clue. An optional second space-separated argument supplies pre-filled grid values, with `0` for empty cells.

With `--stdin`, the solver reads one puzzle per line, with each argument in quotes. Only `-s` can be combined with it. The results are framed by numbered markers:

```
--- INSTANCE 1 ---
Max solutions: 1
Solutions found: 1
...
--- END_OF_INSTANCE ---
--- INSTANCE 2 ---
--- END_OF_INSTANCE ---
```

The puzzles are numbered from 1. Blank lines are skipped, but invalid lines count, also those longer than 4095 bytes. If a puzzle fails, there is nothing between its markers, the error on stderr names its number, such as `Error (2): Wrong puzzle constraints format.`, and the solver goes on with the next line. The exit status is 1 at the end if any puzzle failed.

The optional `-s <n_solutions>` flag controls solution enumeration. By default, the solver stops after the first solution. A positive value searches for up to that many solutions. `-s 0` enumerates and counts **all** solutions, retaining only the most recently found solution grid and displaying it in the normal CLI. Below it, `Domains:` lists the values that each cell has in at least one solution, one row of the grid per line. These are the smallest domains that keep every solution; they are left out if there is none. A dot stands for an excluded value: `1.3.` is a cell of a size 4 grid that is 1 or 3. The argument must be a nonnegative decimal integer within the supported unsigned 64-bit range. The solutions are kept in memory until the search ends. Room for them is made as they are found, so a high limit alone costs nothing. If there is not enough memory, the CLI prints an error instead of a result. If the output cannot be written, for example because the disk is full, the CLI stops with an error and exit status 1.

## Python cross-checking solver

[src/python/skyscraper_reference/](src/python/skyscraper_reference/) provides an independent reference solver using Z3 or OR-Tools CP-SAT to cross-check solution counts and cell assignments.

```sh
pip install -r src/python/skyscraper_reference/requirements.txt
PYTHONPATH=src/python python -m skyscraper_reference.verify --backend z3
```

## Auxiliary tools and benchmarking

[src/python/skyscraper_tools/](src/python/skyscraper_tools/) contains tools for puzzle generation, benchmarking, verification, and parameter tuning (including SPSA; see [docs/spsa-workflow.md](docs/spsa-workflow.md)). The native Python interface is [src/python/skyscraper_native/](src/python/skyscraper_native/). The backend-agnostic `skyscraper` frontend solves through the native, Z3 or CP-SAT backend (or a third-party one) by name or instance. Names need `pip install -e .`, and the native backend also `python -m skyscraper_native.build`; with only `src/python` on `PYTHONPATH`, pass an instance. See [docs/python-api.md](docs/python-api.md). The Python packages need Python 3.11 or newer and live under `src/python`: install them from a checkout with `pip install -e .` (add extras such as `.[tools]` as needed; without `-e` the native solver cannot be built, as its C sources are not installed) or put `src/python` on `PYTHONPATH`. Shell entry points are in [scripts/](scripts/); `./setup_and_tune.sh` remains as a wrapper for `scripts/setup_and_tune.sh`. [puzzle_bank/](puzzle_bank/) holds test and evaluation instances: the puzzle databases in `puzzle_bank/tuning_data` (train, val and benchmark splits), the verification sets that CI and the tests read in [puzzle_bank/ci/](puzzle_bank/ci/), and the older text-file sets in [puzzle_bank/archive/](puzzle_bank/archive/). `python -m skyscraper_tools.benchmarking.run_benchmark` times the solver through the Python interface (or the CLI with `--engine cli`) on a database split or on plaintext files (`--size`, `--split`, `--db`, `--plaintext-file`, `--limit`/`--sample`, `-s`/`--all-sols`; `-o` for per-puzzle rows, `--solver-output` for the full solver output). The binary tuning and calibration puzzle databases are described in [src/python/skyscraper_tools/puzzle_data/README.md](src/python/skyscraper_tools/puzzle_data/README.md). These tools are not required to build or run the C solver.

The other documentation is listed in [docs/](docs/README.md). For release highlights and earlier development notes, see [Version History](HISTORY.md).

## License

Copyright (C) 2025-2026 Tony Wang

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It comes without any warranty. See [LICENSE](LICENSE) for the details.

Questions and ideas are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before you open an issue.
