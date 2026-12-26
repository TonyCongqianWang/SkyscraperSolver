#!/usr/bin/env python3
"""Run batches of puzzles on the Python interface across worker processes.

``InterfaceRunner`` owns a pool of spawned worker processes. Each worker loads
its own ``skyscraper_native.Solver`` for one library variant once and reuses
its workspace for every chunk. ``run`` splits the rows into chunks, hands them
to idle workers, and gathers the per-row results into NumPy arrays in input
order. Results do not depend on the worker count or the chunk size, apart
from the timing fields and ``worker``.

    from skyscraper_native.runner import InterfaceRunner

    with InterfaceRunner("work_tunable", workers=3) as runner:
        runner.set_work_model("calibration/work_calibration.model.json")
        result = runner.run(clues, size=9, max_solutions=2, work=True,
                            parameters={"SEL_FAILURE_WEIGHT_S9": 0.3},
                            work_seconds=0.5)
        penalised = result.timed_out

``workers=0`` runs every chunk in the calling process, which is handy for
tests and debugging. The libraries are built by ``python -m
skyscraper_native.build``; the runner never builds them. Nothing here
reads or sets environment variables.

Run ``python -m skyscraper_native.runner --check`` for a quick
self-test of the built libraries. See docs/interface-runner.md.
"""

import argparse
from collections.abc import Mapping
import ctypes
import hashlib
import json
from math import ceil, isfinite
from multiprocessing import connection as mp_connection
import multiprocessing
from numbers import Real
from operator import index
import os
from pathlib import Path
import pickle
import queue
import shlex
import signal
import sys
import threading
import time
import traceback
from types import SimpleNamespace
import weakref

import numpy as np

from .build import HERE as _INTERFACE_DIR, ROOT, SUFFIX, VARIANTS
from .solver import Cancellation, Solver, Status, _budget_values

__all__ = ["InterfaceRunner", "RunResult", "WorkerError", "LibraryMissingError",
           "BUILD_COMMAND", "DEFAULT_LIBRARY_DIR", "available_cpus", "default_chunk_size"]

DEFAULT_LIBRARY_DIR = _INTERFACE_DIR / "build"
BUILD_COMMAND = "python -m skyscraper_native.build"
# Row in the ABI layout of skyscraper_native.solver.Row.
ROW_DTYPE = np.dtype([(name, np.uint64) for name in (
    "solutions_found", "nodes", "clue_checks", "cells_checked", "setup_ns", "solve_ns",
    "stored")]
    + [("status", np.uint32), ("_reserved", np.uint32)])
_UINT64_MAX = 2**64 - 1
# Upper bound for the default chunk size. Chunks this large already make the
# per-chunk IPC cost negligible next to even the easiest solves.
MAX_DEFAULT_CHUNK = 64
# Chunks per worker the default chunk size aims for, so that the last chunks
# finish close together however uneven the rows are.
CHUNKS_PER_WORKER = 8
# Chunks queued per worker, so a worker never waits for the parent.
PIPELINE_DEPTH = 2
STARTUP_TIMEOUT = 120.0
SHUTDOWN_GRACE = 2.0
POLL_SECONDS = 0.2
# How often a worker's watcher looks at a batch with row timeouts: a tenth of
# the shortest one, within these bounds (seconds).
MIN_TICK, MAX_TICK = 0.001, 0.05


class _Rejected(Exception):
    """A worker's solve_batch refused a chunk's inputs (re-raised as .error)."""

    def __init__(self, error):
        super().__init__(error)
        self.error = error


class WorkerError(RuntimeError):
    """A worker process raised an exception or died. The pool is shut down."""


class LibraryMissingError(FileNotFoundError):
    """The shared library of the requested variant has not been built."""


def default_chunk_size(rows, workers):
    """Chunk size used when ``run`` gets ``chunk_size=None``.

    It aims at CHUNKS_PER_WORKER chunks per worker, capped at
    MAX_DEFAULT_CHUNK rows: small enough to balance uneven rows, large enough
    that the per-chunk round trip (tens of microseconds) is amortised.
    """
    return max(1, min(MAX_DEFAULT_CHUNK, ceil(rows / (max(1, workers) * CHUNKS_PER_WORKER))))


class RunResult:
    """Per-row results of ``InterfaceRunner.run`` as NumPy arrays in input order.

    Attributes (N = number of rows):

    - ``status`` (N,) uint32: ``skyscraper_native.Status`` values. Rows that
      never started (after ``cancel``) are ``Status.UNPROCESSED``.
    - ``solutions_found``, ``nodes``, ``clue_checks``, ``cells_checked``, ``stored`` (N,) uint64.
    - ``setup_ns``, ``solve_ns`` (N,) uint64: monotonic nanoseconds when
      ``timing=True``, else zero.
    - ``worker`` (N,) int32: index of the worker that ran the row (0 for
      ``workers=0``), -1 for rows that never started (UNPROCESSED).
      Useful for per-worker timing analysis.
    - ``work`` (N, len(work_names)) uint64 or None; ``work_names`` is the
      counter order (empty when work was not requested).
    - ``micro`` (N, len(work_names), 4) uint64 or None: calls, samples,
      ticks and sampled volume, as in the interface (WORK_MICRO v1).
      ``micro_ticks_per_second`` converts ticks to seconds.
    - ``grids`` (N, max(1, max_solutions), size ** 2) uint8 or None; only
      the first ``stored[row]`` slots of a row are defined.
    - ``domains`` (N, size ** 2) uint16 or None: masks of the values each cell
      has in the solutions found (bit v - 1 for value v).
    - ``size``, ``max_solutions``, ``cancelled`` (a cancel() hit this run)
      and ``wall_seconds`` (elapsed time of the whole run).
    """

    __slots__ = ("status", "solutions_found", "nodes", "clue_checks",
                 "cells_checked", "stored", "setup_ns", "solve_ns", "worker", "work", "work_names", "micro",
                 "micro_ticks_per_second", "grids", "domains", "size", "max_solutions",
                 "cancelled", "wall_seconds")

    # Fields that do not depend on the worker count or on timing.
    DETERMINISTIC_FIELDS = ("status", "solutions_found", "nodes", "clue_checks",
                            "cells_checked", "stored", "work", "grids", "domains")

    def __init__(self, **fields):
        for name in self.__slots__:
            setattr(self, name, fields.get(name))

    def __len__(self):
        return len(self.status)

    def __repr__(self):
        counts = {Status(code).name: int(n) for code, n in
                  zip(*np.unique(self.status, return_counts=True))}
        return f"RunResult(rows={len(self)}, size={self.size}, status={counts})"

    @property
    def timed_out(self):
        """Mask of rows stopped by a budget or their timeout (Status.TIMEOUT)."""
        return self.status == Status.TIMEOUT

    @property
    def complete(self):
        """Mask of rows whose search finished: Status.COMPLETE (exhausted) or
        Status.LIMIT (max_solutions reached). A COMPLETE row with one
        solution is proven unique."""
        return (self.status == Status.COMPLETE) | (self.status == Status.LIMIT)

    def solution_grids(self, row):
        """The stored grids of one row, shape (stored[row], size ** 2)."""
        if self.grids is None:
            raise ValueError("Grids were not requested")
        return self.grids[row, :int(self.stored[row])]

    def equal_results(self, other):
        """True when every field except timing and worker placement agrees."""
        for name in self.DETERMINISTIC_FIELDS:
            mine, theirs = getattr(self, name), getattr(other, name)
            if (mine is None) != (theirs is None):
                return False
            if mine is not None and not np.array_equal(mine, theirs):
                return False
        return True


