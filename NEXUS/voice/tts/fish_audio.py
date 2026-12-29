"""Fish Audio TTS provider boundary."""
from .base import TTSEngine
class FishAudioEngine(TTSEngine):
    def __init__(self, client): self.client = client
    def synthesize(self, text, **kwargs):
        return self.client.synthesize(text=text, **kwargs)
