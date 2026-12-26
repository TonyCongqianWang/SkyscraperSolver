"""Standard-library interface to the caller-owned native batch API."""

from collections.abc import Mapping
import ctypes as C
from dataclasses import dataclass
from enum import IntEnum
import hashlib
import json
from math import isfinite
from numbers import Real
from operator import index
import os
from pathlib import Path
import sys
import threading

from .build import HERE, SUFFIX, VARIANTS


class Status(IntEnum):
    UNPROCESSED = 0
    COMPLETE = 1
    LIMIT = 2
    CANCELLED = 3
    INVALID = 4
    ERROR = 5
    TIMEOUT = 6
    OUT_OF_MEMORY = 7


ABI_VERSION = 9
WORK_MODEL_FORMAT = ("skyscraper-work-model", 1, "pooled", "v4")
_UINT64_MAX = 2**64 - 1
_INTEGER_FORMATS = frozenset("bBhHiIlLqQnN")
_FLOAT_FORMATS = frozenset("fd")


class Row(C.Structure):
    _fields_ = [(name, C.c_uint64) for name in (
        "solutions_found", "nodes", "clue_checks", "cells_checked", "setup_ns", "solve_ns", "stored"
    )] + [("status", C.c_uint32), ("_reserved", C.c_uint32)]


class _Buffer(C.Structure):
    _fields_ = [("data", C.c_void_p), ("bytes", C.c_size_t)]


class _Batch(C.Structure):
    _fields_ = [
        ("count", C.c_size_t), ("size", C.c_uint32), ("timing", C.c_uint32),
        ("max_solutions", C.c_uint64),
    ] + [(name, _Buffer) for name in (
        "workspace", "scratch", "clues", "givens", "results", "grids", "work", "micro",
        "budgets", "domains",
    )] + [("resize", C.c_void_p)]


# The solver calls PyMem_RawRealloc itself while it runs. It needs no GIL, and no
# Python code runs during the search.
_raw_malloc = C.pythonapi.PyMem_RawMalloc
_raw_malloc.argtypes, _raw_malloc.restype = [C.c_size_t], C.c_void_p
_raw_free = C.pythonapi.PyMem_RawFree
_raw_free.argtypes, _raw_free.restype = [C.c_void_p], None
_RAW_REALLOC = C.cast(C.pythonapi.PyMem_RawRealloc, C.c_void_p).value
# Room for solutions that a search with grow=True starts with.
FIRST_CAPACITY = 1024


class _GrowingStorage:
    """The scratch of a batch with resize. The block is freed with this object.

    The address is only kept in the batch, where the solver updates it, so it is
    right even if an exception arrives as soon as the solver returns.
    """

    def __init__(self, batch, size):
        self._batch = batch
        batch.scratch, batch.resize = _Buffer(), _RAW_REALLOC
        batch.scratch.data = _raw_malloc(size)
        if not batch.scratch.data:
            raise MemoryError("Not enough memory for the solutions")
        batch.scratch.bytes = size

    def __del__(self):
        _raw_free(self._batch.scratch.data)

    def view(self, length):
        """The first bytes, without a copy, which may not fit in memory either."""
        if not length:
            return memoryview(bytearray())
        array = (C.c_ubyte * length).from_address(self._batch.scratch.data)
        array._storage = self  # the view keeps the array and so the block
        return memoryview(array).cast("B")


class Budget(C.Structure):
    """One row's search budgets in the ABI layout. Zero disables a budget."""

    _fields_ = [("main_node_limit", C.c_uint64), ("work_seconds", C.c_double)]


@dataclass
class OutputBuffers:
    """Optional preallocated writable buffers. Supply only the outputs you request."""

    results: object = None
    grids: object = None
    work: object = None
    micro: object = None
    domains: object = None


