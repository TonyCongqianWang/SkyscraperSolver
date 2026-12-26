"""Ctrl-C that is never lost while a solver library is at work."""
import signal
import threading
from contextlib import contextmanager

_interrupted = False


def _remember(*_):
    global _interrupted
    _interrupted = True


def raise_if_interrupted():
    if _interrupted:
        raise KeyboardInterrupt


@contextmanager
def interruptible():
    """Raises KeyboardInterrupt for a Ctrl-C at the next raise_if_interrupted(),
    at the latest at the end.

    Python's own handler raises it at once. That does not work while a library is
    imported, which turns it into an ImportError, or while a Z3 object is deleted,
    where Python ignores exceptions. Does nothing in other threads, inside
    another interruptible(), or if the program has its own handler.
    """
    global _interrupted
    if (threading.current_thread() is not threading.main_thread()
            or signal.getsignal(signal.SIGINT) is not signal.default_int_handler):
        yield
        return
    signal.signal(signal.SIGINT, _remember)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, signal.default_int_handler)
        interrupted, _interrupted = _interrupted, False
        if interrupted:
            raise KeyboardInterrupt
