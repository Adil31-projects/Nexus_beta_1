"""Cloud voice providers for Nexus (STT and TTS).

API credentials are supplied by the caller from the encrypted settings vault.
This module never persists or logs credentials.
"""
from __future__ import annotations

import io
import wave
from typing import Dict, Optional, Tuple

import httpx
import numpy as np


STT_PROVIDERS = {
    "local": {"label": "Локально (Vosk)", "key_name": None},
    "google": {"label": "Google Speech (без ключа)", "key_name": None},
    "openai": {"label": "OpenAI Whisper", "key_name": "openai"},
    "groq": {"label": "Groq Whisper", "key_name": "groq"},
}

TTS_PROVIDERS = {
    "local": {"label": "Локальные голоса", "key_name": None},
    "elevenlabs": {"label": "ElevenLabs", "key_name": "elevenlabs"},
    "fish_audio": {"label": "Fish Audio", "key_name": "fish_audio"},
}


class VoiceAPIError(RuntimeError):
    """Sanitized voice-provider API error."""


def _raise_response_error(response: httpx.Response, api_key: str = "") -> None:
    if response.is_success:
        return
    detail = response.text or "Пустой ответ сервера"
    if api_key:
        detail = detail.replace(api_key, "***")
    detail = detail[:500]
    status = response.status_code
    hints = {
        401: "Провайдер отклонил API-ключ (401). Проверьте ключ.",
        402: "Недостаточно средств или исчерпан баланс API (402).",
        403: "Доступ запрещён (403). Проверьте права API-ключа.",
        404: "Ресурс или голос не найден (404). Проверьте ID голоса и модель.",
        429: "Достигнут лимит запросов (429). Попробуйте позже.",
    }
    message = hints.get(status, f"Ошибка голосового API HTTP {status}.")
    raise VoiceAPIError(f"{message}\n{detail}")


def _wav_bytes(pcm: bytes, sample_rate: int) -> bytes:
    stream = io.BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)
    return stream.getvalue()


def transcribe_audio(
    audio_bytes: bytes,
    sample_rate: int,
    provider_id: str,
    api_key: str,
    language: str = "ru",
    model: Optional[str] = None,
) -> str:
    """Transcribe 16-bit mono PCM audio with OpenAI or Groq Whisper."""
    if provider_id not in ("openai", "groq"):
        raise VoiceAPIError(f"Неизвестный STT-провайдер: {provider_id}")
    if not api_key:
        raise VoiceAPIError(f"Для {provider_id} не задан API-ключ.")
    endpoint = (
        "https://api.openai.com/v1/audio/transcriptions"
        if provider_id == "openai"
        else "https://api.groq.com/openai/v1/audio/transcriptions"
    )
    model_id = model or ("whisper-1" if provider_id == "openai" else "whisper-large-v3-turbo")
    wav_data = _wav_bytes(audio_bytes, int(sample_rate))
    try:
        with httpx.Client(timeout=httpx.Timeout(90.0, connect=15.0), follow_redirects=False) as client:
            response = client.post(
                endpoint,
                headers={"Authorization": f"Bearer {api_key}"},
                data={"model": model_id, "language": language, "response_format": "json"},
                files={"file": ("nexus_voice.wav", wav_data, "audio/wav")},
            )
        _raise_response_error(response, api_key)
        result = response.json()
        text = str(result.get("text") or "").strip()
        if not text:
            raise VoiceAPIError("Сервис распознавания вернул пустой текст.")
        return text
    except httpx.HTTPError as error:
        raise VoiceAPIError(f"Не удалось подключиться к {provider_id}: {type(error).__name__}") from None


