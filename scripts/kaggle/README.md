# Kaggle tuning waves

Helpers for running sweeps, calibrations and test suites on Kaggle CPU
notebooks. Kaggle clones the repository from GitHub and checks out a commit,
so every commit a notebook runs must be pushed first. `KAGGLE_KERNEL`
(`owner/slug`, default `tony14587/spsa-tuning`) names the notebook. Each push
is a new version of that notebook, and up to five versions run at once.

| Script | Purpose |
| --- | --- |
| `make_notebook.py [--intel] OUT COMMIT LABEL CMD...` | Write a push directory that checks out `COMMIT` and runs the commands within an 11.5 h budget. `--intel` stops on a non-Intel CPU. |
| `status.py VERSION... [--fetch DIR]` | Print each version's state. With `--fetch`, download its logs, summaries, winners and calibration files into `DIR/v<version>/`. |
| `sweep_report.py DIR/v<version>` | Val gains per seed, plus every parameter a sweep moved. |
| `edge_report.py GRID_MAX DIR/v<version>...` | Flag moves that chose the largest grid offset (`EDGE`) or landed on a bound or constraint (`BOUND`). |
| `cross_score.py DIR VERSION... [--deployed MODEL]` | Score each seed's work model on every seed's held-out rows. |
| `average_models.py DIR OUTPUT VERSION... [--scale]` | Average the per-seed work models into one deployable model. |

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
   `benchmark_sets/calibrated_single_solution/size9_lvl3`, using predicted
   work (deterministic: one repeat is enough).
6. Repeat the modes whose winners hit an edge or a bound. Widen the range
   when a bound is the limit.

## Rules

- Work-model calibrations run only on Intel machines (`--intel`); requeue a
  calibration Kaggle placed on an AMD CPU. Sweeps and tests can run anywhere.
- Kaggle runs Python 3.10, which has no `tomllib`. Prepend a shim to the test
  commands:
  `pip install -q tomli && mkdir -p /kaggle/working/shim && echo 'from tomli import *' > /kaggle/working/shim/tomllib.py`,
  then run pytest with `PYTHONPATH=/kaggle/working/shim:src/python`.
- Never time `benchmarkSet9_minimal20`: it is an easy verification set.
- Fit nothing across sweep winners by least squares. Averaging thresholds
  between runs can switch a method off entirely.
