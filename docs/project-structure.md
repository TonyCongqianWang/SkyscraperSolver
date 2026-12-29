# Project structure

The solver is a C library with several interfaces. Around it are Python packages that
use it, check it against other solvers and tune it, a bank of puzzles, and a website.

```
             command line   Python (native)   browser
                   |            |               |
                   |            +---- C API ----+
                   |                    |
                   +------- solver library
```

## Folders

| Folder | Contents |
|---|---|
| [`include/`](../include/) | the header of the [C API](usage/c-api.md) |
| [`src/c/`](../src/c/) | the solver and its interfaces |
| [`src/python/`](../src/python/) | the Python packages |
| [`config/`](../config/) | `parameters.toml`, the one place where the [solver's parameters](development/parameters.md) are defined |
| [`calibration/`](../calibration/) | the model that predicts the solver's time from its work |
| [`puzzle_bank/`](../puzzle_bank/) | puzzles for tests, tuning and benchmarks, and the settings of the published banks |
| [`scripts/`](../scripts/) | shell scripts, and `kaggle/` for tuning runs on Kaggle |
| [`tests/`](../tests/) | tests in `python/`, and the C programs that some of them run in `c/` |
| [`web/`](../web/) | the [website](https://tonycongqianwang.github.io/SkyscraperSolver/) with the demo and the puzzle explorer |
| [`docs/`](README.md) | the documentation |

`make` also creates `obj*/` for object files. `scratch/` is for temporary files. Git
ignores both.

## The C code

| Folder in `src/c/` | Contents |
|---|---|
| `core/` | the solver itself, see [How the solver works](how-it-works.md) |
| `parameters/` | the parameters of a solver instance and their defaults |
| `search_control/` | stopping a search, from outside or by a budget |
| `instrumentation/` | counters and timers for calibration, compiled out of normal builds |
| `cli/` | the [command line](usage/cli.md): reading arguments and input, printing |
| `interfaces/native/` | the C API |
| `interfaces/python/` | the part of the API that reads and sets parameters |
| `interfaces/wasm/` | the function for the browser |

The first four are the library. It has no global state: everything belongs to an
instance (`t_solver_state` in `core/puzzle_structs.h`), so several can solve at the
same time.

[`src/c/components.mk`](../src/c/components.mk) lists the files of each part. All
builds read it, so a new C file must be added there. The code of the library and the
command line follows the style that Norminette checks (`make norm`).

## The Python packages

| Package in `src/python/` | Contents | May import |
|---|---|---|
| `skyscraper_api` | the types that all solvers share | nothing |
| `skyscraper` | the [common interface](usage/python-api.md) to all solvers | `skyscraper_api` |
| [`skyscraper_native`](../src/python/skyscraper_native/README.md) | this solver, through its C API | `skyscraper_api` |
| [`skyscraper_reference`](../src/python/skyscraper_reference/README.md) | independent solvers with Z3 and CP-SAT, to check the results | `skyscraper_api` |
| `skyscraper_tools` | everything else, see below | all but `skyscraper` |

The last column only concerns the packages of this repository. A test checks it.

| Folder in `skyscraper_tools/` | Purpose |
|---|---|
| `verification/` | compares the number of solutions with known results (`make test`) |
| `benchmarking/` | measures and compares speed |
| `parameters/` | generates the parameter code from `config/parameters.toml` |
| [`tuning/`](development/spsa-workflow.md) | searches for better parameters |
| [`calibration/`](development/work-calibration.md) | fits the model of the solver's time |
| [`puzzle_data/`](../src/python/skyscraper_tools/puzzle_data/README.md) | creates and reads the databases for tuning |
| [`puzzle_bank/`](../src/python/skyscraper_tools/puzzle_bank/README.md) | creates the published puzzle banks |

## Generated files

Some files are generated from `config/parameters.toml` and committed, so that a build
needs no Python: change the TOML file and run `make generate`, not the files.
[Solver parameters](development/parameters.md#generated-files) lists them.

## Checking a change

- `make test` compares the command line with known numbers of solutions.
- `python -m pytest tests/python` runs the Python tests. Build the libraries first,
  with `python -m skyscraper_native.build`.
- `make check-generated` and `make norm` check the generated files and the style.

GitHub runs all of this for pull requests, as far as the changed files need it
([ci.yml](../.github/workflows/ci.yml)). The website is published from main
([web/README.md](../web/README.md)).
