"""Nexus application module."""
from __future__ import annotations
from .config import *

_SENSITIVE_SETTING_KEYS = ("api_keys", "groq_api_key")
_SENSITIVE_PLUGIN_FIELDS = {
    "github": ("token",),
    "telegram": ("bot_token",),
    "email": ("password", "username"),
}
_PLUGIN_AUTH_FAIL_CACHE: dict = {}
_PLUGIN_AUTH_FAIL_TTL = 600.0  # 10 минут


class ChatDataEncryptionError(RuntimeError):
    pass


def _machine_secret_seed() -> bytes:
    """Детерминированный seed для локального шифрования (без отдельного пароля)."""
    parts = [
        str(BASE_DIR),
        platform.node() if hasattr(platform, "node") else "nexus",
        platform.system(),
        os.environ.get("USERNAME") or os.environ.get("USER") or "user",
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).digest()


def _dpapi_protect(raw: bytes) -> bytes | None:
    if platform.system() != "Windows":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        blob_in = DATA_BLOB(len(raw), ctypes.create_string_buffer(raw, len(raw)))
        blob_out = DATA_BLOB()
        if not crypt32.CryptProtectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
            return None
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            kernel32.LocalFree(blob_out.pbData)
    except Exception:
        return None


def _dpapi_unprotect(raw: bytes) -> bytes | None:
    if platform.system() != "Windows":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        blob_in = DATA_BLOB(len(raw), ctypes.create_string_buffer(raw, len(raw)))
        blob_out = DATA_BLOB()
        if not crypt32.CryptUnprotectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
            return None
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            kernel32.LocalFree(blob_out.pbData)
    except Exception:
        return None


def _encrypt_local_json(value, label: str) -> str:
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    protected = _dpapi_protect(raw)
    if protected is None:
        raise ChatDataEncryptionError(
            f"Windows DPAPI не смог зашифровать {label}; открытые данные не сохранены."
        )
    return "dpapi:" + base64.b64encode(protected).decode("ascii")


def _decrypt_local_json(value: str, label: str):
    if not isinstance(value, str) or not value.startswith("dpapi:"):
        raise ChatDataEncryptionError(f"Формат зашифрованных данных ({label}) не распознан.")
    try:
        protected = base64.b64decode(value.partition(":")[2].encode("ascii"), validate=True)
        raw = _dpapi_unprotect(protected)
        if raw is None:
            raise ChatDataEncryptionError(
                f"Не удалось расшифровать {label} средствами Windows DPAPI."
            )
        return json.loads(raw.decode("utf-8"))
    except ChatDataEncryptionError:
        raise
    except Exception as error:
        raise ChatDataEncryptionError(
            f"Зашифрованные данные ({label}) повреждены или недоступны: {error}"
        ) from error


def _encrypt_chat_data_inplace(data: dict) -> dict:
    if platform.system() != "Windows":
        return data
    protected_fields = ("chats_history", "chats_display_text", "user_memory", "chat_memory")
    chat_data = {key: data.get(key, {}) for key in protected_fields}
    data["encrypted_chat_data"] = _encrypt_local_json(chat_data, "историю чатов")
    for key in protected_fields:
        data.pop(key, None)
    return data


def _decrypt_chat_data_inplace(data: dict) -> dict:
    encrypted = data.pop("encrypted_chat_data", None)
    if encrypted is None:
        return data
    chat_data = _decrypt_local_json(encrypted, "историю чатов")
    if not isinstance(chat_data, dict):
        raise ChatDataEncryptionError("Содержимое зашифрованной истории чатов имеет неверный формат.")
    for key in ("chats_history", "chats_display_text", "user_memory", "chat_memory"):
        if key in chat_data:
            data[key] = chat_data[key]
    return data


def _xor_cipher(data: bytes, key: bytes) -> bytes:
    """Legacy decoder only. New secrets are always encrypted with AES-GCM."""
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))


