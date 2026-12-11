"""Interface execution for tuning: work model, puzzle panels and budgets.

SPSA (spsa_tune.py), the coordinate sweep (sweep_tune.py) and the post-tuning
comparison (compare_performance.py) all run on the Python interface through
one persistent InterfaceRunner per run (python_scripts/interface_runner.py),
and draw their puzzles from the binary puzzle databases
(python_scripts/puzzle_data). Nothing here starts solver subprocesses, parses
CLI output or reads environment variables.

Scoring rules (see SPSA_WORKFLOW.md, "Budgets, timeouts and failures"):

- work objective: variant work_tunable with the work model set. Each row runs
  with a predicted-work budget (``work_timeout``) and a thread-CPU watchdog
  (``work_watchdog``). Its time is the predicted seconds, intercept +
  counters . seconds_per_count.
- nodes-time objective: variant native_tunable with timing=True. Each row
  runs with a thread-CPU budget (``cpu_timeout``, the interface's
  ``cpu_seconds``); its time is setup_ns + solve_ns, the elapsed (monotonic)
  native time. The workers are pinned to one CPU each to reduce noise. The
  budget and the measured time use different clocks.
- A TIMEOUT row is charged ``budget * timeout_penalty`` seconds and its nodes
  at the trip times the penalty. Every timeout is counted and reported.
- COMPLETE and LIMIT (the max_solutions limit was reached) rows are scored as
  measured; LIMIT rows are counted. INVALID, ERROR, CANCELLED and UNPROCESSED
  rows raise BadStatusError. In the work objective a TIMEOUT that neither the
  work budget nor main_node_limit explains came from the CPU watchdog, whose
  trip depends on the machine; it raises WatchdogError instead of scoring.
"""
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import warnings

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from calibrate_work import COUNTER_NAMES, SCHEMA  # noqa: E402
from work_model_export import FORMAT, FORMAT_VERSION  # noqa: E402
from spsa_metrics import size_group  # noqa: E402
from tuning_objective import (DEFAULT_MAX_SOLUTIONS, GROUPS, MAX_SOLUTIONS_CHOICES,  # noqa: E402
                              TIME_NODES, WORK)

DEFAULT_MODEL = ROOT / "calibration" / "work_calibration.model.json"
DEFAULT_DATA_DIR = ROOT / "puzzle_bank" / "tuning_data"

# Per-row budgets by size group (7 = le7, 8, 9), in seconds. With the
# defaults under max_solutions=2 the slowest of 26,000 le7, 20,000 s8 and
# 15,000 s9 format 3 train puzzles predicted 0.0052, 0.010 and 0.32 s of work
# and took 0.0067, 0.019 and 0.25 s of elapsed native time (see
# SPSA_WORKFLOW.md), so none timed out: a timeout marks a candidate that made a
# puzzle about 3x (s9) to 5-10x (le7, s8) slower than the worst default solve.
WORK_TIMEOUTS = {7: 0.05, 8: 0.1, 9: 1.0}  # predicted work seconds
CPU_TIMEOUTS = {7: 0.05, 8: 0.1, 9: 1.0}   # thread CPU seconds (nodes-time budget)
DEFAULT_WORK_WATCHDOG = 10.0               # thread CPU seconds per row (work)
DEFAULT_TIMEOUT_PENALTY = 4.0             # PAR-4


def _available_cpus():
    """Number of CPUs this process may run on: its affinity mask where the OS
    reports one (os.sched_getaffinity), else os.cpu_count()."""
    if hasattr(os, "sched_getaffinity"):
        try:
            return max(1, len(os.sched_getaffinity(0)))
        except OSError:
            pass
    return os.cpu_count() or 1


def effective_work_budget(work_timeout, groups):
    """The largest per-row work budget of the size groups a run evaluates:
    work_timeout if given, else the WORK_TIMEOUTS of those groups."""
    if work_timeout is not None:
        return float(work_timeout)
    return max(WORK_TIMEOUTS[group] for group in groups)


class BadStatusError(RuntimeError):
    """A row ended INVALID, ERROR, CANCELLED or UNPROCESSED."""


class WatchdogError(RuntimeError):
    """The CPU watchdog stopped a work-objective row before its work budget."""


# -- work model ---------------------------------------------------------------

