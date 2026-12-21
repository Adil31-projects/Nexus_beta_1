"""Authenticated local encryption for Nexus secrets (AES-256-GCM).

Windows: the random data-encryption key is wrapped with DPAPI.
Other platforms: the key is stored in the OS keyring. No insecure fallback.
"""
from __future__ import annotations

import base64
import json
import os
import platform
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_PREFIX = "enc:aesgcm:v2:"
_SERVICE = "Nexus.Desktop"
_ACCOUNT = "local-data-key"


class CryptoError(RuntimeError):
    pass


def _dpapi(data: bytes, decrypt: bool = False) -> bytes:
    if platform.system() != "Windows":
        raise CryptoError("DPAPI доступен только в Windows.")
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

    source = ctypes.create_string_buffer(data)
    blob_in = DATA_BLOB(len(data), ctypes.cast(source, ctypes.POINTER(ctypes.c_ubyte)))
    blob_out = DATA_BLOB()
    crypt = ctypes.windll.crypt32
    kernel = ctypes.windll.kernel32
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not fn(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
        raise CryptoError("Windows DPAPI не смог обработать ключ шифрования.")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel.LocalFree(blob_out.pbData)


def _key_path() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Nexus"
    root.mkdir(parents=True, exist_ok=True)
    return root / "secret.key.dpapi"


def _get_key() -> bytes:
    if platform.system() == "Windows":
        path = _key_path()
        if path.exists():
            try:
                key = _dpapi(path.read_bytes(), decrypt=True)
            except Exception as exc:
                raise CryptoError("Не удалось открыть локальный ключ Nexus; данные не перезаписаны.") from exc
            if len(key) != 32:
                raise CryptoError("Локальный ключ Nexus повреждён.")
            return key
        key = AESGCM.generate_key(bit_length=256)
        protected = _dpapi(key)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(protected)
        os.replace(tmp, path)
        return key

    try:
        import keyring
        encoded = keyring.get_password(_SERVICE, _ACCOUNT)
        if encoded:
            key = base64.b64decode(encoded, validate=True)
            if len(key) != 32:
                raise CryptoError("Ключ в системном хранилище имеет неверный размер.")
            return key
        key = AESGCM.generate_key(bit_length=256)
        keyring.set_password(_SERVICE, _ACCOUNT, base64.b64encode(key).decode("ascii"))
        return key
    except CryptoError:
        raise
    except Exception as exc:
        raise CryptoError("Для безопасного хранения ключа установите и настройте пакет keyring.") from exc


def encrypt_text(value: str) -> str:
    if value is None or value == "":
        return ""
    nonce = os.urandom(12)
    ciphertext = AESGCM(_get_key()).encrypt(nonce, str(value).encode("utf-8"), b"Nexus/secrets/v2")
    return _PREFIX + base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_text(value: str) -> str:
    if not value or not value.startswith(_PREFIX):
        raise CryptoError("Неверная версия зашифрованного секрета.")
    try:
        raw = base64.b64decode(value[len(_PREFIX):], validate=True)
        if len(raw) < 29:
            raise ValueError("short ciphertext")
        return AESGCM(_get_key()).decrypt(raw[:12], raw[12:], b"Nexus/secrets/v2").decode("utf-8")
    except Exception as exc:
        raise CryptoError("Секрет повреждён или ключ недоступен; исходные данные сохранены.") from exc
