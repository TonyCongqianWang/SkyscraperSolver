"""Find backends through packaging entry points.

Backends are registered in the skyscraper.backends entry-point group by any
installed distribution. Nothing here imports a backend until it is asked
for by name, and no backend is named in this module.
"""

from dataclasses import dataclass
from importlib import metadata

from skyscraper_api import (ENTRY_POINT_GROUP, Backend, BackendError,
                            BackendNotFoundError, BackendUnavailableError,
                            DuplicateBackendError)


@dataclass(frozen=True)
class BackendInfo:
    """A registered backend name and whether it can be used here."""

    name: str
    targets: tuple       # "module:attribute" for each registration
    distributions: tuple
    usable: bool | None  # None: not checked
    reason: str = ""


def _entry_points():
    """Map each name to its registrations, collapsing identical targets."""
    found = {}
    for entry in metadata.entry_points(group=ENTRY_POINT_GROUP):
        distribution = entry.dist.name if entry.dist is not None else "?"
        targets = found.setdefault(entry.name, {})
        if entry.value in targets:
            targets[entry.value][1].append(distribution)
        else:
            targets[entry.value] = (entry, [distribution])
    return found


def _describe_targets(targets):
    return ", ".join(f"{value} (from {', '.join(dists)})"
                     for value, (_, dists) in sorted(targets.items()))


def backend_names():
    """Names of the registered backends, sorted. Imports no backend."""
    return tuple(sorted(_entry_points()))


def _entry(name):
    targets = _entry_points().get(name)
    if not targets:
        known = ", ".join(backend_names()) or "none"
        raise BackendNotFoundError(
            f"No backend named {name!r} is registered in the {ENTRY_POINT_GROUP!r} "
            f"entry-point group (registered: {known}). Backends are registered by "
            f"installed distributions.")
    if len(targets) > 1:
        raise DuplicateBackendError(
            f"Backend name {name!r} is registered more than once: {_describe_targets(targets)}")
    (entry, _), = targets.values()
    return entry


def load_backend(name, **options):
    """Import the backend registered as name and construct it with options."""
    entry = _entry(name)
    try:
        factory = entry.load()
    except BackendUnavailableError as error:
        raise BackendUnavailableError(f"Backend {name!r} is not usable: {error}") from error
    except ImportError as error:
        raise BackendUnavailableError(
            f"Backend {name!r} ({entry.value}) is registered but not usable: "
            f"cannot import it: {error}") from error
    try:
        backend = factory(**options)
    except (BackendUnavailableError, ImportError, OSError) as error:
        raise BackendUnavailableError(f"Backend {name!r} is not usable: {error}") from error
    if not isinstance(backend, Backend):
        raise BackendError(f"Backend {name!r} ({entry.value}) did not create a Backend")
    return backend


def describe_backends(check=True):
    """Describe every registered backend.

    With check, each backend is loaded with default options to tell
    registered from usable; a failure is reported, not raised.
    """
    result = []
    for name, targets in sorted(_entry_points().items()):
        values = tuple(sorted(targets))
        dists = tuple(sorted({d for _, ds in targets.values() for d in ds}))
        if len(targets) > 1:
            result.append(BackendInfo(name, values, dists, False,
                                      "registered more than once with different targets"))
            continue
        usable, reason = None, ""
        if check:
            try:
                load_backend(name)
                usable = True
            except Exception as error:  # a broken third-party backend must not stop the listing
                usable, reason = False, f"{type(error).__name__}: {error}"
        result.append(BackendInfo(name, values, dists, usable, reason))
    return result
