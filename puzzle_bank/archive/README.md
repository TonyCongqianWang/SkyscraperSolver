# Legacy text-file puzzle sets

The puzzle databases in `puzzle_bank/tuning_data` (`le7.sqlite`, `s8.sqlite`,
`s9.sqlite`, each with train, val and benchmark splits) replace these sets for
benchmarking. Time a database split with:

```sh
PYTHONPATH=src/python python -m skyscraper_tools.benchmarking.run_benchmark --size 9 --sample 100000
```

The text files stay for comparison with older results:

- `legacy_benchmark_sets/`: the former `benchmark_sets/` directory, with the
  benchmark sets `benchmarkSet{7,8,9}.txt` and the calibrated sets. The
  verification sets that CI and the tests read moved to `puzzle_bank/ci/`.
  Some benchmarking tools still read files here (`compare_profiles`,
  `verify_nodes`, `scripts/kaggle/tail_check.py`); CI and the tests do not.
- `legacy_puzzle_bank/`: the former `puzzle_bank/puzzle_bank{4..9}.txt`.

One puzzle per line: quoted clues, optionally followed by quoted givens. The
database runner reads these files with `--plaintext-file` (its lines run as they are):

```sh
PYTHONPATH=src/python python -m skyscraper_tools.benchmarking.run_benchmark \
    --plaintext-file puzzle_bank/archive/legacy_benchmark_sets/benchmarkSet9.txt -s 1
```

The legacy runner (which deduplicates symmetric puzzles first) still runs them too:

```sh
PYTHONPATH=src/python python -m skyscraper_tools.benchmarking.legacy.run_benchmark \
    puzzle_bank/archive/legacy_benchmark_sets/benchmarkSet9.txt -o results.txt
```
