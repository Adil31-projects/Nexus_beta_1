"""Small synchronous event bus with explicit unsubscribe support."""
from collections import defaultdict
from threading import RLock
from typing import Callable, DefaultDict

class EventBus:
    def __init__(self):
        self._subscribers: DefaultDict[str, list[Callable]] = defaultdict(list)
        self._lock = RLock()

    def subscribe(self, event: str, callback: Callable) -> Callable[[], None]:
        with self._lock:
            self._subscribers[event].append(callback)
        def unsubscribe():
            with self._lock:
                if callback in self._subscribers[event]:
                    self._subscribers[event].remove(callback)
        return unsubscribe

    def publish(self, event: str, payload=None) -> None:
        with self._lock:
            callbacks = tuple(self._subscribers[event])
        for callback in callbacks:
            callback(payload)
