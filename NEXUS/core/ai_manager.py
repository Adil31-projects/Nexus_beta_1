"""Provider-neutral AI orchestration facade."""
from typing import Any

class AIManager:
    def __init__(self, registry: Any):
        self.registry = registry
    def complete(self, prompt: str, provider: str | None = None, **kwargs):
        selected = self.registry.get(provider) if provider else self.registry.default()
        if selected is None:
            raise RuntimeError("No AI provider is configured")
        return selected.complete(prompt, **kwargs)
