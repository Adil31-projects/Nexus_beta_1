"""Optional offline Vosk speech recognizer."""
from .base import STTEngine
class VoskEngine(STTEngine):
    def __init__(self, model_path):
        try:
            from vosk import Model
        except ImportError as exc:
            raise RuntimeError("Install vosk to enable offline speech recognition") from exc
        self._model = Model(str(model_path))
    def transcribe(self, audio, *, sample_rate=16000):
        import json
        from vosk import KaldiRecognizer
        rec = KaldiRecognizer(self._model, sample_rate)
        rec.AcceptWaveform(bytes(audio))
        return json.loads(rec.FinalResult()).get("text", "").strip()
