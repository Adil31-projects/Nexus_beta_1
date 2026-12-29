"""Tracks provider connectivity state without coupling to the UI."""
class ConnectionManager:
    def __init__(self): self._states = {}
    def set_state(self, service, state): self._states[service] = str(state)
    def get_state(self, service): return self._states.get(service, "unknown")
