# Python batch solver

With `src/python` importable (`pip install -e .` or `PYTHONPATH=src/python`),
run `python -m skyscraper_native.build` with a
GCC-compatible C compiler and linker that support LTO. A normal `pip install .`
does not include the C sources, so the libraries cannot be built from it. It uses `gcc` unless
you pass `--cc`, and `--cflags` adds shell-quoted compiler flags. The build
reads no environment variables. It places the shared libraries in
`src/python/skyscraper_native/build/`. Python 3.11 or later is required. The wrapper uses
the standard library.

| Variant | Runtime parameters | Work counters | Micro-timing |
| --- | --- | --- | --- |
| `native_fixed` | Read-only | | |
| `native_tunable` | Yes | | |
| `work_tunable` | Yes | Yes | |
| `work_timing_tunable` | Yes | Yes | Yes |

```python
from skyscraper_native import Solver, Status

solver = Solver("native_fixed")
clues = bytes(16)  # 4×4, all clues missing
result = solver.solve(clues, max_solutions=1)
assert result.rows[0].status == Status.LIMIT
first_grid = bytes(result.solution_grids(0))  # 16 row-major entries

worker = Solver("work_tunable")
default_parameters = worker.get_default_parameters()
worker.set_parameters({"SEL_FAILURE_WEIGHT_S9": 0.3})
result = worker.solve_batch(clues * 2, size=4, max_solutions=2, grids=True, work=True)
worker.reset_parameters()
```

Pass C-contiguous unsigned 8-bit buffers. Batch clues have shape
`(count, 4 * size)` in CLI order (top, bottom, left, right), with the horizontal
edges listed from row 0 and vertical edges from column 0. Optional givens have
shape `(count, size ** 2)` in row-major order. Zero means missing. Supported sizes
are 1 through 9. A flat batch needs an explicit `size`. `solve` accepts a single
flat row and delegates to `solve_batch`. Buffers from `bytearray`, `array('B')`,
memoryviews, mmap, and optional NumPy `uint8` arrays are accepted. Writable inputs
can be passed directly. Read-only inputs, including read-only mappings, are
copied once per input buffer before entering C.

Each row contains native unsigned 64-bit counts for solutions, nodes, clue
checks, cells checked, and stored grids. The statuses are `COMPLETE` (exhausted),
`LIMIT` (requested count reached), `CANCELLED` (partial search after a stop
request), `TIMEOUT` (partial search after a budget expired, see below),
`INVALID` (out-of-range clues or givens, duplicate givens, or inconsistent full
given lines), `ERROR` (solver or clock failure), and `UNPROCESSED`. When
several apply, the precedence is `ERROR`, `OUT_OF_MEMORY`, `CANCELLED`, `TIMEOUT`, `LIMIT`,
then `COMPLETE`.
A valid instance can have zero solutions. A finite-limit result only establishes
uniqueness if the search exhausted with one solution. When `timing=True`, setup
covers native reset and initialization, and solve covers the native search.
Both use monotonic elapsed nanoseconds and exclude output copies. Invalid and
unstarted rows have zero timings. Optional work and micro slots are defined
only for rows that reached search.

A positive `max_solutions` allows that many full grids per row. Zero requests
exhaustive counting with one retained scratch slot. If any solution was found,
that slot holds the last retained grid. This matches the CLI enumeration
behavior. `grids=True` copies stored grids to a packed output of shape
`(count, max(1, max_solutions), size ** 2)`. Use `solution_grids(row)` to read
only the `stored` slots. `solve` includes grid output by default. Batch calls
default to counts only. Invalid and unprocessed rows have zero stored slots.

By default the memory for `max_solutions` grids per row is reserved first. For a
single puzzle, `grow=True` makes room as solutions are found: first for 1024, and
eight times as many whenever it is full. The search goes on where it was. If
there is not enough memory for that, the solver tries four and two times as many.
Then the row stops with `OUT_OF_MEMORY`; the solutions found before are counted
and stored. They are returned without a copy, and their memory is freed with the
result. If not even the start fits, `solve` raises `MemoryError`.

With `max_solutions=0`, `domains=True` returns the values that each cell has in
the solutions found, as a native `uint16` view of `size ** 2` masks per row.
Bit `v - 1` stands for value `v`. `solution_domains(row)` returns the masks of
one row in row-major order. For a `COMPLETE` row these are the smallest domains
that keep every solution; after a `TIMEOUT` or `CANCELLED` they only cover the
solutions found so far. Without a solution all masks are zero.