# --- worker side -----------------------------------------------------------

STOP_ALL = -1


class _StopSignal:
    """Stop requests that keep working when a worker process dies.

    ``generation`` holds the id of the cancelled run, or STOP_ALL. Each
    worker has a semaphore that wakes its watcher thread. Neither ever
    blocks the parent: a multiprocessing.Event can deadlock in set() once a
    process waiting on it has been killed.
    """

    def __init__(self, context, workers):
        if context is None:
            self.generation = SimpleNamespace(value=0)
            self.wakeups = [threading.Semaphore(0)]
        else:
            self.generation = context.RawValue(ctypes.c_int64, 0)
            self.wakeups = [context.Semaphore(0) for _ in range(workers)]

    def request(self, run_id):
        self.generation.value = run_id
        for wakeup in self.wakeups:
            wakeup.release()

    def cancelled(self, run_id):
        return self.generation.value in (run_id, STOP_ALL)


class _Watched:
    """A batch in progress, as the worker's watcher thread sees it.

    The solver has no clock of its own. The watcher follows the number of
    finished rows and stops the batch when its current row has run for
    longer than that row's timeout; ``expired`` is then the row's index.
    """

    def __init__(self, run_id, timeouts=None):
        self.run_id = run_id
        self.token = Cancellation()
        # Not a row until the solver starts and sets it to 0, so that the
        # preparation of the batch does not count as time of its first row.
        self.progress = ctypes.c_size_t(-1)
        self.timeouts = timeouts
        self.expired = None
        # The row seen last, and when it was first seen. A stop needs two
        # looks at a row, so every batch gets ahead whatever the timeout.
        self.row = self.since = None
        # How often to look, None for only when a run is cancelled.
        self.tick = None
        if timeouts is not None and (timeouts > 0).any():
            shortest = float(timeouts[timeouts > 0].min())
            self.tick = min(MAX_TICK, max(MIN_TICK, shortest / 10))

    def check(self, stop):
        now = time.monotonic()
        if stop.cancelled(self.run_id):
            self.token.request_stop()
        elif self.tick is not None and self.expired is None:
            row = self.progress.value
            if row != self.row:
                self.row, self.since = row, now
            elif row < len(self.timeouts) and 0 < self.timeouts[row] <= now - self.since:
                self.expired = row
                self.token.request_stop()


