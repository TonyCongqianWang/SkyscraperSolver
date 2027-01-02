"""The WORK_COUNTERS v5 schema: names of the 11 work counters, in C order.

Standard library only, so the low-level interface tests do not need NumPy.
"""

SCHEMA = "v5"
COUNTER_NAMES = (
    "setup_cell", "constraint_check_call", "constraint_check_cell",
    "selection_call", "selection_cell", "assignment", "domain_invalidation",
    "solution_copy", "hard_selection_line", "single_scan", "line_inspection",
)
