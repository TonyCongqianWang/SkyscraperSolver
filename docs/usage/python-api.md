# Python solver API and backends

Install the packages from a clone of the repository, best in a virtual environment,
and build the native solver:

```sh
python3 -m pip install -e .              # with Z3 and CP-SAT: -e ".[reference]"
python3 -m skyscraper_native.build
```

Three layers, each importable without the ones below it:

| Package | Role | Depends on |
| --- | --- | --- |
| `skyscraper_api` | The contract: puzzle, options, result and status types, the `Backend` protocol, errors | standard library only |
| `skyscraper` | Backend-agnostic frontend: `solve`, `solve_many`, backend discovery, `python -m skyscraper` | `skyscraper_api` |
| `skyscraper_native`, `skyscraper_reference`, third-party packages | Concrete backends | `skyscraper_api` (never the frontend) |

The reference solvers stay independent of the native solver.
tests/python/test_package_boundaries.py checks these import directions.

## Solving

```python
import skyscraper

puzzle = skyscraper.Puzzle.parse("3 2 1 2  2 3 2 1  2 2 1 4  2 3 3 1")
result = skyscraper.solve(puzzle, backend="native", max_solutions=2)
assert result.unique and skyscraper.check_solution(puzzle, result.solutions[0])

z3 = skyscraper.get_backend("z3")  # build once, reuse
counts = [r.solution_count for r in
          skyscraper.solve_many(['"0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0"'], backend=z3, max_solutions=0)]
```

- **Puzzles.** A `Puzzle` holds `clues` (4 × size, in CLI order: top, bottom,
  left, right; top and bottom from column 0, left and right from row 0) and
  `givens` (size², row-major). Zero means missing in both.
  - The constructor rejects malformed input with `PuzzleFormatError`, a
    `ValueError`: wrong lengths, non-integers, or values outside 0 to size.
  - `Puzzle.parse(clues, givens="")` reads whitespace-separated text.
  - `Puzzle.from_line` reads a benchmark row, `"<clues>"` or
    `"<clues>" "<givens>"`, and `to_line` writes one. The quotes are required:
    without them, 16 clues and 16 givens of size 4 look like the 32 clues of
    size 8. A string given to `solve`, or in the list for `solve_many`, is
    such a row.
  - The contract does not cap the size; the native backend takes sizes 1 to 9.
- **Options.** `SolveOptions(max_solutions=1, return_solutions=True)`.
  - A positive `max_solutions` stops after that many solutions and returns
    them.
  - Zero counts every solution. It returns the domains of all of them, but only
    the last one found. Which one that is can differ between backends and, with
    Z3, between calls.
  - `return_solutions=False` returns no solutions, but still the domains.
- **Results.** `SolveResult` has `status`, `solution_count`, `solutions`
  (row-major tuples), `backend` and backend-specific `details` (for example
  native `nodes`, `clue_checks` and `cells_checked`; these keys are not part of the contract).
- **Domains.** With `max_solutions=0`, `result.domains` holds the values that each
  cell has in at least one solution: a tuple of ascending values per cell, in
  row-major order.
  - For a `complete` result these are the smallest domains that keep every
    solution; otherwise they only cover the solutions found so far.
  - Without a solution all of them are empty.
  - It is `None` with a positive `max_solutions`, and for third-party backends
    that do not support it.
- **Statuses.** `Status` values are `complete` (exhausted: the count is exact),
  `limit` (`max_solutions` reached), `timeout`, `cancelled`, `invalid` (the
  backend rejected the instance before search) and `error`.
  - The native backend reports duplicate givens, and complete given lines that
    contradict a clue, as `invalid`. The reference backends search and report `complete` with zero solutions.
  - A `limit` result with one solution does not establish uniqueness; ask
    for two.
- **Checking.** `check_solution(puzzle, grid)` verifies a grid independently of
  any backend.

Only these common options cross the contract. Native-specific features stay
on `skyscraper_native` directly, unchanged:
- runtime parameters and tuning;
- budgets and the work model;
- work counters and micro-timing;
- reusable workspaces and cancellation;
- the process `runner`.

`NativeBackend(...).solver` exposes the underlying `Solver`.

## Backends and discovery

`get_backend`, `solve` and `solve_many` take a backend instance (anything
satisfying the `Backend` protocol) or a registered name. A name is resolved
lazily through the `skyscraper.backends` entry-point group: listing names
imports no backend, and loading one imports only that backend. The frontend
names no backend in its code.

This repository's distribution (`pyproject.toml`) registers:

| Name | Object | Needs |
| --- | --- | --- |
| `native` | `skyscraper_native.backend:NativeBackend` | the built libraries (`python -m skyscraper_native.build`); options `variant`, `library_dir` |
| `z3` | `skyscraper_reference.backends:Z3Backend` | `z3-solver` (`.[reference]`) |
| `cpsat` | `skyscraper_reference.backends:CpSatBackend` | `ortools` (`.[reference]`) |

The native backend needs an editable install (`-e`), as a normal one does not
include the C sources. It keeps the solutions in memory, and a high `max_solutions` alone
costs nothing. If they do not fit, the result of that puzzle has the status
`error`, a `reason` in `details` and no solutions.

Ctrl-C during a search raises `KeyboardInterrupt`, if the search runs in the main
thread.

Entry points come from installed distribution metadata, so resolving names
needs `pip install -e .`. Putting `src/python` on `PYTHONPATH` makes the
packages importable but registers nothing. Backend instances work either way.

```sh
python -m skyscraper --list          # name, usable/unusable, target, reason
python -m skyscraper -b native -s 2 "3 2 1 2 2 3 2 1 2 2 1 4 2 3 3 1"
python -m skyscraper -b cpsat -s 0 --stdin < puzzle_bank/ci/benchmarkSet7_python20.txt
```

Each puzzle prints its status and solution count, then a line per returned
solution. With `-s 0` a line such as `domains 1,2 2,3 4 ...` follows if there is
a solution: the values of each cell in row-major order.

Resolution distinguishes:
- **Not registered:** `BackendNotFoundError`, a `LookupError`.
- **Registered twice:** different targets under one name raise
  `DuplicateBackendError`. Identical targets from two distributions count as
  one backend.
- **Registered but unusable:** `BackendUnavailableError`. The cause is a
  missing optional dependency or native library, or a backend that refuses
  to start. The message names the cause and the fix.

`describe_backends()` reports each registered backend as usable or unusable,
with the reason, without raising.

### Adding a backend

A backend is a class (or any callable taking keyword options) whose instances
have a `name` and `solve(puzzle, options) -> SolveResult`. The result should
have every solution found if `options.keeps_solutions`, only the last one if
`options.keeps_last_solution`, and `domains` if `options.keeps_domains`. It can
also add `solve_many(puzzles, options) -> list[SolveResult]` (the `BatchBackend`
capability): the frontend then sends whole batches to it. Raise
`BackendUnavailableError` from the constructor when a dependency is missing.
Register it from any distribution:

```toml
[project.entry-points."skyscraper.backends"]
mysolver = "my_package.backend:MyBackend"
```

No change to the frontend is needed. tests/python/test_backend_registry.py does
exactly this with throwaway distributions.
