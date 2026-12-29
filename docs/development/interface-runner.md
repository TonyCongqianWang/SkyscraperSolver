# Interface runner

`src/python/skyscraper_native/runner.py` runs batches of puzzles on the Python
interface (`src/python/skyscraper_native/`, see its README) across worker processes. It
is the shared execution layer for tuning and calibration: no per-puzzle
subprocesses, no CLI text parsing, no environment variables. It needs the
standard library and NumPy.

The commands below need the `src/python` packages importable: install them
with `pip install -e .` or set `PYTHONPATH=src/python`.

Build the libraries first. The runner never builds them, and raises
`LibraryMissingError` naming this command when one is missing:

```sh
python -m skyscraper_native.build
python -m skyscraper_native.runner --check   # load each variant, solve a few puzzles
```

`--check` prints each variant's `build_info`, compares in-process and
two-worker results on a few benchmark puzzles, and exits non-zero on a
mismatch. `--variant` and `--workers` narrow it.

## API

```python
from skyscraper_native.runner import InterfaceRunner, RunResult, available_cpus

available_cpus()                 # CPUs this process may use (affinity mask)
with InterfaceRunner(variant, workers=N, library_dir=None, work_model=None,
                     pin_cpus=False) as runner:
    runner.build_info            # dict, identical in every worker (checked at start)
    runner.default_parameters    # dict of compiled-in defaults
    runner.parameters            # the full set currently applied
    runner.set_work_model(path_or_mapping)   # -> sha256; work variants only
    runner.clear_work_model()
    result = runner.run(clues, *, givens=None, size=None, max_solutions=2,
                        parameters=None, main_node_limit=None, row_timeout=None,
                        work_seconds=None, work=False, micro=False, timing=False,
                        grids=False, chunk_size=None, domains=False)
    runner.cancel()              # from another thread or a signal handler
    runner.worker_stats()        # per worker: chunks, rows, parameter_updates, warmups
```

- **Workers.** `workers=N` starts N processes with the `spawn` start method;
  each loads its own `Solver` and workspace once. `workers=0` runs in the
  calling process, for tests and debugging. `None` uses `available_cpus()`
  workers: the number of CPUs in the process's affinity mask
  (`os.sched_getaffinity`), or `os.cpu_count()` where that is unavailable.
  Use `available_cpus()` to cap worker counts. Because of `spawn`, a script that creates a runner must
  guard its entry point with `if __name__ == "__main__":`.
- **Inputs.** `clues` is a `(count, 4 * size)` uint8 array in CLI order, a
  flat buffer with `size`, or a sequence of per-row buffers. `givens` is
  `None`, a `(count, size ** 2)` array, or a sequence of per-row buffers or
  `None` (no givens for that row). One call solves one puzzle size.
- **Parameters.** A mapping of physical values applied on top of the library
  defaults; `None` means the defaults. The runner and each worker remember
  the set in force and skip identical updates, so repeated runs with the
  same candidate cost nothing extra. The interface validates names and
  ranges before anything runs, and a rejected set leaves the pool usable.
  `native_fixed` raises `ValueError` for any non-empty `parameters`.
  After a change, timed runs warm up first; see "Timing and warm-up".
- **Budgets.** `main_node_limit`, `work_seconds` and `row_timeout` are a
  scalar for every row or one value per row; zero or `None` disables one.
  The first two are the solver's own, deterministic budgets and go to
  `Solver.solve_batch` unchanged. `row_timeout` is wall-clock time and unknown
  to the solver: the worker watches the batch and stops the solver through its
  stop flag, so it works for every variant, `native_fixed` included. Such a row
  ends with `TIMEOUT`, never early and about a tenth late. `work_seconds` needs `set_work_model`, which
  broadcasts the model and returns its SHA-256 (of the file bytes for a path; of the compact sorted-key JSON for a
  mapping).
- **Work model.** The parent reads the model file once, or normalises a
  mapping (read-only views such as `MappingProxyType` included) to plain
  JSON data, and sends that same content to every worker, so the workers
  cannot load different versions of a file that changes on disk. A missing
  or unreadable file, invalid JSON or a value that is not JSON data raises
  in the parent before anything is sent. A model the interface rejects in
  every worker raises its `ValueError`; in both cases the pool stays usable
  with its previous model. If some workers accepted a model and others
  rejected it, they would disagree, so the pool is closed and `WorkerError`
  raised.