Work output is a flat native `uint64` view with shape `(count, len(work_names))`
and the CLI's `WORK_COUNTERS v5` order. Micro-timing output has shape
`(count, len(work_names), 4)`, with calls, samples, ticks, and sampled volume
in `WORK_MICRO v1` order. Ticks represent wall-clock time, at
`solver.micro_ticks_per_second` ticks per second. Asking for an unsupported
output raises `ValueError`.

## Search budgets and the work model

`solve_batch` and `solve` accept two optional budgets. Each is a scalar for
every row or a one-dimensional array with one entry per row. Zero or `None`
turns a budget off.

- `main_node_limit`: non-negative integers (Python ints, lists, or integer
  buffers such as `array('Q')` or a NumPy integer array).
- `work_seconds`: finite, non-negative floats of predicted work in seconds
  (`float32` or `float64` buffers). It is available on the work variants after `set_work_model`. Otherwise passing
  it raises `ValueError`, even when it is zero.

Both are deterministic. There is no budget in real time: to limit the time,
request a stop from another thread. `InterfaceRunner` does that for its
`row_timeout` (wall-clock seconds), using `progress`, a `ctypes.c_size_t` that
holds the number of finished rows while a batch runs. The CLI has no budgets.

Every value is validated before any row starts, and an invalid value rejects
the whole call. Several budgets can be active on a row; the first to expire
stops it with `TIMEOUT`. Budgets are checked only at the main-node
checkpoint, so a row can overshoot its budget until the next
checkpoint. Each row starts with only its own budgets, and they are cleared
when the call returns.

A timed-out row keeps the solutions confirmed before the trip. The checkpoint
is skipped once the solution limit is reached. A row whose search finished but
used up its work budget after the last checkpoint also reports `TIMEOUT`. A
stop request that races a budget trip reports `CANCELLED`.

```python
from skyscraper_native import Solver, Status

clues = bytes(36 * 3)  # three 9×9 rows, all clues missing
solver = Solver("work_tunable")
digest = solver.set_work_model("calibration/work_calibration.model.json")
result = solver.solve_batch(clues, size=9, max_solutions=2, work=True,
                            main_node_limit=[0, 500, 0],
                            work_seconds=[0.05, 0.0, 0.02])
timed_out = [row.status == Status.TIMEOUT for row in result.rows]
info = solver.build_info()  # variant, commit, compiler, model SHA, parameters
solver.clear_work_model()
```

`set_work_model` takes a path to a model in the
`calibration/work_calibration.model.json` format, or an equivalent mapping.
It checks the format, the counter names and that every coefficient is finite
and non-negative. Only Python parses the JSON. The library receives the
coefficients in `work_names` order and the intercept, and computes predicted work. It returns the model's SHA-256,
and `work_model_sha256` holds it until the model is cleared. For a path,
that digest is of the file bytes.
For a mapping, it is of the compact, key-sorted JSON encoding. Like the
parameters, the model belongs to the `Solver`: it is applied to the workspace
of each batch, and other `Solver`s of the library keep their own.

`build_info()` returns the variant, ABI version, git commit (with `-dirty` for
a modified checkout), and compiler that were baked into the library, its
capabilities, the current work model SHA-256 (or `None`), and this
`Solver`'s parameter values.

Each `Solver` owns its parameters, and each workspace its prepared tables
(see [docs/development/parameters.md](../../../docs/development/parameters.md)). A `Solver`'s
parameters are applied to the workspace of each batch it solves; other
`Solver` objects of the same library keep theirs. Updates validate every key
and value before applying the complete change.
`get_default_parameters()` returns the defaults compiled into the library
(`default` in `config/parameters.toml`).
For threads, give each thread its own `Solver` (or its own workspace from
`make_workspace`): batches on different workspaces run in parallel, since
ctypes releases the GIL during a native call and the library keeps no shared
mutable state. Batches that share a workspace, such as two threads calling
`solve` on one `Solver` without a `workspace`, run one after the other.
`Solver.request_stop()` stops only that `Solver`'s running batches.
For multiprocessing, initialize a solver per worker. Use the spawn start method
when the parent is running solver threads.
`src/python/skyscraper_native/runner.py` provides such a pool, with chunked
batches, parameter caching, cancellation and NumPy results; see
`docs/development/interface-runner.md`.