class _WorkerState:
    """One solver and its workspace; shared by both backends."""

    def __init__(self, index, variant, library_dir, stop):
        self.index = index
        self.solver = Solver(variant, library_dir=library_dir)
        self.stop = stop
        self.lock = threading.Lock()
        self.watched = None
        # Puzzle size whose tables the workspace holds, or None
        # after loading and after any parameter or work-model change. The
        # first solve of another size rebuilds them inside setup_ns.
        self.warm_size = None
        self.fault = None
        self.closed = False
        self.stats = {"chunks": 0, "rows": 0, "parameter_updates": 0, "warmups": 0}
        threading.Thread(target=self._watch, name="runner-cancel-watch", daemon=True).start()

    def _watch(self):
        # A token bound after this check sees the request in run() instead.
        wakeup = self.stop.wakeups[self.index]
        tick = None
        while True:
            wakeup.acquire(timeout=tick)
            with self.lock:
                if self.closed and self.watched is None:
                    return
                if self.watched is not None:
                    self.watched.check(self.stop)
                tick = None if self.watched is None else self.watched.tick

    def ready(self):
        solver = self.solver
        return {"build_info": solver.build_info(),
                "defaults": solver.get_default_parameters(),
                "work_names": solver.work_names,
                "micro_ticks_per_second": solver.micro_ticks_per_second,
                "max_size": solver._library.max_size,
                "max_solutions_limit": _max_solutions_limit(solver._library.dll)}

    def handle(self, message):
        kind = message[0]
        if self.fault == "reject" and kind in ("parameters", "model"):
            self.fault = None
            return ("rejected", ValueError(f"Injected rejection in runner worker {self.index}"))
        if kind == "run":
            return self.run(*message[1:])
        if kind == "parameters":
            return self.apply_parameters(message[1])
        if kind == "model":
            return self.apply_model(message[1])
        if kind == "stats":
            return ("ok", dict(self.stats))
        if kind == "fault":
            self.fault = message[1]
            return ("ok", None)
        raise ValueError(f"Unknown runner message {kind!r}")

    def apply_parameters(self, values):
        # The Solver owns its parameters, so no other Solver can change them.
        if values == self.solver.get_parameters():
            return ("ok", False)
        try:
            self.solver.set_parameters(values)
        except (KeyError, TypeError, ValueError) as error:
            return ("rejected", error)
        self.warm_size = None
        self.stats["parameter_updates"] += 1
        return ("ok", True)

    def apply_model(self, model):
        try:
            if model is None:
                self.solver.clear_work_model()
                digest = None
            else:
                digest = self.solver.set_work_model(model)
        except (OSError, TypeError, ValueError) as error:
            return ("rejected", error)
        self.warm_size = None
        return ("ok", digest)

    def warm_up(self, clues, givens, options):
        """Solve the first row untimed with a one-node budget and discard it,
        so the next timed row does not pay for rebuilding the depth tables."""
        self.solver.solve_batch(
            clues[:1], givens=None if givens is None else givens[:1],
            size=options["size"], max_solutions=options["max_solutions"],
            work=options["work"], micro=options["micro"], main_node_limit=1)
        self.stats["warmups"] += 1

    def run(self, chunk, run_id, clues, givens, options, budgets):
        fault, self.fault = self.fault, None
        if fault == "raise":
            raise RuntimeError(f"Injected fault in runner worker {self.index}")
        if fault == "exit":
            os._exit(70)
        if fault == "hang":
            while True:
                time.sleep(1)
        try:
            if (options["timing"] or options["micro"]) and len(clues) \
                    and self.warm_size != options["size"] and not self.stop.cancelled(run_id):
                self.warm_up(clues, givens, options)
            outputs = self.solve_rows(run_id, clues, givens, options, budgets)
        except (ValueError, TypeError, OverflowError, MemoryError) as error:
            # solve_batch validates everything before it solves, so the
            # solver is unchanged: reject the chunk and keep the worker.
            return ("rejected", chunk, error)
        done = int(np.count_nonzero(outputs[0]["status"]))
        if done:
            self.warm_size = options["size"]
        self.stats["chunks"] += 1
        self.stats["rows"] += done
        return ("done", chunk, *outputs)

    def solve_rows(self, run_id, clues, givens, options, budgets):
        """Solve every row: one batch, and another for the rows after each
        row whose timeout stopped the batch."""
        count = len(clues)
        budgets = {name: np.broadcast_to(value, count) for name, value in budgets.items()}
        timeouts = budgets.pop("row_timeout", None)
        outputs, start = None, 0
        while True:
            watched = _Watched(run_id, None if timeouts is None else timeouts[start:])
            values, done = self.solve_batch(
                watched, clues[start:], None if givens is None else givens[start:],
                options, {name: np.ascontiguousarray(value[start:])
                          for name, value in budgets.items()})
            if outputs is None:
                outputs = values
            else:
                for output, value in zip(outputs, values):
                    if output is not None:
                        output[start:] = value
            start += done
            if start >= count or self.stop.cancelled(run_id):
                return outputs

    def solve_batch(self, watched, clues, givens, options, budgets):
        """Run one batch under the watcher. Returns its output arrays and the
        number of rows that are done."""
        with self.lock:
            self.watched = watched
            if self.stop.cancelled(watched.run_id):
                watched.token.request_stop()
        if watched.tick is not None:
            self.stop.wakeups[self.index].release()
        try:
            result = self.solver.solve_batch(
                clues, givens=givens, cancellation=watched.token,
                progress=watched.progress, **options, **budgets)
        finally:
            with self.lock:
                self.watched = None
            if self.closed:  # let the watcher see that it can end
                self.stop.wakeups[self.index].release()
        count, done = len(clues), result.processed
        rows = np.frombuffer(result.rows, dtype=ROW_DTYPE, count=count).copy()
        if done and rows["status"][done - 1] == Status.CANCELLED \
                and not self.stop.cancelled(watched.run_id):
            if watched.expired == done - 1:
                rows["status"][done - 1] = Status.TIMEOUT
            else:  # the row had finished, and the stop met the next one
                done -= 1
        work = micro = grids = domains = None
        if result.work is not None:
            work = np.frombuffer(result.work, dtype=np.uint64).reshape(count, -1).copy()
        if result.micro is not None:
            micro = np.frombuffer(result.micro, dtype=np.uint64).reshape(count, -1, 4).copy()
        if result.grids is not None:
            grids = np.frombuffer(result.grids, dtype=np.uint8).reshape(
                count, result.grid_slots, result.size ** 2).copy()
        if result.domains is not None:
            domains = np.frombuffer(result.domains, dtype=np.uint16).reshape(count, -1).copy()
        return (rows, work, micro, grids, domains), done


def _max_solutions_limit(dll):
    """Largest max_solutions whose solution scratch size fits in size_t."""
    low, high = 1, _UINT64_MAX  # sky_scratch_size is non-zero up to an overflow
    if dll.sky_scratch_size(high):
        return high
    while high - low > 1:
        middle = (low + high) // 2
        if dll.sky_scratch_size(middle):
            low = middle
        else:
            high = middle
    return low


def _dumps(message):
    """Pickle a message for a worker; unpicklable content is a TypeError."""
    try:
        return pickle.dumps(message, protocol=pickle.HIGHEST_PROTOCOL)
    except (pickle.PicklingError, TypeError, AttributeError, RecursionError) as error:
        raise TypeError(f"Cannot send this value to the runner workers: {error}") from None


def _put(conn, message):
    # Pickle to bytes first: Connection.send pickles into a BytesIO whose
    # exported buffer outlives a failed send in the traceback.
    conn.send_bytes(pickle.dumps(message, protocol=pickle.HIGHEST_PROTOCOL))


