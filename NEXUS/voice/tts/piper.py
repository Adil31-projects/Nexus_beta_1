"""Piper TTS adapter boundary."""
from .base import TTSEngine
class PiperEngine(TTSEngine):
    def __init__(self, executable, model_path):
        self.executable, self.model_path = executable, model_path
    def synthesize(self, text, **kwargs):
        raise NotImplementedError("Connect the existing Piper worker during voice migration")
