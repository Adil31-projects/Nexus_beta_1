"""Storage package with backwards-compatible access to the previous module."""
from importlib import import_module
_legacy = None
def __getattr__(name):
    global _legacy
    if _legacy is None:
        _legacy = import_module(".legacy", __name__)
    try:
        return getattr(_legacy, name)
    except AttributeError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