def _put_reply(conn, reply):
    """Send a worker reply; a rejection whose error cannot be pickled is sent
    as a ValueError carrying its text."""
    try:
        data = pickle.dumps(reply, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        if reply[0] != "rejected":
            raise
        error = reply[-1]
        data = pickle.dumps(reply[:-1] + (ValueError(f"{type(error).__name__}: {error}"),),
                            protocol=pickle.HIGHEST_PROTOCOL)
    conn.send_bytes(data)


def _get(conn):
    return pickle.loads(conn.recv_bytes())


def _worker_main(conn, index, variant, library_dir, cpu, stop):
    """Entry point of a spawned worker process."""
    # Ctrl-C reaches the whole process group; the parent handles it and stops
    # the workers through the stop signal.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        if cpu is not None:
            os.sched_setaffinity(0, {cpu})
        state = _WorkerState(index, variant, library_dir, stop)
        _put(conn, ("ready", state.ready()))
        while True:
            message = _get(conn)
            if message[0] == "close":
                break
            _put_reply(conn, state.handle(message))
    except BaseException:  # report everything, including SystemExit
        try:
            _put(conn, ("error", traceback.format_exc()))
        except Exception:
            pass
        os._exit(1)
    finally:
        conn.close()


# --- parent side -----------------------------------------------------------

class _Sender:
    """Writes pickled messages to one worker from a background thread.

    A send blocks once the pipe buffer is full, until the worker reads. The
    worker only reads between chunks, after its reply is sent, so a parent
    that blocked on sending the next chunk while the worker blocked on
    sending a large reply would deadlock. With every send on this thread the
    parent's main thread only ever waits on replies, which it always drains.
    """

    _CLOSE = pickle.dumps(("close",), protocol=pickle.HIGHEST_PROTOCOL)

    def __init__(self, conn, name):
        self.conn = conn
        self.queue = queue.SimpleQueue()
        self.error = None
        self.thread = threading.Thread(target=self._loop, name=name, daemon=True)
        self.thread.start()

    def _loop(self):
        while True:
            data = self.queue.get()
            if data is None:
                return
            try:
                self.conn.send_bytes(data)
            except BaseException as error:  # the worker is gone; reported by the parent
                self.error = error
                return

    @property
    def broken(self):
        return self.error is not None or not self.thread.is_alive()

    def put(self, data):
        """Queue bytes for the worker; False when the sender has stopped."""
        if self.broken:
            return False
        self.queue.put(data)
        return True

    def close(self):
        """Queue the worker's close message and stop the thread. Never raises."""
        self.queue.put(self._CLOSE)
        self.queue.put(None)


def _shutdown(processes, connections, senders, stop, grace=SHUTDOWN_GRACE):
    """Stop the workers: cancel their searches, ask them to exit, drain
    replies, then terminate whatever is left after the grace period."""
    stop.request(STOP_ALL)
    for sender in senders:
        sender.close()
    deadline = time.monotonic() + grace
    open_connections = list(connections)
    while open_connections and any(p.is_alive() for p in processes):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        # Drain replies so a worker blocked on a full pipe can reach "close".
        for conn in mp_connection.wait(open_connections, timeout=min(remaining, 0.05)):
            try:
                conn.recv_bytes()
            except (EOFError, OSError):
                open_connections.remove(conn)
    for process in processes:
        process.join(max(0.0, deadline - time.monotonic()))
        if process.is_alive():
            process.terminate()
            process.join(1.0)
        if process.is_alive():
            process.kill()
            process.join()
    # With the workers gone a pending send fails at once; let the sender
    # threads finish before their connections are closed under them.
    for sender in senders:
        sender.thread.join(1.0)
    for conn in connections:
        conn.close()


def _library_path(variant, library_dir):
    if variant not in VARIANTS:
        raise ValueError(f"Unknown solver variant {variant!r}; "
                         f"expected one of {', '.join(VARIANTS)}")
    directory = Path(DEFAULT_LIBRARY_DIR if library_dir is None else library_dir).resolve()
    path = directory / (variant + SUFFIX)
    if not path.is_file():
        raise LibraryMissingError(
            f"Solver library {path} is missing. Build the interface libraries "
            f"from the repository root with: {BUILD_COMMAND}")
    return directory


def _uint8_rows(values, width, name, optional_rows=False):
    """Normalise clues or givens to a C-contiguous (count, width) uint8 array.

    Accepts a uint8 buffer or array of shape (count, width) or (count * width,),
    an integer array with values 0..255, or a sequence of per-row buffers
    (None entries allowed for givens and mean "no givens").
    """
    if isinstance(values, (list, tuple)) and values and (
            values[0] is None or isinstance(values[0], (bytes, bytearray, memoryview, np.ndarray))):
        rows = []
        for item in values:
            if item is None:
                if not optional_rows:
                    raise ValueError(f"{name} rows cannot be None")
                rows.append(np.zeros(width, np.uint8))
            else:
                rows.append(_uint8_rows(item, width, name).reshape(-1))
        array = np.stack(rows) if rows else np.zeros((0, width), np.uint8)
    elif isinstance(values, (bytes, bytearray)) or (
            isinstance(values, memoryview) and values.format in ("B", "c")):
        array = np.frombuffer(values, dtype=np.uint8)
    else:
        array = np.asarray(values)
        if array.dtype != np.uint8:
            if array.dtype.kind not in "iu" or (array.size and (
                    array.min() < 0 or array.max() > 255)):
                raise ValueError(f"{name} must hold integers between 0 and 255")
            array = array.astype(np.uint8)
    if array.ndim == 1 and array.size % width == 0:
        array = array.reshape(-1, width)
    if array.ndim != 2 or array.shape[1] != width:
        raise ValueError(f"{name} must have shape (count, {width})")
    return np.ascontiguousarray(array)


def _budget_column(value, count, name, integer):
    """Validate one budget with the interface's own rules; return a scalar,
    a per-row NumPy array, or None."""
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) and np.ndim(value) == 0:
        return _budget_values(value, 1, name, integer)[0]
    if isinstance(value, (list, tuple)):
        values = _budget_values(value, count, name, integer)
    else:
        values = _budget_values(value, count, name, integer)
    return np.array(values, dtype=np.uint64 if integer else np.float64)


def _check_parameters(parameters, defaults, tunable):
    """Merge physical overrides onto the defaults; None for "no change"."""
    if parameters is None:
        parameters = {}
    if not isinstance(parameters, Mapping):
        raise TypeError("parameters must be a mapping of parameter names to values")
    if not tunable:
        if parameters:
            raise ValueError("This solver variant has fixed parameters; "
                             "use a *_tunable variant to apply parameters")
        return None
    merged = dict(defaults)
    for name, value in parameters.items():
        if name not in defaults:
            raise KeyError(name)
        if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(float(value)):
            raise TypeError(f"{name} requires a finite real number")
        kind = type(defaults[name])
        if kind is int and value != int(value):
            raise ValueError(f"{name} requires an integer")
        merged[name] = kind(value)
    return merged


def _json_data(model):
    """A work-model mapping as plain JSON data (dicts, lists, numbers, ...).

    Nested mappings become dicts, so read-only views such as MappingProxyType
    work. The interface hashes a mapping as compact sorted-key JSON, which
    this round trip leaves unchanged.
    """
    def plain(value):
        if isinstance(value, Mapping):
            return dict(value)
        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")

    try:
        return json.loads(json.dumps(model, default=plain, allow_nan=False, sort_keys=True))
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError(f"Work model must be JSON serializable: {error}") from None


class _LocalBackend:
    """workers=0: one in-process solver driven by the same message handler."""

    def __init__(self, variant, library_dir, stop):
        self.state = _WorkerState(0, variant, library_dir, stop)
        self.processes = []

    def ready(self):
        return [self.state.ready()]

    def broadcast(self, message):
        return [self.state.handle(message)]

    def close(self):
        # A run in another thread ends as after cancel().
        # The watcher must not end before a batch that starts now sees the stop.
        self.state.stop.generation.value = STOP_ALL
        self.state.closed = True
        self.state.stop.request(STOP_ALL)