_SECRET_KEYRING_SERVICE = "Nexus"
_SECRET_KEYRING_USERNAME = "api-secrets-aesgcm-v2"
_SECRET_AAD = b"Nexus API secrets v2"
_SECRET_PREFIX = "enc:aesgcm:v2:"


def _get_secret_master_key() -> bytes:
    """Get a per-user 256-bit key protected by Windows DPAPI or the OS keyring."""
    if platform.system() == "Windows":
        key_path = os.path.join(BASE_DIR, "nexus_api_secret_key.dpapi")
        if os.path.isfile(key_path):
            try:
                wrapped = open(key_path, "rb").read()
                key = _dpapi_unprotect(wrapped)
                if key is None or len(key) != 32:
                    raise ChatDataEncryptionError("Не удалось открыть ключ шифрования Nexus через Windows DPAPI.")
                return key
            except ChatDataEncryptionError:
                raise
            except Exception as error:
                raise ChatDataEncryptionError(f"Не удалось прочитать защищённый ключ Nexus: {error}") from error
        key = os.urandom(32)
        wrapped = _dpapi_protect(key)
        if wrapped is None:
            raise ChatDataEncryptionError("Windows DPAPI не смог защитить ключ шифрования Nexus.")
        os.makedirs(BASE_DIR, exist_ok=True)
        temporary_path = key_path + ".tmp"
        with open(temporary_path, "wb") as stream:
            stream.write(wrapped)
        os.replace(temporary_path, key_path)
        return key

    try:
        import keyring
        encoded = keyring.get_password(_SECRET_KEYRING_SERVICE, _SECRET_KEYRING_USERNAME)
        if encoded:
            key = base64.urlsafe_b64decode(encoded.encode("ascii"))
            if len(key) != 32:
                raise ChatDataEncryptionError("В системном хранилище найден повреждённый ключ Nexus.")
            return key
        key = os.urandom(32)
        keyring.set_password(
            _SECRET_KEYRING_SERVICE,
            _SECRET_KEYRING_USERNAME,
            base64.urlsafe_b64encode(key).decode("ascii"),
        )
        return key
    except ChatDataEncryptionError:
        raise
    except Exception as error:
        raise ChatDataEncryptionError(
            "Не удалось получить системное хранилище ключей. Установите keyring и настройте "
            "Windows DPAPI / macOS Keychain / Secret Service (Linux). Ключи не сохранены."
        ) from error


def encrypt_secret(plain: str) -> str:
    """Encrypt a secret with AES-256-GCM and an OS-protected master key."""
    if plain is None or str(plain) == "":
        return ""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as error:
        raise ChatDataEncryptionError(
            "Для шифрования API-ключей установите зависимости: pip install cryptography keyring."
        ) from error
    key = _get_secret_master_key()
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, str(plain).encode("utf-8"), _SECRET_AAD)
    return _SECRET_PREFIX + base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_secret(value: str) -> str:
    """Decrypt current AES-GCM values and read legacy DPAPI/XOR values for migration."""
    if not value or not isinstance(value, str):
        return value or ""
    if not value.startswith("enc:"):
        return value
    try:
        if value.startswith(_SECRET_PREFIX):
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            encrypted = base64.b64decode(value[len(_SECRET_PREFIX):].encode("ascii"), validate=True)
            if len(encrypted) < 12 + 16:
                raise ChatDataEncryptionError("Зашифрованный API-ключ повреждён.")
            key = _get_secret_master_key()
            return AESGCM(key).decrypt(encrypted[:12], encrypted[12:], _SECRET_AAD).decode("utf-8")

        legacy_kind, _, payload = value[len("enc:"):].partition(":")
        raw = base64.b64decode(payload.encode("ascii"), validate=True)
        if legacy_kind == "dpapi":
            plain = _dpapi_unprotect(raw)
            if plain is None:
                raise ChatDataEncryptionError("Windows DPAPI не смог расшифровать старый API-ключ.")
            return plain.decode("utf-8")
        if legacy_kind == "v1":
            return _xor_cipher(raw, _machine_secret_seed()).decode("utf-8")
        raise ChatDataEncryptionError("Формат сохранённого API-ключа не поддерживается.")
    except ChatDataEncryptionError:
        raise
    except Exception as error:
        raise ChatDataEncryptionError(
            "Не удалось расшифровать API-ключ. Старый ключ не был заменён пустым значением; "
            "проверьте доступ к системному хранилищу."
        ) from error