def load_model(path=DEFAULT_MODEL):
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(
            f"Current 48-counter work model missing at {source}. "
            "Generate a candidate with python3 python_scripts/calibrate_work.py, then promote it explicitly.")
    payload = source.read_bytes()
    model = json.loads(payload)
    if (model.get("format") != FORMAT
            or model.get("format_version") != FORMAT_VERSION
            or model.get("fit") != "pooled"
            or model.get("counter_schema") != SCHEMA):
        raise ValueError("Unsupported pooled work calibration format or counter schema")
    if model.get("usable_for_tuning") is False:
        raise ValueError("Unresolved work calibration: incomplete model cannot be used "
                         "for tuning; inspect calibration warnings")
    coeffs = model.get("seconds_per_count", {})
    if set(coeffs) != set(COUNTER_NAMES):
        raise ValueError("Work counter names do not match model schema")
    for value in [model.get("intercept_seconds"), *coeffs.values()]:
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("Invalid work model coefficient")
    if model.get("provisional_allocation"):
        warnings.warn("Provisional work calibration: allocated ranking accuracy is unverified", RuntimeWarning, stacklevel=2)
    elif (model.get("allocated_validation_status") == "not_evaluated"
          or ("held_out_score_basis" in model
              and model["held_out_score_basis"] != "allocated_model"
              and model.get("allocated_validation_status") != "evaluated")):
        warnings.warn("Work calibration allocation has not been evaluated against native held-out timings; "
                      "historical regression scores do not validate the current coefficients",
                      RuntimeWarning, stacklevel=2)
    return model, hashlib.sha256(payload).hexdigest()


def model_coefficients(model, work_names):
    """(intercept, coefficients in work_names order) of a loaded model."""
    weights = model["seconds_per_count"]
    if set(weights) != set(work_names):
        raise ValueError("Work counter names of the library and the model differ")
    return (float(model["intercept_seconds"]),
            np.array([float(weights[name]) for name in work_names], dtype=np.float64))


def predict_rows(intercept, coefficients, work):
    """work_model_export.predict_seconds for every row of an (N, 48) counter array."""
    return intercept + np.asarray(work, dtype=np.float64) @ coefficients


# -- puzzle databases ---------------------------------------------------------

def database_path(data_dir, group):
    """<data_dir>/<le7|s8|s9>.sqlite for a size group (7, 8 or 9)."""
    return Path(data_dir) / f"{GROUPS[group]}.sqlite"


def open_database(path):
    from python_scripts.puzzle_data import PuzzleDatabase
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Puzzle database missing: {path}. Generate it with "
            "python -m python_scripts.puzzle_data generate --group <le7|s8|s9> "
            "--output puzzle_bank/tuning_data/<group>.sqlite (see python_scripts/puzzle_data/README.md)")
    return PuzzleDatabase(path)


def file_sha256(path, chunk=1 << 22):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def portable_path(path):
    path = Path(path).resolve()
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


def database_identity(db, sha256=True):
    """The meta identity of a database, plus its file hash and size."""
    meta = db.meta
    identity = {key: meta.get(key) for key in (
        "group", "format_version", "seed", "generator_commit", "created_at",
        "masks_per_square")}
    identity.update(path=portable_path(db.path), bytes=db.path.stat().st_size,
                    sha256=file_sha256(db.path) if sha256 else None)
    return identity


def apportion(total, weights):
    """Split total into integers proportional to weights (largest remainder)."""
    weights = [float(w) for w in weights]
    if total < 0 or not weights or min(weights) < 0 or sum(weights) <= 0:
        raise ValueError("apportion needs a non-negative total and positive weights")
    exact = [total * w / sum(weights) for w in weights]
    shares = [math.floor(x) for x in exact]
    order = sorted(range(len(weights)), key=lambda i: (shares[i] - exact[i], i))
    for i in order[:total - sum(shares)]:
        shares[i] += 1
    return shares


def size_shares(db, split, count, sizes=None):
    """{size: n}: count puzzles of split spread over sizes by puzzle count."""
    sizes = list(db.sizes if sizes is None else sizes)
    counts = [db.puzzle_count(split, size) for size in sizes]
    return dict(zip(sizes, apportion(count, counts)))


def generator(rng):
    """A NumPy Generator seeded from a random.Random (or the random module)."""
    return np.random.default_rng(rng.getrandbits(64))


