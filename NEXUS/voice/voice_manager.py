class VoiceManager:
    def __init__(self, stt=None, tts=None):
        self.stt, self.tts = stt, tts
    def transcribe(self, audio, sample_rate=16000):
        if self.stt is None: raise RuntimeError("No STT engine configured")
        return self.stt.transcribe(audio, sample_rate=sample_rate)
    def speak(self, text, **kwargs):
        if self.tts is None: raise RuntimeError("No TTS engine configured")
        return self.tts.synthesize(text, **kwargs)
