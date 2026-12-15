"""Optional, task-local observations from the normal scanner."""
from contextvars import ContextVar

sink = ContextVar("omission_trace", default=None)


def emit(stage, **fields):
    callback = sink.get()
    if callback is not None:
        callback(stage, fields)