def sample_panel(db, split, count, rng, sizes=None):
    """{size: PuzzleBatch}: count puzzles drawn uniformly per size, sizes in
    proportion to their puzzle counts (1:5:20 in le7). rng is a NumPy
    Generator. Sizes that get no puzzle are left out."""
    shares = size_shares(db, split, count, sizes)
    return {size: db.materialize(db.sample(split, size, n, rng))
            for size, n in shares.items() if n > 0}


def refs_identity(refs_by_size):
    """Count and SHA-256 of {size: (N, 2) refs}, in size then row order."""
    digest = hashlib.sha256()
    count = 0
    for size in sorted(refs_by_size):
        refs = np.ascontiguousarray(refs_by_size[size], dtype="<i8")
        digest.update(f"{size}:{refs.shape[0]};".encode())
        digest.update(refs.tobytes())
        count += refs.shape[0]
    return {"count": count, "sha256": digest.hexdigest()}


# -- evaluation ---------------------------------------------------------------

@dataclass
class Evaluation:
    """Charged per-row scores of one batch under one parameter set."""
    size: int
    seconds: np.ndarray   # predicted work or elapsed native seconds; timeouts charged
    nodes: np.ndarray     # nodes; timeouts charged nodes at the trip x penalty
    timeouts: int
    limits: int
    budget: float

    @property
    def rows(self):
        return int(self.seconds.shape[0])

    def counts(self):
        return {"rows": self.rows, "timeouts": self.timeouts, "limits": self.limits}


def _status_names(statuses):
    from python_interface import Status
    values, counts = np.unique(statuses, return_counts=True)
    return {Status(int(v)).name: int(c) for v, c in zip(values, counts)}


def check_statuses(result, refs=None, what="row"):
    """Raise BadStatusError unless every row is COMPLETE, LIMIT or TIMEOUT."""
    from python_interface import Status
    good = np.isin(result.status, [Status.COMPLETE, Status.LIMIT, Status.TIMEOUT])
    if not good.all():
        bad = np.flatnonzero(~good)
        where = ([tuple(int(x) for x in refs[i]) for i in bad[:5]]
                 if refs is not None else bad[:5].tolist())
        raise BadStatusError(
            f"{bad.size} {what}(s) ended with a status that cannot be scored "
            f"{_status_names(result.status[bad])}; first (square_id, mask) refs: {where}")


def resolve_budget(budgets, size):
    """Budget for a puzzle size: a scalar, or a {group: seconds} mapping."""
    if isinstance(budgets, dict):
        return float(budgets[size_group(size)])
    return float(budgets)


def validate_budgets(budgets, name):
    values = budgets.values() if isinstance(budgets, dict) else [budgets]
    for value in values:
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be positive and finite")


