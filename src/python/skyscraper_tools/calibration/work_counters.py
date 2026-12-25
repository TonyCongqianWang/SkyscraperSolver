"""The WORK_COUNTERS v4 schema: names of the 8 work counters, in C order.

Standard library only, so the low-level interface tests do not need NumPy.
"""

SCHEMA = "v4"
COUNTER_NAMES = (
    "setup_cell", "constraint_check_call", "constraint_check_cell",
    "selection_call", "selection_cell", "assignment", "domain_invalidation",
    "solution_copy",
)