- **Input errors.** `max_solutions` above the largest value whose solution
  scratch fits in `size_t` raises `ValueError` up front. Errors the
  interface's `solve_batch` raises while validating a chunk before solving
  (`ValueError`, `TypeError`, `OverflowError`, `MemoryError`, for example a
  scratch allocation that fails) are rejections: the run stops, the error is
  raised in the parent, and the workers, which changed nothing, stay
  usable. Values that cannot be pickled for the workers raise `TypeError`
  before anything is sent.
- **Outputs.** `work`, `micro`, `timing`, `grids` and `domains` select outputs
  as in `Solver.solve_batch`. `domains` needs `max_solutions=0`.

`RunResult` holds NumPy arrays over all rows, in input order:

| Field | Shape and type | Notes |
| --- | --- | --- |
| `status` | (N,) uint32 | `skyscraper_native.Status` values |
| `solutions_found`, `nodes`, `clue_checks`, `cells_checked`, `stored` | (N,) uint64 | |
| `setup_ns`, `solve_ns` | (N,) uint64 | zero unless `timing=True` |
| `worker` | (N,) int32 | worker that ran the row; -1 if it never started |
| `work`, `work_names` | (N, len(work_names)) uint64 | when `work=True`, `WORK_COUNTERS v4` order |
| `micro`, `micro_ticks_per_second` | (N, len(work_names), 4) uint64 | when `micro=True`: calls, samples, ticks, volume |
| `grids` | (N, max(1, max_solutions), size²) uint8 | when `grids=True`; `solution_grids(row)` |
| `domains` | (N, size²) uint16 | when `domains=True`: masks of the values each cell has in the solutions found, bit `v - 1` for value `v` |

`timed_out` masks `TIMEOUT` rows and `complete` masks rows whose search
finished (`COMPLETE` or `LIMIT`). `cancelled`, `wall_seconds`, `size` and
`max_solutions` describe the run, and `equal_results(other)` compares every
field except timing and worker placement.

Results do not depend on the worker count or the chunk size, apart from
`setup_ns`, `solve_ns`, `micro` ticks and `worker`. The tests check this
against `workers=0` and against direct `Solver.solve_batch` calls.

## Chunking and load balance

`run` splits the rows into chunks and hands each to the next idle worker,
with two chunks queued per worker so workers never wait for the parent.
The first chunks go round robin, so every worker gets one before any gets
two.

Every send to a worker happens on a per-worker sender thread; the calling
thread only reads replies. A worker reads its next chunk only after its
previous reply is written, so with a blocking send in the calling thread,
chunks whose request and reply both exceed the pipe buffer (a few hundred
KiB, e.g. thousands of rows with givens and work or micro outputs) would
leave the parent and the worker each waiting for the other. Large chunks
are therefore safe, though rarely useful.
The default chunk size, `default_chunk_size(rows, workers)`, aims for eight
chunks per worker and caps chunks at 64 rows. Inputs are pickled NumPy slices
(36 bytes per 9×9 row); shared memory would gain nothing at this size.

Measured on 2000 easy 7×7 puzzles (about 170 µs per solve, the worst case
for overhead) with three workers on a shared 4-core machine: one row per
chunk took 172 ms against an ideal 117 ms (a round trip of about 80 µs per
chunk); 16- and 64-row chunks took 121 and 122 ms, within 5% of ideal.

## Errors, cancellation and Ctrl-C

- A worker that raises or dies makes `run` (or any call) raise
  `WorkerError` with the worker's traceback or exit code. The pool is then
  shut down and the runner is closed; nothing hangs.
- Bad inputs and rejected parameter sets or work models are not worker
  failures: the error is raised in the parent and the pool stays usable
  (see "Input errors" and "Work model" above).
