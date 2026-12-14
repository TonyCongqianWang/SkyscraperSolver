"""Shared SGM shifts for tuning losses and performance comparisons.

Shifts are keyed by (puzzle size, max_solutions) and by what is measured:
``work`` (seconds predicted by the work model), ``elapsed`` (native
setup + solve time, the interface's monotonic elapsed ``setup_ns + solve_ns``;
not CPU time) and ``nodes``. ``cpu``, the name stored by earlier runs, is read
as an alias of ``elapsed``. Training and the post-tuning
comparison use the same table, so both report the same shifted geometric
means.

max_solutions=2 (find a solution and prove uniqueness, or find a second
solution) is the primary objective. Its shifts are the 75th percentiles of
the default parameters on a train sample of the masked format 3 puzzle
databases, rounded to two significant digits; see docs/spsa-workflow.md
("Objective") for the measurement. The max_solutions=0 and 1
entries keep the earlier full-enumeration (-s 0) and single-solution (-s 1)
values of the CLI-era objective for the size group (le7 for sizes 5-7), which
were set on CLI wall time and also served for predicted work.
"""
import math

TIME_MEASURES = ("work", "elapsed")
# Earlier name of the elapsed measure; it was never thread CPU time.
LEGACY_MEASURES = {"cpu": "elapsed"}

# (size, max_solutions): {"work": seconds, "elapsed": seconds, "nodes": count}
SGM_SHIFTS = {
    # -s 2, measured (defaults, masked format 3 train sample, 75th percentiles;
    # measure_objective_shifts.py)
    (5, 2): {"work": 0.0016, "elapsed": 3.5e-05, "nodes": 72.0},
    (6, 2): {"work": 0.0024, "elapsed": 9.1e-05, "nodes": 170.0},
    (7, 2): {"work": 0.0036, "elapsed": 0.00025, "nodes": 240.0},
    (8, 2): {"work": 0.0058, "elapsed": 0.00068, "nodes": 650.0},
    (9, 2): {"work": 0.0092, "elapsed": 0.0015, "nodes": 1100.0},
}
_LEGACY = {  # group: (single -s 1, enumeration -s 0) as (seconds, nodes)
    7: ((0.002, 100.0), (0.005, 1000.0)),
    8: ((0.200, 10000.0), (2.000, 100000.0)),
    9: ((1.000, 120000.0), (1.000, 120000.0)),
}
for _size in (5, 6, 7, 8, 9):
    for _max_solutions, (_seconds, _nodes) in ((1, _LEGACY[max(7, _size)][0]),
                                               (0, _LEGACY[max(7, _size)][1])):
        SGM_SHIFTS[(_size, _max_solutions)] = {
            "work": _seconds, "elapsed": _seconds, "nodes": _nodes}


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