class InterfaceRunner:
    """A pool of interface solvers for one library variant.

    ``InterfaceRunner(variant, workers=N, library_dir=None, work_model=None,
    pin_cpus=False)`` starts N spawned worker processes (``workers=0`` runs in
    the calling process). Each worker loads its own Solver and workspace once.
    Use it as a context manager or call ``close()``.

    Raises LibraryMissingError (a FileNotFoundError) naming the build command
    when the variant's library has not been built, and WorkerError when a
    worker fails to start or later dies or raises; the pool is then shut
    down and every further call raises.
    """

    def __init__(self, variant="native_fixed", *, workers=None, library_dir=None,
                 work_model=None, pin_cpus=False):
        if workers is None:
            workers = available_cpus()
        workers = index(workers)
        if workers < 0:
            raise ValueError("workers must be non-negative")
        self.variant = variant
        self.workers = workers
        self.library_dir = _library_path(variant, library_dir)
        self.pinned_cpus = [None] * workers
        if pin_cpus and workers and hasattr(os, "sched_setaffinity"):
            cpus = _allowed_cpus()
            if workers > len(cpus):
                raise ValueError(
                    f"pin_cpus needs one CPU per worker: {workers} workers but this "
                    f"process may only use {len(cpus)} CPUs ({cpus}); see available_cpus()")
            self.pinned_cpus = cpus[:workers]
        self._closed = False
        self._run_lock = threading.Lock()
        self._state_lock = threading.RLock()  # cancel() may run in a signal handler
        self._active = False
        self._run_id = 0
        self._processes = []
        self._connections = []
        self._senders = []
        if workers == 0:
            self._stop = _StopSignal(None, 1)
            self._local = _LocalBackend(variant, self.library_dir, self._stop)
            ready = self._local.ready()
            self._finalizer = None
        else:
            self._local = None
            context = multiprocessing.get_context("spawn")
            self._stop = _StopSignal(context, workers)
            # The finalizer holds the (growing) lists, so a failed start and a
            # runner that is never closed both stop their workers.
            self._finalizer = weakref.finalize(
                self, _shutdown, self._processes, self._connections, self._senders,
                self._stop)
            try:
                for i in range(workers):
                    parent, child = context.Pipe()
                    process = context.Process(
                        target=_worker_main, name=f"interface-runner-{variant}-{i}",
                        args=(child, i, variant, str(self.library_dir), self.pinned_cpus[i],
                              self._stop), daemon=True)
                    self._connections.append(parent)
                    self._senders.append(_Sender(parent, f"runner-send-{i}"))
                    process.start()
                    child.close()
                    self._processes.append(process)
                ready = self._gather([None] * workers, timeout=STARTUP_TIMEOUT)
            except BaseException:
                self._abort()
                raise
        first = ready[0]
        for other in ready[1:]:
            if other != first:
                self._abort()
                raise WorkerError("Workers loaded libraries with different build information")
        self._build_info = first["build_info"]
        self._defaults = first["defaults"]
        self.work_names = tuple(first["work_names"])
        self.micro_ticks_per_second = first["micro_ticks_per_second"]
        self._max_size = first["max_size"]
        self._max_solutions_limit = first["max_solutions_limit"]
        self._parameters = dict(self._build_info["parameters"])
        self._work_model_sha256 = None
        if work_model is not None:
            try:
                self.set_work_model(work_model)
            except BaseException:
                self.close()
                raise

    # -- lifecycle -----------------------------------------------------------

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        """Stop the workers and the search of a run in another thread. Idempotent."""
        if self._closed:
            return
        self._abort()

    def _abort(self):
        self._closed = True
        if self._local is not None:
            self._local.close()
        elif self._finalizer is not None:
            self._finalizer()

    @property
    def closed(self):
        return self._closed

    def _check_open(self):
        if self._closed:
            raise RuntimeError("The InterfaceRunner is closed")

    # -- configuration -------------------------------------------------------

    @property
    def build_info(self):
        """Library identity, as Solver.build_info(), checked identical in every
        worker at start. ``work_model_sha256`` and ``parameters`` reflect the
        model and the parameter set currently applied by the runner."""
        info = dict(self._build_info)
        info["work_model_sha256"] = self.work_model_sha256
        info["parameters"] = self.parameters
        return info

    @property
    def default_parameters(self):
        """The parameter defaults compiled into the library."""
        return dict(self._defaults)

    @property
    def parameters(self):
        """The full parameter set currently applied in the workers."""
        if self._local is not None:
            return self._local.state.solver.get_parameters()
        return dict(self._parameters)

    @property
    def tunable(self):
        return bool(self._build_info["tunable"])

    @property
    def work_model_sha256(self):
        """SHA-256 of the work model set with set_work_model, or None."""
        if self._local is not None:
            return self._local.state.solver.work_model_sha256
        return self._work_model_sha256

    def set_work_model(self, model):
        """Set the work model in every worker (work variants only).

        ``model`` is a path (relative paths resolve against the current
        directory) or a mapping, as for Solver.set_work_model. Returns the
        SHA-256: of the file bytes for a path,
        of the compact sorted-key JSON for a mapping.

        The parent reads the file, or normalises the mapping to plain JSON
        data, once and sends the same content to every worker, so the workers
        cannot disagree. Unreadable files and values that are not JSON data
        raise here; a model the interface rejects raises its error. In both
        cases the pool stays usable and keeps its previous model. If some
        workers accept the model and others reject it, the pool is closed and
        WorkerError is raised.
        """
        self._check_open()
        if not self._build_info["work"]:
            raise ValueError("Work models need a work variant")
        if model is None:
            self.clear_work_model()
            return None
        file_digest = None
        if isinstance(model, Mapping):
            model = _json_data(model)
        elif isinstance(model, (str, os.PathLike)):
            path = Path(model).resolve()
            if self._local is not None:
                model = str(path)  # one process: the solver reads it once
            else:
                payload = path.read_bytes()
                file_digest = hashlib.sha256(payload).hexdigest()
                try:
                    model = json.loads(payload)
                except ValueError as error:
                    raise ValueError(f"Work model {path} is not valid JSON: {error}") from None
                if not isinstance(model, dict):
                    raise ValueError("Work model must be a JSON object")
        else:
            raise TypeError("Work model must be a path or a mapping")
        with self._run_lock:
            self._check_open()
            digests = self._broadcast(("model", model))
        if len(set(digests)) != 1:
            self._abort()
            raise WorkerError("Workers computed different work model digests; "
                              "the pool is closed")
        self._work_model_sha256 = file_digest or digests[0]
        return self.work_model_sha256

    def clear_work_model(self):
        """Remove the work model from every worker (work variants only)."""
        self._check_open()
        if not self._build_info["work"]:
            raise ValueError("Work models need a work variant")
        with self._run_lock:
            self._check_open()
            self._broadcast(("model", None))
        self._work_model_sha256 = None

    def worker_stats(self):
        """Per-worker counters: chunks, rows, parameter_updates and warmups
        (untimed warm-up solves, see ``run``)."""
        self._check_open()
        with self._run_lock:
            return self._broadcast(("stats",))

    def _apply_parameters(self, parameters):
        merged = _check_parameters(parameters, self._defaults, self.tunable)
        # This cache only saves messages to worker processes. In-process, the
        # worker compares with its solver's values itself.
        if merged is None or (merged == self._parameters and self._local is None):
            return
        self._broadcast(("parameters", merged))
        self._parameters = merged

    # -- messaging -----------------------------------------------------------

    def _broadcast(self, message):
        """Send one message to every worker; return the payloads in worker order.

        A message that cannot be pickled raises TypeError before anything is
        sent. When every worker answers ("rejected", error), that error is
        raised and the pool stays usable (the interface validates atomically,
        so nothing changed). Mixed answers mean the workers now disagree:
        the pool is closed and WorkerError raised. Every other failure also
        closes the pool.
        """
        if self._local is not None:
            replies = self._local.broadcast(message)
        else:
            data = _dumps(message)
            try:
                replies = self._gather([data] * self.workers, timeout=None)
            except BaseException:
                self._abort()
                raise
        rejected = [reply[1] for reply in replies if reply[0] == "rejected"]
        if rejected:
            if len(rejected) < len(replies):
                self._abort()
                raise WorkerError(
                    f"Runner workers disagreed on {message[0]!r}: {len(rejected)} of "
                    f"{len(replies)} rejected it ({rejected[0]!r}); the pool is closed")
            raise rejected[0]
        return [reply[1] for reply in replies]

    def _send(self, worker, data):
        """Queue pickled bytes for a worker; raise WorkerError if it is gone."""
        if not self._senders[worker].put(data):
            raise self._death(worker)

    def _receive(self, conn, worker):
        try:
            reply = _get(conn)
        except (EOFError, OSError):
            failure = self._death(worker)
        else:
            if reply[0] == "error":
                raise self._raised(worker, reply[1])
            return reply
        raise failure

    def _raised(self, worker, report):
        return WorkerError(f"Runner worker {worker} ({self.variant}) raised:\n{report}")

    def _death(self, worker):
        """The error for a worker that is gone, preferring its own report."""
        conn = self._connections[worker]
        try:
            while conn.poll():
                reply = _get(conn)
                if reply[0] == "error":
                    return self._raised(worker, reply[1])
        except (EOFError, OSError, pickle.UnpicklingError):
            pass
        process = self._processes[worker]
        process.join(0.5)
        return WorkerError(f"Runner worker {worker} ({self.variant}) died "
                           f"(exit code {process.exitcode})")

    def _gather(self, messages, timeout):
        """Send messages[i] (pickled bytes, or None to send nothing) to
        worker i and collect one reply from each."""
        for worker, data in enumerate(messages):
            if data is not None:
                self._send(worker, data)
        pending = dict(enumerate(self._connections))
        replies = [None] * self.workers
        deadline = None if timeout is None else time.monotonic() + timeout
        while pending:
            self._wait_ready(pending, replies, deadline)
        if any(reply[0] not in ("ok", "rejected", "ready") for reply in replies):
            raise WorkerError("Unexpected reply from a runner worker")
        return [reply[1] if reply[0] == "ready" else reply for reply in replies]

    def _wait_ready(self, pending, replies, deadline):
        objects = list(pending.values()) + [self._processes[i].sentinel for i in pending]
        wait = POLL_SECONDS if deadline is None else min(POLL_SECONDS, deadline - time.monotonic())
        if wait <= 0:
            raise WorkerError(f"Runner workers did not answer within {STARTUP_TIMEOUT:g}s")
        ready = mp_connection.wait(objects, timeout=wait)
        for worker, conn in list(pending.items()):
            if conn in ready:
                replies[worker] = self._receive(conn, worker)
                del pending[worker]
            elif self._processes[worker].sentinel in ready:
                if conn.poll():
                    continue  # read the final message first
                raise self._death(worker)

    # -- running -------------------------------------------------------------

    def cancel(self):
        """Stop the active run. Running rows end as CANCELLED (or finish), rows
        not yet started stay UNPROCESSED, and ``run`` returns early with
        ``cancelled=True``. The workers stay usable. Returns whether a run was
        active. Safe to call from another thread or a signal handler."""
        with self._state_lock:
            if not self._active:
                return False
            self._stop.request(self._run_id)
            return True

    def run(self, clues, *, givens=None, size=None, max_solutions=2, parameters=None,
            main_node_limit=None, work_seconds=None, row_timeout=None,
            work=False, micro=False, timing=False, grids=False, chunk_size=None,
            domains=False):
        """Solve rows of same-size puzzles and return a RunResult.

        clues: (count, 4 * size) uint8 rows in CLI order, a flat buffer with
        ``size``, or a sequence of per-row buffers. givens: None, (count,
        size ** 2) uint8, or a sequence of per-row buffers or None.
        parameters: physical values applied on top of the library defaults
        (None = defaults); not allowed for native_fixed.
        main_node_limit, work_seconds: the solver's deterministic budgets, a
        scalar for every row or one value per row; zero or None disables,
        validated by the interface. work_seconds needs ``set_work_model``.
        row_timeout: wall-clock seconds, given the same way. The solver does
        not know it: the worker watches the batch and stops the solver
        through its stop flag, so it works for every variant. A row ends
        with Status.TIMEOUT, never early and about a tenth late
        (a millisecond at least).
        work, micro, timing, grids and domains (only with max_solutions=0)
        select outputs as in Solver.solve_batch. chunk_size defaults to
        ``default_chunk_size(count, workers)``.
        """
        self._check_open()
        start_time = time.perf_counter()
        options, inputs, budgets, count = self._prepare(
            clues, givens, size, max_solutions, main_node_limit, work_seconds,
            row_timeout, work, micro, timing, grids, domains)
        if chunk_size is None:
            chunk_size = default_chunk_size(count, self.workers)
        chunk_size = index(chunk_size)
        if chunk_size < 1:
            raise ValueError("chunk_size must be positive")
        result = self._empty_result(count, options)
        with self._run_lock:
            self._check_open()
            self._apply_parameters(parameters)
            chunks = [(start, min(count, start + chunk_size))
                      for start in range(0, count, chunk_size)]
            with self._state_lock:
                self._run_id += 1
                self._active = True
            try:
                if self._local is not None:
                    self._run_local(chunks, inputs, options, budgets, result)
                else:
                    self._run_pool(chunks, inputs, options, budgets, result)
            except _Rejected as rejected:
                # The interface refused the inputs before solving: the
                # workers are unchanged and the pool stays usable.
                raise rejected.error from None
            except BaseException:
                if self._local is None:
                    self._abort()
                raise
            finally:
                with self._state_lock:
                    self._active = False
                    result.cancelled = self._stop.cancelled(self._run_id)
        result.wall_seconds = time.perf_counter() - start_time
        return result

    def _prepare(self, clues, givens, size, max_solutions, main_node_limit,
                 work_seconds, row_timeout, work, micro, timing, grids, domains):
        info = self._build_info
        if size is None:
            shape = np.shape(clues) if isinstance(clues, np.ndarray) else ()
            if len(shape) != 2 or shape[1] % 4:
                if isinstance(clues, (list, tuple)) and clues and \
                        isinstance(clues[0], (bytes, bytearray, memoryview, np.ndarray)):
                    shape = (len(clues), np.size(np.asarray(memoryview(clues[0]))))
                else:
                    raise ValueError("size is required unless clues have shape (count, 4 * size)")
            size = shape[1] // 4
        size = index(size)
        if not 1 <= size <= self._max_size:
            raise ValueError(f"size must be between 1 and {self._max_size}")
        clues = _uint8_rows(clues, 4 * size, "clues")
        count = len(clues)
        if givens is not None:
            givens = _uint8_rows(givens, size * size, "givens", optional_rows=True)
            if len(givens) != count:
                raise ValueError("givens must have one row per clue row")
        if isinstance(max_solutions, bool):
            raise TypeError("max_solutions must be an integer")
        max_solutions = index(max_solutions)
        if not 0 <= max_solutions <= self._max_solutions_limit:
            raise ValueError(f"max_solutions must be between 0 and {self._max_solutions_limit} "
                             "(the solution scratch size must fit in size_t)")
        if domains and max_solutions:
            raise ValueError("domains needs max_solutions=0")
        if work and not info["work"]:
            raise ValueError("Work counters are unavailable in this variant")
        if micro and not info["micro"]:
            raise ValueError("Micro-timing is unavailable in this variant")
        if work_seconds is not None:
            if not info["work"]:
                raise ValueError("work_seconds needs a work variant")
            if self.work_model_sha256 is None:
                raise ValueError("work_seconds needs a work model; call set_work_model first")
        budgets = {name: column for name, column in (
            ("main_node_limit", _budget_column(main_node_limit, count, "main_node_limit", True)),
            ("work_seconds", _budget_column(work_seconds, count, "work_seconds", False)),
            ("row_timeout", _budget_column(row_timeout, count, "row_timeout", False)),
        ) if column is not None}
        options = {"size": size, "max_solutions": max_solutions, "work": bool(work),
                   "micro": bool(micro), "timing": bool(timing), "grids": bool(grids),
                   "domains": bool(domains)}
        return options, (clues, givens), budgets, count

    def _empty_result(self, count, options):
        width = len(self.work_names)
        slots = max(1, options["max_solutions"])
        cells = options["size"] ** 2
        return RunResult(
            status=np.zeros(count, np.uint32),
            **{name: np.zeros(count, np.uint64) for name in (
                "solutions_found", "nodes", "clue_checks", "cells_checked", "stored", "setup_ns",
                "solve_ns")},
            worker=np.full(count, -1, np.int32),
            work=np.zeros((count, width), np.uint64) if options["work"] else None,
            work_names=self.work_names if options["work"] else (),
            micro=np.zeros((count, width, 4), np.uint64) if options["micro"] else None,
            micro_ticks_per_second=self.micro_ticks_per_second if options["micro"] else None,
            grids=np.zeros((count, slots, cells), np.uint8) if options["grids"] else None,
            domains=np.zeros((count, cells), np.uint16) if options["domains"] else None,
            size=options["size"], max_solutions=options["max_solutions"], cancelled=False)

    def _chunk_message(self, number, chunk, inputs, options, budgets, run_id):
        start, stop = chunk
        clues, givens = inputs
        sliced = {name: (value[start:stop] if isinstance(value, np.ndarray) else value)
                  for name, value in budgets.items()}
        return ("run", number, run_id, clues[start:stop],
                None if givens is None else givens[start:stop], options, sliced)

    @staticmethod
    def _store(result, chunk, reply, worker):
        start, stop = chunk
        _, _, rows, work, micro, grids, domains = reply
        for name in ("solutions_found", "nodes", "clue_checks", "cells_checked", "stored",
                     "setup_ns", "solve_ns", "status"):
            getattr(result, name)[start:stop] = rows[name]
        result.worker[start:stop] = np.where(rows["status"] != Status.UNPROCESSED, worker, -1)
        if work is not None:
            result.work[start:stop] = work
        if micro is not None:
            result.micro[start:stop] = micro
        if grids is not None:
            result.grids[start:stop] = grids
        if domains is not None:
            result.domains[start:stop] = domains

    def _run_local(self, chunks, inputs, options, budgets, result):
        # The solves run in a helper thread so that Ctrl-C reaches this
        # thread while C code runs, and can stop the search through the token.
        # The helper keeps its own run id, as the next run may start before
        # it has seen the stop, and reports its end through an event: on
        # Python 3.12, Ctrl-C during Thread.join can mark a running thread
        # stopped (bpo-45274), after which join returns at once.
        outcome = {}
        run_id = self._run_id
        done = threading.Event()

        def solve_all():
            try:
                for number, chunk in enumerate(chunks):
                    if self._stop.cancelled(run_id):
                        break
                    reply = self._local.state.handle(self._chunk_message(
                        number, chunk, inputs, options, budgets, run_id))
                    if reply[0] == "rejected":
                        raise _Rejected(reply[2])
                    self._store(result, chunk, reply, 0)
            except BaseException as error:  # re-raised in the calling thread
                outcome["error"] = error
            finally:
                done.set()

        thread = threading.Thread(target=solve_all, name="runner-local", daemon=True)
        try:
            thread.start()
            while not done.wait(POLL_SECONDS):
                pass
        except BaseException:
            self._stop.request(run_id)
            if thread.ident is not None:
                while not done.wait(POLL_SECONDS):
                    pass
            raise
        if "error" in outcome:
            raise outcome["error"]

    def _run_pool(self, chunks, inputs, options, budgets, result):
        # All sends go through the per-worker sender threads, so this thread
        # never blocks on a send while a worker blocks on sending its reply.
        waiting = list(range(len(chunks)))[::-1]  # pop() from the end
        in_flight = {i: [] for i in range(self.workers)}
        rejected = None

        def feed(worker, depth=PIPELINE_DEPTH):
            while waiting and len(in_flight[worker]) < depth \
                    and not self._stop.cancelled(self._run_id):
                number = waiting.pop()
                self._send(worker, _dumps(self._chunk_message(
                    number, chunks[number], inputs, options, budgets, self._run_id)))
                in_flight[worker].append(number)

        # Round robin, so that every worker gets a chunk before any gets two.
        for depth in range(1, PIPELINE_DEPTH + 1):
            for worker in range(self.workers):
                feed(worker, depth)
        while any(in_flight.values()):
            busy = [w for w, numbers in in_flight.items() if numbers]
            objects = [self._connections[w] for w in busy] + \
                      [self._processes[w].sentinel for w in busy]
            ready = mp_connection.wait(objects, timeout=POLL_SECONDS)
            for worker in busy:
                conn = self._connections[worker]
                if conn in ready or conn.poll():
                    reply = self._receive(conn, worker)
                    number = in_flight[worker].pop(0)
                    if reply[0] not in ("done", "rejected") or reply[1] != number:
                        raise WorkerError(f"Runner worker {worker} answered out of order")
                    if reply[0] == "rejected":
                        # Every chunk shares the options, so stop feeding and
                        # let the chunks in flight finish, then raise.
                        if rejected is None:
                            rejected = reply[2]
                            self._stop.request(self._run_id)
                        continue
                    self._store(result, chunks[number], reply, worker)
                    feed(worker)
                elif self._processes[worker].sentinel in ready or self._senders[worker].broken:
                    raise self._death(worker)
        if rejected is not None:
            raise _Rejected(rejected)

    # -- test hooks ----------------------------------------------------------

    def _inject_fault(self, kind, worker=0):
        """Testing aid: make a worker "raise", "exit" or "hang" on its next
        chunk, or "reject" its next parameter or work-model message."""
        if self._local is not None:
            self._local.state.fault = kind
            return
        self._send(worker, _dumps(("fault", kind)))
        self._receive(self._connections[worker], worker)


