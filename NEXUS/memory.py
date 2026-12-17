"""Nexus application module."""
from __future__ import annotations
from .config import *

MEMORY_CATEGORIES = ("fact", "preference", "project", "other")


def normalize_memory_store(raw) -> dict:
    """Приводит legacy {key: value} и новый формат к единому виду.
    Новый формат: {key: {value, category, created, ttl_days, priority}}
    """
    store = {}
    if not isinstance(raw, dict):
        return store
    now_iso = datetime.datetime.now().isoformat(timespec="seconds")
    for key, val in raw.items():
        if isinstance(val, dict) and "value" in val:
            entry = {
                "value": str(val.get("value", "")),
                "category": val.get("category") if val.get("category") in MEMORY_CATEGORIES else "fact",
                "created": val.get("created") or now_iso,
                "ttl_days": val.get("ttl_days"),
                "priority": int(val.get("priority") or 1),
            }
        else:
            entry = {
                "value": str(val),
                "category": "fact",
                "created": now_iso,
                "ttl_days": None,
                "priority": 1,
            }
        store[str(key)] = entry
    return purge_expired_memory(store)


def purge_expired_memory(store: dict) -> dict:
    if not isinstance(store, dict):
        return {}
    now = datetime.datetime.now()
    kept = {}
    for key, entry in store.items():
        if not isinstance(entry, dict):
            continue
        ttl = entry.get("ttl_days")
        if ttl is None:
            kept[key] = entry
            continue
        try:
            created = datetime.datetime.fromisoformat(str(entry.get("created")))
            if (now - created).days <= int(ttl):
                kept[key] = entry
        except Exception:
            kept[key] = entry
    return kept


def memory_set(store: dict, key: str, value: str, category: str = "fact",
               ttl_days=None, priority: int = 1) -> dict:
    store = normalize_memory_store(store)
    store[str(key)] = {
        "value": str(value),
        "category": category if category in MEMORY_CATEGORIES else "fact",
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "ttl_days": ttl_days,
        "priority": int(priority or 1),
    }
    return store


def memory_forget(store: dict, key: str) -> tuple:
    store = normalize_memory_store(store)
    match = key if key in store else next((k for k in store if k.lower() == key.lower()), None)
    if match:
        store.pop(match, None)
        return store, match
    return store, None


def memory_as_prompt_lines(store: dict, limit: int = 40) -> list:
    store = purge_expired_memory(normalize_memory_store(store))
    items = sorted(
        store.items(),
        key=lambda kv: (-int(kv[1].get("priority") or 1), str(kv[1].get("category") or "z"), kv[0]),
    )
    lines = []
    for key, entry in items[:limit]:
        cat = entry.get("category") or "fact"
        lines.append(f"• [{cat}] {key}: {entry.get('value')}")
    return lines


def memory_flat_view(store: dict) -> dict:
    """Плоский вид для совместимости UI."""
    return {k: v.get("value", "") for k, v in normalize_memory_store(store).items()}


# ====================== АГЕНТ: АДАПТИВНЫЕ ШАГИ И СЕССИИ ======================

CHAT_EMBED_FILE = os.path.join(BASE_DIR, "nexus_chat_embeddings.json")


