"""Nexus application module."""
from __future__ import annotations
from .config import *
from .voice_api import VoiceAPIError, transcribe_audio, synthesize_audio

"""
nexus_wake.py — Быстрый офлайн wake-word детектор на Vosk.

Установка:
    pip install vosk sounddevice
    Скачай модель: https://alphacephei.com/vosk/models
    Рекомендуется: vosk-model-small-ru-0.22  (~45 МБ, очень быстрая)
    Распакуй в папку рядом со скриптом: ./vosk-model-small-ru-0.22/

Как работает:
  - Слушает микрофон непрерывно через sounddevice (низкая задержка)
  - Vosk распознаёт речь ЛОКАЛЬНО — без интернета, мгновенно
  - Если слышит wake-word — emit сигнала PySide6
  - Cooldown 2.5 сек между активациями
  - Автоматически находит модель в подпапках рядом со скриптом
"""

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Optional

import numpy as np
import sounddevice as sd

try:
    from vosk import KaldiRecognizer, Model, SetLogLevel
    VOSK_AVAILABLE = True
    SetLogLevel(-1)  # Отключаем шумный лог Kaldi
except ImportError:
    VOSK_AVAILABLE = False
    Model = None
    KaldiRecognizer = None

try:
    from PySide6.QtCore import QThread, Signal
    QT_AVAILABLE = True
except ImportError:
    # Fallback без Qt — используется как standalone модуль
    QT_AVAILABLE = False
    class QThread:  # type: ignore
        pass
    class Signal:  # type: ignore
        def __init__(self, *a): pass

# ──────────────────────────────────────────────
# Wake words: все фонетические варианты «Nexus»
# ──────────────────────────────────────────────
WAKE_WORDS: tuple[str, ...] = (
    "нексус", "nexus", "некс", "нэксус", "нэкус",
    "некзус", "нексас", "нэкс", "нексусс", "некзусс",
    "nex", "nexis", "nexas", "neksus", "neks", "nekzus",
    "hey nexus", "окей нексус", "okay nexus",
)

WAKE_COOLDOWN: float = 0.9   # короткая защита от повтора, не мешает быстрой активации
SAMPLE_RATE: int = 16_000    # Vosk требует 16 kHz
BLOCK_SIZE: int = 800        # 50 мс — чаще проверяем partial-результат

# ──────────────────────────────────────────────
# Автопоиск модели Vosk
# ──────────────────────────────────────────────

def find_vosk_model(search_dir: Optional[str] = None) -> Optional[str]:
    """Ищет папку с моделью Vosk рядом со скриптом (или в search_dir)."""
    base = Path(search_dir) if search_dir else APP_DIR
    candidates = sorted(
        base.glob("vosk-model*"),
        key=lambda p: (
            # Сначала маленькие/быстрые модели
            0 if "small" in p.name else 1,
            # Потом русские
            0 if "-ru" in p.name else 1,
            p.name,
        ),
    )
    for cand in candidates:
        if cand.is_dir() and (cand / "am" / "final.mdl").exists():
            return str(cand)
    return None


def _vosk_compatible_model_path(model_path: str) -> str:
    """Возвращает путь, совместимый с нативным Vosk на Windows."""
    if os.name != "nt" or model_path.isascii():
        return model_path

    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    get_short_path = kernel32.GetShortPathNameW
    get_short_path.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
    get_short_path.restype = ctypes.c_uint
    required_size = get_short_path(model_path, None, 0)
    if not required_size:
        raise ctypes.WinError(ctypes.get_last_error())

    buffer = ctypes.create_unicode_buffer(required_size)
    if not get_short_path(model_path, buffer, required_size):
        raise ctypes.WinError(ctypes.get_last_error())
    short_path = buffer.value
    if not short_path.isascii():
        raise OSError(
            "Windows не смогла преобразовать путь к модели Vosk в ASCII-путь. "
            "Переместите модель в каталог без кириллицы."
        )
    return short_path


_VOSK_MODEL_LOCK = threading.Lock()
_VOSK_MODEL_CACHE = None
_VOSK_MODEL_CACHE_PATH = None
_VOSK_MODEL_CACHE_ERROR = None


