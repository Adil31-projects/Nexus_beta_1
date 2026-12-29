"""Gemini provider adapter."""
from .base import BaseProvider
class GeminiProvider(BaseProvider):
    name = "gemini"
    def __init__(self, client): self.client = client
    def complete(self, prompt, **kwargs): return self.client.complete(prompt, **kwargs)
