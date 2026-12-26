# Version History

### v2.0.0

- The project is now licensed under the GNU GPL, version 3 or later.
- Enumerating all solutions (`-s 0`) also returns the smallest domains that keep
  every solution: the values each cell has in at least one of them. The CLI
  prints them below the last solution. The native Python interface and the runner
  return them with `domains=True`, and `skyscraper.solve` with every backend as
  `result.domains`. The latter now also returns the last solution found.
- Finding up to two solutions is about 55, 90, 200, 400 and 860 times as fast as
  in v1.0.0 for sizes 5 to 9. This is the mean time in the solver for random
  validation puzzles, both with their default builds; at size 9 it fell from
  7.2 ms to 8.4 µs. The command line gains less, as reading and printing a puzzle
  take 20 to 50 µs. The solver core is rewritten: clue checks that fit a
  machine word, branching that picks a line first, and candidates stored as bit
  planes in which all singles are found at once. See
  [docs/solver-speedups.md](docs/solver-speedups.md).
- Removed the effective depth, its warps and all depth schedules. Settings that
  depend on the depth gained nothing. Eight parameters are left. Five are for branching: the weight
  of line failures per size group (`SEL_FAILURE_WEIGHT_*`), of clues
  (`SEL_CLUE_WEIGHT`) and of the distance to the open clue
  (`SEL_DISTANCE_WEIGHT`). `CHECK_WAIT_CLUE` is the lowest clue whose check
  waits for a second building in the line. `SEARCH_RESTART_NODES` and
  `SEARCH_RESTART_LEVELS` set how many guesses an attempt may take.
  Winners files that name removed parameters are rejected.
- A search that gets large without a solution starts again at the root. It keeps
  the failures of the lines and first removes candidates that lead to a
  contradiction at once (a lookahead). It also keeps the path it gives up, so
  that nothing refuted there is searched again. Normal puzzles take the same
  time; the largest searches get much smaller.
- The CLI prints the grid after the counts, and no longer prints `Pruning runs`.
  With `--stdin` it prints the same as for a single puzzle: also the limit, the
  number of solutions and the grid. In v1.0.0 it was only the number of nodes.
- The CLI's `--stdin` mode buffers its output and flushes it after each puzzle
  instead of making one system call per character. A size 9 puzzle takes about
  25 µs instead of 200 to 300 µs there, although the solver itself is not
  faster. Compare with older versions by the time of the solver, not of the CLI.
  A single puzzle on the command line is still written directly.
- Time limits are wall-clock time and live outside the solver. The runner's
  `row_timeout` replaces `cpu_seconds` and works for every variant; the tools'
  `--row-timeout` replaces `--cpu-timeout`. The native ABI is now version 9.
- Removed the CLI's `SOLVER_CPU_TIMEOUT`, `SOLVER_WORK_TIMEOUT` and
  `SOLVER_MAIN_NODE_LIMIT` variables, its SEARCH_STATUS line and the
  `WORK_TIMEOUT` build.
- Removed value probing, the scheduled propagation pass, the clue-bound check
  and the line entropies. The clues of a line are checked once
  its tallest building is placed, each until it is settled. See
  [docs/line-support.md](docs/line-support.md).
- New native Python interface, `skyscraper_native`, which solves batches of
  puzzles in the calling process, in several threads or in a pool of worker
  processes. It takes solver parameters and budgets per call. See
  [its README](src/python/skyscraper_native/README.md).
- New Python package `skyscraper` with one `solve` function for this solver, Z3
  and OR-Tools CP-SAT. Other solvers can be added as backends. See
  [docs/python-api.md](docs/python-api.md).
- The solver is a library with a C interface
  (`include/skyscraper/solver_api.h`), used by Python and WebAssembly. Several
  instances can solve at the same time. The sources moved to `src/c`, the Python
  packages to `src/python`.
- `make PROFILE=x86-64-v3` builds a faster CLI for x86-64 CPUs from 2013 onwards.
- The browser solver also returns the clue checks and cells checked.
- New puzzle bank v3 with 1.8 million public puzzles of sizes 4 to 9 in 50
  difficulty levels: Easy, Medium and Hard 1 to 10 and Extreme 1 to 20. A level is a fixed amount of solver work, so
  it means the same for every size. The bank is an SQLite file like the tuning
  databases, and its new generator replaces the old one. `puzzles.js` takes
  `version: "v3"`; the default is still v1. The website serves the v3 shards as
  `.json.gz`, which `puzzles.js` unpacks.