def _load_chat_embeddings() -> dict:
    try:
        if os.path.isfile(CHAT_EMBED_FILE):
            with open(CHAT_EMBED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "encrypted_payload" in data:
                data = _decrypt_local_json(data["encrypted_payload"], "индекс чатов")
            elif isinstance(data, dict) and platform.system() == "Windows":
                _save_chat_embeddings(data)
            return data if isinstance(data, dict) else {}
    except ChatDataEncryptionError:
        raise
    except Exception:
        pass
    return {}


def _save_chat_embeddings(data: dict):
    try:
        stored_data = data
        if platform.system() == "Windows":
            stored_data = {
                "encrypted_payload": _encrypt_local_json(data, "индекс чатов")
            }
        with open(CHAT_EMBED_FILE, "w", encoding="utf-8") as f:
            json.dump(stored_data, f, ensure_ascii=False)
    except ChatDataEncryptionError:
        raise
    except Exception as e:
        if DEBUG:
            print(f"[chat embeddings save]: {e}")


def index_chat_message(chat_name: str, msg_idx: int, role: str, text: str):
    """Индексирует одно сообщение для семантического поиска (если доступен ST)."""
    model = _get_embedding_model() if "_get_embedding_model" in globals() else None
    if model is None:
        try:
            model = _get_embedding_model()
        except Exception:
            return
    if model is None:
        return
    clean = re.sub(r"<[^>]+>", " ", text or "")
    clean = re.sub(r"\\s+", " ", clean).strip()
    if len(clean) < 12:
        return
    try:
        emb = _embed_text(clean[:2000])
        if emb is None:
            return
        data = _load_chat_embeddings()
        key = f"{chat_name}::{msg_idx}"
        data[key] = {
            "chat": chat_name,
            "idx": msg_idx,
            "role": role,
            "snippet": clean[:240],
            "embedding": emb if isinstance(emb, list) else list(emb),
        }
        # ограничим размер индекса
        if len(data) > 5000:
            # удалим самые старые ключи
            for old_key in list(data.keys())[: len(data) - 5000]:
                data.pop(old_key, None)
        _save_chat_embeddings(data)
    except Exception as e:
        if DEBUG:
            print(f"[chat index]: {e}")


def semantic_chat_search(query: str, chats_display_text: dict = None, max_results: int = 8) -> list:
    """Семантический поиск по истории чатов (embeddings + keyword fallback)."""
    query = (query or "").strip()
    if not query:
        return []
    results = []
    q_low = query.lower()
    # keyword fallback always available
    if isinstance(chats_display_text, dict):
        for chat_name, messages in chats_display_text.items():
            for idx, item in enumerate(messages or []):
                try:
                    role, text = item[0], item[1]
                except Exception:
                    continue
                plain = re.sub(r"<[^>]+>", " ", text or "")
                if q_low in plain.lower():
                    results.append({
                        "chat": chat_name,
                        "idx": idx,
                        "role": role,
                        "snippet": plain.strip()[:240],
                        "score": 1.0,
                        "method": "keyword",
                    })
    # embeddings
    try:
        q_emb = _embed_text(query)
        data = _load_chat_embeddings()
        if q_emb is not None and data:
            scored = []
            for key, meta in data.items():
                emb = meta.get("embedding")
                if not emb:
                    continue
                score = _cosine_similarity(q_emb, emb)
                scored.append((score, meta))
            scored.sort(key=lambda x: -x[0])
            for score, meta in scored[:max_results * 2]:
                if score < 0.35:
                    continue
                results.append({
                    "chat": meta.get("chat"),
                    "idx": meta.get("idx"),
                    "role": meta.get("role"),
                    "snippet": meta.get("snippet"),
                    "score": float(score),
                    "method": "semantic",
                })
    except Exception:
        pass
    # unique by chat+idx
    seen = set()
    unique = []
    for item in sorted(results, key=lambda r: -float(r.get("score") or 0)):
        k = (item.get("chat"), item.get("idx"))
        if k in seen:
            continue
        seen.add(k)
        unique.append(item)
        if len(unique) >= max_results:
            break
    return unique


def format_chat_search_results(items: list) -> str:
    if not items:
        return "Ничего не найдено в истории чатов."
    lines = ["Результаты поиска по чатам:"]
    for i, item in enumerate(items, 1):
        lines.append(
            f"{i}. [{item.get('method')}] {item.get('chat')} · {item.get('role')} · "
            f"score={float(item.get('score') or 0):.2f}\n   {item.get('snippet')}"
        )
    return "\n".join(lines)


# ====================== ПЛАГИНЫ: ВЕРСИИ И СТОРОННИЕ ======================

FILE_EMBEDDINGS_PATH = os.path.join(BASE_DIR, "nexus_file_embeddings.json")
EMBEDDING_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
_embedding_model = None
_embedding_model_failed = False
_embedding_model_lock = threading.Lock()


def _get_embedding_model():
    """Лениво загружает локальную модель эмбеддингов (один раз за сессию)."""
    global SentenceTransformer, _embedding_model, _embedding_model_failed
    if not SENTENCE_TRANSFORMERS_AVAILABLE or _embedding_model_failed:
        return None
    with _embedding_model_lock:
        if _embedding_model is None and not _embedding_model_failed:
            try:
                if SentenceTransformer is None:
                    from sentence_transformers import SentenceTransformer

                _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
            except Exception as e:
                if DEBUG:
                    print(f"[Ошибка загрузки embedding-модели]: {e}")
                _embedding_model_failed = True
        return _embedding_model


def _embed_text(text: str):
    model = _get_embedding_model()
    if model is None or not text:
        return None
    try:
        vec = model.encode(text[:2000], normalize_embeddings=True)
        return vec.tolist()
    except Exception as e:
        if DEBUG:
            print(f"[Ошибка вычисления эмбеддинга]: {e}")
        return None


def _cosine_similarity(a, b) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _load_file_embeddings() -> dict:
    if os.path.exists(FILE_EMBEDDINGS_PATH):
        try:
            with open(FILE_EMBEDDINGS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_file_embeddings(embeddings: dict):
    try:
        with open(FILE_EMBEDDINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(embeddings, f)
    except Exception as e:
        if DEBUG:
            print(f"[Ошибка сохранения эмбеддингов]: {e}")





# Explicit module dependencies for static analysis and direct imports.
from .storage import (
    ChatDataEncryptionError,
    _decrypt_local_json,
    _encrypt_local_json,
)