class TuningEvaluator:
    """One persistent InterfaceRunner that scores puzzle batches for tuning.

    ``evaluate(batch, parameters)`` runs a PuzzleBatch with the physical
    parameter mapping (None = library defaults) and returns an Evaluation.
    groups (size groups 7, 8, 9), if given, limits the check that the work
    watchdog exceeds the work budget to the groups the run evaluates.
    Use it as a context manager or call close().
    """

    def __init__(self, objective=WORK, *, workers=1, max_solutions=DEFAULT_MAX_SOLUTIONS,
                 work_model=DEFAULT_MODEL, work_timeout=None,
                 work_watchdog=DEFAULT_WORK_WATCHDOG, cpu_timeout=None,
                 main_node_limit=None, timeout_penalty=DEFAULT_TIMEOUT_PENALTY,
                 library_dir=None, pin_cpus=None, groups=None):
        from python_scripts.interface_runner import InterfaceRunner
        if objective not in (WORK, TIME_NODES):
            raise ValueError(f"Unknown tuning objective: {objective}")
        if max_solutions not in MAX_SOLUTIONS_CHOICES:
            raise ValueError(f"max_solutions must be one of {MAX_SOLUTIONS_CHOICES}")
        if not math.isfinite(timeout_penalty) or timeout_penalty < 1:
            raise ValueError("timeout penalty must be finite and at least 1")
        if main_node_limit is not None and main_node_limit < 0:
            raise ValueError("main_node_limit must be non-negative")
        self.objective = objective
        self.max_solutions = max_solutions
        self.timeout_penalty = float(timeout_penalty)
        self.main_node_limit = main_node_limit or None
        self.model = self.model_sha256 = self.model_source = None
        if objective == WORK:
            self.budgets = WORK_TIMEOUTS if work_timeout is None else work_timeout
            validate_budgets(self.budgets, "work timeout")
            self.watchdog = float(work_watchdog)
            if not math.isfinite(self.watchdog) or self.watchdog <= 0:
                raise ValueError("work watchdog must be positive and finite")
            if isinstance(self.budgets, dict):
                budget = max(self.budgets[g] for g in (groups or self.budgets))
            else:
                budget = float(self.budgets)
            if budget >= self.watchdog:
                raise ValueError(f"the work watchdog ({self.watchdog:g}s) must exceed the "
                                 f"work budget ({budget:g}s)")
            self.model, self.model_sha256 = load_model(work_model)
            self.model_source = portable_path(work_model)
            self.variant = "work_tunable"
        else:
            self.budgets = CPU_TIMEOUTS if cpu_timeout is None else cpu_timeout
            validate_budgets(self.budgets, "CPU timeout")
            self.watchdog = None
            self.variant = "native_tunable"
        if pin_cpus is None:
            pin_cpus = objective == TIME_NODES  # elapsed timings: one CPU per worker
        self.runner = InterfaceRunner(self.variant, workers=workers,
                                      library_dir=library_dir, pin_cpus=pin_cpus)
        try:
            if objective == WORK:
                digest = self.runner.set_work_model(work_model)
                if digest != self.model_sha256:
                    raise RuntimeError("Work model SHA-256 differs between loader and library")
                self.intercept, self.coefficients = model_coefficients(
                    self.model, self.runner.work_names)
        except BaseException:
            self.runner.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.runner.close()

    @property
    def build_info(self):
        info = dict(self.runner.build_info)
        info.pop("parameters", None)
        return info

    def budget(self, size):
        return resolve_budget(self.budgets, size)

    def describe(self):
        """Run metadata: objective, variant, budgets, penalty, model, build."""
        budgets = (dict(self.budgets) if isinstance(self.budgets, dict)
                   else float(self.budgets))
        return {
            "objective": self.objective, "variant": self.variant,
            "max_solutions": self.max_solutions,
            "time_measure": "predicted_work_seconds" if self.objective == WORK
                            else "elapsed_seconds_setup_plus_solve",
            "time_budget_clock": "predicted work" if self.objective == WORK
                                 else "thread CPU (cpu_seconds)",
            "time_budget_seconds": budgets,
            "work_watchdog_cpu_seconds": self.watchdog,
            "main_node_limit": self.main_node_limit,
            "timeout_penalty": self.timeout_penalty,
            "timeout_charge": "budget * timeout_penalty seconds; nodes at the trip * timeout_penalty",
            "work_model_sha256": self.model_sha256,
            "work_model_source": self.model_source,
            "workers": self.runner.workers,
            "build_info": self.build_info,
        }

    def evaluate(self, batch, parameters=None):
        from python_interface import Status
        budget = self.budget(batch.size)
        options = dict(givens=batch.givens, max_solutions=self.max_solutions,
                       parameters=parameters, main_node_limit=self.main_node_limit)
        if self.objective == WORK:
            result = self.runner.run(batch.clues, work=True, work_seconds=budget,
                                     cpu_seconds=self.watchdog, **options)
        else:
            result = self.runner.run(batch.clues, timing=True, cpu_seconds=budget, **options)
        if result.cancelled:
            raise BadStatusError("The run was cancelled")
        check_statuses(result, batch.refs)
        timed_out = result.timed_out
        if self.objective == WORK:
            seconds = predict_rows(self.intercept, self.coefficients, result.work)
            node_trips = (result.main_nodes >= self.main_node_limit
                          if self.main_node_limit else np.zeros_like(timed_out))
            watchdog = timed_out & (seconds < budget) & ~node_trips
            if watchdog.any():
                raise WatchdogError(
                    f"{int(watchdog.sum())} row(s) hit the {self.watchdog:g}s CPU watchdog "
                    f"before the {budget:g}s work budget; no score was charged. Increase "
                    "--work-watchdog or reduce the machine load.")
        else:
            seconds = (result.setup_ns + result.solve_ns).astype(np.float64) / 1e9
        nodes = result.nodes.astype(np.float64)
        charged = np.where(timed_out, budget * self.timeout_penalty, seconds)
        nodes = np.where(timed_out, nodes * self.timeout_penalty, nodes)
        return Evaluation(size=batch.size, seconds=charged, nodes=nodes,
                          timeouts=int(timed_out.sum()),
                          limits=int((result.status == Status.LIMIT).sum()),
                          budget=budget)