def fetch_tts_voices(provider_id: str, api_key: str) -> list[dict]:
    """Fetch available voices for the selected cloud TTS provider."""
    if not api_key:
        raise VoiceAPIError("Сначала вставьте API-ключ TTS.")
    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=12.0), follow_redirects=False) as client:
            if provider_id == "elevenlabs":
                response = client.get(
                    "https://api.elevenlabs.io/v1/voices",
                    headers={"xi-api-key": api_key},
                )
                _raise_response_error(response, api_key)
                payload = response.json()
                voices = payload.get("voices", []) if isinstance(payload, dict) else []
                return [
                    {"id": str(item.get("voice_id")), "name": str(item.get("name") or item.get("voice_id"))}
                    for item in voices if isinstance(item, dict) and item.get("voice_id")
                ]
            if provider_id == "fish_audio":
                response = client.get(
                    "https://api.fish.audio/model",
                    params={"self": "true", "page_size": 100},
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                _raise_response_error(response, api_key)
                payload = response.json()
                if isinstance(payload, dict):
                    voices = payload.get("items") or payload.get("data") or payload.get("models") or []
                else:
                    voices = payload if isinstance(payload, list) else []
                return [
                    {"id": str(item.get("_id") or item.get("id") or item.get("reference_id")),
                     "name": str(item.get("title") or item.get("name") or item.get("_id") or item.get("id"))}
                    for item in voices
                    if isinstance(item, dict) and (item.get("_id") or item.get("id") or item.get("reference_id"))
                ]
            raise VoiceAPIError("Список голосов доступен только для ElevenLabs и Fish Audio.")
    except VoiceAPIError:
        raise
    except httpx.HTTPError as error:
        raise VoiceAPIError(f"Не удалось загрузить голоса: {type(error).__name__}") from None


def synthesize_audio(
    text: str,
    provider_id: str,
    api_key: str,
    voice_id: str = "",
    model: str = "",
) -> Tuple[bytes, int]:
    """Return mono 16-bit PCM and its sample rate for sounddevice playback."""
    if not api_key:
        raise VoiceAPIError(f"Для {provider_id} не задан API-ключ.")
    try:
        with httpx.Client(timeout=httpx.Timeout(120.0, connect=15.0), follow_redirects=False) as client:
            if provider_id == "elevenlabs":
                if not voice_id:
                    raise VoiceAPIError("Укажите Voice ID из ElevenLabs.")
                model_id = model or "eleven_multilingual_v2"
                response = client.post(
                    f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                    params={"output_format": "pcm_24000"},
                    headers={"xi-api-key": api_key, "Content-Type": "application/json"},
                    json={"text": text, "model_id": model_id},
                )
                _raise_response_error(response, api_key)
                return response.content, 24000

            if provider_id == "fish_audio":
                payload = {"text": text, "format": "wav", "sample_rate": 24000, "latency": "balanced"}
                if voice_id:
                    payload["reference_id"] = voice_id
                response = client.post(
                    "https://api.fish.audio/v1/tts",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                        "model": model or "s3-pro",
                    },
                    json=payload,
                )
                _raise_response_error(response, api_key)
                try:
                    with wave.open(io.BytesIO(response.content), "rb") as wav:
                        channels = wav.getnchannels()
                        sample_width = wav.getsampwidth()
                        sample_rate = wav.getframerate()
                        frames = wav.readframes(wav.getnframes())
                    if sample_width != 2:
                        raise VoiceAPIError("Fish Audio вернул WAV не в формате 16-bit PCM.")
                    samples = np.frombuffer(frames, dtype="<i2")
                    if channels > 1:
                        samples = samples.reshape(-1, channels).mean(axis=1).astype("<i2")
                    return samples.tobytes(), sample_rate
                except (wave.Error, ValueError) as error:
                    raise VoiceAPIError(f"Не удалось прочитать WAV от Fish Audio: {error}") from None

            raise VoiceAPIError(f"Неизвестный TTS-провайдер: {provider_id}")
    except VoiceAPIError:
        raise
    except httpx.HTTPError as error:
        raise VoiceAPIError(f"Не удалось подключиться к {provider_id}: {type(error).__name__}") from None
