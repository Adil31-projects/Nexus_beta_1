"""Microphone capture interface."""
class AudioCapture:
    def start(self, callback): raise NotImplementedError
    def stop(self): raise NotImplementedError