def _encrypt_secret_for_storage(value: str) -> str:
    if not isinstance(value, str) or not value:
        return value or ""
    if value.startswith(_SECRET_PREFIX):
        return value
    plaintext = decrypt_secret(value) if value.startswith("enc:") else value
    return encrypt_secret(plaintext)


def _encrypt_settings_inplace(settings: dict) -> dict:
    if not isinstance(settings, dict):
        return settings
    api_keys = settings.get("api_keys")
    if isinstance(api_keys, dict):
        settings["api_keys"] = {
            k: _encrypt_secret_for_storage(v) if isinstance(v, str) and v else v
            for k, v in api_keys.items()
        }
    voice_api_keys = settings.get("voice_api_keys")
    if isinstance(voice_api_keys, dict):
        settings["voice_api_keys"] = {
            k: _encrypt_secret_for_storage(v) if isinstance(v, str) and v else v
            for k, v in voice_api_keys.items()
        }
    legacy_groq_key = settings.get("groq_api_key")
    if isinstance(legacy_groq_key, str) and legacy_groq_key:
        settings["groq_api_key"] = _encrypt_secret_for_storage(legacy_groq_key)
    plugins = settings.get("plugins")
    if isinstance(plugins, dict):
        for plug, fields in _SENSITIVE_PLUGIN_FIELDS.items():
            cfg = plugins.get(plug)
            if not isinstance(cfg, dict):
                continue
            for field in fields:
                val = cfg.get(field)
                if isinstance(val, str) and val:
                    cfg[field] = _encrypt_secret_for_storage(val)
    return settings


def _decrypt_settings_inplace(settings: dict) -> dict:
    if not isinstance(settings, dict):
        return settings
    api_keys = settings.get("api_keys")
    if isinstance(api_keys, dict):
        settings["api_keys"] = {
            k: (decrypt_secret(v) if isinstance(v, str) and str(v).startswith("enc:") else v)
            for k, v in api_keys.items()
        }
    voice_api_keys = settings.get("voice_api_keys")
    if isinstance(voice_api_keys, dict):
        settings["voice_api_keys"] = {
            k: (decrypt_secret(v) if isinstance(v, str) and str(v).startswith("enc:") else v)
            for k, v in voice_api_keys.items()
        }
    legacy_groq_key = settings.get("groq_api_key")
    if isinstance(legacy_groq_key, str) and legacy_groq_key.startswith("enc:"):
        settings["groq_api_key"] = decrypt_secret(legacy_groq_key)
    plugins = settings.get("plugins")
    if isinstance(plugins, dict):
        for plug, fields in _SENSITIVE_PLUGIN_FIELDS.items():
            cfg = plugins.get(plug)
            if not isinstance(cfg, dict):
                continue
            for field in fields:
                val = cfg.get(field)
                if isinstance(val, str) and val.startswith("enc:"):
                    cfg[field] = decrypt_secret(val)
    return settings


def plugin_auth_failed(plugin_id: str, reason: str = "auth"):
    """Кеширует ошибку авторизации, чтобы не долбить API при каждом шаге."""
    _PLUGIN_AUTH_FAIL_CACHE[plugin_id] = (time.monotonic(), str(reason or "auth"))


