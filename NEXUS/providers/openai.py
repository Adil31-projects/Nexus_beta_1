"""OpenAI-compatible provider adapter."""
from .base import BaseProvider
class OpenAIProvider(BaseProvider):
    name = "openai"
    def __init__(self, client): self.client = client
    def complete(self, prompt, **kwargs): return self.client.complete(prompt, **kwargs)
