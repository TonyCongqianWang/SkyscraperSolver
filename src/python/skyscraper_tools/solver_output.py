"""The counts the solver reports, and how to read them from its CLI output.

The node count includes guesses and the root. clue_checks counts visibility
walks and cells_checked counts the cells walked after trimming hidden cells.
"""
import re

# Result field -> label in the CLI summary.
SEARCH_COUNTS = {
    "nodes": "Nodes visited",
    "clue_checks": "Clue checks",
    "cells_checked": "Cells checked",
}


def read_count(output, label):
    match = re.search(rf"^{label}:\s*(\d+)\s*$", output, re.M)
    return int(match[1]) if match else None


def read_search_counts(output):
    """{field: count} of the first summary in the output.

    A count the binary does not report is None: solvers from before December
    2026 only know nodes.
    """
    return {field: read_count(output, label) for field, label in SEARCH_COUNTS.items()}


def result_counts(result, index):
    """The same counts of one row of an InterfaceRunner result."""
    return {field: int(getattr(result, field)[index]) for field in SEARCH_COUNTS}


def format_counts(counts):
    return ", ".join(f"{label}: {counts[field]}" for field, label in SEARCH_COUNTS.items()
                     if counts.get(field) is not None)
