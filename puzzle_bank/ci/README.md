# Verification sets for CI and the tests

`make test`, CI and the Python tests read these files. They stay here, apart
from the legacy sets in `puzzle_bank/archive`, so archiving or removing old
benchmark files cannot break CI. They are verification sets of easy instances:
never use them for timing.

| File | Use |
| --- | --- |
| `benchmarkSet7_easy500.txt`, `benchmarkSet8_easy50.txt`, `benchmarkSet9_minimal20.txt` | `make test` (`verify_consistency`), interface and native tests |
| `benchmarkSet{7,8}_python20.txt`, `benchmarkSet9_minimal20.txt` | Python reference-backend verification ([details](benchmarkSet9_minimal20.md)) |
| `_num_solutions_*.txt` | The exact solution count of each line of the set |
| `*_sources.txt`, `*.json` | Sources and selection records of the `python20` and `minimal20` sets |
| `stdin_mixed.txt` | `test_stdin_mode`: two size-9 lvl1 puzzles, three `puzzle_bank7` puzzles and two `benchmarkSet8_hard` puzzles (the first lines of those legacy files) |

One puzzle per line: quoted clues, optionally followed by quoted givens.
