"""Difficulty levels of the puzzle bank: work of this solver in points.

The points of a puzzle are its work counters for finding the solution and
proving it unique (max_solutions=2), weighted with COUNTER_WEIGHTS. One point
was about a nanosecond in the work model of December 2026. The weights are part
of the rating: they stay as they are when the work model is calibrated again.

Work that every board of a size needs does not count: setting it up, storing the
solution and placing each cell once. This makes points comparable between sizes.
A puzzle is rated with the geometric mean over its eight rotations and
reflections.
"""
from bisect import bisect_left

RATING = "work_points_v1"
CELL_POINTS = 17
COUNTER_WEIGHTS = {
    "constraint_check_call": 30,
    "constraint_check_cell": 7,
    "selection_call": 112,
    "selection_cell": 10,
    "assignment": CELL_POINTS,
    "domain_invalidation": 35,
}

FIRST_LIMIT = 500
# Band, number of levels, and the ratio between the limits of its levels.
BANDS = (("easy", 10, 1.2), ("medium", 10, 1.2), ("hard", 10, 1.25), ("extreme", 20, 1.25))
LEVELS = tuple(f"{band}_{number}" for band, count, _ in BANDS for number in range(1, count + 1))


def _limits():
    limits, value = [], FIRST_LIMIT
    for _, count, ratio in BANDS:
        for _ in range(count):
            value = value * ratio if limits else FIRST_LIMIT
            limits.append(round(value))
    return tuple(limits[:-1])


# Most points of each level but the last, which has no limit.
LIMITS = _limits()


def level_index(points):
    """Index in LEVELS of a puzzle with this many points."""
    return bisect_left(LIMITS, points)
