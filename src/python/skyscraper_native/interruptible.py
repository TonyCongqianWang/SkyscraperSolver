"""Ctrl-C during a call into the solver library."""

import threading

POLL_SECONDS = 0.2


def run_interruptibly(function, stop):
    """Return function(), run in a helper thread so that Ctrl-C reaches this one.

    Python handles signals in the main thread only, and not while C code runs
    there. After an exception, such as KeyboardInterrupt, stop() must make
    function return soon; the exception is raised once it has.

    The helper reports its end through an event: on Python 3.12, Ctrl-C during
    Thread.join can mark a running thread stopped (bpo-45274), after which join
    returns at once.
    """
    outcome = {}
    done = threading.Event()

    def run():
        try:
            outcome["result"] = function()
        except BaseException as error:  # re-raised in the calling thread
            outcome["error"] = error
        finally:
            done.set()

    thread = threading.Thread(target=run, name="solver-call", daemon=True)
    try:
        thread.start()
        while not done.wait(POLL_SECONDS):
            pass
    except BaseException:
        stop()
        if thread.ident is not None:
            while not done.wait(POLL_SECONDS):
                pass
        raise
    if "error" in outcome:
        raise outcome["error"]
    return outcome["result"]