## Cancellation and reusable buffers

```python
from threading import Timer
from skyscraper_native import Cancellation, Solver

solver = Solver("native_fixed")
stop = Cancellation()
timer = Timer(0.1, stop.request_stop)
timer.start()
try:
    result = solver.solve_batch(bytes(36 * 3), size=9, max_solutions=0, cancellation=stop)
finally:
    timer.cancel()
    timer.join()
```

A cancellation token is single-use. A request made before entry prevents the
first row from starting. A late request on that token cannot affect the next
batch. `solver.request_stop()` stops the batches that are running on this
`Solver` and returns whether there was one. Use a token for timers or
other requests tied to a specific batch.

The native solver observes a stop at its existing outer search checkpoints.
A pruning step can finish before the stop is observed. A row can return
`COMPLETE` or `LIMIT` if it finishes at the root or reaches a terminal path
before polling. The batch starts no more rows once it sees the stop flag.
`processed` counts rows started, including invalid or cancelled rows. A
cancelled row may retain confirmed solutions.

For repeated calls, reuse `workspace=solver.make_workspace(max_solutions=2)`.
Each solver also caches a default workspace and grows it as required. Supply
`out=OutputBuffers(results=..., grids=..., work=..., micro=..., domains=...)` to
reuse output storage. Fields take writable contiguous buffers of sufficient byte capacity.
Rows have the ABI layout and alignment of `skyscraper_native.solver.Row`.
Grid output is byte-aligned. Work and micro outputs must be aligned for
native `uint64`, domains for native `uint16`. Returned views alias reusable
output storage and can be overwritten by the next call. Keep inputs and outputs
stable while C runs and use disjoint buffers.

`include/skyscraper/solver_api.h` describes the C ABI, implemented in
`src/c/interfaces/native/solver_api.c` (shared with the WASM adapter) and
`src/c/interfaces/python/parameters.c` (runtime parameters). A caller supplies workspace, scratch, input,
and output memory and may reuse it across calls. Native code borrows it for the
duration of each call and performs no heap allocation, except through the
optional `resize` function, which works like `realloc` and enlarges the scratch. Use the reported sizes
and alignments, and pass the batch descriptor and processed count in separate
storage. The optional `budgets` buffer holds one `sky_budget` per row. Initialize the workspace once with `sky_workspace_init` before using
it. Pass that workspace to `sky_request_stop` or `sky_clear_stop` to control its
atomic flag. Puzzle resets preserve the flag. Parameters, the work model
and the work counters belong to the workspace
(`sky_set_parameters(workspace, ...)`, `sky_set_work_model(workspace, ...)`);
the library itself holds no mutable state. Different workspaces may solve
at the same time on different threads; one workspace serves one call at a
time, apart from the stop calls.

The libraries read no environment variables, and the Python wrapper and
build script do not consult `os.environ`. The tests check both. The compiler
and `git` processes that `build.py` starts still inherit the caller's
environment, as any child process does; pass `--cc`/`--cflags` to control
the build explicitly. The CLI reads no environment variables either.

Run `python -m pytest tests/python/test_interface.py tests/python/test_budgets.py`
after building.
On ELF platforms with `nm`, the suite checks that no built library imports
an allocator, `exit` or `abort`. On Linux, it also links a guarded copy of each
variant that wraps `clock_gettime` to inject clock failures and stops at fixed
points during calls. The suite compares CLI
results, including under node and work budgets, checks invalid inputs and
buffer reuse, and exercises stops in search, between rows, and racing a
budget.

## As a `skyscraper` backend

`backend.py` adapts `Solver` to the `skyscraper_api` contract and is
registered as the `native` backend of the `skyscraper` frontend (see
[docs/usage/python-api.md](../../../docs/usage/python-api.md)). `NativeBackend(variant=
"native_fixed", library_dir=None)` runs batches of puzzles of one size. Above
`max_solutions=1024` it solves the puzzles one by one, as the memory grows with
the solutions found. The native statuses are mapped one to one, except that
`OUT_OF_MEMORY` and `UNPROCESSED` (which does not occur) become `error`. In the
main thread, Ctrl-C stops a search and raises `KeyboardInterrupt`. `Solver` itself
does not react to it before a call returns, as Python handles signals only between
calls; solve in another thread and request a stop there. Everything above stays available
through `NativeBackend(...).solver` or `Solver` itself.