@dataclass(frozen=True)
class BatchResult:
    rows: C.Array
    processed: int
    size: int
    grid_slots: int
    grids: memoryview | None
    work: memoryview | None
    micro: memoryview | None
    domains: memoryview | None = None

    def solution_grids(self, row):
        """Return the stored grids for one row, packed in row-major order."""
        if self.grids is None:
            raise ValueError("Grids were not requested")
        if not 0 <= row < len(self.rows):
            raise IndexError(row)
        cells = self.size ** 2
        start = row * self.grid_slots * cells
        return self.grids[start:start + self.rows[row].stored * cells]

    def solution_domains(self, row):
        """Return one row's domains: a mask per cell, in row-major order.

        Bit v - 1 is set if a solution found has value v in the cell. All
        masks are zero if there is none.
        """
        if self.domains is None:
            raise ValueError("Domains were not requested")
        if not 0 <= row < len(self.rows):
            raise IndexError(row)
        cells = self.size ** 2
        return self.domains[row * cells:(row + 1) * cells]


class Cancellation:
    """Single-use cancellation token. Safe to request before or after batch entry."""

    def __init__(self):
        self._lock = threading.Lock()
        self._used = False
        self._requested = False
        self._active = None

    def request_stop(self):
        with self._lock:
            self._requested = True
            if self._active is not None:
                self._active()

    def _bind(self, callback):
        with self._lock:
            if self._used:
                raise ValueError("Cancellation tokens can only be used for one batch")
            self._used = True
            self._active = callback
            if self._requested:
                callback()

    def _unbind(self):
        with self._lock:
            self._active = None


def _integer(value, low, high, name):
    if isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    result = index(value)
    if not low <= result <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return result


def _aligned_buffer(length, alignment):
    raw = (C.c_ubyte * (length + alignment - 1))()
    offset = -C.addressof(raw) % alignment
    return memoryview(raw).cast("B")[offset:offset + length]


class Workspace:
    """Reusable opaque workspace and scratch owned by Python.

    A workspace is one native solver instance. It serves one batch at a
    time: concurrent batches on the same workspace wait for each other,
    while batches on different workspaces run in parallel.
    """

    def __init__(self, library, limit):
        dll = library.dll
        scratch_size = dll.sky_scratch_size(limit)
        if not scratch_size:
            raise OverflowError("Solution scratch size overflows size_t")
        self._library = library
        self._workspace = _aligned_buffer(dll.sky_workspace_size(), dll.sky_workspace_alignment())
        self._scratch = _aligned_buffer(scratch_size, dll.sky_scratch_alignment())
        storage = _pointer(self._workspace)
        if dll.sky_workspace_init(storage.data, storage.bytes):
            raise RuntimeError("Could not initialize the solver workspace")
        self._address = storage.data
        # The configuration this workspace holds; a new one starts at the
        # compiled defaults.
        self._applied = library.default_config
        self._lock = threading.Lock()  # held for a whole batch
        self._stop_lock = threading.Lock()
        self._active = None  # identity of the running batch

    def _request_stop(self, identity=None):
        """Stop the running batch (only batch identity, if given)."""
        with self._stop_lock:
            if self._active is None or (identity is not None and identity is not self._active):
                return False
            self._library.dll.sky_request_stop(self._address)
            return True

    def _solve(self, batch, token, identity, processed):
        """Run one batch as `identity`; the caller holds self._lock.

        A stop request naming another identity (an earlier batch on this
        workspace) does not reach this one.
        """
        dll = self._library.dll
        bound = False
        with self._stop_lock:
            dll.sky_clear_stop(self._address)
            self._active = identity
        try:
            if token is not None:
                token._bind(lambda: self._request_stop(identity))
                bound = True
            if dll.sky_solve_batch(C.byref(batch), C.byref(processed)):
                raise ValueError("Invalid buffer size, alignment, or overlap")
            return processed.value
        finally:
            if bound:
                token._unbind()
            with self._stop_lock:
                self._active = None
                dll.sky_clear_stop(self._address)

    def _configure(self, config):
        """Make this workspace hold a Solver's configuration.

        config is (token, parameter vector or None, work model or None).
        """
        token, vector, model = config
        if self._applied is token:
            return
        dll = self._library.dll
        if self._library.flags & 1:
            status = (dll.sky_reset_parameters(self._address) if vector is None
                      else dll.sky_set_parameters(self._address, vector, len(vector)))
            if status:
                raise RuntimeError("The library rejected a validated parameter vector")
        if self._library.flags & 2:
            status = (dll.sky_clear_work_model(self._address) if model is None
                      else dll.sky_set_work_model(self._address, model[0], len(model[0]),
                                                  model[1]))
            if status:
                raise RuntimeError("The library rejected a validated work model")
        self._applied = token


