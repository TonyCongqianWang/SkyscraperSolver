"""Shared SGM shifts for tuning losses and performance comparisons.

Shifts are keyed by (puzzle size, max_solutions) and by what is measured:
``work`` (seconds predicted by the work model), ``cpu`` (native solve CPU
seconds, setup + solve) and ``nodes``. Training and the post-tuning
comparison use the same table, so both report the same shifted geometric
means.

max_solutions=2 (find a solution and prove uniqueness) is the primary
objective. Its shifts are the medians of the default parameters on a train
sample of the puzzle databases, rounded to two significant digits; see
SPSA_WORKFLOW.md ("Objective") for the measurement. The max_solutions=0 and 1
entries keep the earlier full-enumeration (-s 0) and single-solution (-s 1)
values of the CLI-era objective for the size group (le7 for sizes 5-7), which
were set on CLI wall time and also served for predicted work.
"""
import math

TIME_MEASURES = ("work", "cpu")

# (size, max_solutions): {"work": seconds, "cpu": seconds, "nodes": count}
SGM_SHIFTS = {
    # -s 2, measured (defaults, train sample, medians)
    (5, 2): {"work": 0.0015, "cpu": 0.000042, "nodes": 63.0},
    (6, 2): {"work": 0.0023, "cpu": 0.00011, "nodes": 220.0},
    (7, 2): {"work": 0.0035, "cpu": 0.00027, "nodes": 380.0},
    (8, 2): {"work": 0.0057, "cpu": 0.00081, "nodes": 760.0},
    (9, 2): {"work": 0.0090, "cpu": 0.0018, "nodes": 1200.0},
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
            "work": _seconds, "cpu": _seconds, "nodes": _nodes}


def size_group(size):
    """Tuning group of a puzzle size: 7 (le7: 5, 6, 7), 8 or 9."""
    return 7 if size <= 7 else size


def get_sgm_shifts(size, max_solutions=2, measure="cpu"):
    """(time shift in seconds, node shift) for a puzzle size and solution limit."""
    if measure not in TIME_MEASURES:
        raise ValueError(f"unknown time measure {measure!r}; expected {TIME_MEASURES}")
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
