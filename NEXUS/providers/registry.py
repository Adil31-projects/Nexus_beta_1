"""Provider registry with explicit default selection."""
class ProviderRegistry:
    def __init__(self):
        self._providers = {}
        self._default = None
    def register(self, provider, *, default=False):
        self._providers[provider.name] = provider
        if default or self._default is None:
            self._default = provider.name
    def get(self, name):
        return self._providers.get(name) if name else None
    def default(self):
        return self.get(self._default)