def _input(value, name):
    view = memoryview(value)
    if not view.c_contiguous or view.itemsize != 1 or view.format not in ("B", "<B", ">B", "=B", "@B"):
        raise ValueError(f"{name} must be a C-contiguous uint8 buffer")
    return view


def _output(value, length, alignment):
    if value is None:
        return _aligned_buffer(length, alignment)
    view = memoryview(value)
    if view.readonly or not view.c_contiguous or view.nbytes < length:
        raise ValueError("Output must be a sufficiently large, writable contiguous buffer")
    return view.cast("B")[:length] if length else memoryview(bytearray())


def _pointer(view):
    if view is None or view.nbytes == 0:
        return _Buffer()
    if view.readonly:
        raise TypeError("Expected a writable buffer")
    return _Buffer(C.addressof(C.c_ubyte.from_buffer(view)), view.nbytes)


def _readable(view):
    if view is None:
        return None
    if view.readonly or not view.nbytes:
        return memoryview(bytearray(view))
    return view.cast("B")


def _budget_scalar(value, name, integer):
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a number, not a bool")
    if integer:
        try:
            result = index(value)
        except TypeError:
            raise TypeError(f"{name} must be an integer") from None
        if not 0 <= result <= _UINT64_MAX:
            raise ValueError(f"{name} must be between 0 and {_UINT64_MAX}")
        return result
    if not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number")
    result = float(value)
    if not isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return result


def _native_format(view):
    code = view.format
    if code[:1] in ("@", "=") or code[:1] == {"little": "<", "big": ">"}[sys.byteorder]:
        code = code[1:]
    return code


def _budget_values(value, count, name, integer):
    """Return a validated list of count values, or None when not given."""
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        items = list(value)
    else:
        try:
            view = memoryview(value)
        except TypeError:
            return [_budget_scalar(value, name, integer)] * count
        code = _native_format(view)
        if view.ndim == 0 and code in _INTEGER_FORMATS | _FLOAT_FORMATS:
            return [_budget_scalar(view.tolist(), name, integer)] * count
        allowed = _INTEGER_FORMATS if integer else _FLOAT_FORMATS
        if code not in allowed or not view.c_contiguous or view.ndim != 1:
            kind = "an integer" if integer else "a float32 or float64"
            raise ValueError(f"{name} must be a scalar or a one-dimensional, C-contiguous "
                             f"buffer of {kind} type")
        items = view.cast("B").cast(code).tolist()
    if len(items) != count:
        raise ValueError(f"{name} must have one entry per row ({count})")
    return [_budget_scalar(item, name, integer) for item in items]


def _budgets(count, main_node_limit, work_seconds):
    columns = (_budget_values(main_node_limit, count, "main_node_limit", True),
               _budget_values(work_seconds, count, "work_seconds", False))
    if all(column is None for column in columns):
        return None
    table = (Budget * count)()
    for field, column in zip(("main_node_limit", "work_seconds"), columns):
        if column is not None:
            for row, entry in zip(table, column):
                setattr(row, field, entry)
    return memoryview(table).cast("B") if count else None


