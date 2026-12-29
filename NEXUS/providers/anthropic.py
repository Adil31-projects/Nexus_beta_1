"""Anthropic provider adapter."""
from .base import BaseProvider
class AnthropicProvider(BaseProvider):
    name = "anthropic"
    def __init__(self, client): self.client = client
    def complete(self, prompt, **kwargs): return self.client.complete(prompt, **kwargs)
