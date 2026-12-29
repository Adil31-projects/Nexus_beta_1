"""Contract implemented by every AI provider."""
from abc import ABC, abstractmethod

class BaseProvider(ABC):
    name = "base"
    @abstractmethod
    def complete(self, prompt: str, **kwargs) -> str:
        raise NotImplementedError
