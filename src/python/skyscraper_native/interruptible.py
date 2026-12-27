"""Ctrl-C during a call into the solver library."""

import signal
import threading

POLL_SECONDS = 0.2
_WAIT_SECONDS = 0.05


def run_interruptibly(function, stop):
    """Return function(), but let Ctrl-C stop it and raise KeyboardInterrupt.

    Python handles signals in the main thread only, and not while C code runs
    there, so function runs in a helper thread. stop() must make it return soon
    and may be called more than once.

    Python's own handler could raise KeyboardInterrupt again while the first one
    is handled, before stop() is called or while a lock is held. It is therefore
    replaced by one that only takes a note, until function has returned. A
    handler of the program stays: if it raises an exception, that stops function
    as well.
    """
    pressed = []
    replaced = (threading.current_thread() is threading.main_thread()
                and signal.getsignal(signal.SIGINT) is signal.default_int_handler)
    if replaced:
        signal.signal(signal.SIGINT, lambda *_: pressed.append(True))
    try:
        return _run(function, stop, pressed)
    finally:
        if replaced:
            signal.signal(signal.SIGINT, signal.default_int_handler)
        if pressed:
            raise KeyboardInterrupt


def _run(function, stop, pressed):
    outcome = {}
    # A flag and a plain lock, which an exception of a signal handler cannot
    # leave in a wrong state, unlike an Event or Thread.join.
    cancelled, ended = [], []
    running = threading.Lock()
    running.acquire()

    def run():
        try:
            if not cancelled:
                outcome["result"] = function()
        except BaseException as error:  # re-raised in the calling thread
            outcome["error"] = error
        finally:
            ended.append(True)  # before the release, which only wakes the waiting thread
            running.release()

    thread = threading.Thread(target=run, name="solver-call", daemon=True)
    try:
        try:
            thread.start()
        except RuntimeError:  # no memory for a thread
            return function()
        while not ended:
            running.acquire(timeout=_WAIT_SECONDS)
            if pressed:
                cancelled.append(True)
                stop()
    except BaseException:
        cancelled.append(True)
        while thread.ident is not None and not ended:  # without ident, run() sees cancelled
            stop()
            running.acquire(timeout=_WAIT_SECONDS)
        raise
    try:
        if "error" in outcome:
            raise outcome["error"]
        return outcome.get("result")
    finally:
        outcome.clear()  # the error's traceback refers to it