- `cancel()` stops the active run: rows in progress end as `CANCELLED` (or
  finish), rows not yet started stay `UNPROCESSED` with `worker == -1`, and
  `run` returns early with `cancelled=True`. The workers stay usable. It
  uses the interface's `Cancellation` tokens, so the native search stops at
  its next checkpoint.
- `close()` also ends a run that is active in another thread. With `workers=0`
  that run returns as after `cancel()`.
- Ctrl-C (`KeyboardInterrupt`) in the parent stops the searches the same
  way, gives the workers two seconds to exit, terminates any that remain,
  and re-raises. The runner is closed afterwards. Workers ignore SIGINT
  themselves. With `workers=0` the search stops and the runner stays usable.
- `pin_cpus=True` pins worker *i* to the *i*-th CPU of the parent's
  affinity mask (`os.sched_setaffinity`, where available), one CPU per
  worker, for timing measurements. More workers than `available_cpus()`
  raises `ValueError` instead of sharing CPUs. `runner.pinned_cpus` lists
  the assignment; it is all `None` where pinning is unavailable and for
  `workers=0`.

With `workers=0`, the runner's parameters and work model belong to its own
`Solver` in the calling process; other `Solver`s of the same variant keep
theirs.

## Timing and warm-up

Any parameter change marks the workspace's size tables stale
(`sky_set_parameters` in `src/c/interfaces/python/parameters.c`), and the
tables also hold one puzzle size at a time. The next solve rebuilds them
inside its setup, which then takes 1 to 5 µs instead of 0.1 to 0.25 µs. Left
alone, the first timed row on each worker after a parameter change would be an
outlier, which biases ABBA comparisons, calibration and time-based objectives.

So when `run` asks for `timing=True` or `micro=True`, a worker whose tables
are not current for the run's size (after loading, after a parameter set or
work model change, or after solving another size) first solves the first
row of its chunk untimed with a one-node budget, discards the result, and
only then solves the chunk. Untimed runs skip this, and so do timed runs
whose tables are already current. `worker_stats()` counts these solves as
`warmups`. The results themselves are unaffected. Each worker's tables
belong to its own workspace, so solves by other `Solver`s, also with
`workers=0`, do not affect them.

## Example: tuning

Score candidate parameter sets under per-row work budgets, with a timeout
penalty instead of filtering hard instances:

```python
import json
import numpy as np
from skyscraper_native.runner import InterfaceRunner

MODEL = "calibration/work_calibration.model.json"


def main():
    model = json.load(open(MODEL))
    with InterfaceRunner("work_tunable", workers=4, work_model=MODEL) as runner:
        coefficients = np.array([model["seconds_per_count"][name]
                                 for name in runner.work_names])
        budgets = np.full(len(clues), 0.5)       # or one value per row
        for candidate in (theta_plus, theta_minus):  # physical values
            result = runner.run(clues, givens=givens, max_solutions=2, work=True,
                                parameters=candidate, work_seconds=budgets)
            seconds = result.work @ coefficients + model["intercept_seconds"]
            loss = np.where(result.timed_out, 3.0 * budgets, seconds)
            ...


if __name__ == "__main__":
    main()
```

## Example: calibration

Pair native timings with work counters for the same rows. Timing runs pin
each worker to a CPU, and `worker` allows per-worker analysis:

```python
from skyscraper_native.runner import InterfaceRunner


def main():
    with InterfaceRunner("native_tunable", workers=3, pin_cpus=True) as native, \
            InterfaceRunner("work_tunable", workers=3) as counted:
        timed = native.run(clues, givens=givens, max_solutions=2,
                           parameters=configuration, timing=True,
                           row_timeout=5.0)
        counts = counted.run(clues, givens=givens, max_solutions=2,
                             parameters=configuration, work=True)
        keep = timed.complete & counts.complete
        seconds = (timed.setup_ns + timed.solve_ns)[keep] / 1e9
        counters = counts.work[keep]          # columns in counts.work_names
        per_worker = {w: seconds[timed.worker[keep] == w] for w in range(3)}


if __name__ == "__main__":
    main()
```

`work_timing_tunable` with `micro=True` adds per-section micro-timing
(`result.micro`, ticks at `result.micro_ticks_per_second`).
