"""Shared SGM shifts for tuning losses and performance comparisons.

Shifts are keyed by (puzzle size, max_solutions) and by what is measured:
``work`` (seconds predicted by the work model), ``elapsed`` (native
setup + solve time, the interface's monotonic elapsed ``setup_ns + solve_ns``;
not CPU time) and ``nodes``. ``cpu``, the name stored by earlier runs, is read
as an alias of ``elapsed``. Training and the post-tuning
comparison use the same table, so both report the same shifted geometric
means.

max_solutions=2 (find a solution and prove uniqueness, or find a second
solution) is the primary objective. The shifts for 2 and 1 are the 75th
percentiles of the default parameters on a train sample of the masked format 3
puzzle databases, rounded to two significant digits; see docs/development/spsa-workflow.md
("Objective") for the measurement. max_solutions=0 (enumeration) cannot be
tuned (tuning_objective.TUNING_MAX_SOLUTIONS). Its entries, from the CLI era,
only serve the performance comparison.
"""
import math

TIME_MEASURES = ("work", "elapsed")
# Earlier name of the elapsed measure; it was never thread CPU time.
LEGACY_MEASURES = {"cpu": "elapsed"}

# (size, max_solutions): {"work": seconds, "elapsed": seconds, "nodes": count}
SGM_SHIFTS = {
    # -s 2, measured (defaults, masked format 3 train sample, 75th percentiles;
    # measure_objective_shifts.py)
    (5, 2): {"work": 2.9e-06, "elapsed": 1.7e-06, "nodes": 2.0},
    (6, 2): {"work": 5.3e-06, "elapsed": 3.6e-06, "nodes": 7.0},
    (7, 2): {"work": 8.6e-06, "elapsed": 5.9e-06, "nodes": 12.0},
    (8, 2): {"work": 1.3e-05, "elapsed": 8.9e-06, "nodes": 19.0},
    (9, 2): {"work": 1.8e-05, "elapsed": 1.3e-05, "nodes": 29.0},
    # -s 1, measured in the same way
    (5, 1): {"work": 2.6e-06, "elapsed": 1.5e-06, "nodes": 2.0},
    (6, 1): {"work": 4.8e-06, "elapsed": 2.9e-06, "nodes": 6.0},
    (7, 1): {"work": 8e-06, "elapsed": 4e-06, "nodes": 12.0},
    (8, 1): {"work": 1.2e-05, "elapsed": 7e-06, "nodes": 19.0},
    (9, 1): {"work": 1.8e-05, "elapsed": 1.3e-05, "nodes": 29.0},
    # -s 0, only for comparisons
    **{(size, 0): {"work": seconds, "elapsed": seconds, "nodes": nodes}
       for size, seconds, nodes in ((5, 0.005, 1000.0), (6, 0.005, 1000.0), (7, 0.005, 1000.0),
                                    (8, 2.0, 100000.0), (9, 1.0, 120000.0))},
}


def size_group(size):
    """Tuning group of a puzzle size: 7 (le7: 5, 6, 7), 8 or 9."""
    return 7 if size <= 7 else size


def time_measure(measure):
    """The canonical time measure name; 'cpu' is read as 'elapsed'."""
    measure = LEGACY_MEASURES.get(measure, measure)
    if measure not in TIME_MEASURES:
        raise ValueError(f"unknown time measure {measure!r}; expected {TIME_MEASURES}")
    return measure


def get_sgm_shifts(size, max_solutions=2, measure="elapsed"):
    """(time shift in seconds, node shift) for a puzzle size and solution limit."""
    measure = time_measure(measure)
    try:
        entry = SGM_SHIFTS[(int(size), int(max_solutions))]
    except KeyError:
        raise ValueError(f"no SGM shifts for size {size}, max_solutions {max_solutions}") from None
    return entry[measure], entry["nodes"]


def shifted_geo_mean(values, shift):
    values = list(values)
    if not values:
        return 0.0
    return math.exp(sum(math.log(max(0.0, float(x)) + shift)
                        for x in values) / len(values)) - shift


def mean_log_shifted(values, shift, reference):
    """Additive SPSA loss: mean log((value + shift) / (reference + shift)).

    The reference centers the objective without changing its derivative.
    """
    values = list(values)
    if not values:
        return 0.0
    if shift <= 0 or reference + shift <= 0:
        raise ValueError("shift and reference + shift must be positive")
    log_reference = math.log(reference + shift)
    return sum(math.log(max(0.0, float(x)) + shift) - log_reference
               for x in values) / len(values)