def _get_vosk_model(model_path: Optional[str] = None):
    """Загружает модель Vosk один раз и переиспользует её между голосовыми потоками."""
    global _VOSK_MODEL_CACHE, _VOSK_MODEL_CACHE_PATH, _VOSK_MODEL_CACHE_ERROR
    if not VOSK_AVAILABLE:
        raise RuntimeError("Пакет Vosk не установлен.")

    model_path = model_path or find_vosk_model()
    if not model_path:
        raise FileNotFoundError("Не найдена папка с моделью Vosk.")
    native_path = _vosk_compatible_model_path(model_path)

    with _VOSK_MODEL_LOCK:
        if _VOSK_MODEL_CACHE_PATH == native_path:
            if _VOSK_MODEL_CACHE_ERROR is not None:
                raise RuntimeError(str(_VOSK_MODEL_CACHE_ERROR)) from _VOSK_MODEL_CACHE_ERROR
            if _VOSK_MODEL_CACHE is not None:
                return _VOSK_MODEL_CACHE
        try:
            model = Model(native_path)
        except Exception as exc:
            _VOSK_MODEL_CACHE = None
            _VOSK_MODEL_CACHE_PATH = native_path
            _VOSK_MODEL_CACHE_ERROR = exc
            raise

        _VOSK_MODEL_CACHE = model
        _VOSK_MODEL_CACHE_PATH = native_path
        _VOSK_MODEL_CACHE_ERROR = None
        return model


# ──────────────────────────────────────────────
# Утилиты
# ──────────────────────────────────────────────