def plugin_auth_ok(plugin_id: str):
    _PLUGIN_AUTH_FAIL_CACHE.pop(plugin_id, None)


def plugin_auth_blocked(plugin_id: str) -> str | None:
    entry = _PLUGIN_AUTH_FAIL_CACHE.get(plugin_id)
    if not entry:
        return None
    ts, reason = entry
    if time.monotonic() - ts > _PLUGIN_AUTH_FAIL_TTL:
        _PLUGIN_AUTH_FAIL_CACHE.pop(plugin_id, None)
        return None
    return reason


# ====================== СТРУКТУРИРОВАННАЯ ПАМЯТЬ ======================

PLUGIN_VERSIONS = {
    "github": "1.1.0",
    "email": "1.1.0",
    "telegram": "1.1.0",
    "calculator": "1.1.0",
    "clipboard": "1.0.0",
    "files": "1.0.0",
    "browser": "1.0.0",
    "word": "1.0.0",
    "excel": "1.0.0",
    "powerpoint": "1.0.0",
    "pdf": "1.0.0",
    "git": "1.0.0",
    "sqlite": "1.0.0",
    "markdown": "1.0.0",
    "json_tools": "1.0.0",
    "http": "1.0.0",
    "archives": "1.0.0",
    "code": "1.0.0",
    "projects": "1.0.0",
    "vscode": "1.0.0",
}
EXTERNAL_PLUGINS_DIR = os.path.join(BASE_DIR, "nexus_plugins")
_EXTERNAL_PLUGIN_HANDLERS = {}


def list_plugin_catalog(settings=None) -> list:
    catalog = []
    for name, ver in PLUGIN_VERSIONS.items():
        enabled = False
        try:
            enabled = bool(get_plugin_settings(settings or {}).get(name, {}).get("enabled"))
        except Exception:
            pass
        catalog.append({"id": name, "version": ver, "enabled": enabled, "source": "builtin"})
    for name, meta in _EXTERNAL_PLUGIN_HANDLERS.items():
        catalog.append({
            "id": name,
            "version": meta.get("version", "0.0.0"),
            "enabled": True,
            "source": "external",
            "path": meta.get("path"),
        })
    return catalog


def load_external_plugins():
    """Загружает сторонние плагины из nexus_plugins/*.py (декларативный API-файл)."""
    global _EXTERNAL_PLUGIN_HANDLERS
    _EXTERNAL_PLUGIN_HANDLERS = {}
    try:
        os.makedirs(EXTERNAL_PLUGINS_DIR, exist_ok=True)
    except Exception:
        return
    for path in sorted(Path(EXTERNAL_PLUGINS_DIR).glob("*.py")):
        try:
            ns = {"PLUGIN": None}
            code = path.read_text(encoding="utf-8")
            # Безопасный минимум: исполняем только если есть PLUGIN = {...}
            if "PLUGIN" not in code:
                continue
            exec(compile(code, str(path), "exec"), {"__builtins__": {
                "str": str, "int": int, "float": float, "dict": dict, "list": list,
                "len": len, "range": range, "print": print, "True": True, "False": False,
                "None": None,
            }}, ns)
            meta = ns.get("PLUGIN")
            if not isinstance(meta, dict) or not meta.get("id"):
                continue
            pid = str(meta["id"])
            _EXTERNAL_PLUGIN_HANDLERS[pid] = {
                "version": str(meta.get("version", "0.1.0")),
                "path": str(path),
                "description": str(meta.get("description", "")),
                "operations": meta.get("operations") or {},
            }
        except Exception as e:
            if DEBUG:
                print(f"[external plugin {path.name}]: {e}")


