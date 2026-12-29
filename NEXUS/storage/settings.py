"""Settings repository boundary."""
class SettingsRepository:
    def __init__(self, backend): self.backend = backend
    def get(self, key, default=None): return self.backend.get(key, default)
    def set(self, key, value): return self.backend.set(key, value)
