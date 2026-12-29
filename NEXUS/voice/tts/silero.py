"""Silero TTS adapter boundary."""
from .base import TTSEngine
class SileroEngine(TTSEngine):
    def synthesize(self, text, **kwargs):
        raise NotImplementedError("Connect the existing Silero worker during voice migration")
