# Python reference verification

The Z3 and CP-SAT models are also available as `z3` and `cpsat` backends of
the `skyscraper` frontend (`backends.py`; see
[docs/usage/python-api.md](../../../docs/usage/python-api.md)). They use the same models,
unrandomized, and depend on nothing but `skyscraper_api` and their solver
packages.

## Command line

`scripts/python_solver.sh` runs `python -m skyscraper_reference.solve_sky`:

```sh
scripts/python_solver.sh -b z3 -s 0 "1 3 3 0 0 0 0 2 0 0 0 0 0 0 0 0"
scripts/python_solver.sh -b cpsat -s 0 --stdin < puzzle_bank/ci/benchmarkSet7_python20.txt
```

A row for `--stdin` holds the clues and optional givens, each in quotes,
with a space between them. The solver only prints a count or `UNSATISFIABLE` if it is certain:

| Case | Exit status |
| --- | --- |
| The search is complete, or `-s N` solutions are found | 0 |
| Invalid puzzle, or the search gave up: an error on stderr. `--stdin` goes on with the next row. | 1 |
| Ctrl-C: a message on stderr and no result for this puzzle; `--stdin` stops | 130 |

## Verification

Install `requirements.txt`, then run both reference backends explicitly:

```sh
python -m skyscraper_reference.verify --backend z3
python -m skyscraper_reference.verify --backend cpsat
```

Each command exhaustively counts 20 size-7, 20 size-8, and 20 size-9 puzzles
against stored native counts. The sets have 2–4 solutions per puzzle. Each comes
from a distinct minimal-bank solution group with one edge clue removed and all
givens preserved. Source IDs, selection rules, and removed indices are recorded
in the adjacent JSON files. Size-7/8 sets are named `benchmarkSetN_python20`;
size 9 is `benchmarkSet9_minimal20`.

The verifier runs the actual CLI with an explicit backend and `-s 0`, including
Python startup in timing. A case exceeding 10 seconds, a wrong/missing count,
or a solver error fails verification. A 180-second total budget also applies.
Timeouts terminate and reap the child process. Override the budgets or provide
other sets with `--dataset PUZZLES COUNTS` (repeatable).

CI creates separate Z3 and CP-SAT matrix jobs, in parallel. They run only when
the reference solver, `skyscraper_api`, their tests or `puzzle_bank/ci` change (the
`python_solver` filter in `ci.yml`), including on manually forced full-suite runs:
this path guard is deliberate. Each job installs the solver dependencies, runs its
backend and verifier regression tests, and checks all 60 puzzles. Jobs have a
four-minute timeout, leaving margin for the changes and gate jobs within the
five-minute pipeline target. Runner scheduling and dependency downloads can
vary, so this is a runtime budget rather than a guarantee about queue time.

The larger native sets remain unchanged: 500 size-7 and 50 size-8 cases. On the
prepared Python 3.12 environment with two native workers, their exhaustive and
10-case finite-limit checks took 0.83s and 4.62s respectively. They are unsuitable
as the Python CI sets: a 120-second size-7 assessment reached only row 125 with
Z3 and row 217 with CP-SAT; size-8 Z3 exceeded 10s on row 1 and CP-SAT on row 15.
These were bounded assessments, not successful full Python verification runs.
