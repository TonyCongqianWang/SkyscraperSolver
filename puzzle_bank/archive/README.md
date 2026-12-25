# Legacy text-file puzzle sets

The puzzle databases in `puzzle_bank/tuning_data` (`le7.sqlite`, `s8.sqlite`,
`s9.sqlite`, each with train, val and benchmark splits) replace these sets for
benchmarking. Time a database split with:

```sh
PYTHONPATH=src/python python -m skyscraper_tools.benchmarking.run_benchmark --size 9 --sample 100000
```

The text files stay for verification and comparison with older results:

- `legacy_benchmark_sets/`: the former `benchmark_sets/` directory. It holds the
  benchmark sets `benchmarkSet{7,8,9}.txt` and the calibrated sets. CI and the
  tests still use its verification sets (`*_python20`, `benchmarkSet7_easy500`,
  `benchmarkSet8_easy50`, `benchmarkSet9_minimal20`, with their
  `_num_solutions_*` counts).
- `legacy_puzzle_bank/`: the former `puzzle_bank/puzzle_bank{4..9}.txt`.

One puzzle per line: quoted clues, optionally followed by quoted givens. Run a
file with the legacy runner:

```sh
PYTHONPATH=src/python python -m skyscraper_tools.benchmarking.legacy.run_benchmark \
    puzzle_bank/archive/legacy_benchmark_sets/benchmarkSet9.txt --all-sols -o results.txt
```