def _normalize(text: str) -> str:
    """Нормализует строку для сравнения с wake-words."""
    text = text.lower().replace("ё", "е")
    text = re.sub(r"[^a-zа-я0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _has_wake_word(text: str) -> bool:
    normalized = _normalize(text)
    if not normalized:
        return False

    phrases = {word for word in WAKE_WORDS if " " in word}
    if any(phrase in normalized for phrase in phrases):
        return True

    words = normalized.split()
    aliases = {word for word in WAKE_WORDS if " " not in word}
    for start in range(len(words)):
        # Vosk partial иногда разделяет одно слово на два-три фонетических куска.
        for end in range(start + 1, min(len(words), start + 3) + 1):
            word = "".join(words[start:end])
            if word in aliases:
                return True
            # PartialResult нередко обрывается на последнем слоге. Допускаем
            # только длинный префикс, чтобы похожие короткие слова не будили Nexus.
            if len(word) >= 4 and any(alias.startswith(word) for alias in aliases):
                return True
    return False


# ──────────────────────────────────────────────
# Qt-поток
# ──────────────────────────────────────────────

class VoskWakeWorker(QThread if QT_AVAILABLE else object):
    """
    Фоновый поток: слушает микрофон через sounddevice,
    распознаёт речь локально Vosk, при wake-word — emit сигнала.

    Сигналы:
        wake_word_detected()   — wake-word услышан
        status_changed(str)    — "ready" / "no_model" / "no_vosk" / "error: ..."
    """
    if QT_AVAILABLE:
        wake_word_detected = Signal()
        status_changed = Signal(str)
    else:
        def wake_word_detected(self): pass
        def status_changed(self, s): pass

    def __init__(self, model_path: Optional[str] = None, parent=None):
        if QT_AVAILABLE:
            super().__init__(parent)
        self.model_path = model_path or find_vosk_model()
        self._active = True
        self._last_detection: float = 0.0
        self._lock = threading.Lock()

    # ── публичный API ──────────────────────────

    def stop(self):
        self._active = False

    def is_listening(self) -> bool:
        return self._active

    # ── внутренняя логика ──────────────────────

    def _emit_wake(self):
        now = time.monotonic()
        with self._lock:
            if now - self._last_detection < WAKE_COOLDOWN:
                return False
            self._last_detection = now
        if QT_AVAILABLE:
            self.wake_word_detected.emit()
        return True

    def _emit_status(self, s: str):
        if QT_AVAILABLE:
            self.status_changed.emit(s)
        else:
            print(f"[VoskWake] {s}")

    def run(self):
        """Точка входа QThread.run() — основной цикл."""
        if not VOSK_AVAILABLE:
            self._emit_status("no_vosk")
            print("[VoskWake] Vosk не установлен: pip install vosk")
            return

        if not self.model_path:
            self._emit_status("no_model")
            print(
                "[VoskWake] Модель Vosk не найдена.\n"
                "  Скачай: https://alphacephei.com/vosk/models\n"
                "  Распакуй рядом со скриптом (папка vosk-model-small-ru-...)"
            )
            return

        try:
            model = _get_vosk_model(self.model_path)
        except Exception as e:
            self._emit_status(f"error: {e}")
            print(f"[VoskWake] Ошибка загрузки модели: {e}")
            return

        rec = KaldiRecognizer(model, SAMPLE_RATE)
        # Отключаем дорогостоящий speaker model — нам нужна только скорость
        rec.SetMaxAlternatives(0)
        rec.SetWords(False)

        self._emit_status("ready")
        print("[VoskWake] Слушаю wake-word…")

        try:
            with sd.RawInputStream(
                samplerate=SAMPLE_RATE,
                blocksize=BLOCK_SIZE,
                dtype="int16",
                channels=1,
            ) as stream:
                while self._active:
                    data, _ = stream.read(BLOCK_SIZE)
                    raw = bytes(data)

                    # Vosk возвращает partial / final результаты
                    if rec.AcceptWaveform(raw):
                        result = json.loads(rec.Result())
                        text = result.get("text", "")
                    else:
                        partial = json.loads(rec.PartialResult())
                        text = partial.get("partial", "")

                    if text and _has_wake_word(text):
                        if self._emit_wake():
                            rec.Reset()   # отделяем wake-word от следующей команды

        except Exception as e:
            self._emit_status(f"error: {e}")
            print(f"[VoskWake] Ошибка микрофона: {e}")


# ──────────────────────────────────────────────
# Standalone тест (python nexus_wake.py)
# ──────────────────────────────────────────────

if __name__ == "__main__" and os.environ.get("NEXUS_WAKE_TEST") == "1":
    if not VOSK_AVAILABLE:
        print("Установи Vosk: pip install vosk")
        raise SystemExit(1)

    model_path = find_vosk_model()
    if not model_path:
        print(
            "Модель не найдена. Скачай vosk-model-small-ru-0.22 "
            "и распакуй рядом с этим скриптом."
        )
        raise SystemExit(1)

    print(f"Модель: {model_path}")
    print("Скажи 'Нексус'…  (Ctrl+C для выхода)")

    worker = VoskWakeWorker(model_path)

    def on_wake():
        print("  ✓ Wake-word обнаружен!")

    worker.wake_word_detected = on_wake   # type: ignore
    worker.run()   # блокирует, т.к. мы не в Qt


# ═══════════════════════════════════════════════════════════════
# === MODULE: nexus_jarvis_ui.py ===

audio_queue = queue.Queue()


def normalize_tts_text(text: str, max_chars: int = 1200) -> str:
    """Готовит текст для системного или Piper TTS, удаляя технический шум."""
    text = str(text or "")
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    text = re.sub(r"~~~.*?~~~", " ", text, flags=re.DOTALL)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"(?i)\b(?:https?|ftp)://\S+", " ссылка ", text)
    text = re.sub(r"(?<!\w)[A-Za-z]:\\[^\s<>\"']+", " путь ", text)
    text = re.sub(r"(?<!\w)/(?:[^/\s<>]+/)+[^/\s<>]*", " путь ", text)
    text = re.sub(r"(?im)^(?:\s*(?:traceback|warning|error|ошибка|debug|log)\b.*)$", " ", text)
    text = re.sub(r"(?m)^\s*(?:[-*+]\s+|\d+[.)]\s+|#{1,6}\s*)", "", text)
    text = re.sub(r"[*_>#~{}\[\]|]+", " ", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" \t\r\n.,;:-")
    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:-") + "..."
    return text


