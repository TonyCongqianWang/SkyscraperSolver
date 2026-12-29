"""Interface execution for tuning: work model, puzzle panels and budgets.

SPSA (spsa_tune.py), the coordinate sweep (sweep_tune.py) and the post-tuning
comparison (compare_performance.py) all run on the Python interface through
one persistent InterfaceRunner per run (skyscraper_native.runner),
and draw their puzzles from the binary puzzle databases
(skyscraper_tools.puzzle_data). Nothing here starts solver subprocesses, parses
CLI output or reads environment variables.

Scoring rules (see docs/development/spsa-workflow.md, "Budgets, timeouts and failures"):

- work objective: variant work_tunable with the work model set. Each row runs
  with a predicted-work budget (``work_timeout``) and a wall-clock watchdog
  (``work_watchdog``). Its time is the predicted seconds, intercept +
  counters . seconds_per_count.
- nodes-time objective: variant native_tunable with timing=True. Each row
  runs with a wall-clock ``row_timeout``, which the runner enforces from
  outside the solver; its time is setup_ns + solve_ns, the elapsed (monotonic)
  native time. The workers are pinned to one CPU each to reduce noise.
- A TIMEOUT row is charged ``budget * timeout_penalty`` seconds and its nodes
  at the trip times the penalty. Every timeout is counted and reported.
- COMPLETE and LIMIT (the max_solutions limit was reached) rows are scored as
  measured; LIMIT rows are counted. INVALID, ERROR, CANCELLED and UNPROCESSED
  rows raise BadStatusError. In the work objective a TIMEOUT that neither the
  work budget nor main_node_limit explains came from the watchdog, whose
  trip depends on the machine; it raises WatchdogError instead of scoring.
"""
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path

import numpy as np

from skyscraper_tools.repository import ROOT

from skyscraper_tools.calibration.work_model import DEFAULT_MODEL, load_model  # noqa: E402,F401  (re-exported)
from skyscraper_tools.tuning.spsa_metrics import size_group  # noqa: E402
from skyscraper_tools.tuning.tuning_objective import (DEFAULT_MAX_SOLUTIONS, GROUPS, MAX_SOLUTIONS_CHOICES,  # noqa: E402
                              SIZE_WEIGHTS, TIME_NODES, WORK)

DEFAULT_DATA_DIR = ROOT / "puzzle_bank" / "tuning_data"

# Per-row budgets by size group (7 = le7, 8, 9), in seconds. With the
# defaults under max_solutions=2 the slowest of 40,000 le7, 20,000 s8 and
# 15,000 s9 masked format 3 train puzzles predicted 0.052, 0.17 and 1.4 ms
# of work (the objective table in docs/development/spsa-workflow.md), and the slowest of
# larger samples (400,000 each of sizes 7, 8 and 9) 0.13, 0.33 and 8.4 ms. A
# work timeout is 11x to 12x the slowest of these, and must stay at least 10x, so
# that a rare hard puzzle does not reach it. The row timeouts leave more room
# where solves are short, as interruptions of a few milliseconds are common.
# Measure again when the solver or the work model changes much.
WORK_TIMEOUTS = {7: 0.0015, 8: 0.004, 9: 0.1}  # predicted work seconds
ROW_TIMEOUTS = {7: 0.02, 8: 0.02, 9: 0.1}  # wall-clock seconds (nodes-time timeout)
DEFAULT_WORK_WATCHDOG = 10.0               # wall-clock seconds per row (work)
DEFAULT_TIMEOUT_PENALTY = 4.0             # PAR-4


def _available_cpus():
    """CPUs this process may run on (skyscraper_native.runner.available_cpus)."""
    from skyscraper_native.runner import available_cpus
    return available_cpus()


def effective_work_budget(work_timeout, groups):
    """The largest per-row work budget of the size groups a run evaluates:
    work_timeout if given, else the WORK_TIMEOUTS of those groups."""
    if work_timeout is not None:
        return float(work_timeout)
    return max(WORK_TIMEOUTS[group] for group in groups)


class BadStatusError(RuntimeError):
    """A row ended INVALID, ERROR, CANCELLED or UNPROCESSED."""


class WatchdogError(RuntimeError):
    """The watchdog stopped a work-objective row before its work budget."""


# -- work model ---------------------------------------------------------------



def model_coefficients(model, work_names):
    """(intercept, coefficients in work_names order) of a loaded model."""
    weights = model["seconds_per_count"]
    if set(weights) != set(work_names):
        raise ValueError("Work counter names of the library and the model differ")
    return (float(model["intercept_seconds"]),
            np.array([float(weights[name]) for name in work_names], dtype=np.float64))


def predict_rows(intercept, coefficients, work):
    """work_model_export.predict_seconds for every row of an (rows, counters) array."""
    return intercept + np.asarray(work, dtype=np.float64) @ coefficients


# -- puzzle databases ---------------------------------------------------------

def database_path(data_dir, group):
    """<data_dir>/<le7|s8|s9>.sqlite for a size group (7, 8 or 9)."""
    return Path(data_dir) / f"{GROUPS[group]}.sqlite"


