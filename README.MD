# Solver for the Skyscraper puzzle game

Originally created for the Rush01 project during the C Piscine at 42 Heilbronn, this C solver now focuses on constraint propagation, search heuristics, and performance optimization.

## Release v1.0.0

This release follows v0.9.1 and uses the `vMAJOR.MINOR.PATCH` naming format.
It brings improved, tuned branching rules, a redesigned search and lookahead
engine, broader test-driven verification, versioned puzzle curation, and a static
website with a browser solver and puzzle API. See the
[release highlights](HISTORY.md#v100) for changes since v09.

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
cc -Wall -Wextra -Werror -O2 -Iinclude $(for d in $dirs; do printf ' -Isrc/c/%s' "$d"; done) \
  -o skyscraper_solver $(for d in $dirs; do printf ' src/c/%s/*.c' "$d"; done)
```

Building the C solver needs only a C compiler and `make`, not Python.
`make norm` runs Norminette on the CLI's sources, and `make wasm` builds the
browser solver with Emscripten.
`make PROFILE=x86-64-v3` builds a faster, non-portable CLI for x86-64 CPUs
with AVX2 and BMI2 (2013 onwards) into its own object directory and binary;
the default flags are unchanged. See [docs/performance.md](docs/performance.md).

Lookahead probe depths (positive and negative side) are defined per nesting
level in `src/c/parameters/lookahead_depth.c`, using the extern array declared
in `lookahead_depth.h`. The lookahead probes one assignment deep, positive side
only, at every nesting level: negative probes cost little but hardly shrink
the main tree.

CI replaces that definition before building the normal solver to exercise
nested lookahead. Unlike the default, it enables negative probes at every
nesting level, and it deepens the probes to at most two assignments:
`{positive, negative}` is `{2, 2}`, `{2, 1}` and `{1, 1}` for nesting levels
0, 1 and 2, so lookahead also runs inside the depth-2 probes of levels 0
and 1. It also zeroes the lookahead periods (`LA_PERIOD_COEF_*`) in the
generated defaults: with the default periods the lookahead hardly runs inside
probes; with zero periods a value is due once the entropy dropped since its
last run, and every nesting level runs. Zero periods with `{2, 2}` probes can
explode on other inputs, so this configuration is only for the fixed datasets
below. To reproduce in a separate checkout:

```sh
cp tests/c/config/lookahead_depth_ci.c src/c/parameters/lookahead_depth.c
PYTHONPATH=src/python python3 -m skyscraper_tools.parameters write \
  --set 'LA_PERIOD_COEF_*=0' --allow-out-of-bounds
make re
for dataset in benchmark_sets/benchmarkSet7_python20.txt \
               benchmark_sets/benchmarkSet8_python20.txt \
               benchmark_sets/benchmarkSet9_minimal20.txt; do
  counts="benchmark_sets/_num_solutions_$(basename "$dataset")"
  make test VERIFY_ARGS="$dataset --expected $counts"
done
```

CI verifies all 20 puzzles in each Python solver dataset, including exhaustive and
finite-limit counts. Omit `VERIFY_ARGS` to run the default verification suite.

`write --set NAME=VALUE` (repeatable) generates the parameter files with the
default of `NAME` replaced, without changing `config/parameters.toml`; `make`
then builds with it, and `make check-generated` reports the files as out of
date until `make generate` restores them. `NAME` may be a glob such as
`'LA_PERIOD_COEF_*'`. An unknown name, a glob without a match, an invalid
number and a value outside the parameter's `[min, max]` are errors; only
`--allow-out-of-bounds` admits the last, for test builds like the one above.

Probe depth bounds the search beneath each hypothesis; it is separate from
`MAX_LOOKAHEAD_DEPTH`, which limits nested lookahead contexts.

Run the solver with a space-separated list of clues:

```sh
./skyscraper_solver "5 2 3 2 2 1 4 1 3 3 3 4 2 2 3 3 4 2 2 2 1 2 3 2 4 3 1 3"
```

Grids up to 9×9 are supported. Clues are ordered top (left to right), bottom (left to right), left (top to bottom), and right (top to bottom). Use `0` for an unspecified clue. An optional second space-separated argument supplies pre-filled grid values, with `0` for empty cells.

The optional `-s <n_solutions>` flag controls solution enumeration. By default, the solver stops after the first solution. A positive value searches for up to that many solutions. `-s 0` enumerates and counts **all** solutions, retaining the most recently found solution grid and displaying that one grid in the normal CLI. The argument must be a nonnegative decimal integer within the supported unsigned 64-bit range.

## Python cross-checking solver

[src/python/skyscraper_reference/](src/python/skyscraper_reference/) provides an independent reference solver using Z3 or OR-Tools CP-SAT to cross-check solution counts and cell assignments.

```sh
pip install -r src/python/skyscraper_reference/requirements.txt
PYTHONPATH=src/python python -m skyscraper_reference.verify --backend z3
```

## Auxiliary tools and benchmarking

[src/python/skyscraper_tools/](src/python/skyscraper_tools/) contains tools for puzzle generation, benchmarking, verification, and parameter tuning (including SPSA; see [docs/spsa-workflow.md](docs/spsa-workflow.md)). The native Python interface is [src/python/skyscraper_native/](src/python/skyscraper_native/). The backend-agnostic `skyscraper` frontend solves through the native, Z3 or CP-SAT backend (or a third-party one) by name or instance; see [docs/python-api.md](docs/python-api.md). The Python packages live under `src/python`: install them with `pip install -e .` (add extras such as `.[tools]` as needed) or put `src/python` on `PYTHONPATH`. Shell entry points are in [scripts/](scripts/); `./setup_and_tune.sh` remains as a wrapper for `scripts/setup_and_tune.sh`. [benchmark_sets/](benchmark_sets/) and [puzzle_bank/](puzzle_bank/) hold test and evaluation instances. The binary tuning and calibration puzzle databases are described in [src/python/skyscraper_tools/puzzle_data/README.md](src/python/skyscraper_tools/puzzle_data/README.md). These tools are not required to build or run the C solver.

For release highlights and earlier development notes, see [Version History](HISTORY.md).