def _allowed_cpus():
    """Sorted ids of the CPUs this process may run on."""
    if hasattr(os, "sched_getaffinity"):
        try:
            allowed = sorted(os.sched_getaffinity(0))
        except OSError:
            allowed = []
        if allowed:
            return allowed
    return list(range(os.cpu_count() or 1))


def available_cpus():
    """Number of CPUs this process may run on: its affinity mask
    (``os.sched_getaffinity``) where available, else ``os.cpu_count()``.

    This is the default worker count and the most workers ``pin_cpus=True``
    accepts; use it to cap worker counts.
    """
    return len(_allowed_cpus())


# --- self-test -------------------------------------------------------------

CHECK_SETS = (("benchmarkSet7_easy500.txt", 7, 6), ("benchmarkSet9_minimal20.txt", 9, 4))


def read_benchmark_rows(path, count=None):
    """Parse a puzzle_bank/ci file into (clues, givens) uint8 arrays.

    Each line holds a quoted clue string and optionally a quoted givens
    string, as accepted by the CLI's --stdin mode. Rows without givens get
    zeros; ``givens`` is None when no line has any.
    """
    lines = [line for line in Path(path).read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.lstrip().startswith("#")][:count]
    clues, givens = [], []
    for line in lines:
        parts = [bytes(map(int, part.split())) for part in shlex.split(line)]
        clues.append(parts[0])
        givens.append(parts[1] if len(parts) > 1 else None)
    size = len(clues[0]) // 4
    clue_rows = _uint8_rows(clues, 4 * size, "clues")
    if all(g is None for g in givens):
        return clue_rows, None
    return clue_rows, _uint8_rows(givens, size * size, "givens", optional_rows=True)