def find_piper_executable() -> Optional[str]:
    candidates = [shutil.which("piper"), shutil.which("piper.exe")]
    candidates += [
        os.path.join(BASE_DIR, "assets", "voices", "piper", "piper.exe"),
        os.path.join(BASE_DIR, "piper", "piper.exe"),
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def find_piper_model() -> Optional[Tuple[str, Optional[str], str]]:
    model_dirs = [
        os.path.join(BASE_DIR, "assets", "voices", "piper"),
        os.path.join(BASE_DIR, "piper"),
    ]
    for model_dir in model_dirs:
        if not os.path.isdir(model_dir):
            continue
        for model_path in sorted(Path(model_dir).glob("*.onnx")):
            config_path = Path(str(model_path) + ".json")
            if not config_path.is_file():
                config_path = model_path.with_suffix(".onnx.json")
            return str(model_path), str(config_path) if config_path.is_file() else None, str(model_dir)
    return None


class TTSWorker(QThread):
    speaking_started = Signal(str)  # text that is about to be spoken
    speaking_finished = Signal()
    queue_idle = Signal()
    voice_error = Signal(str)

    def __init__(self, voice_id=None, voice_settings=None):
        super().__init__()
        self.queue = queue.Queue()
        self.is_running = True
        self._is_speaking = False
        self._voice_lock = threading.Lock()
        self._voice_id = voice_id
        self._voice_settings = dict(voice_settings or {})
        self._rvc_converter = None
        self._rvc_error_reported = False
        self._silero_model = None
        self._silero_load_error = None
        self._silero_error_reported = False

    def set_voice(self, voice_id, voice_settings=None):
        """Применяет голос и настройки API к следующей реплике без перезапуска потока."""
        with self._voice_lock:
            self._voice_id = voice_id
            if voice_settings is not None:
                self._voice_settings = dict(voice_settings)
            if voice_id == "silero":
                self._silero_load_error = None
                self._silero_error_reported = False

    def _current_voice_id(self):
        with self._voice_lock:
            return self._voice_id

    def _speak_with_cloud(self, text: str, provider_id: str) -> bool:
        settings = dict(self._voice_settings)
        keys = settings.get("voice_api_keys") or {}
        api_key = str(keys.get(provider_id) or "")
        audio_bytes, sample_rate = synthesize_audio(
            text=text,
            provider_id=provider_id,
            api_key=api_key,
            voice_id=str(settings.get("tts_voice_id") or ""),
            model=str(settings.get("tts_model") or ""),
        )
        if not audio_bytes:
            raise VoiceAPIError("Голосовой API вернул пустое аудио.")
        samples = np.frombuffer(audio_bytes, dtype="<i2")
        if samples.size == 0:
            raise VoiceAPIError("Не удалось декодировать PCM-аудио от голосового API.")
        sd.play(samples, samplerate=sample_rate, blocking=True)
        return True

    def _speak_with_silero(self, text: str) -> bool:
        if self._silero_model is None:
            if self._silero_load_error:
                raise RuntimeError(self._silero_load_error)
            try:
                from silero import silero_tts
                self._silero_model, _ = silero_tts(language="ru", speaker="v5_ru")
            except ImportError as exc:
                self._silero_load_error = (
                    "Для Silero TTS установите зависимости из requirements-voice-silero.txt"
                )
                raise RuntimeError(self._silero_load_error) from exc
            except Exception as exc:
                self._silero_load_error = str(exc)
                raise

        waveform = self._silero_model.apply_tts(text=text)
        if hasattr(waveform, "detach"):
            waveform = waveform.detach().cpu().numpy()
        audio = np.asarray(waveform, dtype=np.float32)
        if audio.size == 0:
            raise RuntimeError("Silero TTS вернул пустое аудио")
        sd.play(audio, samplerate=48000, blocking=True)
        return True

    def _speak_with_piper(self, text: str) -> bool:
        model_info = find_piper_model()
        executable = find_piper_executable()
        if model_info is None:
            raise RuntimeError("Не найдена модель Piper (.onnx) в assets/voices/piper")
        model_path, config_path, _model_dir = model_info

        if executable:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
                output_path = wav_file.name
            try:
                command = [executable, "--model", model_path, "--output_file", output_path]
                if config_path:
                    command.extend(["--config", config_path])
                completed = subprocess.run(
                    command,
                    input=text,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=60,
                    check=False,
                )
                if completed.returncode != 0:
                    detail = (completed.stderr or completed.stdout or "").strip()[:500]
                    raise RuntimeError(detail or f"Piper завершился с кодом {completed.returncode}")
                if not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
                    raise RuntimeError("Piper не создал аудиофайл")
                import soundfile as sf
                audio, sample_rate = sf.read(output_path, dtype="float32", always_2d=False)
                if audio.size == 0:
                    raise RuntimeError("Piper вернул пустое аудио")
                sd.play(audio, samplerate=int(sample_rate), blocking=True)
                return True
            finally:
                try:
                    os.remove(output_path)
                except OSError:
                    pass

        try:
            from piper.voice import PiperVoice
        except ImportError as exc:
            raise RuntimeError("Piper не установлен и исполняемый piper.exe не найден") from exc

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
            output_path = wav_file.name
        try:
            voice = PiperVoice.load(model_path, config_path=config_path)
            synthesize = getattr(voice, "synthesize", None)
            if callable(synthesize):
                try:
                    synthesize(text, wav_file=output_path)
                except TypeError:
                    synthesize(text)
            else:
                raise RuntimeError("Установленная версия Piper не поддерживает синтез в WAV")
            if not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
                raise RuntimeError("Piper не создал аудиофайл")
            import soundfile as sf
            audio, sample_rate = sf.read(output_path, dtype="float32", always_2d=False)
            if audio.size == 0:
                raise RuntimeError("Piper вернул пустое аудио")
            sd.play(audio, samplerate=int(sample_rate), blocking=True)
            return True
        finally:
            try:
                os.remove(output_path)
            except OSError:
                pass

    def _speak_with_ultron(self, engine, text: str) -> bool:
        """Синтезирует базовую речь и конвертирует её локальной RVC-моделью."""
        model_dir = os.path.join(BASE_DIR, "assets", "voices", "ultron")
        model_path = os.path.join(model_dir, "Ultron.pth")
        index_path = os.path.join(model_dir, "added_IVF301_Flat_nprobe_1_Ultron_v2.index")
        if not (os.path.isfile(model_path) and os.path.isfile(index_path)):
            raise FileNotFoundError("Файлы модели Ultron не найдены в assets/voices/ultron")
        if self._rvc_converter is None:
            from rvc_python.infer import RVCInference
            self._rvc_converter = RVCInference(device="cpu:0")
            self._rvc_converter.load_model(model_path, version="v2", index_path=index_path)
            if callable(getattr(self._rvc_converter, "set_params", None)):
                self._rvc_converter.set_params(f0up_key=0, index_rate=0.65, protect=0.33)

        try:
            import soundfile as sf
        except ImportError as exc:
            raise RuntimeError("Для воспроизведения результата установите пакет soundfile") from exc

        with tempfile.TemporaryDirectory(prefix="nexus_ultron_") as temp_dir:
            source_path = os.path.join(temp_dir, "source.wav")
            result_path = os.path.join(temp_dir, "ultron.wav")
            engine.save_to_file(text, source_path)
            engine.runAndWait()
            if not os.path.isfile(source_path) or os.path.getsize(source_path) == 0:
                raise RuntimeError("Системный синтезатор не создал исходное аудио")
            self._rvc_converter.infer_file(source_path, result_path)
            audio, sample_rate = sf.read(result_path, dtype="float32", always_2d=False)
            if audio.size == 0:
                raise RuntimeError("Модель не вернула аудио")
            sd.play(audio, samplerate=int(sample_rate), blocking=True)
        return True

    def run(self):
        try:
            engine = None
            voice_ids = set()
            selected_voice = self._current_voice_id()
            if pyttsx3 is not None:
                engine = pyttsx3.init()
                engine.setProperty("rate", 230)
                engine.setProperty("volume", 0.9)
                voices = engine.getProperty("voices") or []
                voice_ids = {voice.id for voice in voices}
                if selected_voice not in voice_ids:
                    legacy = str(selected_voice or "").lower()
                    selected_voice = next((
                        voice.id for voice in voices
                        if ("russian" in legacy or "рус" in legacy)
                        and any(tag in (voice.name or "").lower() for tag in ("russian", "ru", "рус", "irina", "alexander", "dmitry"))
                    ), None)
                if selected_voice not in voice_ids:
                    selected_voice = next((
                        voice.id for voice in voices
                        if "ru" in str(getattr(voice, "languages", "")).lower()
                        or "419" in str(getattr(voice, "languages", ""))
                        or "russian" in (voice.name or "").lower()
                    ), None)
                if selected_voice not in voice_ids and voices:
                    selected_voice = voices[0].id

            while self.is_running:
                text = self.queue.get()
                if text is None:
                    break
                text = normalize_tts_text(text)
                if text:
                    requested_voice = self._current_voice_id()
                    if requested_voice in ("off", "Без озвучки"):
                        self.queue.task_done()
                        continue
                    if engine is not None and requested_voice in voice_ids and requested_voice != selected_voice:
                        selected_voice = requested_voice
                    if engine is not None and selected_voice:
                        try:
                            engine.setProperty("voice", selected_voice)
                        except Exception as voice_error:
                            if DEBUG:
                                print(f"[TTS] Не удалось применить голос {selected_voice}: {voice_error}")
                    self._is_speaking = True
                    self.speaking_started.emit(text)
                    try:
                        cloud_provider = str(self._voice_settings.get("tts_provider") or "local")
                        if cloud_provider in ("elevenlabs", "fish_audio"):
                            try:
                                self._speak_with_cloud(text, cloud_provider)
                            except Exception as voice_error:
                                self.voice_error.emit(str(voice_error))
                                if engine is None:
                                    raise
                                engine.say(text)
                                engine.runAndWait()
                        elif requested_voice == "silero":
                            try:
                                self._speak_with_silero(text)
                                self._silero_error_reported = False
                            except Exception as voice_error:
                                if not self._silero_error_reported:
                                    self.voice_error.emit(str(voice_error))
                                    self._silero_error_reported = True
                                if engine is not None:
                                    engine.say(text)
                                    engine.runAndWait()
                        elif requested_voice == "piper":
                            try:
                                self._speak_with_piper(text)
                            except Exception as voice_error:
                                if not self._rvc_error_reported and DEBUG:
                                    print(f"[Piper недоступен, используется резервный голос]: {voice_error}")
                                if engine is None:
                                    raise RuntimeError("Piper и системный TTS недоступны")
                                engine.say(text)
                                engine.runAndWait()
                        elif requested_voice == "ultron":
                            try:
                                if engine is None:
                                    raise RuntimeError("pyttsx3 не установлен")
                                self._speak_with_ultron(engine, text)
                            except Exception as voice_error:
                                if not self._rvc_error_reported and DEBUG:
                                    print(f"[Голос Ultron недоступен, используется голос системы]: {voice_error}")
                                    self._rvc_error_reported = True
                                if engine is None:
                                    raise RuntimeError("Ultron и системный TTS недоступны")
                                engine.say(text)
                                engine.runAndWait()
                        else:
                            if engine is None:
                                raise RuntimeError("pyttsx3 не установлен для этой системы")
                            engine.say(text)
                            engine.runAndWait()
                    finally:
                        self._is_speaking = False
                        self.speaking_finished.emit()
                self.queue.task_done()
                if self.queue.empty():
                    time.sleep(0.12)
                    self.queue_idle.emit()
        except Exception as e:
            if DEBUG:
                print(f"[Ошибка TTS]: {e}")
            self._is_speaking = False
            self.speaking_finished.emit()
            self.queue_idle.emit()

    def say_sentence(self, text: str):
        normalized = normalize_tts_text(text)
        if normalized:
            self.queue.put(normalized)

    def is_speaking(self) -> bool:
        return self._is_speaking

    def stop_tts(self):
        self.is_running = False
        with self.queue.mutex:
            self.queue.queue.clear()
        self.queue.put(None)
        self.queue_idle.emit()


class ScreenWatchWorker(QThread):
    result_ready = Signal(str)
    error = Signal(str)

    def __init__(self, image_path, preferred_model=None, temperature=0.7):
        super().__init__()
        self.image_path = image_path
        self.preferred_model = preferred_model
        self.temperature = temperature

    def run(self):
        prompt = (
            "Осмотри этот снимок экрана как помощник во время встречи. "
            "Если на экране явно видна конференция и участнику задан вопрос, "
            "на который полезно ответить сейчас, верни строку WATCH_SUGGESTION: "
            "и затем короткий черновик ответа на русском. Опирайся только на "
            "видимый текст и факты; если данных недостаточно, предложи уточнить их. "
            "Ничего не отправляй, не произноси и не нажимай. "
            "Если вопроса или необходимости отвечать не видно, верни ровно WATCH_NO_ACTION."
        )
        try:
            answer = ask_online_ai(
                prompt,
                [],
                image_path=self.image_path,
                preferred_model=self.preferred_model,
                temperature=self.temperature,
            )
            self.result_ready.emit(str(answer or "").strip())
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            try:
                os.remove(self.image_path)
            except OSError:
                pass


def _recognize_speech(audio_bytes: bytes, sample_rate: int, recognizer, voice_settings=None) -> str:
    """Uses the configured STT provider, with local Vosk as the default."""
    voice_settings = voice_settings if isinstance(voice_settings, dict) else {}
    stt_provider = str(voice_settings.get("stt_provider") or "local")
    if stt_provider in ("openai", "groq"):
        keys = voice_settings.get("voice_api_keys") or {}
        return transcribe_audio(
            audio_bytes, sample_rate, stt_provider,
            str(keys.get(stt_provider) or ""),
            language=str(voice_settings.get("stt_language") or "ru"),
            model=str(voice_settings.get("stt_model") or "") or None,
        )
    if stt_provider == "google":
        audio_data = sr.AudioData(audio_bytes, sample_rate, 2)
        return recognizer.recognize_google(audio_data, language="ru-RU")
    if VOSK_AVAILABLE:
        try:
            vosk_recognizer = KaldiRecognizer(_get_vosk_model(), sample_rate)
            vosk_recognizer.SetWords(False)
            vosk_recognizer.AcceptWaveform(audio_bytes)
            text = json.loads(vosk_recognizer.FinalResult()).get("text", "").strip()
            if text:
                return text
        except Exception as exc:
            if DEBUG:
                print(f"[Speech] Vosk недоступен, пробую Google Speech: {exc}")

    audio_data = sr.AudioData(audio_bytes, sample_rate, 2)
    return recognizer.recognize_google(audio_data, language="ru-RU")


class SpeechWorker(QThread):
    text_recognized = Signal(str)
    volume_level = Signal(list)
    voice_error = Signal(str)

    def __init__(self, silence_timeout: float = 1.2, max_duration: float = 25.0, voice_settings=None):
        super().__init__()
        self.voice_settings = dict(voice_settings or {})
        self.is_recording = True
        self.silence_timeout = max(0.5, float(silence_timeout))
        self.max_duration = max(3.0, float(max_duration))

    def stop_recording(self):
        self.is_recording = False

    def run(self):
        r = sr.Recognizer()
        sample_rate = 16000

        with audio_queue.mutex:
            audio_queue.queue.clear()

        audio_bytes = b""
        block_size = 4000
        record_start_time = time.time()
        silence_start_time = time.time()
        has_speech = False

        def audio_callback(indata, frames, time_info, status):
            if self.is_recording:
                audio_queue.put(bytes(indata))

        try:
            with sd.RawInputStream(
                    samplerate=sample_rate,
                    blocksize=block_size,
                    dtype="int16",
                    channels=1,
                    callback=audio_callback,
            ):
                while self.is_recording:
                    if time.time() - record_start_time > self.max_duration:
                        break
                    try:
                        data = audio_queue.get(timeout=0.2)
                        audio_bytes += data

                        samples = array.array("h", data)
                        max_vol = max(abs(s) for s in samples) if samples else 0

                        base_h = min(max_vol / 300, 24)
                        levels = [
                            max(4, int(base_h * 0.6)),
                            max(6, int(base_h * 0.9)),
                            max(8, int(base_h)),
                            max(6, int(base_h * 0.8)),
                            max(4, int(base_h * 0.5))
                        ]
                        self.volume_level.emit(levels)

                        if max_vol > 500:
                            has_speech = True
                            silence_start_time = time.time()
                        else:
                            # Начинаем отсчёт тишины только после того, как речь уже была
                            if has_speech and (time.time() - silence_start_time > self.silence_timeout):
                                break
                    except queue.Empty:
                        # Если речи ещё не было — продолжаем ждать
                        if has_speech and (time.time() - silence_start_time > self.silence_timeout):
                            break

            if audio_bytes and has_speech:
                try:
                    text = _recognize_speech(audio_bytes, sample_rate, r, self.voice_settings)
                    self.text_recognized.emit(text)
                except Exception as exc:
                    if DEBUG:
                        print(f"[Speech] Ошибка распознавания: {exc}")
                    self.voice_error.emit(str(exc))
                    self.text_recognized.emit("")
            else:
                self.text_recognized.emit("")
        except Exception as exc:
            if DEBUG:
                print(f"[Speech] Ошибка записи с микрофона: {exc}")
            self.voice_error.emit(str(exc))
            self.text_recognized.emit("")


class ContinuousVoiceWorker(QThread):
    """Непрерывный голосовой режим: слушает, после короткой паузы отдаёт фразу (почти мгновенно)."""

    text_recognized = Signal(str)
    volume_level = Signal(list)
    listening_state = Signal(bool)
    voice_error = Signal(str)

    SILENCE_TIMEOUT = 0.65  # Очень короткая пауза — ответ почти мгновенный
    ENERGY_THRESHOLD = 400
    SAMPLE_RATE = 16000
    BLOCK_SIZE = 1600  # Ещё меньшие блоки → ниже задержка

    def __init__(self, voice_settings=None):
        super().__init__()
        self.voice_settings = dict(voice_settings or {})
        self.active = True
        self._paused = False
        self._pause_lock = threading.Lock()

    def set_voice_settings(self, voice_settings):
        """Update cloud STT credentials/settings while continuous mode is active."""
        self.voice_settings = dict(voice_settings or {})

    def pause(self):
        with self._pause_lock:
            self._paused = True

    def resume(self):
        with self._pause_lock:
            self._paused = False

    def stop(self):
        self.active = False

    def run(self):
        r = sr.Recognizer()
        sample_rate = self.SAMPLE_RATE

        def is_paused():
            with self._pause_lock:
                return self._paused

        try:
            with sd.RawInputStream(
                    samplerate=sample_rate,
                    blocksize=self.BLOCK_SIZE,
                    dtype="int16",
                    channels=1,
            ) as stream:
                while self.active:
                    if is_paused():
                        time.sleep(0.15)
                        continue

                    self.listening_state.emit(True)
                    audio_bytes = b""
                    silence_start = None
                    speech_detected = False
                    phrase_start = time.time()

                    while self.active and not is_paused():
                        try:
                            data, _ = stream.read(self.BLOCK_SIZE)
                            raw = bytes(data)
                        except Exception:
                            time.sleep(0.05)
                            continue

                        samples = array.array("h", raw)
                        max_vol = max(abs(s) for s in samples) if samples else 0

                        base_h = min(max_vol / 300, 24)
                        levels = [
                            max(4, int(base_h * 0.6)),
                            max(6, int(base_h * 0.9)),
                            max(8, int(base_h)),
                            max(6, int(base_h * 0.8)),
                            max(4, int(base_h * 0.5)),
                        ]
                        self.volume_level.emit(levels)

                        if max_vol > self.ENERGY_THRESHOLD:
                            speech_detected = True
                            silence_start = None
                            audio_bytes += raw
                        else:
                            if speech_detected:
                                if silence_start is None:
                                    silence_start = time.time()
                                audio_bytes += raw
                                if time.time() - silence_start >= self.SILENCE_TIMEOUT:
                                    break
                            if not speech_detected and time.time() - phrase_start > 25:
                                phrase_start = time.time()

                    self.listening_state.emit(False)

                    if not self.active or is_paused():
                        continue

                    if speech_detected and len(audio_bytes) > sample_rate:
                        try:
                            text = _recognize_speech(audio_bytes, sample_rate, r, self.voice_settings)
                            if text and text.strip():
                                self.text_recognized.emit(text.strip())
                                while self.active and is_paused():
                                    time.sleep(0.2)
                        except sr.UnknownValueError:
                            pass
                        except Exception as e:
                            if DEBUG:
                                print(f"[ContinuousVoice] STT error: {e}")
                            self.voice_error.emit(str(e))
                    time.sleep(0.08)  # Минимальная пауза перед следующим прослушиванием

        except Exception as e:
            if DEBUG:
                print(f"[ContinuousVoice] Mic error: {e}")
            self.voice_error.emit(str(e))



# Explicit module dependencies for static analysis and direct imports.
from .ai import (
    ask_online_ai,
)