def _work_model(model, names):
    """Validate a pooled work model; return (coefficients, intercept, sha256).

    A path is hashed as file bytes.
    A mapping is hashed as compact JSON with sorted keys.
    """
    if isinstance(model, Mapping):
        try:
            payload = json.dumps(model, sort_keys=True, separators=(",", ":"),
                                 allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as error:
            raise ValueError(f"Work model must be JSON serializable: {error}") from None
    elif isinstance(model, (str, os.PathLike)):
        payload = Path(model).read_bytes()
        model = json.loads(payload)
        if not isinstance(model, dict):
            raise ValueError("Work model must be a JSON object")
    else:
        raise TypeError("Work model must be a path or a mapping")
    if (model.get("format"), model.get("format_version"), model.get("fit"),
            model.get("counter_schema")) != WORK_MODEL_FORMAT:
        raise ValueError("Unsupported pooled work model format or counter schema")
    if model.get("usable_for_tuning") is False:
        raise ValueError("The work model is marked unusable for tuning")
    coefficients = model.get("seconds_per_count")
    if not isinstance(coefficients, Mapping) or set(coefficients) != set(names):
        raise ValueError("Work model counters do not match this library's counters")
    values = [coefficients[name] for name in names] + [model.get("intercept_seconds")]
    for value in values:
        if (isinstance(value, bool) or not isinstance(value, Real)
                or not isfinite(value) or value < 0):
            raise ValueError("Work model coefficients must be finite and non-negative")
    return [float(v) for v in values[:-1]], float(values[-1]), hashlib.sha256(payload).hexdigest()


class _Library:
    def __init__(self, dll):
        self.dll = dll
        dll.sky_abi_version.argtypes = ()
        dll.sky_abi_version.restype = C.c_uint32
        if dll.sky_abi_version() != ABI_VERSION:
            raise RuntimeError("Incompatible solver ABI. Rebuild the shared libraries.")
        signatures = [
            ("capabilities", C.c_uint32, ()),
            ("max_size", C.c_uint32, ()),
            ("scratch_size", C.c_size_t, (C.c_uint64,)),
            ("work_name", C.c_char_p, (C.c_size_t,)),
            ("micro_ticks_per_second", C.c_uint64, ()),
            ("parameter_name", C.c_char_p, (C.c_size_t,)),
            ("parameter_integer", C.c_int, (C.c_size_t,)),
            ("parameter_value", C.c_double, (C.c_void_p, C.c_size_t)),
            ("parameter_default", C.c_double, (C.c_size_t,)),
            ("check_parameters", C.c_int, (C.POINTER(C.c_double), C.c_size_t)),
            ("set_parameters", C.c_int, (C.c_void_p, C.POINTER(C.c_double), C.c_size_t)),
            ("reset_parameters", C.c_int, (C.c_void_p,)),
            ("workspace_init", C.c_int, (C.c_void_p, C.c_size_t)),
            ("build_info", C.c_char_p, ()),
            ("set_work_model", C.c_int,
             (C.c_void_p, C.POINTER(C.c_double), C.c_size_t, C.c_double)),
            ("clear_work_model", C.c_int, (C.c_void_p,)),
            ("request_stop", None, (C.c_void_p,)), ("clear_stop", None, (C.c_void_p,)),
            ("solve_batch", C.c_int, (C.POINTER(_Batch), C.POINTER(C.c_size_t))),
        ]
        for name in ("workspace_size", "workspace_alignment", "scratch_alignment",
                     "result_size", "batch_size", "budget_size", "work_count",
                     "parameter_count"):
            signatures.append((name, C.c_size_t, ()))
        for name, result, arguments in signatures:
            function = getattr(dll, "sky_" + name)
            function.restype = result
            function.argtypes = arguments
        if (dll.sky_result_size() != C.sizeof(Row)
                or dll.sky_batch_size() != C.sizeof(_Batch)
                or dll.sky_budget_size() != C.sizeof(Budget)):
            raise RuntimeError("Incompatible solver ABI")
        self.flags = dll.sky_capabilities()
        self.max_size = dll.sky_max_size()
        self.work_names = tuple(dll.sky_work_name(i).decode("ascii")
                                for i in range(dll.sky_work_count())) if self.flags & 2 else ()
        self.parameters = {
            dll.sky_parameter_name(i).decode("ascii"): (i, int if dll.sky_parameter_integer(i) else float)
            for i in range(dll.sky_parameter_count())
        }
        self.defaults = tuple(dll.sky_parameter_default(i)
                              for i in range(dll.sky_parameter_count()))
        self.default_bytes = bytes((C.c_double * len(self.defaults))(*self.defaults))
        # Token of the configuration a new workspace holds (compiled default
        # parameters, no work model); any other configuration gets a fresh
        # token, so a workspace can tell whether it already holds a Solver's.
        self.default_config = object()


_libraries = {}
_load_lock = threading.Lock()


class Solver:
    def __init__(self, variant="native_fixed", *, library_dir=HERE / "build"):
        if variant not in VARIANTS:
            raise ValueError(f"Unknown solver variant: {variant}")
        path = (Path(library_dir) / (variant + SUFFIX)).resolve(strict=True)
        with _load_lock:
            dll = C.CDLL(str(path))
            if dll._handle not in _libraries:
                _libraries[dll._handle] = _Library(dll)
            self._library = _libraries[dll._handle]
        self._workspace = None
        # (token, vector, model): this Solver's parameters and work model,
        # applied to a workspace before each batch. vector is None for the
        # compiled defaults; model is None or (coefficients, intercept, sha256).
        self._config = (self._library.default_config, None, None)
        # Serializes read-modify-publish of _config. Readers take the tuple
        # in one step and need no lock.
        self._config_lock = threading.Lock()
        self._lock = threading.Lock()  # guards _workspace and _running
        # workspace -> identity of this Solver's batch running on it
        self._running = {}

    @property
    def work_names(self):
        return self._library.work_names

    @property
    def micro_ticks_per_second(self):
        return self._library.dll.sky_micro_ticks_per_second() or None

    def _values(self, config=None):
        """Parameter values of config (default: the current configuration)."""
        vector = (self._config if config is None else config)[1]
        return self._library.defaults if vector is None else tuple(vector)

    def _parameters(self, values):
        return {name: kind(values[i]) for name, (i, kind) in self._library.parameters.items()}

    def get_parameters(self):
        """This Solver's parameters (other Solvers keep their own)."""
        return self._parameters(self._values())

    def get_default_parameters(self):
        return self._parameters(self._library.defaults)

    def _set_config(self, vector, model):
        """Publish a new configuration; the caller holds _config_lock."""
        lib = self._library
        if vector is not None and bytes(vector) == lib.default_bytes:
            vector = None
        token = lib.default_config if vector is None and model is None else object()
        self._config = (token, vector, model)

    def _set_values(self, values):
        """Validate and publish; the caller holds _config_lock."""
        vector = (C.c_double * len(values))(*values)
        if self._library.dll.sky_check_parameters(vector, len(vector)):
            raise ValueError("Parameter value outside its supported range")
        self._set_config(vector, self._config[2])

    def set_parameters(self, values: Mapping):
        """Change some of this Solver's parameters; all or none are applied.

        A value replaces the current one only when it compares unequal, so
        0.0 keeps a current -0.0.
        """
        lib = self._library
        if not lib.flags & 1:
            raise ValueError("This solver variant has fixed parameters")
        # A caller's mapping or numeric values can run Python code during conversion.
        overrides = {}
        for name, value in values.items():
            if name not in lib.parameters:
                raise KeyError(name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} requires a real number")
            i, kind = lib.parameters[name]
            numeric = float(value)
            if not isfinite(numeric):
                raise ValueError(f"{name} requires a finite number")
            if kind is int and value != int(value):
                raise ValueError(f"{name} requires an integer")
            overrides[i] = numeric
        # Concurrent partial updates of this Solver merge instead of the
        # last one dropping the other's overrides.
        with self._config_lock:
            current = list(self._values())
            for i, value in overrides.items():
                if current[i] != value:
                    current[i] = value
            self._set_values(current)

    def reset_parameters(self):
        """Return this Solver to the compiled defaults."""
        lib = self._library
        if not lib.flags & 1:
            raise ValueError("This solver variant has fixed parameters")
        with self._config_lock:
            self._set_values([value if value == default else default
                              for value, default in zip(self._values(), lib.defaults)])

    @property
    def work_model_sha256(self):
        """SHA-256 of this Solver's work model, or None."""
        model = self._config[2]
        return None if model is None else model[2]

    def set_work_model(self, model):
        """Set the work model used by work_seconds budgets (work variants only).

        Accepts a path to a calibration/work_calibration.model.json-format file
        or an equivalent mapping. Like the parameters, the model belongs to
        this Solver; other Solvers of the library keep theirs.
        """
        lib = self._library
        if not lib.flags & 2:
            raise ValueError("Work models need a work variant")
        coefficients, intercept, digest = _work_model(model, lib.work_names)
        vector = (C.c_double * len(coefficients))(*coefficients)
        with self._config_lock:
            self._set_config(self._config[1], (vector, intercept, digest))
        return digest

    def clear_work_model(self):
        if not self._library.flags & 2:
            raise ValueError("Work models need a work variant")
        with self._config_lock:
            self._set_config(self._config[1], None)

    def build_info(self):
        """Return the library identity and this Solver's configuration."""
        lib = self._library
        native = lib.dll.sky_build_info().decode("ascii")
        # One snapshot, so the parameters and the model digest belong to the
        # same configuration even while another thread updates it.
        config = self._config
        parameters = self._parameters(self._values(config))
        sha = None if config[2] is None else config[2][2]
        info = dict(entry.split("=", 1) for entry in native.split(";"))
        info["abi"] = int(info["abi"])
        flags = lib.flags
        info.update(native=native, tunable=bool(flags & 1), work=bool(flags & 2),
                    micro=bool(flags & 4), work_model_sha256=sha, parameters=parameters)
        return info

    def make_workspace(self, max_solutions=1):
        limit = _integer(max_solutions, 0, 2**64 - 1, "max_solutions")
        return Workspace(self._library, limit)

    def request_stop(self):
        """Request stop for this Solver's running batches; True if there were any.

        Batches of other Solvers are unaffected. Use a Cancellation for
        deferred requests or to stop one batch.
        """
        with self._lock:
            running = list(self._running.items())
        # The identity keeps a request from reaching a later batch (of any
        # Solver) that started on the same workspace after the snapshot.
        stopped = [workspace._request_stop(identity) for workspace, identity in running]
        return any(stopped)

    def solve(self, clues, *, givens=None, grids=True, **options):
        """Solve a single puzzle and return a batch result with one row."""
        clues = _input(clues, "clues")
        if clues.ndim != 1 or clues.nbytes % 4:
            raise ValueError("Single-puzzle clues must have length 4 * size")
        size = clues.nbytes // 4
        if givens is not None and _input(givens, "givens").shape != (size * size,):
            raise ValueError("Single-puzzle givens must have length size ** 2")
        return self.solve_batch(clues, size=size, givens=givens, grids=grids, **options)

    def solve_batch(self, clues, *, size=None, givens=None, max_solutions=1,
                    grids=False, timing=False, work=False, micro=False,
                    workspace=None, out=None, cancellation=None,
                    main_node_limit=None, work_seconds=None, progress=None,
                    domains=False, grow=False):
        """Solve a batch of same-size puzzles.

        main_node_limit and work_seconds are optional, deterministic per-row
        budgets: a scalar applied to every row, or one entry per row. Zero
        disables a budget. A row stops with Status.TIMEOUT when the first of
        its budgets expires at a main-node checkpoint. work_seconds is
        predicted work and needs an instrumented variant. There is no budget
        in real time: request a stop from another thread instead, as the
        runner's row_timeout does. progress, a ctypes.c_size_t, then holds the
        number of finished rows while the batch runs.

        domains needs max_solutions=0. It returns the values that each cell
        has in the solutions found (BatchResult.solution_domains). For a
        COMPLETE row these are the smallest domains that keep all solutions.

        By default memory for max_solutions solutions per row is reserved first.
        With grow=True, for a single puzzle only, it grows with the solutions
        found, so a high limit costs nothing. If there is not enough memory, the
        row stops with Status.OUT_OF_MEMORY and keeps the solutions found before.

        The batch runs on workspace, or on this Solver's own workspace, with
        this Solver's parameters and work model. Batches on different
        workspaces (of different Solvers, or from make_workspace) run in
        parallel; batches on one workspace run one at a time.
        """
        lib = self._library
        clues = _input(clues, "clues")
        if size is None and clues.ndim == 2 and clues.shape[1] % 4 == 0:
            size = clues.shape[1] // 4
        size = _integer(size, 1, lib.max_size, "size")
        width = 4 * size
        count, remainder = divmod(clues.nbytes, width)
        if remainder or clues.ndim not in (1, 2) or (clues.ndim == 2 and clues.shape != (count, width)):
            raise ValueError("Clues must have shape (count, 4 * size)")
        cells = size ** 2
        if givens is not None:
            givens = _input(givens, "givens")
            if givens.shape not in ((count * cells,), (count, cells)):
                raise ValueError("Givens must have shape (count, size ** 2)")
        limit = _integer(max_solutions, 0, 2**64 - 1, "max_solutions")
        out = OutputBuffers() if out is None else out
        if grow and (count != 1 or out.grids is not None):
            raise ValueError("grow needs a single puzzle and no buffer for grids")
        capacity = min(limit, FIRST_CAPACITY) if grow else limit
        scratch_size = lib.dll.sky_scratch_size(capacity)
        if not scratch_size:
            raise OverflowError("Solution scratch size overflows size_t")
        if domains and limit:
            raise ValueError("domains needs max_solutions=0")
        if work and not lib.flags & 2:
            raise ValueError("Work counters are unavailable in this variant")
        if micro and not lib.flags & 4:
            raise ValueError("Micro-timing is unavailable in this variant")
        if cancellation is not None and not isinstance(cancellation, Cancellation):
            raise TypeError("cancellation must be a Cancellation token")
        if work_seconds is not None and not lib.flags & 2:
            raise ValueError("work_seconds needs a work variant")
        budgets = _budgets(count, main_node_limit, work_seconds)
        slots = max(1, limit)
        clues, givens = _readable(clues), _readable(givens)
        results = _output(out.results, count * C.sizeof(Row), C.alignment(Row))
        grid_bytes = _output(out.grids, count * slots * cells, 1) if grids and not grow else None
        work_width = len(lib.work_names)
        alignment = C.alignment(C.c_uint64)
        work_bytes = _output(out.work, count * work_width * 8, alignment) if work else None
        micro_bytes = _output(out.micro, count * work_width * 32, alignment) if micro else None
        domain_bytes = _output(out.domains, count * cells * 2,
                               C.alignment(C.c_uint16)) if domains else None
        config = self._config
        if work_seconds is not None and config[2] is None:
            raise ValueError("work_seconds needs a work model; call set_work_model first")
        reserved = 0 if grow else scratch_size  # in the workspace
        if workspace is None:
            with self._lock:
                if self._workspace is None or self._workspace._scratch.nbytes < reserved:
                    self._workspace = Workspace(lib, 1 if grow else limit)
                workspace = self._workspace
        if workspace._library is not lib or workspace._scratch.nbytes < reserved:
            raise ValueError("Workspace has the wrong library or insufficient scratch")
        with workspace._lock:
            workspace._configure(config)
            batch = _Batch(count, size, bool(timing), limit, *map(_pointer, (
                workspace._workspace, workspace._scratch, clues, givens,
                results, grid_bytes, work_bytes, micro_bytes, budgets, domain_bytes,
            )))
            if grow:
                storage = _GrowingStorage(batch, scratch_size)
            identity = object()
            with self._lock:
                self._running[workspace] = identity
            try:
                processed = workspace._solve(
                    batch, cancellation, identity,
                    C.c_size_t() if progress is None else progress)
            finally:
                with self._lock:
                    del self._running[workspace]
        rows = (Row * count).from_buffer(results) if count else (Row * 0)()
        if grow and grids:
            slots = rows[0].stored
            grid_bytes = storage.view(slots * cells)
        return BatchResult(rows, processed, size, slots, grid_bytes,
                           None if work_bytes is None else work_bytes.cast("Q"),
                           None if micro_bytes is None else micro_bytes.cast("Q"),
                           None if domain_bytes is None else domain_bytes.cast("H"))