def self_check(variants=None, workers=2, library_dir=None, out=sys.stdout):
    """Load each variant, solve a few benchmark puzzles in-process and with
    ``workers`` processes, compare the results, and print build_info."""
    failures = 0
    for variant in variants or VARIANTS:
        try:
            with InterfaceRunner(variant, workers=0, library_dir=library_dir) as local, \
                    InterfaceRunner(variant, workers=workers, library_dir=library_dir) as pool:
                info = pool.build_info
                info.pop("parameters")
                print(f"{variant}: {json.dumps(info, sort_keys=True)}", file=out)
                for name, size, count in CHECK_SETS:
                    clues, givens = read_benchmark_rows(ROOT / "puzzle_bank/ci" / name, count)
                    options = dict(givens=givens, size=size, max_solutions=2, grids=True,
                                   work=bool(info["work"]), chunk_size=2)
                    expected, got = local.run(clues, **options), pool.run(clues, **options)
                    same = expected.equal_results(got)
                    failures += not same or not got.complete.all()
                    print(f"  {name}: {got!r} {'ok' if same else 'MISMATCH'} "
                          f"({got.wall_seconds * 1e3:.1f} ms)", file=out)
        except (FileNotFoundError, WorkerError, ValueError) as error:
            print(f"{variant}: FAILED: {error}", file=out)
            failures += 1
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true",
                        help="load each variant, solve a few puzzles, print build_info")
    parser.add_argument("--variant", action="append", choices=sorted(VARIANTS),
                        help="variant to check (repeatable; default: all)")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--library-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    if not args.check:
        parser.print_help()
        return 0
    failures = self_check(args.variant, args.workers, args.library_dir)
    print("interface runner check: " + ("OK" if not failures else f"{failures} FAILED"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
