from abc import ABC, abstractmethod
class STTEngine(ABC):
    @abstractmethod
    def transcribe(self, audio, *, sample_rate: int = 16000) -> str:
        raise NotImplementedError
