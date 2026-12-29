"""ElevenLabs TTS provider boundary; API keys must come from CredentialStore."""
from .base import TTSEngine
class ElevenLabsEngine(TTSEngine):
    def __init__(self, client): self.client = client
    def synthesize(self, text, **kwargs):
        return self.client.synthesize(text=text, **kwargs)
