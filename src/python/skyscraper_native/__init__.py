"""Batch-first Python interface for the native Skyscraper Solver."""

__all__ = ["BatchResult", "Budget", "Cancellation", "OutputBuffers", "Solver", "Status", "Workspace"]


def __getattr__(name):
    # Resolved lazily, so that `python -m skyscraper_native.build` does not
    # import the build module twice (the wrapper imports its constants).
    if name in __all__:
        from . import solver
        return getattr(solver, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | set(__all__))
