"""Errors raised while finding and loading backends."""


class BackendError(Exception):
    """Base class for backend registration and loading errors."""


class BackendNotFoundError(BackendError, LookupError):
    """No installed distribution registers a backend under this name."""


class DuplicateBackendError(BackendError):
    """Several distributions register different backends under one name."""


class BackendUnavailableError(BackendError):
    """A backend is registered but cannot be used here, for example because
    an optional dependency is not installed or a native library is not built."""
