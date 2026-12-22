"""Record where Maya is stuck when it freezes.

Run this once per Maya session, before the freeze happens:

    import rawkee4maya.maya.auxilary.hang_watchdog as w
    w.start()

While Maya is responsive it re-arms a timer on every idle event. If Maya stops
responding for ``timeout`` seconds, the timer fires on its own thread and
writes the Python stack of every thread to the log file, again every
``timeout`` seconds until Maya recovers. Read the file after killing Maya.

    w.stop()   # turn it off again

A stack that never changes between dumps is a deadlock or a modal dialog; one
that changes is a loop. No RawKee or mGear frames in the main thread's stack
means the freeze is inside Maya itself, not in Python code.
"""

import faulthandler
import os
import tempfile
import time

import maya.cmds as cmds

DEFAULT_LOG = os.path.join(tempfile.gettempdir(), "rawkee_hang_stack.log")

_state = {"file": None, "job": None, "timeout": 15.0, "armed": 0.0}


def _rearm():
    now = time.time()
    if now - _state["armed"] < 1.0:
        return
    _state["armed"] = now
    faulthandler.cancel_dump_traceback_later()
    faulthandler.dump_traceback_later(
        _state["timeout"], repeat=True, file=_state["file"]
    )


def start(timeout=15.0, log_path=DEFAULT_LOG):
    """Start watching; returns the path of the log file."""
    stop()
    _state["file"] = open(log_path, "a")
    _state["file"].write(
        "=== watchdog started {} (dump after {} s without an idle event) "
        "===\n".format(time.strftime("%Y-%m-%d %H:%M:%S"), timeout)
    )
    _state["file"].flush()
    _state["timeout"] = float(timeout)
    _state["armed"] = 0.0
    _rearm()
    _state["job"] = cmds.scriptJob(event=["idle", _rearm])
    return log_path


def stop():
    if _state["job"] is not None:
        if cmds.scriptJob(exists=_state["job"]):
            cmds.scriptJob(kill=_state["job"], force=True)
        _state["job"] = None
    faulthandler.cancel_dump_traceback_later()
    if _state["file"] is not None:
        _state["file"].close()
        _state["file"] = None
