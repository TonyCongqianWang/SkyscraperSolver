# Verification sets for CI and the tests

`make test`, CI and the Python tests read these files. They stay here, apart
from the legacy sets in `puzzle_bank/archive`, so archiving or removing old
benchmark files cannot break CI. They are verification sets of easy instances:
never use them for timing.

| File | Read by |
| --- | --- |
| `benchmarkSet7_easy500.txt` | `make test` (`verify_consistency`), `skyscraper_native.runner` checks, `test_budgets`, `test_interface_runner` |
| `benchmarkSet8_easy50.txt` | `make test`, `test_budgets`, `test_work_section_plausibility` |
| `benchmarkSet9_minimal20.txt` | `make test`, `skyscraper_reference.verify`, `skyscraper_native.runner` checks, `test_budgets`, `test_concurrency`, `test_interface`, `test_interface_runner`, `test_native_backend`, `test_size9_verification`, `test_stdin_mode`, `test_run_benchmark` |
| `benchmarkSet{7,8}_python20.txt` | `skyscraper_reference.verify`, `test_concurrency`, `test_reference_backends` (size 7), `test_size9_verification`, `test_stdin_mode` and `test_run_benchmark` (size 7) |
| `_num_solutions_*.txt` | The exact solution count of each line of the set |
| `*_sources.txt`, `*.json` | Sources and selection records of the `python20` and `minimal20` sets (checked by `test_size9_verification`; see [benchmarkSet9_minimal20.md](benchmarkSet9_minimal20.md)) |
| `stdin_mixed.txt` | `test_stdin_mode`: two size-9 lvl1 puzzles, three `puzzle_bank7` puzzles and two `benchmarkSet8_hard` puzzles (the first lines of those legacy files) |

One puzzle per line: quoted clues, optionally followed by quoted givens.