- `--stdin` can only be combined with one `-s`, in either order. Other arguments
  are an error instead of being ignored. A line that is longer than 4095 bytes or
  has a NUL byte is an error and counts as one puzzle. An unknown option such as
  `--help` prints the usage instead of blaming the clues.
- The CLI accepts `--stdin` lines with Windows line endings, says so if `-s` is
  invalid, and exits with status 1 if its output cannot
  be written. Before, it blamed the clues or reported success.
- The Python reference solver no longer reports an interrupted search as a final
  count or as unsatisfiable. It rejects values out of range, and its exit
  status shows errors. It no longer takes a file name instead of a puzzle; use
  `--stdin < FILE`. There, clues and givens each need quotes, as in the CLI.
- With `--stdin`, the CLI prints `--- INSTANCE <n> ---` before each puzzle, and
  errors name that number, such as `Error (2): ...`. Invalid lines count too. The
  exit status is 1 at the end if any puzzle failed, instead of 0. A missing closing
  quote is an error.
- A high `-s` or `max_solutions` no longer reserves memory for all these solutions
  in the CLI and the native backend. Room is made as they are found, and running
  out of memory is reported as an error. `Solver.solve` does the same with
  `grow=True`.
- Two tuning runs that start at the same time no longer write to the same winners
  file. `analyze_spsa_runs` and `aggregate_runs` do not count copies of a run.
- `make DEBUG=1` builds `skyscraper_solver_debug` in its own directory, so it no
  longer replaces the normal solver. `CFLAGS` on the command line no longer
  drops the flags of the debug and instrumented builds.
- The puzzle banks are release assets instead of files in the repository. The
  website keeps the banks v1 and v2 as archives. They were rated with an earlier
  solver.
- The files in `benchmark_sets/` moved to `puzzle_bank/ci/` and
  `puzzle_bank/archive/legacy_benchmark_sets/`, and `puzzle_bank/puzzle_bank{4..9}.txt`
  to `puzzle_bank/archive/legacy_puzzle_bank/`.
- `run_benchmark` is a new program that times the solver on the puzzle databases.
  The previous one is `skyscraper_tools.benchmarking.legacy.run_benchmark`.
- The Python packages need Python 3.11 or newer.
- Tuning reads the puzzle databases in `puzzle_bank/tuning_data/`. The generators
  and the files of the older text datasets, `examples/` and
  `compile_ref_binaries.py` are gone.
- The size of a search is reported as `nodes` (guesses), `clue_checks` and
  `cells_checked` (the cells of the checked sides), in all builds and interfaces
  (command line, Python, native, web). `main_nodes`, which had become the same as
  `nodes`, is gone, also from the output ("Main nodes visited"). The benchmark,
  verification, calibration and puzzle bank tools read the new counts through
  `skyscraper_tools.solver_output`.
- The work counter schema is `WORK_COUNTERS v4` with 8 counters. Work models of
  earlier schemas are rejected; the committed one is recalibrated.
- The coordinate sweep can try multiples (`--factors`) and confirm changes on a
  second panel (`--confirm`). Its modes are `math7`, `math8` and `math9`, which
  can be combined. SPSA's `--tune-mode` is gone.
- The shifts and reference times of the tuning objective are measured again. The
  old ones, from a solver 20 to 250 times slower, hid every difference.
- SPSA and the sweep no longer accept `--max-solutions 0` (nor its alias
  `--enumeration-only`): most puzzles would time out. Steps for the integer
  parameters are now large enough to change them. `apply_winners` rejects
  fractions for these instead of cutting them off.
- Work calibration samples 6000 size 9 puzzles and doubles the count for every
  smaller size, so `calibrate_work --sizes 7 8 9` now draws 24,000, 12,000 and
  6000 puzzles instead of 6000 each. The default `--sizes` is now `5 6 7 8 9`
  (96,000 and 48,000 puzzles of sizes 5 and 6). `--puzzles-per-size N` still
  sets one count for every size, and `--puzzles-sizeN` sets one size's count.
  Calibration journals from before this change cannot be resumed.

### v1.0.0

