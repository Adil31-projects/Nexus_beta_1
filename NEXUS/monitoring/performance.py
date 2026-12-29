from contextlib import contextmanager
from time import perf_counter
@contextmanager
def measure(callback, name):
    started=perf_counter()
    try: yield
    finally: callback(name, perf_counter()-started)
