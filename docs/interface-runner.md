# Interface runner

`python_scripts/interface_runner.py` runs batches of puzzles on the Python
interface (`python_interface/`, see its README) across worker processes. It
is the shared execution layer for tuning and calibration: no per-puzzle
subprocesses, no CLI text parsing, no environment variables. It needs the
standard library and NumPy.

Build the libraries first. The runner never builds them, and raises
`LibraryMissingError` naming this command when one is missing:

```sh
python python_interface/build.py
python python_scripts/interface_runner.py --check   # load each variant, solve a few puzzles
```

`--check` prints each variant's `build_info`, compares in-process and
two-worker results on a few benchmark puzzles, and exits non-zero on a
mismatch. `--variant` and `--workers` narrow it.

## API

```python
from python_scripts.interface_runner import InterfaceRunner, RunResult

with InterfaceRunner(variant, workers=N, library_dir=None, work_model=None,
                     pin_cpus=False) as runner:
    runner.build_info            # dict, identical in every worker (checked at start)
    runner.default_parameters    # dict of compiled-in defaults
    runner.parameters            # the full set currently applied
    runner.set_work_model(path_or_mapping)   # -> sha256; work variants only
    runner.clear_work_model()
    result = runner.run(clues, *, givens=None, size=None, max_solutions=2,
                        parameters=None, main_node_limit=None, cpu_seconds=None,
                        work_seconds=None, work=False, micro=False, timing=False,
                        grids=False, chunk_size=None)
    runner.cancel()              # from another thread or a signal handler
    runner.worker_stats()        # per worker: chunks, rows, parameter_updates
```

- **Workers.** `workers=N` starts N processes with the `spawn` start method;
  each loads its own `Solver` and workspace once. `workers=0` runs in the
  calling process, for tests and debugging. `None` uses one worker per
  available CPU. Because of `spawn`, a script that creates a runner must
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
- **Budgets.** `main_node_limit`, `cpu_seconds` and `work_seconds` are a
  scalar for every row or one value per row; zero or `None` disables one.
  They go to `Solver.solve_batch` unchanged, and the interface's own rules
  validate them up front. `work_seconds` needs `set_work_model`, which
  broadcasts the model and returns its SHA-256 (of the file bytes for a path,
  as the CLI's `--work-model-sha256`).
- **Outputs.** `work`, `micro`, `timing` and `grids` select outputs as in
  `Solver.solve_batch`.

`RunResult` holds NumPy arrays over all rows, in input order:

| Field | Shape and type | Notes |
| --- | --- | --- |
| `status` | (N,) uint32 | `python_interface.Status` values |
| `solutions_found`, `nodes`, `main_nodes`, `stored` | (N,) uint64 | |
| `setup_ns`, `solve_ns` | (N,) uint64 | zero unless `timing=True` |
| `worker` | (N,) int32 | worker that ran the row; -1 if it never started |
| `work`, `work_names` | (N, 48) uint64 | when `work=True`, `WORK_COUNTERS v1` order |
| `micro`, `micro_ticks_per_second` | (N, 48, 4) uint64 | when `micro=True`: calls, samples, ticks, volume |
| `grids` | (N, max(1, max_solutions), size²) uint8 | when `grids=True`; `solution_grids(row)` |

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
- `cancel()` stops the active run: rows in progress end as `CANCELLED` (or
  finish), rows not yet started stay `UNPROCESSED` with `worker == -1`, and
  `run` returns early with `cancelled=True`. The workers stay usable. It
  uses the interface's `Cancellation` tokens, so the native search stops at
  its next checkpoint.
- Ctrl-C (`KeyboardInterrupt`) in the parent stops the searches the same
  way, gives the workers two seconds to exit, terminates any that remain,
  and re-raises. The runner is closed afterwards. Workers ignore SIGINT
  themselves. With `workers=0` the search stops and the runner stays usable.
- `pin_cpus=True` pins worker *i* to the *i*-th CPU the parent may use
  (`os.sched_setaffinity`, where available), for timing measurements.
  `runner.pinned_cpus` lists the assignment.

With `workers=0`, parameters and the work model live in the library loaded
by the calling process, which every `Solver` of that variant in the process
shares; the runner always compares with the live values.

## Example: tuning

Score candidate parameter sets under per-row work budgets, with a timeout
penalty instead of filtering hard instances:

```python
import json
import numpy as np
from python_scripts.interface_runner import InterfaceRunner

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
from python_scripts.interface_runner import InterfaceRunner


def main():
    with InterfaceRunner("native_tunable", workers=3, pin_cpus=True) as native, \
            InterfaceRunner("work_tunable", workers=3) as counted:
        timed = native.run(clues, givens=givens, max_solutions=2,
                           parameters=configuration, timing=True,
                           cpu_seconds=5.0)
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
