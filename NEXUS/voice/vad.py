"""Voice activity detection interface."""
class VoiceActivityDetector:
    def is_speech(self, frame) -> bool: raise NotImplementedError
