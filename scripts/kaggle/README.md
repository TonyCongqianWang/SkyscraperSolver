# Kaggle tuning waves

Helpers for running sweeps, calibrations and test suites on Kaggle CPU
notebooks. Kaggle clones the repository from GitHub and checks out a commit,
so every commit a notebook runs must be pushed first. Name your notebook
with `--kernel OWNER/SLUG` or the `KAGGLE_KERNEL` environment variable
(required; there is no default). Each push is a new version of that
notebook, and up to five versions run at once. The notebook clones
`--repo-url` (or `SKYSCRAPER_REPO_URL`; default: the upstream GitHub
repository), so a fork can run its own commits.

The scripts run on your machine, with `src/python` on `PYTHONPATH`, on
Python 3.11 or newer (`requires-python` in `pyproject.toml`); `status.py`
also needs the `kaggle` package.

| Script | Purpose |
| --- | --- |
| `make_notebook.py [--intel] [--kernel OWNER/SLUG] [--repo-url URL] OUT COMMIT LABEL CMD...` | Write a push directory that checks out `COMMIT`, builds the interface libraries (`python3 -m skyscraper_native.build`) and runs the commands within an 11.5 h budget. Each command runs as `bash -c CMD` under `timeout`, so it may set variables (`VAR=value python3 ...`) or chain steps with `&&`. `--intel` stops on a non-Intel CPU. |
| `status.py [--kernel OWNER/SLUG] VERSION... [--fetch DIR]` | Print each version's state. With `--fetch`, download its logs, summaries, winners and calibration files into `DIR/v<version>/`. |
| `sweep_report.py DIR/v<version>` | Val gains per seed (any PAR-k penalty), plus every parameter a sweep moved. |
| `edge_report.py [--perturb F] GRID_MAX DIR/v<version>...` | Flag moves that chose the largest grid offset (`EDGE`) or landed on a bound or constraint (`BOUND`). Grid widths use each sweep's recorded `--perturb` unless `--perturb` is given. |
| `cross_score.py DIR VERSION... [--deployed MODEL]` | Score each seed's work model on every seed's held-out rows. |
| `perturb_scales.py SIDECAR.json...` | Propose each parameter's `perturb_scale` from the loss curves of sweeps, and flag parameters without effect (`DEAD`). |
| `tail_check.py [--sizes 9] [--lvl3] --variant LABEL SPEC...` | Compare the predicted work of parameter variants on the same puzzles, with quantiles up to p99.99 and the maximum. |
| `validation_summary.py REPORT.json` | Summarize per size how well a work model predicts the timings of a `benchmark_work_calibration` report. |
| `average_models.py DIR OUTPUT VERSION... [--scale]` | Average the per-seed work models into one deployable model. Prints each seed's machine factor; `--scale` divides by it (two or more versions). |

Push a directory with `kaggle kernels push -p OUT`.

## One wave

1. Split the sweep modes over five notebooks. Give each mode three seeds,
   and give `--sweep-grid` multipliers wide enough (up to ±2048) that a
   winner can move far.
2. Poll with `status.py`. Rerun versions that fail for reasons outside the
   solver.
3. Fetch the results. Read `sweep_report.py` for the val gains per seed, and
   `edge_report.py` for winners that stopped at the grid edge or a bound.
4. Pick winners per mode from the seeds that improve val without hurting the
   tails (p99.9, max). Then apply them with
   `python -m skyscraper_tools.tuning.apply_winners`.
5. Verify the new defaults on the full val split and on
   `puzzle_bank/archive/legacy_benchmark_sets/calibrated_single_solution/size9_lvl3`, using predicted
   work (deterministic: one repeat is enough).
6. Repeat the modes whose winners hit an edge or a bound. Widen the range
   when a bound is the limit.

## Rules

- Work-model calibrations run only on Intel machines (`--intel`); requeue a
  calibration Kaggle placed on an AMD CPU. Sweeps and tests can run on any CPU.
- The repository requires Python 3.11 or newer; run the test suite there
  (CI uses 3.13). Kaggle notebooks ran Python 3.10 when these helpers were
  written: the tuning and calibration commands run there with the shim
  below, but the tests that need `hashlib.file_digest` (3.11+) fail, so a
  Kaggle test run is no substitute for a 3.11+ run. Inside a Kaggle notebook
  command only (the paths are Kaggle's working directory), the shim
  provides `tomllib`:
  `pip install -q tomli && mkdir -p /kaggle/working/shim && echo 'from tomli import *' > /kaggle/working/shim/tomllib.py`,
  then prefix the command with `PYTHONPATH=/kaggle/working/shim:src/python`
  (each command runs through `bash -c`, so the prefix applies to it), for
  example `'PYTHONPATH=/kaggle/working/shim:src/python python3 -m
  skyscraper_tools.tuning.sweep_tune ...'` as one `CMD` argument.
- Never time `benchmarkSet9_minimal20`: it is an easy verification set.
- Fit nothing across sweep winners by least squares. Averaging thresholds
  between runs can switch a method off entirely.