The v1.0.0 milestone follows v0.9.1 and uses the `vMAJOR.MINOR.PATCH` naming
format. These highlights cover changes since v09. The solver has been
substantially reworked to make search behavior more consistent and easier to
extend, with correctness and practical solving performance as the main
priorities. The performance figures below are for a 2.20 GHz Intel Xeon.

Development now puts greater emphasis on test-driven changes and reproducible
verification. Regression tests cover solution limits, initial givens, nested
lookahead, and other correctness edge cases; independent Z3 and OR-Tools CP-SAT
backends cross-check results. CI combines native verification, Python tests,
WebAssembly smoke tests, and mixed-depth checks. Benchmarking and SPSA tooling
also gained better dataset screening, provenance, and sensitivity reporting.

The project now includes puzzle curation and a static website alongside the
core solver. Versioned unique puzzle banks feed difficulty-rated collections,
with published metadata, statistics, and a browser-side puzzle API. The site
provides a WebAssembly solver demo, a curated puzzle explorer, and browsable
assets. A version selector defaults to the latest stable release and offers a
newer prerelease, with a prerelease fallback when no stable release exists.
Ongoing solver development continues to be checked separately in CI.

- Improved and SPSA-tuned branching rules deliver the most important performance gains.
- Two-sided lookahead informs both branching scores and pruning decisions.
- DFS and lookahead share one traversal model with consistent solution and exhaustion handling.
- Configurable per-tier probe depths and controlled nesting make lookahead more flexible.
- Symmetric puzzle variants now solve in roughly the same time.
- The roughly 80,000 size 9 instances in the puzzle bank solve in about one hour.
- The previous roughly 8,000-instance size 9 benchmark set solves in under 10 minutes.

### v09
Large-scale refactoring and tuning across the codebase, with agent-assisted development.
Expanded the benchmarking tools and added automated parameter tuning using SPSA.
Added CI checks to help verify correctness throughout development.

Completes the size 9 benchmark set in roughly 20 minutes on a 2.20 GHz Intel Xeon. This result is workload- and version-dependent; see earlier entries for historical comparisons.

Some regression in size 8 enumeration performance.

### v08
Added Python Z3 Cross-Checking Solver.
Added more auxiliary python scripts to measure and improve performance.
Refactored lookahead node pruning logic and integrated domain-specific type definitions and tuned parameters.

Solves the size 9 benchmark set in roughly 7:48 on a 2.20GHz Intel Xeon.

### v07
Added flag to allow searching for multiple solutions. Special case is 0, where solutions are not stored and output, instead only the number of solutions will be displayed at the end.

First version being able to solve the size 9 benchmarkset in roughly 7:59 on a 2.20GHz Intel Xeon.

### v06 / v06a / v06b
Added support for inputing grid values (v06) and empty constraint values (v06a). Changed program name in readme and benchmark scripts. Refactored and improved node pruning: Sacrificing a bit of speed for easier instances but being faster on harder ones.
Added bugfix in v06b and improved benchmarking. Bugfix has a very significant performance impact.

### v05
Solving process now sets cells as soon as only one value remains.

### v04
Added scripts to generate instances and for benchmarking. Refactored and improved constraint bound calculation slightly. Improved update of bounds / availability when marking values invalid. Added consideration of availability of values across columns / rows to the node selection heuristic.

### v03
Added arrays to keep track of cell bounds to allow more efficient calculations. Refactored node selection procedure to be more readable and maintainable. Constraint tightening now has the possibility to be iterated during early nodes to make use of cell bounds. Node selection now allows cell and value to be selected independently. Version v03 is somewhat work in progress, it regressed a lot in speed due to unecessary recalculations of constraints after trying every value instead of just once per node.

### v02 / v02a / v02b
Constraint calculation was changed to be more efficient and now takes lower and upper bounds of unset cells into consideration. Different print utilities were added to allow for easier understanding and debugging. In v02b debug prints are removed from main to reduce noisy outputs. Compared to v01 v02 is a lot faster on random 7x7 instances, but was slower on the few 9x9 example instances.

### v01
No algorithmic changes but lots of refactoring was done to clean up a few files and functions that got messy due to the projects time rectrictions as well as norminette.

### v00 / v00-fix
Submitted version for the piscine. Unfortunatly there was still a typo inside which caused invalid grids to be generated. In v00-fix this is fixed. This version also has no additional utilities and outputs the format exactly as specified in the projects subject.