def open_database(path):
    from skyscraper_tools.puzzle_data import PuzzleDatabase
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Puzzle database missing: {path}. Generate it with "
            "python -m skyscraper_tools.puzzle_data generate --group <le7|s8|s9> "
            "--output puzzle_bank/tuning_data/<group>.sqlite (see src/python/skyscraper_tools/puzzle_data/README.md)")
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
        "group", "format_version", "seed", "generator_source_sha256", "created_at",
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
    """{size: n}: count puzzles of split spread over sizes by their loss
    weights (tuning_objective.SIZE_WEIGHTS: 1:2:4 in le7).

    A size with fewer puzzles in the split than its share gets all of them,
    and the rest of its share goes to the other sizes, again by weight. The
    group loss still weighs each size by SIZE_WEIGHTS; only that size's
    panel is smaller. On the committed databases no size runs short, so the
    split is exactly the weighted one. A size without a loss weight (outside
    5 to 9) or a count above the puzzles of all sizes is a ValueError.
    """
    sizes = list(db.sizes if sizes is None else sizes)
    unweighted = [size for size in sizes if size not in SIZE_WEIGHTS.get(size_group(size), {})]
    if unweighted:
        raise ValueError(f"no loss weight for puzzle size(s) {unweighted}: tuning covers "
                         "sizes 5 to 9 (tuning_objective.SIZE_WEIGHTS)")
    available = {size: int(db.puzzle_count(split, size)) for size in sizes}
    total = sum(available.values())
    if not 0 <= count <= total:
        raise ValueError(f"cannot sample {count} {split} puzzles of sizes {sizes}: "
                         f"the database holds {total} ({available})")
    shares = dict.fromkeys(sizes, 0)
    open_sizes = [size for size in sizes if available[size] > 0]
    remaining = count
    while remaining > 0:
        split_shares = apportion(remaining, [SIZE_WEIGHTS[size_group(size)][size]
                                             for size in open_sizes])
        short = [size for size, n in zip(open_sizes, split_shares) if n >= available[size]]
        if not short:
            shares.update(zip(open_sizes, split_shares))
            break
        # Short sizes take all their puzzles; the rest is split again.
        for size in short:
            shares[size] = available[size]
            remaining -= available[size]
        open_sizes = [size for size in open_sizes if size not in short]
    return shares


def generator(rng):
    """A NumPy Generator seeded from a random.Random (or the random module)."""
    return np.random.default_rng(rng.getrandbits(64))


def sample_panel(db, split, count, rng, sizes=None):
    """{size: PuzzleBatch}: count puzzles drawn uniformly per size, sizes in
    proportion to their loss weights (1:2:4 in le7, see size_shares). rng is
    a NumPy Generator. Sizes that get no puzzle are left out."""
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
    from skyscraper_native import Status
    values, counts = np.unique(statuses, return_counts=True)
    return {Status(int(v)).name: int(c) for v, c in zip(values, counts)}


def check_statuses(result, refs=None, what="row"):
    """Raise BadStatusError unless every row is COMPLETE, LIMIT or TIMEOUT."""
    from skyscraper_native import Status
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
                 work_watchdog=DEFAULT_WORK_WATCHDOG, row_timeout=None,
                 main_node_limit=None, timeout_penalty=DEFAULT_TIMEOUT_PENALTY,
                 library_dir=None, pin_cpus=None, groups=None):
        from skyscraper_native.runner import InterfaceRunner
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
            self.budgets = ROW_TIMEOUTS if row_timeout is None else row_timeout
            validate_budgets(self.budgets, "row timeout")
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
                                 else "wall clock (row_timeout)",
            "time_budget_seconds": budgets,
            "work_watchdog_seconds": self.watchdog,
            "main_node_limit": self.main_node_limit,
            "timeout_penalty": self.timeout_penalty,
            "timeout_charge": "budget * timeout_penalty seconds; nodes at the trip * timeout_penalty",
            "work_model_sha256": self.model_sha256,
            "work_model_source": self.model_source,
            "workers": self.runner.workers,
            "build_info": self.build_info,
        }

    def evaluate(self, batch, parameters=None):
        from skyscraper_native import Status
        budget = self.budget(batch.size)
        options = dict(givens=batch.givens, max_solutions=self.max_solutions,
                       parameters=parameters, main_node_limit=self.main_node_limit)
        if self.objective == WORK:
            result = self.runner.run(batch.clues, work=True, work_seconds=budget,
                                     row_timeout=self.watchdog, **options)
        else:
            result = self.runner.run(batch.clues, timing=True, row_timeout=budget, **options)
        if result.cancelled:
            raise BadStatusError("The run was cancelled")
        check_statuses(result, batch.refs)
        timed_out = result.timed_out
        if self.objective == WORK:
            seconds = predict_rows(self.intercept, self.coefficients, result.work)
            node_trips = (result.nodes >= self.main_node_limit
                          if self.main_node_limit else np.zeros_like(timed_out))
            watchdog = timed_out & (seconds < budget) & ~node_trips
            if watchdog.any():
                raise WatchdogError(
                    f"{int(watchdog.sum())} row(s) hit the {self.watchdog:g}s watchdog "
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