def run_external_plugin(plugin_id: str, operation: str, payload, settings):
    meta = _EXTERNAL_PLUGIN_HANDLERS.get(plugin_id)
    if not meta:
        return False, f"Плагин {plugin_id} не найден"
    ops = meta.get("operations") or {}
    # operations в API-файле — только декларативные шаблоны/описания; исполнение
    # ограничено возвратом описания, без произвольного кода runtime.
    if operation not in ops:
        return False, f"Операция {operation} не объявлена в плагине {plugin_id}"
    return True, f"[external:{plugin_id} v{meta.get('version')}] {ops.get(operation)}"



def load_app_data():
    data = None
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = None
    migrate_plaintext_chat_data = (
        platform.system() == "Windows"
        and isinstance(data, dict)
        and "encrypted_chat_data" not in data
        and any(data.get(key) for key in (
            "chats_history", "chats_display_text", "user_memory", "chat_memory"
        ))
    )
    if not isinstance(data, dict):
        data = {
            "user_memory": {
                "Имя": {"value": "Адиль", "category": "fact", "created": datetime.datetime.now().isoformat(timespec="seconds"), "ttl_days": None, "priority": 2},
            },
            "chat_memory": {},
            "chats_history": {},
            "chats_display_text": {},
            "pinned_chats": [],
            "archived_chats": [],
            "reminders": [],
            "settings": {
                "theme": "Тёмная",
                "voice": "silero",
                "model": "openai/gpt-oss-20b",
                "temperature": 80,
                "provider": "auto",
                "api_keys": {},
                "plugins": default_plugin_settings(),
                "permission_mode": "safe",
            },
            "debugger_history": {},
        }
    _decrypt_chat_data_inplace(data)
    # decrypt secrets for runtime use
    if isinstance(data.get("settings"), dict):
        data["settings"] = _decrypt_settings_inplace(data["settings"])
    data["user_memory"] = normalize_memory_store(data.get("user_memory") or {})
    chat_mem = data.get("chat_memory") or {}
    if isinstance(chat_mem, dict):
        data["chat_memory"] = {k: normalize_memory_store(v) for k, v in chat_mem.items()}
    data.setdefault("debugger_history", {})
    if migrate_plaintext_chat_data:
        save_app_data(data)
    return data


def save_app_data(data):
    try:
        if isinstance(data, dict) and "custom_skills" not in data:
            previous = None
            try:
                if os.path.exists(DATA_FILE):
                    with open(DATA_FILE, "r", encoding="utf-8") as f:
                        previous = json.load(f)
            except Exception:
                previous = None
            if isinstance(previous, dict) and previous.get("custom_skills"):
                data["custom_skills"] = previous["custom_skills"]
        to_store = copy.deepcopy(data) if isinstance(data, dict) else data
        if isinstance(to_store, dict):
            # normalize memory before write
            to_store["user_memory"] = normalize_memory_store(to_store.get("user_memory") or {})
            cm = to_store.get("chat_memory") or {}
            if isinstance(cm, dict):
                to_store["chat_memory"] = {k: normalize_memory_store(v) for k, v in cm.items()}
            if isinstance(to_store.get("settings"), dict):
                to_store["settings"] = _encrypt_settings_inplace(copy.deepcopy(to_store["settings"]))
            _encrypt_chat_data_inplace(to_store)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(to_store, f, ensure_ascii=False, indent=4)
    except ChatDataEncryptionError:
        raise
    except Exception as e:
        if DEBUG:
            print(f"[Ошибка сохранения данных]: {e}")


def persist_custom_skill_registry(registry):
    """Сохраняет только декларативные custom-skill данные в app-data Nexus."""
    try:
        data = load_app_data()
        data["custom_skills"] = registry.custom_specs()
        save_app_data(data)
        return True
    except Exception as e:
        if DEBUG:
            print(f"[SkillRegistry] Не удалось сохранить пользовательские скиллы: {e}")
        return False


# ====================== ВЕБ-ПОИСК И ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ======================



# Explicit module dependencies for static analysis and direct imports.
from .memory import (
    normalize_memory_store,
)
from .skills import (
    default_plugin_settings,
    get_plugin_settings,
)
