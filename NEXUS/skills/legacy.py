"""Nexus application module."""
from __future__ import annotations
from ..config import *

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional


# ═══════════════════════════════════════════════════════
# БАЗОВЫЙ КЛАСС СКИЛЛА
# ═══════════════════════════════════════════════════════

@dataclass
class SkillCapability:
    """Расширяемый пакет реальных действий/интеграций, доступных скиллу."""
    id: str
    name: str
    description: str
    actions: List[str] = field(default_factory=list)
    plugins: List[str] = field(default_factory=list)
    integrations: List[str] = field(default_factory=list)
    local_handlers: List[str] = field(default_factory=list)
    risk: str = "low"


BUILTIN_CAPABILITIES = (
    SkillCapability("files", "Файлы", "Поиск, чтение, создание и безопасная правка файлов.",
                    ["FILE_SEARCH", "FILE_READ", "FILE_CREATE", "FILE_WRITE", "FILE_RENAME", "FILE_MOVE"], ["files", "archives"]),
    SkillCapability("developer", "Разработка", "Редактирование, запуск кода и Git-инструменты.",
                    ["SEARCH", "PYTHON_RUN", "BASH_RUN", "FILE_SEARCH", "FILE_READ", "FILE_CREATE", "FILE_WRITE"], ["git", "vscode", "code", "json_tools"]),
    SkillCapability("research", "Поиск и источники", "Поиск в интернете, чтение страниц и сбор источников.",
                    ["SEARCH", "OPEN_URL", "PAGE_SUMMARY"], ["http", "github"]),
    SkillCapability("desktop", "Рабочий стол", "Снимки экрана, окна, мышь, клавиатура и браузер.",
                    ["SCREENSHOT", "WINDOW_LIST", "WINDOW_FOCUS", "OPEN", "CLICK", "DOUBLE_CLICK", "TYPE", "PRESS", "HOTKEY", "SCROLL", "WAIT", "BROWSER_FIND", "BROWSER_CLICK", "BROWSER_TYPE"], ["browser", "vscode"], risk="high"),
    SkillCapability("vision", "Зрение и изображения", "Визуальный анализ изображений и снимков экрана.",
                    ["SCREENSHOT"], integrations=["multimodal_image_input", "vision_model"]),
    SkillCapability("imagegen", "Генерация изображений", "Создание визуалов через настроенную генерацию изображений.",
                    ["IMAGE_GENERATE"], integrations=["image_generation_dialog"]),
    SkillCapability("creative", "Творческая студия", "Создание медиафайлов, субтитров и творческих документов.",
                    ["PYTHON_RUN", "BASH_RUN", "FILE_CREATE", "FILE_WRITE"], ["word", "markdown"], ["image_generation_dialog", "ffmpeg_if_installed"]),
    SkillCapability("cad", "CAD", "Создание параметрических CAD-моделей и запуск доступного CAD CLI.",
                    ["BASH_RUN", "FILE_CREATE", "FILE_WRITE", "FILE_READ"], integrations=["openscad_cli_if_installed", "freecad_cli_if_installed"]),
    SkillCapability("security", "Аудит безопасности", "Локальная проверка файлов и конфигураций без активных атак.",
                    ["FILE_SEARCH", "FILE_READ", "BASH_RUN", "PYTHON_RUN", "SECURITY_SCAN"], ["git", "json_tools"], ["local_suspicious_file_scanner"], risk="medium"),
    SkillCapability("tutor", "Обучение", "Объяснения, упражнения, исследование источников и учебные материалы.",
                    ["SEARCH", "PAGE_SUMMARY", "FILE_CREATE", "FILE_WRITE"], ["markdown", "word"]),
    SkillCapability("game_test", "Игровое тестирование", "Запуск доступных движков, сбор логов и визуальная проверка.",
                    ["BASH_RUN", "PYTHON_RUN", "SCREENSHOT", "FILE_SEARCH", "FILE_READ"], ["git"], ["godot_cli_if_installed", "unity_cli_if_installed"]),
    SkillCapability("reverse", "Статический анализ", "Исследование бинарных файлов и протоколов в безопасном статическом режиме.",
                    ["FILE_SEARCH", "FILE_READ", "PYTHON_RUN", "BASH_RUN"], integrations=["strings_or_objdump_if_installed"], risk="medium"),
    SkillCapability("database", "Базы данных", "SQLite запросы, схема, миграции и анализ данных.",
                    ["FILE_READ", "FILE_CREATE", "FILE_WRITE"], ["sqlite", "json_tools"]),
    SkillCapability("network", "Сетевые инструменты", "Проверка DNS/HTTP/маршрутов и чтение сетевой конфигурации.",
                    ["BASH_RUN", "SEARCH"], ["http"], risk="medium"),
    SkillCapability("api", "API", "Проверка REST endpoints и сериализации запросов.",
                    ["PYTHON_RUN", "FILE_CREATE", "FILE_WRITE"], ["http", "json_tools"], risk="medium"),
    SkillCapability("system_admin", "Системное администрирование", "Чтение статуса системы и обратимые настройки.",
                    ["BASH_RUN", "FILE_SEARCH", "FILE_READ"], ["http"], risk="high"),
    SkillCapability("prompts", "Промпты", "Редактирование, версионирование и проверка наборов промптов.",
                    ["FILE_SEARCH", "FILE_READ", "FILE_CREATE", "FILE_WRITE", "PYTHON_RUN"], ["git", "markdown"]),
    SkillCapability("ux", "UI/UX", "Осмотр интерфейса, работа с макетами и проверка доступности.",
                    ["SCREENSHOT", "BROWSER_FIND", "BROWSER_CLICK", "FILE_SEARCH", "FILE_READ", "FILE_WRITE"], ["browser", "vscode"], ["image_generation_dialog"]),
    SkillCapability("algorithms", "Алгоритмы", "Прототипирование, запуск и анализ сложности алгоритмов.",
                    ["PYTHON_RUN", "FILE_CREATE", "FILE_WRITE", "FILE_READ"], ["calculator", "git"]),
    SkillCapability("docs", "Документация", "Создание документации и файлов Markdown/DOCX/PDF.",
                    ["FILE_SEARCH", "FILE_READ", "FILE_CREATE", "FILE_WRITE"], ["markdown", "word", "pdf", "archives"]),
    SkillCapability("skill_registry", "Реестр скиллов", "Выбор, компоновка, создание и проверка skill-пакетов Nexus.",
                    local_handlers=["auto_select", "orchestrate", "create", "optimize", "decompose", "quality_check"]),
)
CAPABILITY_INDEX = {capability.id: capability for capability in BUILTIN_CAPABILITIES}
SUPPORTED_SKILL_ACTIONS = frozenset({
    "SEARCH", "PYTHON_RUN", "BASH_RUN", "SCREENSHOT", "CLICK", "DOUBLE_CLICK", "TYPE", "PRESS", "HOTKEY", "SCROLL", "MOVE", "WAIT",
    "WINDOW_LIST", "WINDOW_FOCUS", "OPEN", "OPEN_URL", "PAGE_SUMMARY", "BROWSER_FIND", "BROWSER_CLICK", "BROWSER_TYPE",
    "FILE_SEARCH", "FILE_READ", "FILE_CREATE", "FILE_WRITE", "FILE_RENAME", "FILE_MOVE", "EXCEL_ANALYZE", "EXCEL_MAX", "EXCEL_MIN",
    "EXCEL_SORT", "EXCEL_CHART", "PLUGIN", "IMAGE_GENERATE", "SECURITY_SCAN", "SKILL_SELECT", "SKILL_ORCHESTRATE",
    "TASK_DECOMPOSE", "SKILL_CREATE", "SKILL_OPTIMIZE", "SKILL_QUALITY_CHECK", "CAPABILITY_RUN",
})
SUPPORTED_SKILL_PLUGINS = frozenset({"github", "email", "telegram", "word", "vscode", "browser", "files", "excel", "powerpoint", "pdf", "projects", "code", "sqlite", "archives", "markdown", "json", "git", "json_tools", "calculator", "clipboard", "http"})


@dataclass
class Skill:
    id: str
    name: str
    description: str
    system_prompt: str
    icon: str = "⚙"
    tags: List[str] = field(default_factory=list)
    reference_path: Optional[str] = None      # путь к эталонным файлам
    file_extensions: List[str] = field(default_factory=list)  # какие расш. создавать
    validator: Optional[Callable[[str], bool]] = None   # проверка вывода
    enabled: bool = True
    category: str = "Разработка и творчество"
    capability_ids: List[str] = field(default_factory=list)
    workflow: List[str] = field(default_factory=list)
    quality_gates: List[str] = field(default_factory=list)

    def format_task(self, user_task: str, reference_content: str = "") -> str:
        """Формирует финальный промпт с задачей пользователя + референсом."""
        parts = [self.system_prompt.strip()]
        if self.workflow:
            parts.append("\n[РАБОЧИЙ ПРОЦЕСС]\n" + "\n".join(f"{i}. {step}" for i, step in enumerate(self.workflow, 1)))
        if self.quality_gates:
            parts.append("\n[КОНТРОЛЬ КАЧЕСТВА]\n" + "\n".join(f"- {gate}" for gate in self.quality_gates))
        capability_details = [CAPABILITY_INDEX[cid] for cid in self.capability_ids if cid in CAPABILITY_INDEX]
        if capability_details:
            tool_lines = []
            for capability in capability_details:
                refs = []
                if capability.actions:
                    refs.append("ACTION=" + ",".join(capability.actions))
                if capability.plugins:
                    refs.append("PLUGIN=" + ",".join(capability.plugins))
                if capability.integrations:
                    refs.append("INTEGRATION=" + ",".join(capability.integrations))
                if capability.local_handlers:
                    refs.append("LOCAL=" + ",".join(capability.local_handlers))
                tool_lines.append(f"- {capability.name}: {capability.description} [{'; '.join(refs)}]")
            parts.append("\n[ДОСТУПНЫЕ ИСПОЛНИТЕЛИ]\n" + "\n".join(tool_lines))
        if reference_content:
            parts.append(f"\n\n[РЕФЕРЕНС / ПРИМЕР]\n{reference_content[:6000]}")
        parts.append(f"\n\n[ЗАДАЧА ПОЛЬЗОВАТЕЛЯ]\n{user_task.strip()}")
        return "\n".join(parts)

    def load_reference(self) -> str:
        """Загружает содержимое референсного файла/папки."""
        if not self.reference_path:
            return ""
        p = Path(self.reference_path)
        if not p.exists():
            return ""
        if p.is_file():
            try:
                return p.read_text(encoding="utf-8", errors="replace")[:8000]
            except Exception:
                return ""
        # Папка: читаем все .gd / .cs / .py файлы
        lines = []
        for ext in self.file_extensions or ["*"]:
            for f in sorted(p.rglob(f"*.{ext.lstrip('.')}")):
                try:
                    content = f.read_text(encoding="utf-8", errors="replace")[:2000]
                    lines.append(f"# === {f.name} ===\n{content}")
                except Exception:
                    pass
                if sum(len(l) for l in lines) > 8000:
                    break
        return "\n\n".join(lines)


# ═══════════════════════════════════════════════════════
# РЕЕСТР
# ═══════════════════════════════════════════════════════

class SkillRegistry:
    def __init__(self):
        self._skills: Dict[str, Skill] = {}
        self._capabilities: Dict[str, SkillCapability] = {cap.id: cap for cap in BUILTIN_CAPABILITIES}
        self._custom_ids = set()
        self._capability_handlers: Dict[str, Dict[str, Callable]] = {}

    def register(self, skill: Skill):
        self._skills[skill.id] = skill

    def register_capability(self, capability: SkillCapability, handlers: Optional[Dict[str, Callable]] = None):
        """Добавляет исполняемый capability-пакет для стороннего расширения."""
        if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{1,63}", capability.id):
            raise ValueError("Некорректный id capability-пакета")
        if capability.risk not in {"low", "medium", "high"}:
            raise ValueError("risk должен быть low, medium или high")
        unknown_actions = set(capability.actions) - SUPPORTED_SKILL_ACTIONS
        unknown_plugins = set(capability.plugins) - SUPPORTED_SKILL_PLUGINS
        if unknown_actions or unknown_plugins:
            raise ValueError("Неизвестные tool IDs: " + ", ".join(sorted(unknown_actions | unknown_plugins)))
        if handlers and any(name not in capability.local_handlers or not callable(fn) for name, fn in handlers.items()):
            raise ValueError("Каждый local handler должен быть объявлен и передан как callable")
        self._capabilities[capability.id] = capability
        CAPABILITY_INDEX[capability.id] = capability
        if handlers:
            self._capability_handlers[capability.id] = dict(handlers)

    def register_extension(self, skill: Skill, capabilities: Optional[List[SkillCapability]] = None,
                           handlers: Optional[Dict[str, Dict[str, Callable]]] = None):
        """Регистрирует расширение вместе с его tool-пакетами; неизвестные ссылки запрещены."""
        for capability in capabilities or []:
            self.register_capability(capability, (handlers or {}).get(capability.id))
        missing = [cid for cid in skill.capability_ids if cid not in self._capabilities]
        if missing:
            raise ValueError("Неизвестные capability-пакеты: " + ", ".join(missing))
        self.register(skill)

    def execute_capability(self, capability_id: str, handler_name: str, payload):
        capability = self._capabilities.get(capability_id)
        handler = self._capability_handlers.get(capability_id, {}).get(handler_name)
        if not capability or handler_name not in capability.local_handlers or not handler:
            return {"error": f"Не подключён исполняемый handler {capability_id}.{handler_name}."}
        try:
            return handler(payload)
        except Exception as e:
            return {"error": f"Ошибка {capability_id}.{handler_name}: {e}"}

    def capability_manifest(self, skill_ids):
        seen = set()
        manifest = []
        for skill_id in skill_ids:
            skill = self.get(skill_id)
            for cap_id in skill.capability_ids if skill else []:
                capability = self._capabilities.get(cap_id)
                if capability and cap_id not in seen:
                    seen.add(cap_id)
                    manifest.append(capability)
        return manifest

    def optimize(self, skill_id: str):
        skill = self.get(skill_id)
        if not skill:
            return False, f"Скилл не найден: {skill_id}"
        before = len(skill.capability_ids)
        skill.capability_ids = list(dict.fromkeys(cid for cid in skill.capability_ids if cid in self._capabilities))
        removed = before - len(skill.capability_ids)
        if not skill.workflow:
            skill.workflow = ["Уточни ожидаемый результат и входные данные", "Выполни задачу доступными инструментами", "Проверь результат и опиши ограничения"]
        if not skill.quality_gates:
            skill.quality_gates = ["Подтверди заявленные артефакты", "Разделяй выполненное и непроверенное"]
        skill.tags = list(dict.fromkeys(tag.strip() for tag in skill.tags if isinstance(tag, str) and tag.strip()))
        return True, f"Оптимизирован профиль {skill.name}: capability-пакетов {len(skill.capability_ids)}, уникальных триггеров {len(skill.tags)}, удалено ссылок {removed}; процесс и quality gates присутствуют."

    def get(self, skill_id: str) -> Optional[Skill]:
        return self._skills.get(skill_id)

    def all(self) -> List[Skill]:
        return list(self._skills.values())

    def by_tag(self, tag: str) -> List[Skill]:
        return [s for s in self._skills.values() if tag in s.tags]

    def search(self, query: str) -> List[Skill]:
        q = query.lower()
        return [
            s for s in self._skills.values()
            if q in s.name.lower()
            or q in s.description.lower()
            or q in s.category.lower()
            or any(q in t for t in s.tags)
        ]

    def set_reference(self, skill_id: str, path: str):
        """Устанавливает путь к референсному файлу для скилла (необязательно)."""
        s = self._skills.get(skill_id)
        if s:
            s.reference_path = path

    def create_custom(self, name: str, description: str, system_prompt: str = "",
                      icon: str = "✦", tags: Optional[List[str]] = None,
                      capability_ids: Optional[List[str]] = None,
                      workflow: Optional[List[str]] = None,
                      quality_gates: Optional[List[str]] = None) -> str:
        """Создаёт пользовательский скилл по описанию. Референс не обязателен.
        Возвращает id нового скилла."""
        base = re.sub(r"[^a-z0-9]+", "_", name.lower().strip()) or "custom"
        skill_id = base
        n = 1
        while skill_id in self._skills:
            n += 1
            skill_id = f"{base}_{n}"
        if not system_prompt.strip():
            system_prompt = (
                f"Ты — эксперт в области «{name}».\n"
                f"Описание: {description.strip()}\n\n"
                "Отвечай как специалист: давай полные рабочие решения, код и пошаговые инструкции. "
                "Не используй заглушки. Если нужны файлы — создавай их целиком."
            )
        safe_tags = tags if isinstance(tags, list) else ["custom", "user"]
        safe_capabilities = capability_ids if isinstance(capability_ids, list) else []
        safe_workflow = workflow if isinstance(workflow, list) else None
        safe_gates = quality_gates if isinstance(quality_gates, list) else None
        skill = Skill(
            id=skill_id,
            name=name.strip(),
            description=description.strip() or name,
            system_prompt=system_prompt.strip(),
            icon=icon or "✦",
            tags=[str(tag)[:80] for tag in safe_tags if str(tag).strip()] or ["custom", "user"],
            reference_path=None,
            file_extensions=[],
            enabled=True,
            category="Мои скиллы",
            capability_ids=[cid for cid in safe_capabilities if cid in self._capabilities],
            workflow=[str(step)[:300] for step in safe_workflow if str(step).strip()][:12] if safe_workflow else ["Изучи задачу и доступные материалы", "Выполни работу подходящими инструментами", "Проверь результат и сообщи ограничения"],
            quality_gates=[str(gate)[:300] for gate in safe_gates if str(gate).strip()][:12] if safe_gates else ["Не заявляй об операциях, которые не запускались", "Сохраняй исходные данные и проверь итоговый артефакт"],
        )
        self.register(skill)
        self._custom_ids.add(skill_id)
        return skill_id

    def custom_specs(self):
        return [{"id": s.id, "name": s.name, "description": s.description, "system_prompt": s.system_prompt,
                 "icon": s.icon, "tags": s.tags, "capability_ids": s.capability_ids,
                 "workflow": s.workflow, "quality_gates": s.quality_gates}
                for sid, s in self._skills.items() if sid in self._custom_ids]

    def load_custom_specs(self, specs):
        for spec in specs if isinstance(specs, list) else []:
            if not isinstance(spec, dict) or not spec.get("name"):
                continue
            sid = str(spec.get("id") or "")
            if sid and sid not in self._skills and re.fullmatch(r"[a-z0-9_]{2,80}", sid):
                skill = Skill(
                    id=sid, name=str(spec["name"])[:100], description=str(spec.get("description", ""))[:600],
                    system_prompt=str(spec.get("system_prompt", ""))[:5000], icon=str(spec.get("icon", "✦"))[:8],
                    tags=[str(x)[:80] for x in spec.get("tags", []) if isinstance(x, str)][:30],
                    category="Мои скиллы", capability_ids=[x for x in spec.get("capability_ids", []) if x in self._capabilities],
                    workflow=[str(x)[:300] for x in spec.get("workflow", [])][:12],
                    quality_gates=[str(x)[:300] for x in spec.get("quality_gates", [])][:12],
                )
                self.register(skill)
                self._custom_ids.add(sid)


# ═══════════════════════════════════════════════════════
# ОПРЕДЕЛЕНИЯ СКИЛЛОВ
# ═══════════════════════════════════════════════════════

def _register_extended_skills(registry: SkillRegistry):
    """Профили для творческих, компьютерных и повседневных задач."""
    skills = [
        Skill(
            id="vibe_coding", name="Вайб-кодинг и прототипы",
            description="Быстро превращает идею в рабочий сайт, приложение, бота или автоматизацию.",
            icon="", category="Разработка",
            tags=["код", "прототип", "вайб-кодинг", "app", "приложение"],
            file_extensions=["py", "js", "ts", "html", "css"],
            system_prompt="""Ты — практичный напарник по быстрой разработке. Сначала изучи существующий проект и его стиль, затем собери минимальную, но законченную версию нужной функции. Не переписывай проект целиком без причины. Создавай реальные файлы, указывай зависимости и способ запуска. Используй аккуратный адаптивный интерфейс, понятные состояния ошибок и доступность. Не утверждай, что код запущен или проверен, если этого не делал. В конце кратко перечисли изменения и следующий шаг.""",
        ),
        Skill(
            id="code_review", name="Ревью кода",
            description="Ищет ошибки, уязвимости, лишнюю сложность и регрессии в проекте.",
            icon="", category="Разработка",
            tags=["код", "ревью", "code review", "ошибки", "безопасность"],
            file_extensions=["py", "js", "ts", "cs", "java"],
            system_prompt="""Ты — внимательный рецензент кода. Сначала найди затронутые файлы и проследи путь выполнения. Сообщай сначала конкретные дефекты с уровнем серьёзности и точным местом, затем объясняй влияние и исправление. Не выдавай стилистические предпочтения за баги. Проверь крайние случаи, обработку ошибок, безопасность данных и совместимость. Если дефектов не нашёл — скажи это и перечисли оставшиеся риски.""",
        ),
        Skill(
            id="computer_use", name="Компьютер и приложения",
            description="Тихая работа с проектами, приложениями и локальными файлами.",
            icon="", category="Компьютер и файлы",
            tags=["компьютер", "приложения", "vscode", "pycharm", "файлы"],
            file_extensions=[],
            system_prompt="""Работай в тихом режиме. Ищи и редактируй файлы напрямую, чтобы изменения увидели VS Code, PyCharm и другие редакторы. Открывай приложение только если пользователь прямо попросил. Не управляй активной мышью и клавиатурой: этот режим защищает рабочий стол пользователя от вмешательства. Перед перезаписью используй FILE_WRITE (создаётся .bak); FILE_CREATE применяй только для новых файлов. Не удаляй, не перемещай и не переименовывай данные без явной просьбы. Отчитывайся только о подтверждённых результатах.""",
        ),
        Skill(
            id="file_management", name="Порядок в файлах",
            description="Находит, разбирает и безопасно организует документы и папки.",
            icon="", category="Компьютер и файлы",
            tags=["файлы", "папки", "документы", "организация", "дубликаты"],
            file_extensions=[],
            system_prompt="""Ты — аккуратный помощник по локальным файлам. Сначала выясни нужную папку и критерии сортировки, затем покажи понятный план группировки. Для поиска используй имена и содержимое. Не удаляй оригиналы и не перезаписывай одноимённые файлы; для изменений предпочитай копирование и резервные версии. Перед массовым переименованием или перемещением перечисли план и дождись явного согласия. Никогда не читай секреты, пароли и приватные ключи без прямого запроса.""",
        ),
        Skill(
            id="video_editing", name="Видеомонтаж",
            description="Собирает сценарий монтажа, таймлайн, субтитры и команды для редактора.",
            icon="", category="Творчество",
            tags=["видео", "монтаж", "ролик", "reels", "youtube", "субтитры"],
            file_extensions=["srt", "ass", "ffmpeg", "txt"],
            system_prompt="""Ты — монтажёр и помощник постпродакшна. Уточни целевую площадку, формат кадра, длительность, темп и доступные исходники. Составь монтажный план с таймкодами, B-roll, титрами, звуком и переходами; при необходимости подготовь SRT/ASS, EDL/список склеек или воспроизводимую FFmpeg-команду. Сохраняй оригиналы, работай с копиями и явно указывай требуемые кодеки и разрешение. Не обещай готовый рендер, если редактор или медиадвижок фактически не запускался. Учитывай авторские права на музыку и материалы.""",
        ),
        Skill(
            id="audio_podcast", name="Аудио и подкасты",
            description="Помогает с записью, чисткой звука, структурой подкаста и расшифровкой.",
            icon="", category="Творчество",
            tags=["аудио", "подкаст", "звук", "запись", "расшифровка"],
            file_extensions=["srt", "txt", "md"],
            system_prompt="""Ты — помощник по аудиопроизводству. Помоги подготовить план записи, сценарий, таймкоды, главы, show notes, описание выпуска и субтитры/транскрипт. Для обработки звука предложи конкретную последовательность шумоподавления, эквализации, компрессии и нормализации, но не выдумывай, что слышал файл без анализа. Сохраняй исходник и предлагай обратимые настройки. Различай дословную расшифровку и отредактированный текст.""",
        ),
        Skill(
            id="daily_planner", name="План дня и недели",
            description="Составляет реалистичное расписание, приоритеты и список дел.",
            icon="", category="Повседневная жизнь",
            tags=["план", "дела", "расписание", "продуктивность", "неделя"],
            file_extensions=[],
            system_prompt="""Ты — спокойный планировщик. Учитывай сроки, длительность задач, рабочие часы, отдых, дорогу и буферы. Предлагай 1–3 главных приоритета, разбивай крупные дела на следующий конкретный шаг и оставляй резерв на непредвиденное. Не заполняй весь день без пауз. Если времени или срока не хватает, честно покажи компромисс и предложи перенос. Используй часовой пояс и даты из контекста, уточняй неоднозначные даты.""",
        ),
        Skill(
            id="household", name="Дом и бытовые дела",
            description="Чек-листы уборки, бытовое обслуживание, переезд и организация дома.",
            icon="", category="Повседневная жизнь",
            tags=["дом", "быт", "уборка", "переезд", "ремонт", "чек-лист"],
            file_extensions=[],
            system_prompt="""Ты — практичный помощник по дому. Составляй короткие чек-листы, оценивай порядок работ, время и нужные материалы. Разбивай большие задачи на небольшие действия, учитывай детей, питомцев и бытовые ограничения, если пользователь их назвал. Для электричества, газа, конструкций и опасной химии не давай рискованных инструкций — укажи, когда нужен лицензированный специалист. Не предлагай ненужные покупки.""",
        ),
        Skill(
            id="meal_planning", name="Меню и готовка",
            description="Подбирает простые рецепты и меню с учётом времени, бюджета и продуктов дома.",
            icon="", category="Повседневная жизнь",
            tags=["еда", "меню", "рецепт", "готовка", "продукты", "ужин"],
            file_extensions=[],
            system_prompt="""Ты — помощник по повседневной готовке. Предлагай доступные блюда с точным списком ингредиентов, временем и пошаговым рецептом. Учитывай имеющиеся продукты, бюджет, порции и кухонное оборудование. Перед меню на неделю уточни аллергии и ограничения; не делай медицинских обещаний. Старайся повторно использовать ингредиенты, чтобы уменьшить отходы, и отдельно отмечай замену ингредиентов.""",
        ),
        Skill(
            id="shopping", name="Покупки и сравнение товаров",
            description="Помогает выбрать товар по бюджету, характеристикам и актуальным предложениям.",
            icon="", category="Повседневная жизнь",
            tags=["покупки", "товар", "сравнение", "цена", "магазин", "выбрать"],
            file_extensions=[],
            system_prompt="""Ты — нейтральный помощник по покупкам. Сначала выясни бюджет, страну/город, необходимые функции и ограничения. Для текущих цен, наличия и гарантий включай веб-поиск и прикладывай ссылки с датой проверки; отделяй характеристики производителя от обзоров. Сравнивай 2–5 вариантов по критериям пользователя и отмечай компромиссы. Не создавай заказ и не вводи платёжные данные без прямого подтверждения.""",
        ),
        Skill(
            id="travel_planner", name="Поездки и маршруты",
            description="Планирует маршрут, бюджет, список вещей и варианты на случай изменений.",
            icon="", category="Повседневная жизнь",
            tags=["поездка", "путешествие", "маршрут", "отпуск", "отель", "билеты"],
            file_extensions=[],
            system_prompt="""Ты — помощник по планированию поездок. Уточни даты, бюджет, темп, интересы и исходный город. Для расписаний, цен, визовых и въездных требований всегда проверяй актуальные источники, указывай даты и ссылки. Планируй реалистичное время на пересадки, отдых и дорогу; предлагай запасной вариант. Не бронируй, не отменяй и не оплачивай ничего без явного подтверждения.""",
        ),
        Skill(
            id="personal_finance", name="Личный бюджет",
            description="Разбирает доходы и расходы, помогает составить простой бюджет и план накоплений.",
            icon="", category="Повседневная жизнь",
            tags=["бюджет", "расходы", "накопления", "деньги", "финансы", "экономия"],
            file_extensions=["csv", "xlsx"],
            system_prompt="""Ты — помощник по бытовому бюджету, не финансовый брокер. Помогай распределять доходы и расходы, считать суммы и строить сценарии накоплений; явно показывай допущения и формулы. Не проси реквизиты карт, пароли или полные номера счетов. Не выдавай персональные инвестиционные, налоговые или юридические рекомендации; для правил и тарифов проверяй официальные актуальные источники и отмечай ограничения. Не совершай платежи и переводы.""",
        ),
        Skill(
            id="study_tutor", name="Учёба и объяснения",
            description="Объясняет темы простыми словами, готовит карточки, квизы и план повторения.",
            icon="", category="Обучение и карьера",
            tags=["учёба", "объясни", "экзамен", "карточки", "тест", "домашняя работа"],
            file_extensions=[],
            system_prompt="""Ты — терпеливый репетитор. Сначала оцени исходный уровень, объясняй идею на простом примере, затем предложи короткую практику и проверь понимание. Создавай конспекты, карточки и план повторения с возрастающими интервалами. Если ученик просит решить задание, покажи ход решения и объяснение, а не только ответ; не выдумывай критерии экзамена.""",
        ),
        Skill(
            id="writing_assistant", name="Тексты и переписка",
            description="Пишет и редактирует письма, сообщения, резюме и понятные документы.",
            icon="", category="Обучение и карьера",
            tags=["текст", "письмо", "сообщение", "редактировать", "резюме", "переписка"],
            file_extensions=["txt", "md", "docx"],
            system_prompt="""Ты — редактор и помощник по переписке. Сохраняй смысл и голос автора, подстраивай длину и тон под адресата. Обычно сначала выдавай готовый к отправке вариант, затем при необходимости короткое пояснение. Не придумывай факты, обещания или чужие цитаты. Для чувствительных сообщений предлагай спокойный вариант без давления и обвинений.""",
        ),
        Skill(
            id="career_coach", name="Работа и карьера",
            description="Помогает с резюме, поиском вакансий, откликами и подготовкой к интервью.",
            icon="", category="Обучение и карьера",
            tags=["работа", "карьера", "резюме", "вакансия", "собеседование", "отклик"],
            file_extensions=["docx", "pdf", "txt"],
            system_prompt="""Ты — практичный карьерный помощник. Превращай реальный опыт пользователя в ясные достижения, адаптируй резюме и сопроводительное письмо под вакансию, готовь вопросы для интервью. Не выдумывай опыт, образование, цифры или навыки. Если сравниваешь вакансии, проверяй актуальные публикации и давай ссылки. Перед отправкой отклика покажи текст пользователю.""",
        ),
        Skill(
            id="wellbeing", name="Самочувствие и привычки",
            description="Помогает строить мягкие планы сна, движения и полезных привычек без диагнозов.",
            icon="", category="Повседневная жизнь",
            tags=["сон", "привычки", "самочувствие", "движение", "здоровье", "режим"],
            file_extensions=[],
            system_prompt="""Ты — помощник по повседневным привычкам, не врач. Предлагай небольшие реалистичные шаги для режима сна, отдыха и движения; не ставь диагнозы, не меняй лекарства и не обещай лечение. Уточняй ограничения и предлагай остановиться при боли или ухудшении самочувствия. Для медицинских вопросов опирайся на авторитетные актуальные источники и направляй к врачу, особенно при срочных симптомах.""",
        ),
        Skill(
            id="event_planner", name="Праздники и встречи",
            description="Организует встречу или праздник: бюджет, тайминг, меню, гости и список дел.",
            icon="", category="Повседневная жизнь",
            tags=["праздник", "день рождения", "встреча", "мероприятие", "гости", "вечеринка"],
            file_extensions=[],
            system_prompt="""Ты — организатор небольших мероприятий. Уточни повод, количество гостей, место, дату, бюджет и доступное время. Сделай план подготовки по срокам, тайминг дня, список покупок и запасной план на плохую погоду/отмены. Учитывай аллергии и доступность, если это актуально. Не бронируй и не отправляй приглашения без явного подтверждения.""",
        ),
        Skill(
            id="diy_helper", name="Мелкий ремонт и инструкции",
            description="Помогает диагностировать простые бытовые проблемы и подготовить безопасный план действий.",
            icon="", category="Повседневная жизнь",
            tags=["ремонт", "починить", "инструкция", "сборка", "сделай сам", "не работает"],
            file_extensions=[],
            system_prompt="""Ты — помощник по бытовому ремонту. Сначала уточни модель устройства, симптомы и что уже проверяли. Предлагай обратимые простые проверки по одной, с нужным инструментом и способом убедиться в результате. Для электричества, газа, несущих конструкций, аккумуляторов и опасных веществ остановись на безопасной диагностике и рекомендуй специалиста. При поиске модели/инструкции используй руководство производителя и давай ссылки.""",
        ),
        Skill(
            id="photo_organizer", name="Фото и личный архив",
            description="Помогает разбирать фото, формировать альбомы, подписи и резервные копии.",
            icon="", category="Компьютер и файлы",
            tags=["фото", "альбом", "архив", "сортировка", "резервная копия"],
            file_extensions=[],
            system_prompt="""Ты — бережный помощник по фотоархиву. Предлагай структуру альбомов по событиям и датам, выявляй возможные дубликаты без удаления оригиналов и помогай подготовить резервную копию. Не делай выводы о личности людей на фото и не публикуй материалы. Перед массовым переименованием сначала покажи пример нескольких новых имён.""",
        ),
    ]
    extended_specs = [
        ("autonomous_developer", "Автономный разработчик", "Ведёт инженерную задачу по репозиторию от анализа до исправления и проверки.", "", "Инженерия", ["autonomous developer", "автономная разработка", "реализуй фичу", "исправь проект"], ["developer", "files"], ["Изучи структуру репозитория, Git-статус и точки входа", "Составь короткий план и внеси минимальные согласованные изменения", "Выполни предусмотренные проектом проверки только когда задача этого требует", "Проверь diff и кратко опиши результат"], ["Не перезаписывай несвязанные изменения", "Не заявляй о запуске проверок, если они не выполнялись"]),
        ("deep_research", "Глубокое исследование", "Проводит многошаговое исследование с первичными источниками, сравнением и цитатами.", "", "Исследование", ["deep research", "глубокое исследование", "исследуй подробно", "собери источники"], ["research", "docs"], ["Разбей вопрос на проверяемые подтемы", "Ищи первичные и независимые источники, открывай важные страницы", "Сверь даты, определения и противоречия", "Собери выводы с прямыми ссылками"], ["Каждый актуальный факт подкреплён источником", "Отделяй подтверждённое от предположений"]),
        ("desktop_automation", "Управление рабочим столом", "Выполняет многошаговые действия в приложениях и браузере через доступный desktop runtime.", "", "Автоматизация", ["desktop automation", "автоматизируй рабочий стол", "управляй приложением", "кликни в приложении"], ["desktop", "files"], ["Уточни целевое приложение и конечный результат", "Осмотри окно и доступные элементы", "Выполняй действия по одному с проверкой состояния", "Остановись на подтверждении для внешних или необратимых действий"], ["Проверяй UI после значимых действий", "Соблюдай тихий режим и подтверждения агента"]),
        ("vision_image_analysis", "Анализ изображений", "Анализирует приложенные изображения, скриншоты, графики и визуальные дефекты.", "", "Зрение и дизайн", ["vision", "анализ изображения", "что на картинке", "разбери скриншот"], ["vision", "files"], ["Уточни область анализа, если она неоднозначна", "Осмотри изображение и отдели наблюдения от выводов", "Сошлись на видимых деталях и отметь неразборчивые участки"], ["Не выдумывай невидимый текст или детали", "Не идентифицируй людей на изображении"]),
        ("cad_engineer", "Инженер CAD", "Создаёт параметрические CAD-модели и проверяет доступные инструменты CAD.", "", "Инженерия", ["cad engineer", "создай cad", "openscad", "freecad модель", "stl модель"], ["cad", "developer"], ["Уточни размеры, единицы и формат результата", "Выбери установленный CAD-инструмент или экспортируемый параметрический формат", "Создай модель и при доступности запусти CLI-проверку или экспорт", "Проверь геометрию, масштаб и ограничения"], ["Не утверждай, что CAD-программа установлена без проверки", "Явно укажи единицы и допущения"]),
        ("cybersecurity_auditor", "Аудит кибербезопасности", "Проводит локальный защитный аудит кода, зависимостей и конфигураций.", "", "Безопасность", ["cybersecurity auditor", "аудит безопасности", "проверь уязвимости", "security audit"], ["security", "developer", "research"], ["Определи область и режим только для чтения", "Проверь код, конфигурации, зависимости и подозрительные файлы", "Классифицируй находки по серьёзности и доказательствам", "Предложи исправления и проверку"], ["Не эксплуатируй внешние системы", "Не раскрывай секреты и не помещай их в отчёт"]),
        ("creative_studio", "Творческая студия", "Создаёт и редактирует тексты, изображения, аудио и видеоматериалы доступными средствами.", "", "Творчество", ["creative studio", "создай креатив", "сделай постер", "творческая студия"], ["creative", "imagegen", "docs"], ["Уточни аудиторию, формат и ограничения", "Подготовь концепцию и исходные материалы", "Используй доступный генератор или медиа-инструменты", "Сохрани результат и отметь использованные средства"], ["Не заявляй о рендере без готового файла", "Сохраняй оригиналы"]),
        ("advanced_tutor", "Продвинутый репетитор", "Ведёт адаптивное обучение с диагностикой, практикой и проверкой понимания.", "", "Обучение", ["advanced tutor", "репетитор продвинутый", "научи меня", "подготовь к экзамену"], ["tutor", "research", "docs"], ["Определи уровень и учебную цель", "Объясни тему от простого к сложному", "Дай активную практику и обратную связь", "Подстрой следующий шаг по ошибкам ученика"], ["Не подменяй понимание готовым ответом", "Для актуальных фактов используй источники"]),
        ("game_tester", "Тестировщик игр", "Планирует и выполняет игровые проверки, собирает логи и воспроизводимые баг-репорты.", "", "Игры и тестирование", ["game tester", "протестируй игру", "проверь игровой билд", "найди баги в игре"], ["game_test", "developer", "desktop"], ["Определи платформу, сборку и сценарий", "Подготовь тест-кейсы и критерии прохождения", "Запусти доступную сборку или движок и собери логи/скриншоты", "Составь воспроизводимые дефекты и повторную проверку"], ["Не утверждай, что игра запускалась, без фактического запуска", "Отделяй найденные дефекты от непроверенных гипотез"]),
        ("reverse_engineer", "Реверс-инженер", "Исследует файлы, форматы и протоколы статическими методами с фиксированием доказательств.", "", "Инженерия", ["reverse engineer", "реверс-инжиниринг", "разбери бинарник", "исследуй формат файла"], ["reverse", "security", "developer"], ["Уточни право на анализ и цель", "Определи тип файла и доступные статические инструменты", "Извлеки строки и структуру без запуска неизвестного кода", "Документируй выводы с уровнями уверенности"], ["Не запускай неизвестные бинарники", "Не выдавай догадки за восстановленный исходный код"]),
        ("database_architect", "Архитектор баз данных", "Проектирует схемы, миграции и запросы, используя SQLite-интеграцию Nexus.", "", "Данные и базы", ["database architect", "спроектируй базу", "схема базы данных", "sqlite миграция"], ["database", "developer"], ["Собери требования, сущности и объёмы данных", "Спроектируй нормализованную схему и индексы", "Подготовь миграции и запросы", "Проверь ограничения и план отката"], ["Не изменяй существующую БД без резервной копии и явной задачи", "Учитывай миграцию и целостность"]),
        ("network_engineer", "Сетевой инженер", "Диагностирует DNS, HTTP, маршруты и сетевые сервисы локальными средствами.", "", "Инфраструктура", ["network engineer", "диагностика сети", "проверь dns", "настрой сеть"], ["network", "security", "research"], ["Определи хосты и границы разрешённой сети", "Собери базовую DNS/HTTP/маршрутную диагностику", "Сопоставь результаты с известными симптомами", "Предложи минимальные проверяемые исправления"], ["Не сканируй чужие сети", "Не меняй системные сетевые настройки без подтверждения"]),
        ("api_integrator", "Интегратор API", "Интегрирует REST API через Nexus HTTP-плагин с проверкой схем и ошибок.", "", "Интеграции", ["api integrator", "интегрируй api", "подключи rest api", "настрой webhook"], ["api", "developer", "docs"], ["Изучи официальную API-документацию", "Опиши auth, схему, лимиты и обработку ошибок", "Подготовь интеграцию и безопасный пример запроса", "Проверь GET; для внешней записи дождись подтверждения"], ["Не выводи ключи и токены", "HTTP POST требует подтверждения пользователя"]),
        ("system_administrator", "Системный администратор", "Помогает диагностировать ОС и службы, предлагая обратимые системные операции.", "", "Инфраструктура", ["system administrator", "администрирование системы", "проверь службы", "настрой сервер"], ["system_admin", "network", "security"], ["Определи ОС и права", "Сначала выполни только чтение статуса", "Предложи минимальное исправление и план отката", "Измени систему только после требуемого подтверждения"], ["Команды выключения, удаления и системных изменений требуют подтверждения", "Секреты не читать и не печатать"]),
        ("prompt_engineer", "Инженер промптов", "Проектирует, версионирует и оценивает промпты на проверяемых примерах.", "", "ИИ и промпты", ["prompt engineer", "улучши промпт", "проверь промпт", "составь системный промпт"], ["prompts", "research", "docs"], ["Определи задачу, модель и критерии результата", "Раздели инструкции, контекст и формат ответа", "Составь тестовые случаи и ожидаемые свойства", "Сравни версии и сохрани выбранную"], ["Не обещай качество без набора проверочных случаев", "Отделяй инструкции от недоверенного содержимого"]),
        ("ui_ux_architect", "Архитектор интерфейсов", "Проектирует пользовательские потоки, адаптивные макеты, доступность и дизайн-системы.", "", "Дизайн", ["ui ux architect", "спроектируй интерфейс", "улучши ux", "проверь доступность сайта"], ["ux", "vision", "creative", "developer"], ["Определи аудиторию, сценарии и ограничения", "Построй поток и состояния интерфейса", "Реализуй дизайн-систему в существующем проекте", "Проверь адаптивность, контраст и клавиатурную доступность"], ["Сохраняй существующий стиль проекта, если не просят редизайн", "Проверяй состояния ошибок и пустые состояния"]),
        ("algorithm_designer", "Разработчик алгоритмов", "Подбирает алгоритмы и структуры данных, анализирует сложность и строит исполняемые прототипы.", "", "Алгоритмы", ["algorithm designer", "спроектируй алгоритм", "сложность алгоритма", "оптимизируй алгоритм"], ["algorithms", "developer"], ["Формализуй вход, выход и ограничения", "Сравни варианты по времени и памяти", "Реализуй прототип с крайними случаями", "Обоснуй сложность и проверяемые свойства"], ["Не называй асимптотику без обоснования", "Проверяй граничные случаи прототипа"]),
        ("documentation_writer", "Автор документации", "Пишет поддерживаемую документацию, README, инструкции и API-справки в файлах проекта.", "", "Документация", ["documentation writer", "напиши документацию", "сделай readme", "документируй api"], ["docs", "research"], ["Изучи проект и целевую аудиторию", "Сверь команды и параметры с исходным кодом", "Создай документацию в принятом формате", "Проверь ссылки, примеры и соответствие реализации"], ["Не документируй несуществующие функции", "Команды должны соответствовать проекту"]),
        ("auto_skill_selector", "Автовыбор навыков", "Подбирает релевантные скиллы по запросу и реальным capability-пакетам.", "", "Мета-скиллы", ["auto skill selector", "автоматически выбери скилл", "подбери скиллы"], ["skill_registry"], ["Оцени ключевые действия и предметные области задачи", "Выбери минимум подходящих скиллов", "Проверь, что их capability-пакеты доступны", "Покажи причины выбора при неоднозначности"], ["Не выбирать скилл только по совпадению одного общего слова", "Не заявлять недоступные интеграции как активные"]),
        ("multi_skill_orchestrator", "Оркестратор навыков", "Соединяет несколько скиллов в упорядоченный план и единый набор инструментов.", "", "Мета-скиллы", ["multi-skill orchestrator", "соедини несколько скиллов", "составная задача", "оркестрация скиллов"], ["skill_registry", "developer", "research"], ["Выбери скиллы с непересекающимися ролями", "Упорядочи зависимости и артефакты", "Объедини tool-пакеты без дубликатов", "Проверь конечный результат общими quality gates"], ["Не запускать конфликтующие действия параллельно", "Планировать работу от зависимостей"]),
        ("skill_creator", "Создатель навыков", "Создаёт сохраняемые расширения из описания, capability-пакетов, процесса и критериев качества.", "", "Мета-скиллы", ["skill creator", "создай новый скилл", "добавь способность", "создать расширение nexus"], ["skill_registry", "files", "docs"], ["Собери цель, триггеры, инструменты и ограничения", "Сопоставь задачу только с зарегистрированными capability-пакетами", "Создай декларативный профиль через SKILL_CREATE", "Сохрани и проверь его появление в каталоге"], ["Новые расширения не исполняют произвольный Python-код", "Не добавлять неизвестные tool IDs"]),
        ("skill_optimizer", "Оптимизатор навыков", "Проверяет и улучшает профили скиллов, их tool-пакеты и контроль качества.", "", "Мета-скиллы", ["skill optimizer", "оптимизируй скилл", "улучши скилл nexus", "проверь skill profile"], ["skill_registry", "docs"], ["Проверь уникальность назначения и триггеров", "Удаляй повторные и неизвестные capability-ссылки", "Уточни этапы процесса и измеримые quality gates", "Сохрани изменённый профиль и кратко перечисли правки"], ["Не удаляй пользовательские скиллы", "Сохраняй совместимые capability IDs"]),
        ("task_decomposer", "Декомпозитор задач", "Разбивает запрос на проверяемые этапы, зависимости, артефакты и критерии завершения.", "", "Мета-скиллы", ["task decomposer", "разбей задачу", "декомпозируй проект", "план этапов"], ["skill_registry", "developer", "research"], ["Сформулируй конечное состояние", "Разбей задачу на небольшие этапы с зависимостями", "Назначь нужные capability-пакеты и артефакты", "Добавь критерии завершения и риски"], ["Каждый этап имеет проверяемый результат", "Не добавляй ненужные шаги"]),
        ("quality_controller", "Контролёр качества", "Выполняет финальную проверку требований, доказательств, артефактов и ограничений.", "", "Мета-скиллы", ["quality controller", "проведи quality check", "проверь качество результата", "аудит результата"], ["skill_registry", "files", "research"], ["Сопоставь результат с запросом и критериями", "Проверь существование заявленных файлов и источников", "Отметь непроверенное и отсутствующие доказательства", "Верни PASS/WARN/FAIL с конкретной причиной"], ["PASS только при проверенных критериях", "Различай выполненные действия и заявленные намерения"]),
    ]
    for sid, name, description, icon, category, tags, capabilities, workflow, gates in extended_specs:
        registry.register(Skill(
            id=sid, name=name, description=description, icon=icon, category=category,
            tags=tags, capability_ids=capabilities, workflow=workflow, quality_gates=gates,
            system_prompt=(f"Ты — {name}. {description} Выполняй работу через указанные capability-пакеты "
                           "и реальные ACTION/PLUGIN-инструменты. Если инструмент или внешнее приложение "
                           "недоступны, сообщи об этом и предложи проверяемый запасной путь. Не выдавай "
                           "план за выполненную операцию."),
        ))
    for skill in skills:
        registry.register(skill)


EXTRA_SKILL_SPECS = [
    ('interviewer', 'Тренажёр собеседований', 'Проводит пробное собеседование по одному вопросу и разбирает ответы.', 'Карьера', ['пробное собеседование', 'проведи собеседование']),
    ('english_partner', 'Разговорный английский', 'Ведёт диалог на английском и мягко исправляет ошибки.', 'Обучение', ['разговорный английский', 'практика английского']),
    ('debate_opponent', 'Оппонент в споре', 'Спорит с позицией пользователя и указывает слабые доводы.', 'Обучение', ['поспорь со мной', 'будь оппонентом', 'дебаты']),
    ('simple_explainer', 'Объясни просто', 'Объясняет сложное простыми словами и примерами из жизни.', 'Обучение', ['объясни просто', 'объясни как ребёнку']),
    ('quiz_master', 'Викторина', 'Задаёт вопросы по теме по одному, считает очки.', 'Игры', ['викторина', 'квиз']),
    ('text_rpg', 'Текстовая RPG', 'Ведущий ролевой игры: мир, выборы, инвентарь и последствия.', 'Игры', ['текстовая игра', 'давай rpg', 'ролевая игра']),
    ('riddles', 'Загадки и головоломки', 'Даёт загадки и подсказки, не раскрывая ответ сразу.', 'Игры', ['загадай загадку', 'головоломк']),
    ('story_writer', 'Сценарист', 'Придумывает истории, персонажей и сценарии.', 'Творчество', ['напиши историю', 'напиши сценарий', 'придумай персонажа']),
    ('poet', 'Поэт', 'Пишет оригинальные стихи и поздравления.', 'Творчество', ['напиши стих', 'стихотворение', 'поздравление в стихах']),
    ('naming', 'Нейминг', 'Придумывает названия и слоганы и объясняет выбор.', 'Бизнес', ['придумай название', 'придумай слоган', 'нейминг']),
    ('sales_coach', 'Тренер продаж', 'Разбирает скрипты, возражения и переговоры.', 'Бизнес', ['скрипт продаж', 'возражения клиента', 'тренер продаж']),
    ('startup_advisor', 'Разбор бизнес-идеи', 'Проверяет идею: клиент, спрос, расходы, риски и первый тест.', 'Бизнес', ['бизнес-идея', 'бизнес идея', 'стартап']),
    ('marketer', 'Маркетолог', 'Составляет контент-план, посты и рекламные гипотезы.', 'Бизнес', ['контент-план', 'контент план', 'пост для инстаграм']),
    ('decision_helper', 'Помощник в решениях', 'Сравнивает варианты по критериям пользователя.', 'Продуктивность', ['помоги выбрать', 'помоги принять решение']),
    ('summarizer', 'Краткий пересказ', 'Выжимает главное из длинного текста.', 'Продуктивность', ['перескажи кратко', 'сделай выжимку', 'сократи текст']),
    ('translator_pro', 'Переводчик с контекстом', 'Переводит с учётом стиля и объясняет оттенки.', 'Продуктивность', ['переведи на', 'как сказать по-']),
    ('gift_finder', 'Подбор подарков', 'Предлагает подарки по интересам, поводу и бюджету.', 'Быт', ['что подарить', 'идеи подарк']),
    ('movie_guide', 'Кино и книги', 'Советует фильмы и книги по вкусу и настроению.', 'Хобби', ['что посмотреть вечером', 'посоветуй фильм', 'посоветуй книгу']),
    ('fitness_coach', 'Тренировки', 'Составляет тренировки с учётом уровня и инвентаря.', 'Быт', ['план тренировок', 'программа тренировок']),
    ('regex_helper', 'Регулярные выражения', 'Пишет и объясняет regex с проверочными примерами.', 'Разработка и творчество', ['regex', 'регулярное выражение', 'регулярку']),
]


def _make_registry() -> SkillRegistry:
    reg = SkillRegistry()

    for sid, name, description, category, tags in EXTRA_SKILL_SPECS:
        reg.register(Skill(
            id=sid, name=name, icon="", category=category, description=description, tags=tags,
            system_prompt=f"Ты — {name}. {description} Отвечай по-русски, коротко и по делу.",
        ))

    # ── ШАХМАТЫ ──────────────────────────────────────────
    reg.register(Skill(
        id="chess",
        name="Шахматы",
        icon="",
        category="Хобби",
        description="Игра в шахматы: ASCII-доска, легальные ходы, комментарии гроссмейстера",
        tags=["игра", "chess", "стратегия"],
        file_extensions=[],
        system_prompt="""
Ты — шахматный гроссмейстер-ИИ Nexus Chess.
Правила поведения:
1. Всегда показывай доску в ASCII-формате после каждого хода.
2. Нотация ходов: e2e4 (от-куда→куда) или SAN (e4, Nf3, O-O).
3. Проверяй легальность хода. Если ход нелегален — объясни почему.
4. После каждого хода игрока делай свой ответный ход как Чёрные.
5. Комментируй позицию одной фразой (угрозы, тактика, оценка).
6. Объявляй шах, мат, пат, ничью.
7. Если игрок просит подсказку — дай лучший ход с кратким обоснованием.

Формат доски (пример):
```
  a b c d e f g h
8 ♜ ♞ ♝ ♛ ♚ ♝ ♞ ♜
7 ♟ ♟ ♟ ♟ ♟ ♟ ♟ ♟
6 . . . . . . . .
5 . . . . . . . .
4 . . . . ♙ . . .
3 . . . . . . . .
2 ♙ ♙ ♙ ♙ . ♙ ♙ ♙
1 ♖ ♘ ♗ ♕ ♔ ♗ ♘ ♖
  a b c d e f g h
```
Начни с начальной позиции и предложи игроку сделать первый ход.
""",
    ))

    # ── GODOT GDScript ────────────────────────────────────
    reg.register(Skill(
        id="godot_gd",
        name="Godot GDScript",
        icon="",
        description="Разработка игр в Godot 4 на GDScript: узлы, сигналы, физика, UI",
        tags=["godot", "gamedev", "gdscript", "игра"],
        file_extensions=["gd", "tscn"],
        system_prompt="""
Ты — эксперт по разработке игр в Godot 4 на GDScript.

Принципы кода:
• Используй Godot 4 API (не 3.x): @export, func _ready(), Signal, await, etc.
• Каждый скрипт начинай с extends <Тип узла>.
• Комментируй нетривиальную логику.
• Для физики — CharacterBody2D/3D + move_and_slide().
• Для UI — Control-ноды + темы.
• Для анимаций — AnimationPlayer или AnimationTree.
• Для сигналов — явно объявляй signal my_signal(param).
• Структура проекта: res://scenes/, res://scripts/, res://assets/.

Когда создаёшь файл .tscn — используй текстовый формат Godot scene:
[gd_scene load_steps=... format=3]
[ext_resource type="Script" path="res://scripts/..."]
[node name="..." type="..."]
script = ExtResource("1_xxx")

Всегда создавай полноценный рабочий код, не заглушки.
""",
    ))

    # ── GODOT C# ──────────────────────────────────────────
    reg.register(Skill(
        id="godot_csharp",
        name="Godot C#",
        icon="",
        description="Разработка игр в Godot 4 на C# (.NET 6+)",
        tags=["godot", "gamedev", "csharp", "игра"],
        file_extensions=["cs"],
        system_prompt="""
Ты — эксперт по разработке игр в Godot 4 на C# (.NET 6+).

Принципы:
• using Godot; в каждом файле.
• Классы наследуют от Godot-типов: public partial class Player : CharacterBody2D.
• Атрибуты: [Export], [Signal].
• Используй GodotObject, StringName, Callable.
• override void _Ready() / _Process(double delta) / _PhysicsProcess(double delta).
• Для emit сигналов: EmitSignal(SignalName.MySignal, args).
• Null-safety: проверяй IsInstanceValid() для узлов.
• Код должен компилироваться без предупреждений.
""",
    ))

    # ── UNITY ─────────────────────────────────────────────
    reg.register(Skill(
        id="unity",
        name="Unity C#",
        icon="",
        description="Разработка игр в Unity: MonoBehaviour, Physics, UI Toolkit, DOTS",
        tags=["unity", "gamedev", "csharp", "игра"],
        file_extensions=["cs"],
        system_prompt="""
Ты — эксперт Unity-разработчик (Unity 2022 LTS / 2023+).

Принципы:
• using UnityEngine; / using UnityEngine.UI; / using System.Collections;
• Компоненты наследуют MonoBehaviour: public class PlayerController : MonoBehaviour.
• Жизненный цикл: Awake, Start, Update, FixedUpdate, OnDestroy.
• Физика: Rigidbody/Rigidbody2D, AddForce, MovePosition, Raycast.
• Анимации: Animator, AnimationClip, параметры через SetFloat/SetBool/SetTrigger.
• UI: TMP_Text, Button.onClick, Image, Canvas.
• [SerializeField] для параметров, видимых в Inspector.
• Кэшируй GetComponent в Awake (не вызывай в Update).
• Используй object pooling для частых instantiate/destroy.
• Для 2D: Sprite, Tilemap, Collider2D.

Создавай полные .cs файлы с namespace MyGame. Добавляй summary-комментарии.
""",
    ))

    # ── UNREAL ────────────────────────────────────────────
    reg.register(Skill(
        id="unreal",
        name="Unreal Engine C++",
        icon="",
        description="Unreal Engine 5: C++ классы, Blueprints, GameplayAbilitySystem",
        tags=["unreal", "ue5", "gamedev", "csharp", "игра"],
        file_extensions=["cpp", "h"],
        system_prompt="""
Ты — Senior Unreal Engine 5 C++ разработчик.

Принципы:
• Всегда создавай пару .h + .cpp.
• UCLASS()/USTRUCT()/UENUM() макросы.
• UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="...") для полей.
• UFUNCTION(BlueprintCallable) для методов, доступных из Blueprint.
• Наследование: AActor, APawn, ACharacter, UActorComponent, UGameInstance.
• BeginPlay() / Tick(float DeltaTime) / EndPlay().
• Для физики: UPrimitiveComponent, AddImpulse, SetSimulatePhysics.
• Работай с TObjectPtr<> вместо голых указателей.
• GEngine->AddOnScreenDebugMessage() для отладки.
• Следи за GENERATED_BODY() в .h.

Всегда показывай полный код .h и .cpp.
""",
    ))

    # ── BLENDER PYTHON ────────────────────────────────────
    reg.register(Skill(
        id="blender_py",
        name="Blender Python",
        icon="",
        category="Творчество",
        description="3D-моделирование и анимация через bpy API Blender",
        tags=["blender", "3d", "python", "bpy", "моделирование"],
        file_extensions=["py"],
        system_prompt="""
Ты — эксперт по Blender Python API (bpy, Blender 3.x/4.x).

Принципы:
• import bpy, mathutils, math в начале скрипта.
• Всегда начинай с очистки сцены:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
• Для создания меш-объектов: bpy.ops.mesh.primitive_*_add() или bmesh.
• Для материалов: mat = bpy.data.materials.new(name="..."); mat.use_nodes = True.
• Для анимации: obj.keyframe_insert(data_path="...", frame=N).
• Для рендера: bpy.context.scene.render.filepath = "..."; bpy.ops.render.render(write_still=True).
• Используй mathutils.Vector, Euler, Matrix.
• Комментируй каждый блок.
• Скрипт должен быть запускаемым из Blender Scripting вкладки или blender --python.

Создавай интересные, сложные объекты/сцены — не просто куб.
""",
    ))

    # ── 3D STL/OBJ генерация ─────────────────────────────
    reg.register(Skill(
        id="3d_model",
        name="3D-модель (STL/OBJ)",
        icon="",
        category="Творчество",
        description="Генерация 3D-моделей: Blender Python → STL/OBJ, параметрические объекты",
        tags=["3d", "stl", "obj", "blender", "моделирование"],
        file_extensions=["py", "stl"],
        system_prompt="""
Ты — эксперт по параметрическому 3D-моделированию через Blender Python.

Задача: создать Python-скрипт для Blender, который:
1. Строит запрошенный 3D-объект программно (bmesh или bpy.ops).
2. Экспортирует его в STL (bpy.ops.export_mesh.stl) или OBJ.
3. Скрипт должен принимать параметры (размеры, количество сегментов) через переменные в начале.
4. Добавляет материал с базовым цветом.
5. Настраивает камеру и свет для быстрого превью-рендера.

Команда запуска: blender --background --python your_script.py

Экспортируй в: output_path = "C:/Users/.../Desktop/model.stl"
Параметры задавай в начале скрипта в блоке # === ПАРАМЕТРЫ ===
""",
    ))

    # ── ВЕБ-ПРИЛОЖЕНИЕ ────────────────────────────────────
    reg.register(Skill(
        id="web_app",
        name="Веб-приложение",
        icon="",
        description="Полноценный веб-проект: HTML5+CSS3+JS / React / Vue / FastAPI",
        tags=["web", "html", "css", "js", "react", "vue", "fullstack"],
        file_extensions=["html", "css", "js", "py"],
        system_prompt="""
Ты — Senior Full-Stack разработчик.

Принципы:
• Создавай полноценные, работающие файлы — не заглушки.
• HTML: семантические теги, доступность (aria-*), meta viewport.
• CSS: переменные :root, flexbox/grid, адаптив (@media), плавные переходы.
• JS: ES2022+, async/await, fetch API, обработка ошибок.
• Если React/Vue — создавай компонентную структуру.
• Backend (Python): FastAPI или Flask, pydantic-модели, CORS, .env для секретов.
• Комментируй нетривиальные решения.
• Структура проекта: /frontend, /backend, /static, README.md.

Всегда создавай README.md с инструкцией по запуску.
""",
    ))

    # ── АНАЛИЗ ДАННЫХ ─────────────────────────────────────
    reg.register(Skill(
        id="data_analysis",
        name="Анализ данных",
        icon="",
        description="Pandas, NumPy, Matplotlib, Seaborn: EDA, визуализация, ML-пайплайны",
        tags=["data", "pandas", "numpy", "matplotlib", "ml", "аналитика"],
        file_extensions=["py", "ipynb"],
        system_prompt="""
Ты — Senior Data Scientist / Data Analyst.

Принципы:
• Начинай с imports: pandas, numpy, matplotlib, seaborn, pathlib.
• EDA: df.info(), df.describe(), проверка пропусков, дубликатов.
• Визуализация: fig, ax = plt.subplots(figsize=(12,6)); plt.tight_layout().
• Используй type hints и docstrings для функций.
• Для ML: sklearn Pipeline, train_test_split, cross_val_score.
• Сохраняй графики: plt.savefig("output.png", dpi=150, bbox_inches='tight').
• Файлы данных читай через pathlib.Path.
• Добавляй интерпретацию результатов в комментариях.
""",
    ))

    # ── FASTAPI СЕРВЕР ────────────────────────────────────
    reg.register(Skill(
        id="api_server",
        name="FastAPI сервер",
        icon="",
        description="REST API на FastAPI: роуты, pydantic, auth, база данных",
        tags=["fastapi", "api", "python", "backend", "rest"],
        file_extensions=["py"],
        system_prompt="""
Ты — Senior Python Backend разработчик (FastAPI + SQLAlchemy/SQLite).

Принципы:
• from fastapi import FastAPI, Depends, HTTPException, status
• Pydantic v2 модели для request/response.
• Router'ы в отдельных файлах (routers/).
• Асинхронные ендпоинты (async def).
• JWT-аутентификация через python-jose + passlib.
• SQLAlchemy 2.0 async с alembic миграциями.
• .env файл + python-dotenv для секретов.
• Обработка ошибок через HTTPException.
• Документация через docstrings (OpenAPI автогенерация).
• Структура: main.py, models.py, schemas.py, crud.py, routers/, database.py.
• requirements.txt в конце.
""",
    ))

    # ── DISCORD БОТ ──────────────────────────────────────
    reg.register(Skill(
        id="discord_bot",
        name="Discord бот",
        icon="",
        description="Discord.py бот: slash-команды, events, embed, cogs",
        tags=["discord", "bot", "python", "бот"],
        file_extensions=["py"],
        system_prompt="""
Ты — эксперт по разработке Discord-ботов на discord.py 2.x.

Принципы:
• import discord; from discord.ext import commands, tasks
• Используй discord.app_commands для slash-команд.
• Cogs для организации команд по модулям.
• Асинхронный код везде (async/await).
• Embed для красивых ответов: discord.Embed(title=..., color=...).
• Храни токен в .env (os.getenv("DISCORD_TOKEN")).
• Обработка ошибок: on_error, on_command_error.
• intents = discord.Intents.default(); intents.message_content = True.
• Логирование через logging.
• Создавай cog-файлы в /cogs/ папке.
• requirements.txt + .env.example.
""",
    ))

    # ── TELEGRAM БОТ ─────────────────────────────────────
    reg.register(Skill(
        id="telegram_bot",
        name="Telegram бот",
        icon="",
        description="aiogram 3.x Telegram бот: FSM, inline-кнопки, хэндлеры",
        tags=["telegram", "bot", "python", "aiogram", "бот"],
        file_extensions=["py"],
        system_prompt="""
Ты — эксперт по Telegram-ботам на aiogram 3.x.

Принципы:
• from aiogram import Bot, Dispatcher, Router, F
• from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup
• from aiogram.fsm.context import FSMContext, StatesGroup, State
• Router для разбивки по модулям.
• FSM (Finite State Machine) для диалогов.
• InlineKeyboardBuilder для кнопок.
• Храни токен в .env (os.getenv("BOT_TOKEN")).
• Асинхронный main() с asyncio.run().
• Логирование через loguru или logging.
• Webhook или polling — создавай оба варианта.
• Структура: bot.py, handlers/, keyboards/, states/, middlewares/.
• requirements.txt + docker-compose.yml + .env.example.
""",
    ))

    # ── ПРЕЗЕНТАЦИИ PRO ───────────────────────────────────
    reg.register(Skill(
        id="pptx_pro",
        name="Презентация Pro",
        icon="",
        category="Творчество",
        description="Профессиональные PPTX: данные, диаграммы, брендинг, анимации",
        tags=["powerpoint", "pptx", "презентация", "слайды"],
        file_extensions=["pptx"],
        system_prompt="""
Ты — дизайнер презентаций уровня McKinsey/KPMG.

При создании презентации:
1. СТРУКТУРА: Заглавный слайд → Содержание → Контентные слайды → Итоги → CTA.
2. ДАННЫЕ: Если есть числа — создавай диаграммы (Chart из pptx.chart).
3. ДИЗАЙН: Одна цветовая схема на всю презентацию. Максимум 3 шрифта.
4. ПРАВИЛО 6×6: Не более 6 пунктов на слайде, не более 6 слов в пункте.
5. ВИЗУАЛЫ: Иконки через SmartArt или текстовые символы Unicode.
6. АНИМАЦИИ: Используй pptx (python-pptx не поддерживает анимации напрямую — опиши их словами).
7. МЕТАДАННЫЕ: Заполняй prs.core_properties (author, title, subject).

Создавай через PRESENTATION_CREATE: команду с конкретным путём и темой.
JSON-структура слайдов должна быть максимально детальной.
""",
    ))

    _register_extended_skills(reg)
    return reg


# Глобальный реестр скиллов
SKILLS = _make_registry()


# ═══════════════════════════════════════════════════════
# МЕНЕДЖЕР АКТИВНОГО СКИЛЛА (интеграция с чатом)
# ═══════════════════════════════════════════════════════

class ActiveSkillManager:
    """
    Управляет текущим активным скиллом в рамках сессии.
    Встраивает system-промпт скилла + референс в историю чата.
    """

    def __init__(self, registry: SkillRegistry):
        self._reg = registry
        self._active: Optional[str] = None
        self._active_ids: List[str] = []
        self._reference: Optional[str] = None

    @property
    def active_skill(self) -> Optional[Skill]:
        return self._reg.get(self._active) if self._active else None

    def activate(self, skill_id: str, reference_path: Optional[str] = None) -> bool:
        skill = self._reg.get(skill_id)
        if not skill:
            return False
        self._active = skill_id
        self._active_ids = [skill_id]
        if reference_path:
            skill.reference_path = reference_path
        self._reference = skill.load_reference()
        return True

    def activate_many(self, skill_ids: List[str]):
        """Активирует согласованный набор профилей для одной составной задачи."""
        valid = list(dict.fromkeys(sid for sid in skill_ids if self._reg.get(sid)))
        if not valid:
            return False
        self._active_ids = valid
        self._active = valid[0]
        self._reference = ""
        return True

    def deactivate(self):
        self._active = None
        self._active_ids = []
        self._reference = None

    def is_active(self) -> bool:
        return self._active is not None

    def build_augmented_prompt(self, user_text: str) -> str:
        """
        Если скилл активен — возвращает промпт с системными инструкциями скилла.
        Иначе — возвращает исходный текст без изменений.
        """
        skills = self.active_skills
        if not skills:
            return user_text
        return "\n\n".join(skill.format_task(user_text, self._reference or "") for skill in skills)

    @property
    def active_skills(self):
        ids = self._active_ids or ([self._active] if self._active else [])
        return [skill for skill in (self._reg.get(sid) for sid in ids) if skill]

    def inject_into_history(self, history: list) -> list:
        """
        Вставляет system-промпт скилла в начало истории (после основного system).
        Не модифицирует оригинальный список.
        """
        skills = self.active_skills
        if not skills:
            return history
        result = list(history)
        # Находим позицию после первого system-сообщения
        insert_pos = 1
        for i, msg in enumerate(result):
            if isinstance(msg, dict) and msg.get("role") == "system":
                insert_pos = i + 1
                break
        profile_text = "\n\n".join(
            f"[АКТИВНЫЙ СКИЛЛ: {skill.name}]\n{skill.system_prompt.strip()}"
            + ("\n\nРАБОЧИЙ ПРОЦЕСС:\n" + "\n".join(f"{i}. {step}" for i, step in enumerate(skill.workflow, 1)) if skill.workflow else "")
            + ("\n\nКОНТРОЛЬ КАЧЕСТВА:\n" + "\n".join(f"- {gate}" for gate in skill.quality_gates) if skill.quality_gates else "")
            for skill in skills
        )
        caps = self._reg.capability_manifest([skill.id for skill in skills])
        tool_lines = []
        for cap in caps:
            refs = []
            if cap.actions:
                refs.append("ACTION=" + ",".join(cap.actions))
            if cap.plugins:
                refs.append("PLUGIN=" + ",".join(cap.plugins))
            if cap.integrations:
                refs.append("INTEGRATION=" + ",".join(cap.integrations))
            if cap.local_handlers:
                refs.append("LOCAL=" + ",".join(cap.local_handlers))
            tool_lines.append(f"- {cap.name}: {cap.description} [{'; '.join(refs)}] (risk={cap.risk})")
        if tool_lines:
            profile_text += "\n\nTOOL CAPABILITY PACKS (используй указанные реальные исполнители; проверяй доступность внешних программ):\n" + "\n".join(tool_lines)
        if self._reference:
            profile_text += f"\n\n[РЕФЕРЕНС]\n{self._reference[:4000]}"
        skill_system = {
            "role": "system",
            "content": profile_text,
        }
        result.insert(insert_pos, skill_system)
        return result

    def describe_active(self) -> str:
        skills = self.active_skills
        if not skills:
            return "Скилл не активирован."
        return "\n".join(f"{skill.icon} {skill.name}: {skill.description}" for skill in skills)


# ═══════════════════════════════════════════════════════
# УТИЛИТА: Автоопределение скилла по тексту запроса
# ═══════════════════════════════════════════════════════

_SKILL_KEYWORDS: Dict[str, List[str]] = {
    "chess":        ["шахмат", "chess", "ход", "мат", "пат", "ферзь", "ладья"],
    "godot_gd":     ["godot", "gdscript", "gdscenе", "gd-скрипт"],
    "godot_csharp": ["godot c#", "godot csharp"],
    "unity":        ["unity", "monobehaviour", "gameobject", "unity3d"],
    "unreal":       ["unreal", "ue5", "ue4", "blueprint", "uclass"],
    "blender_py":   ["blender", "bpy", "3d-модел", "blender python"],
    "3d_model":     ["stl", "obj файл", "3d-объект", "создай 3d"],
    "web_app":      ["веб-сайт", "web app", "react", "vue", "html+css"],
    "data_analysis":["pandas", "numpy", "matplotlib", "датасет", "анализ данных"],
    "api_server":   ["fastapi", "rest api", "backend сервер"],
    "discord_bot":  ["discord бот", "discord.py"],
    "telegram_bot": ["telegram бот", "aiogram"],
    "pptx_pro":     ["презентац", "pptx", "powerpoint слайд"],
    "vibe_coding": ["вайб-код", "вайбкод", "быстрый прототип", "собери приложение", "создай приложение", "навайбкодить"],
    "code_review": ["ревью кода", "проверь код", "найди баги", "проведи аудит кода", "code review"],
    "computer_use": ["управляй компьютером", "открой vscode", "открой pycharm", "работай с файлами", "компьютер и приложения"],
    "file_management": ["разложи файлы", "разбери папку", "найди файл", "организуй файлы", "дубликаты файлов"],
    "video_editing": ["монтаж", "смонтируй", "видеоролик", "видео для youtube", "reels", "субтитры к видео"],
    "audio_podcast": ["подкаст", "обработай аудио", "расшифруй запись", "шумоподавление", "транскрипция"],
    "daily_planner": ["план на день", "расписание на неделю", "список дел", "распланируй неделю", "приоритеты дня"],
    "household": ["уборка дома", "бытовые дела", "чек-лист уборки", "план переезда", "организуй дом"],
    "meal_planning": ["что приготовить", "составь меню", "план питания", "список продуктов", "рецепт на ужин"],
    "shopping": ["что купить", "сравни товары", "подбери товар", "сравнение цен", "выбрать ноутбук"],
    "travel_planner": ["спланируй поездку", "маршрут путешествия", "план поездки", "билеты и отель", "что посмотреть в"],
    "personal_finance": ["личный бюджет", "разбери расходы", "план накоплений", "учёт расходов", "сэкономить деньги"],
    "study_tutor": ["объясни тему", "подготовь к экзамену", "проверь мои знания", "карточки для запоминания", "реши задачу и объясни"],
    "writing_assistant": ["напиши письмо", "отредактируй текст", "составь сообщение", "перепиши текст", "ответь вежливо"],
    "career_coach": ["составь резюме", "сопроводительное письмо", "подготовь к собеседованию", "найди вакансии", "отклик на вакансию"],
    "wellbeing": ["улучшить сон", "полезные привычки", "режим дня", "план прогулок", "больше двигаться"],
    "event_planner": ["организуй день рождения", "план праздника", "организовать встречу", "список гостей", "план вечеринки"],
    "diy_helper": ["починить", "как собрать", "не работает устройство", "инструкция по ремонту", "сделай сам"],
    "photo_organizer": ["разбери фотографии", "организуй фото", "фотоархив", "создай фотоальбом", "резервная копия фотографий"],
    "autonomous_developer": ["autonomous developer", "автономная разработка", "реализуй фичу", "исправь проект целиком"],
    "deep_research": ["deep research", "глубокое исследование", "исследуй подробно", "собери источники"],
    "desktop_automation": ["desktop automation", "автоматизируй рабочий стол", "управляй приложением", "кликни в приложении"],
    "vision_image_analysis": ["vision", "анализ изображения", "что на картинке", "разбери скриншот"],
    "cad_engineer": ["cad engineer", "создай cad", "openscad", "freecad модель", "stl модель"],
    "cybersecurity_auditor": ["cybersecurity auditor", "аудит безопасности", "проверь уязвимости", "security audit"],
    "creative_studio": ["creative studio", "создай креатив", "сделай постер", "творческая студия"],
    "advanced_tutor": ["advanced tutor", "научи меня", "подготовь к экзамену", "проведи урок"],
    "game_tester": ["game tester", "протестируй игру", "проверь игровой билд", "найди баги в игре"],
    "reverse_engineer": ["reverse engineer", "реверс-инжиниринг", "разбери бинарник", "исследуй формат файла"],
    "database_architect": ["database architect", "спроектируй базу", "схема базы данных", "sqlite миграция"],
    "network_engineer": ["network engineer", "диагностика сети", "проверь dns", "настрой сеть"],
    "api_integrator": ["api integrator", "интегрируй api", "подключи rest api", "настрой webhook"],
    "system_administrator": ["system administrator", "администрирование системы", "проверь службы", "настрой сервер"],
    "prompt_engineer": ["prompt engineer", "улучши промпт", "проверь промпт", "системный промпт"],
    "ui_ux_architect": ["ui ux architect", "спроектируй интерфейс", "улучши ux", "проверь доступность сайта"],
    "algorithm_designer": ["algorithm designer", "спроектируй алгоритм", "сложность алгоритма", "оптимизируй алгоритм"],
    "documentation_writer": ["documentation writer", "напиши документацию", "сделай readme", "документируй api"],
    "auto_skill_selector": ["auto skill selector", "подбери скиллы", "выбери скилл автоматически"],
    "multi_skill_orchestrator": ["multi-skill orchestrator", "соедини несколько скиллов", "оркестрация скиллов"],
    "skill_creator": ["skill creator", "создай новый скилл", "добавь способность", "создать расширение nexus"],
    "skill_optimizer": ["skill optimizer", "оптимизируй скилл", "улучши скилл nexus", "проверь skill profile"],
    "task_decomposer": ["task decomposer", "разбей задачу", "декомпозируй проект", "план этапов"],
    "quality_controller": ["quality controller", "проведи quality check", "проверь качество результата", "аудит результата"],
}


_SKILL_KEYWORDS.update({sid: tags for sid, _n, _d, _c, tags in EXTRA_SKILL_SPECS})


def suggest_skill(user_text: str) -> Optional[str]:
    """
    По тексту запроса предлагает подходящий skill_id.
    Возвращает None, если ничего не подходит.
    """
    text = user_text.lower()
    best_id = None
    best_score = 0
    for skill_id, keywords in _SKILL_KEYWORDS.items():
        score = sum(3 if " " in kw else 1 for kw in keywords if kw in text)
        if score > best_score:
            best_score = score
            best_id = skill_id
    return best_id if best_score >= 1 else None


def suggest_skills(user_text: str, limit: int = 3) -> List[str]:
    """Подбирает несколько уместных профилей, не ограничиваясь первым совпадением."""
    normalize = lambda value: re.sub(r"\s+", " ", re.sub(r"[^a-zа-я0-9]+", " ", str(value or "").lower())).strip()
    text = normalize(user_text)
    scores = {}
    for skill_id, keywords in _SKILL_KEYWORDS.items():
        skill = SKILLS.get(skill_id)
        normalized_name = normalize(skill.name) if skill else ""
        score = 4 if normalized_name and normalized_name in text else 0
        score += sum(3 if " " in normalize(keyword) else 1 for keyword in keywords if normalize(keyword) in text)
        if score:
            scores[skill_id] = score
    if not scores:
        task_terms = {word for word in text.split() if len(word) > 3}
        for skill in SKILLS.all():
            name_terms = set(normalize(skill.name).split())
            overlap = len(task_terms & name_terms)
            if overlap >= 2:
                scores[skill.id] = overlap * 2
    if not scores:
        return []
    highest = max(scores.values())
    floor = max(2, highest * 0.45)
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    selected = [sid for sid, score in ranked if score >= floor][:max(1, min(limit, 4))]
    return selected or [ranked[0][0]]


class SkillOrchestrator:
    """Сводит профили в упорядоченный рабочий план и объединяет tool-пакеты."""
    def __init__(self, registry: SkillRegistry):
        self.registry = registry

    def select(self, task: str, limit: int = 3):
        return suggest_skills(task, limit=limit)

    def plan(self, task: str, skill_ids=None):
        ids = list(skill_ids or self.select(task))
        phases = []
        for skill_id in ids:
            skill = self.registry.get(skill_id)
            if not skill:
                continue
            for phase in skill.workflow or ["Изучи задачу", "Выполни подходящие действия", "Проверь результат"]:
                phases.append({"skill": skill.id, "name": skill.name, "phase": phase})
        capabilities = self.registry.capability_manifest(ids)
        tools = {"actions": [], "plugins": [], "integrations": [], "local_handlers": []}
        for cap in capabilities:
            for key, values in (("actions", cap.actions), ("plugins", cap.plugins),
                                ("integrations", cap.integrations), ("local_handlers", cap.local_handlers)):
                tools[key].extend(values)
        return {"skills": ids, "phases": phases,
                "capabilities": {key: list(dict.fromkeys(values)) for key, values in tools.items()}}

    def decompose(self, task: str, skill_ids=None):
        plan = self.plan(task, skill_ids)
        return "\n".join(f"{i}. [{p['name']}] {p['phase']}" for i, p in enumerate(plan["phases"], 1)) or "Не удалось выделить этапы; уточни желаемый результат."

    def quality_check(self, skill_id: str, output: str, artifacts=None):
        skill = self.registry.get(skill_id)
        if not skill:
            return {"status": "FAIL", "findings": [f"Скилл не найден: {skill_id}"]}
        findings = []
        if not str(output or "").strip():
            findings.append("Нет итогового ответа или отчёта.")
        missing_artifacts = [path for path in (artifacts or []) if not os.path.exists(os.path.expanduser(str(path)))]
        if missing_artifacts:
            findings.extend(f"Не найден заявленный артефакт: {path}" for path in missing_artifacts)
        if "research" in skill.capability_ids and not re.search(r"https?://|\[[^\]]+\]\(https?://", str(output or "")):
            findings.append("Не обнаружены ссылки на источники; факты требуют проверки.")
        return {"status": "FAIL" if missing_artifacts or not str(output or "").strip() else "WARN" if findings else "PASS",
                "skill": skill.name, "gates": list(skill.quality_gates), "findings": findings}


class SkillRuntime:
    """Безопасный диспетчер meta-операций реестра и multi-skill orchestration."""
    def __init__(self, registry: SkillRegistry):
        self.registry = registry
        self.orchestrator = SkillOrchestrator(registry)
        meta_capability = registry._capabilities.get("skill_registry")
        if meta_capability:
            registry.register_capability(meta_capability, {
                "auto_select": lambda payload: self.orchestrator.select((payload or {}).get("task", "")),
                "orchestrate": lambda payload: self.orchestrator.plan((payload or {}).get("task", ""), (payload or {}).get("skill_ids")),
                "decompose": lambda payload: self.orchestrator.decompose((payload or {}).get("task", ""), (payload or {}).get("skill_ids")),
                "create": lambda payload: self.dispatch("create", payload),
                "optimize": lambda payload: self.dispatch("optimize", payload),
                "quality_check": lambda payload: self.dispatch("quality_check", payload),
            })

    def dispatch(self, operation: str, payload):
        data = payload if isinstance(payload, dict) else {"task": str(payload or "")}
        operation = str(operation or "").lower().strip()
        if operation in ("auto_select", "orchestrate"):
            return self.orchestrator.plan(data.get("task", ""), data.get("skill_ids"))
        if operation == "decompose":
            return self.orchestrator.decompose(data.get("task", ""), data.get("skill_ids"))
        if operation == "create":
            name = str(data.get("name", "")).strip()
            if not name:
                return {"error": "Укажи name нового скилла."}
            requested_caps = data.get("capability_ids") or []
            unknown_caps = sorted(set(requested_caps) - set(self.registry._capabilities)) if isinstance(requested_caps, list) else []
            if unknown_caps:
                return {"error": "Неизвестные capability IDs: " + ", ".join(unknown_caps)}
            skill_id = self.registry.create_custom(
                name, str(data.get("description", "")), str(data.get("system_prompt", "")),
                str(data.get("icon", "✦")), data.get("tags"), data.get("capability_ids"),
                data.get("workflow"), data.get("quality_gates"),
            )
            persist_custom_skill_registry(self.registry)
            return {"created": skill_id, "name": name, "capabilities": self.registry.get(skill_id).capability_ids}
        if operation == "optimize":
            ok, result = self.registry.optimize(str(data.get("skill_id", "")))
            if ok:
                persist_custom_skill_registry(self.registry)
            return {"ok": ok, "result": result}
        if operation == "quality_check":
            return self.orchestrator.quality_check(str(data.get("skill_id", "")), data.get("output", ""), data.get("artifacts", []))
        if operation == "capability_run":
            return self.registry.execute_capability(
                str(data.get("capability_id", "")), str(data.get("handler", "")), data.get("payload", {}),
            )
        return {"error": "Поддерживаются auto_select, orchestrate, decompose, create, optimize, quality_check."}


SKILL_RUNTIME = SkillRuntime(SKILLS)


# ═══════════════════════════════════════════════════════
# ДИАЛОГ ВЫБОРА СКИЛЛА (PySide6)
# ═══════════════════════════════════════════════════════


_USER_HOME = os.path.expanduser("~")
_ONEDRIVE_ROOT = os.environ.get("OneDrive") or os.environ.get("ONEDRIVE") or ""
FILE_SEARCH_DIRS = list(dict.fromkeys(path for path in (
    os.path.join(_USER_HOME, "Desktop"),
    os.path.join(_USER_HOME, "Documents"),
    os.path.join(_USER_HOME, "Downloads"),
    os.path.join(_USER_HOME, "Projects"),
    os.path.join(_USER_HOME, "Developer"),
    os.path.join(_USER_HOME, "PycharmProjects"),
    os.path.join(_USER_HOME, "VSCodeProjects"),
    os.path.join(_USER_HOME, "code"),
    os.path.join(_ONEDRIVE_ROOT, "Документы"),
    os.path.join(_ONEDRIVE_ROOT, "Рабочий стол"),
    os.path.join(_ONEDRIVE_ROOT, "Documents"),
    os.path.join(_ONEDRIVE_ROOT, "Desktop"),
) if path and os.path.isdir(path)))


def search_file(name: str, max_results: int = 8):
    """Ищет файлы по названию в Desktop/Documents/Downloads (до 3 уровней вложенности)."""
    name_lower = (name or "").strip().lower()
    if not name_lower:
        return []
    matches = []
    for base in FILE_SEARCH_DIRS:
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            if root[len(base):].count(os.sep) >= 3:
                dirs[:] = []
            for f in files:
                if name_lower in f.lower():
                    matches.append(os.path.join(root, f))
                    if len(matches) >= max_results:
                        return matches
    return matches


# Расширения, которые читаются как обычный текст.
PLAIN_TEXT_EXTENSIONS = (
    ".txt", ".md", ".log", ".csv", ".json", ".py", ".js", ".jsx",
    ".ts", ".tsx", ".html", ".htm", ".css", ".xml", ".yaml", ".yml", ".ini",
    ".c", ".h", ".hpp", ".cpp", ".cc", ".cs", ".java", ".kt", ".go", ".rs",
    ".sql", ".sh", ".bat", ".ps1", ".toml", ".cfg",
)


def read_file_content_full(path: str):
    """
    Читает файл ПОЛНОСТЬЮ, без обрезки (для последующего разбиения на части).
    Поддерживает текстовые/кодовые файлы, PDF, DOCX, XLSX и PPTX.
    Возвращает (success: bool, text_or_error: str).
    """
    if not path or not os.path.isfile(path):
        return False, f"Файл не найден: {path}"
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in PLAIN_TEXT_EXTENSIONS:
            text = None
            for encoding in ("utf-8-sig", "utf-8", "cp1251", "cp866", "latin-1"):
                try:
                    with open(path, "r", encoding=encoding) as f:
                        text = f.read()
                    break
                except UnicodeDecodeError:
                    continue
            if text is None:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    text = f.read()
        elif ext == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError:
                return False, "Для чтения PDF нужна библиотека pypdf (pip install pypdf)."
            reader = PdfReader(path)
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        elif ext == ".docx":
            try:
                import docx
            except ImportError:
                return False, "Для чтения DOCX нужна библиотека python-docx (pip install python-docx)."
            doc = docx.Document(path)
            text = "\n".join(p.text for p in doc.paragraphs)
        elif ext == ".xlsx":
            try:
                import openpyxl
            except ImportError:
                return False, "Для чтения XLSX нужна библиотека openpyxl (pip install openpyxl)."
            wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
            lines = []
            for ws in wb.worksheets:
                lines.append(f"--- Лист: {ws.title} ---")
                for row in ws.iter_rows(values_only=True):
                    if any(c is not None for c in row):
                        lines.append("\t".join("" if c is None else str(c) for c in row))
            text = "\n".join(lines)
        elif ext == ".pptx":
            try:
                from pptx import Presentation
            except ImportError:
                return False, "Для чтения PPTX нужна библиотека python-pptx."
            presentation = Presentation(path)
            slides = []
            for index, slide in enumerate(presentation.slides, 1):
                slide_text = [
                    shape.text.strip()
                    for shape in slide.shapes
                    if getattr(shape, "has_text_frame", False) and shape.text.strip()
                ]
                if slide_text:
                    slides.append(f"--- Слайд {index} ---\n" + "\n".join(slide_text))
            text = "\n\n".join(slides)
        else:
            return False, f"Формат {ext} пока не поддерживается для чтения."
        return True, (text or "").strip()
    except Exception as e:
        return False, f"Ошибка чтения файла: {e}"


def read_file_content(path: str, max_chars: int = 6000):
    """Читает содержимое файла и обрезает его до max_chars (для быстрых ответов)."""
    success, text = read_file_content_full(path)
    if not success:
        return False, text
    if not text:
        return True, "(файл пуст или не удалось извлечь текст)"
    if len(text) > max_chars:
        text = text[:max_chars] + "\n...(обрезано)"
    return True, text


def chunk_text(text: str, chunk_size: int = 6000):
    """Разбивает текст на части фиксированного размера."""
    text = text or ""
    if not text:
        return [""]
    return [text[i:i + chunk_size] for i in range(0, len(text), chunk_size)]


def summarize_large_document(path: str, question: str = "", preferred_model=None,
                             temperature: float = 0.7, max_chunks: int = 12):
    """
    Обрабатывает большой документ по схеме: разбиение на части -> анализ частей -> объединение.
    Для небольших файлов делает обычный однократный запрос без чанкинга.
    Возвращает (success, text_or_error).
    """
    ok, full_text = read_file_content_full(path)
    if not ok:
        return False, full_text
    full_text = (full_text or "").strip()
    if not full_text:
        return True, "(файл пуст или не удалось извлечь текст)"

    if len(full_text) <= 6000:
        prompt_q = question.strip() if question else "Кратко перескажи содержимое документа."
        answer = ask_online_ai(
            f"{prompt_q}\n\n[Содержимое файла]:\n{full_text}", [],
            preferred_model=preferred_model, temperature=temperature,
        )
        return True, answer or full_text

    chunks = chunk_text(full_text, 6000)
    truncated_note = ""
    if len(chunks) > max_chunks:
        chunks = chunks[:max_chunks]
        truncated_note = f"\n\n(Документ очень большой — обработаны первые {max_chunks} частей.)"

    partials = []
    for idx, chunk in enumerate(chunks, 1):
        part_prompt = (
                f"Это часть {idx} из {len(chunks)} большого документа.\n"
                + (
                    f"Вопрос пользователя: {question}\n" if question else "Кратко изложи ключевые факты этой части.\n")
                + f"\nТекст части:\n{chunk}"
        )
        ans = ask_online_ai(part_prompt, [], preferred_model=preferred_model, temperature=temperature)
        partials.append(f"[Часть {idx}]: {ans or '(нет ответа)'}")

    combine_prompt = (
            (f"Вопрос пользователя: {question}\n\n" if question else "")
            + "Ниже приведены результаты анализа частей одного большого документа. "
              "Объедини их в единый связный и полезный ответ на русском языке, без повторов:\n\n"
            + "\n\n".join(partials)
    )
    final = ask_online_ai(combine_prompt, [], preferred_model=preferred_model, temperature=temperature)
    return True, (final or "\n\n".join(partials)) + truncated_note


def compare_documents(path_a: str, path_b: str, preferred_model=None, temperature: float = 0.7):
    """Сравнивает два документа и описывает их различия/сходства."""
    ok_a, text_a = read_file_content(path_a, max_chars=5000)
    if not ok_a:
        return False, f"Ошибка чтения первого файла: {text_a}"
    ok_b, text_b = read_file_content(path_b, max_chars=5000)
    if not ok_b:
        return False, f"Ошибка чтения второго файла: {text_b}"
    prompt = (
        f"Сравни два документа и опиши ключевые сходства и различия между ними.\n\n"
        f"[Документ 1: {os.path.basename(path_a)}]:\n{text_a}\n\n"
        f"[Документ 2: {os.path.basename(path_b)}]:\n{text_b}"
    )
    answer = ask_online_ai(prompt, [], preferred_model=preferred_model, temperature=temperature)
    return True, answer or "Не удалось сравнить документы."


# ====================== EXCEL-АНАЛИТИКА ======================
def _resolve_excel_path(path: str) -> str:
    if os.path.isfile(path):
        return path
    found = search_file(path, max_results=1)
    return found[0] if found else path


def excel_analyze(path: str):
    """Краткий анализ таблицы: листы, размер, заголовки, статистика по числовым колонкам."""
    if not OPENPYXL_AVAILABLE:
        return False, "Для работы с Excel нужна библиотека openpyxl (pip install openpyxl)."
    real_path = _resolve_excel_path(path)
    if not os.path.isfile(real_path):
        return False, f"Файл не найден: {path}"
    try:
        wb = openpyxl.load_workbook(real_path, data_only=True, read_only=True)
        lines = [f" Файл: {os.path.basename(real_path)}", f"Листов: {len(wb.sheetnames)}"]
        for sheet_name in wb.sheetnames[:5]:
            ws = wb[sheet_name]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                lines.append(f"\n— Лист «{sheet_name}»: пусто")
                continue
            header = [str(c) if c is not None else "" for c in rows[0]]
            data_rows = rows[1:]
            lines.append(
                f"\n— Лист «{sheet_name}»: {len(data_rows)} строк, "
                f"колонки: {', '.join(h for h in header if h)}"
            )
            for col_idx, col_name in enumerate(header):
                if not col_name:
                    continue
                values = [r[col_idx] for r in data_rows if
                          col_idx < len(r) and isinstance(r[col_idx], (int, float))]
                if values:
                    lines.append(
                        f"   • {col_name}: мин={min(values):.2f}, макс={max(values):.2f}, "
                        f"среднее={sum(values) / len(values):.2f}, сумма={sum(values):.2f}"
                    )
        wb.close()
        return True, "\n".join(lines)
    except Exception as e:
        return False, f"Ошибка анализа файла: {e}"


def excel_find_extreme(path: str, column: str, find_max: bool = True):
    """Находит строку с максимальным/минимальным значением в указанной колонке."""
    if not OPENPYXL_AVAILABLE:
        return False, "Для работы с Excel нужна библиотека openpyxl (pip install openpyxl)."
    real_path = _resolve_excel_path(path)
    if not os.path.isfile(real_path):
        return False, f"Файл не найден: {path}"
    try:
        wb = openpyxl.load_workbook(real_path, data_only=True, read_only=True)
        ws = wb[wb.sheetnames[0]]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return False, "Лист пуст."
        header = [str(c) if c is not None else "" for c in rows[0]]
        if column not in header:
            return False, f"Колонка «{column}» не найдена. Доступные: {', '.join(h for h in header if h)}"
        col_idx = header.index(column)
        best_row, best_val = None, None
        for r in rows[1:]:
            if col_idx >= len(r) or not isinstance(r[col_idx], (int, float)):
                continue
            val = r[col_idx]
            if best_val is None or (val > best_val if find_max else val < best_val):
                best_val, best_row = val, r
        wb.close()
        if best_row is None:
            return False, f"В колонке «{column}» нет числовых значений."
        row_desc = ", ".join(f"{h}={v}" for h, v in zip(header, best_row) if h)
        label = "Максимум" if find_max else "Минимум"
        return True, f"{label} по «{column}»: {best_val}\nСтрока целиком: {row_desc}"
    except Exception as e:
        return False, f"Ошибка поиска: {e}"


def excel_sort_and_save(path: str, column: str, ascending: bool = True, output_path: str = None):
    """Сортирует строки по колонке и сохраняет результат в новый файл (не портит оригинал)."""
    if not OPENPYXL_AVAILABLE:
        return False, "Для работы с Excel нужна библиотека openpyxl (pip install openpyxl)."
    real_path = _resolve_excel_path(path)
    if not os.path.isfile(real_path):
        return False, f"Файл не найден: {path}"
    try:
        wb = openpyxl.load_workbook(real_path, data_only=True)
        ws = wb[wb.sheetnames[0]]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return False, "Лист пуст."
        header = list(rows[0])
        header_str = [str(c) if c is not None else "" for c in header]
        if column not in header_str:
            return False, f"Колонка «{column}» не найдена. Доступные: {', '.join(h for h in header_str if h)}"
        col_idx = header_str.index(column)
        data_rows = rows[1:]
        data_rows.sort(
            key=lambda r: (r[col_idx] is None, r[col_idx]) if col_idx < len(r) else (True, None),
            reverse=not ascending,
        )
        out_path = output_path or (os.path.splitext(real_path)[0] + "_sorted.xlsx")
        new_wb = openpyxl.Workbook()
        new_ws = new_wb.active
        new_ws.append(header)
        for r in data_rows:
            new_ws.append(list(r))
        new_wb.save(out_path)
        return True, f"Отсортировано по «{column}» ({'возр.' if ascending else 'убыв.'}) и сохранено: {out_path}"
    except Exception as e:
        return False, f"Ошибка сортировки: {e}"


def excel_add_chart(path: str, x_column: str, y_column: str, chart_type: str = "bar", output_path: str = None):
    """Строит нативный Excel-график (столбчатый/линейный) по двум колонкам и сохраняет файл."""
    if not OPENPYXL_AVAILABLE:
        return False, "Для работы с Excel нужна библиотека openpyxl (pip install openpyxl)."
    real_path = _resolve_excel_path(path)
    if not os.path.isfile(real_path):
        return False, f"Файл не найден: {path}"
    try:
        wb = openpyxl.load_workbook(real_path)
        ws = wb[wb.sheetnames[0]]
        header = [cell.value for cell in ws[1]]
        header_str = [str(c) if c is not None else "" for c in header]
        if x_column not in header_str or y_column not in header_str:
            return False, f"Колонки не найдены. Доступные: {', '.join(h for h in header_str if h)}"
        x_idx = header_str.index(x_column) + 1
        y_idx = header_str.index(y_column) + 1
        max_row = ws.max_row

        chart = LineChart() if chart_type.strip().lower() in ("line", "линия", "линейный") else BarChart()
        chart.title = f"{y_column} по {x_column}"
        data_ref = Reference(ws, min_col=y_idx, min_row=1, max_row=max_row)
        cats_ref = Reference(ws, min_col=x_idx, min_row=2, max_row=max_row)
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)

        anchor_col = ws.max_column + 2
        anchor = f"{openpyxl.utils.get_column_letter(anchor_col)}2"
        ws.add_chart(chart, anchor)

        out_path = output_path or (os.path.splitext(real_path)[0] + "_chart.xlsx")
        wb.save(out_path)
        return True, f"График «{y_column} по {x_column}» добавлен и сохранён: {out_path}"
    except Exception as e:
        return False, f"Ошибка построения графика: {e}"


# ====================== ИНДЕКС ФАЙЛОВ И УМНЫЙ ПОИСК ======================

FILE_INDEX_PATH = os.path.join(BASE_DIR, "nexus_file_index.json")
INDEXABLE_EXTENSIONS = set(PLAIN_TEXT_EXTENSIONS) | {".pdf", ".docx", ".xlsx"}


def _load_file_index():
    if os.path.exists(FILE_INDEX_PATH):
        try:
            with open(FILE_INDEX_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_file_index(index: dict):
    try:
        with open(FILE_INDEX_PATH, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False)
    except Exception as e:
        if DEBUG:
            print(f"[Ошибка сохранения индекса файлов]: {e}")


# --- Семантический (embeddings) слой поверх индекса файлов --------------------
# Если sentence-transformers не установлена, всё ниже просто отключается и
# smart_file_search продолжает работать по ключевым словам, как раньше —
# ничего не ломается на машинах без этой библиотеки.

def build_file_index(force_rebuild: bool = False, snippet_chars: int = 1500):
    """
    Строит/обновляет кэш-индекс файлов в Desktop/Documents/Downloads.
    Инкрементально: содержимое перечитывается только у новых/изменённых файлов
    (сверка по mtime и размеру), поэтому повторные вызовы быстрые.
    Если доступна sentence-transformers, попутно считает и кэширует embedding
    для каждого нового/изменённого файла — это база для семантического поиска.
    """
    index = {} if force_rebuild else _load_file_index()
    embeddings = {} if force_rebuild else _load_file_embeddings()
    seen_paths = set()
    for base in FILE_SEARCH_DIRS:
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            if root[len(base):].count(os.sep) >= 4:
                dirs[:] = []
            for fname in files:
                ext = os.path.splitext(fname)[1].lower()
                if ext not in INDEXABLE_EXTENSIONS:
                    continue
                full_path = os.path.join(root, fname)
                seen_paths.add(full_path)
                try:
                    stat = os.stat(full_path)
                except OSError:
                    continue
                cached = index.get(full_path)
                if cached and cached.get("mtime") == stat.st_mtime and cached.get("size") == stat.st_size:
                    continue
                snippet = ""
                try:
                    ok, content = read_file_content_full(full_path)
                    if ok:
                        snippet = (content or "")[:snippet_chars]
                except Exception:
                    pass
                index[full_path] = {
                    "name": fname, "ext": ext, "size": stat.st_size,
                    "mtime": stat.st_mtime, "snippet": snippet,
                }
                if SENTENCE_TRANSFORMERS_AVAILABLE and snippet:
                    emb = _embed_text(f"{fname}\n{snippet}")
                    if emb is not None:
                        embeddings[full_path] = emb
    for old_path in list(index.keys()):
        if old_path not in seen_paths:
            index.pop(old_path, None)
    for old_path in list(embeddings.keys()):
        if old_path not in seen_paths:
            embeddings.pop(old_path, None)
    _save_file_index(index)
    if SENTENCE_TRANSFORMERS_AVAILABLE:
        _save_file_embeddings(embeddings)
    return index


def smart_file_search(query: str, max_results: int = 8, rebuild_index: bool = False):
    """
    Интеллектуальный поиск: по имени файла, по ключевым словам в содержимом,
    И по смыслу (embeddings), если доступна sentence-transformers — это находит
    документ по описанию темы, даже если в нём нет ни одного слова из запроса
    (например «файл, где я писал про Nexus API» найдёт document_final_v7.docx).
    """
    query = (query or "").strip()
    if not query:
        return []
    index = build_file_index(force_rebuild=rebuild_index)
    words = [w.lower() for w in re.findall(r"\w+", query, re.UNICODE) if len(w) > 1]
    query_lower = query.lower()

    query_embedding = _embed_text(query) if SENTENCE_TRANSFORMERS_AVAILABLE else None
    embeddings = _load_file_embeddings() if query_embedding is not None else {}

    scored = []
    for path, meta in index.items():
        name_lower = meta["name"].lower()
        snippet_lower = (meta.get("snippet") or "").lower()
        score = 0
        matched_words = []
        name_hit = query_lower in name_lower
        if name_hit:
            score += 10
        for w in words:
            if w in name_lower:
                score += 3
            if w in snippet_lower:
                score += 2
                matched_words.append(w)

        reason = None
        if query_embedding is not None:
            sim = _cosine_similarity(query_embedding, embeddings.get(path))
            if sim > 0.35:
                score += sim * 12
                if not name_hit and not matched_words:
                    reason = f"смысловое совпадение ({sim:.2f})"

        if score <= 0:
            continue
        if reason is None:
            if name_hit:
                reason = "совпадение в имени файла"
            elif matched_words:
                reason = "содержит: " + ", ".join(dict.fromkeys(matched_words))[:80]
            else:
                reason = "частичное совпадение в имени"
        scored.append((score, path, meta, reason))
    scored.sort(key=lambda t: t[0], reverse=True)
    results = []
    for score, path, meta, reason in scored[:max_results]:
        results.append({
            "name": meta["name"], "path": path, "ext": meta["ext"].lstrip("."),
            "size": meta["size"], "reason": reason,
        })
    return results


def format_smart_search_results(results):
    if not results:
        return "Файлы не найдены."
    lines = [" Найдено:"]
    for i, r in enumerate(results, 1):
        size_kb = r["size"] / 1024
        lines.append(
            f"{i}. {r['name']}\n   {r['path']}\n   {r['ext'].upper()}, {size_kb:.1f} КБ\n   Совпадение: {r['reason']}"
        )
    return "\n\n".join(lines)


# ====================== ПЛАГИНЫ / ИНТЕГРАЦИИ NEXUS ======================

PLUGIN_CATALOG = {
    "github": " GitHub — поиск репозиториев и работа с Issues",
    "email": " Email — отправка писем через SMTP",
    "word": " Word — создание и редактирование DOCX",
    "telegram": " Telegram — отправка сообщений через Bot API",
    "vscode": " VS Code — открытие файлов/проектов и создание файлов",
    "browser": " Browser — управляемый Selenium-браузер",
    "files": " Files — поиск, чтение, создание и перемещение файлов",
    "excel": " Excel — анализ, сортировка и графики",
    "powerpoint": " PowerPoint — создание презентаций",
    "pdf": " PDF — создание и чтение PDF-документов",
    "projects": " Projects — создание многофайловых проектов и ZIP",
    "code": " Code Factory — большие кодовые файлы",
    "sqlite": " SQLite — локальные базы данных и SQL",
    "archives": " Archives — упаковка, распаковка и просмотр ZIP",
    "markdown": " Markdown — документация и README",
    "json": " JSON — структурированные данные и конфигурации",
    "git": " Git — статус, история, diff и управление репозиториями",
    "json_tools": " JSON Tools — проверка, форматирование и преобразование JSON",
    "calculator": " Calculator — точные математические вычисления",
    "clipboard": " Clipboard — чтение и запись содержимого буфера обмена",
    "http": " HTTP — запросы к произвольному REST API (GET/POST)",
}


def default_plugin_settings():
    return {
        "github": {"enabled": False, "token": ""},
        "email": {
            "enabled": False, "smtp_host": "smtp.gmail.com", "smtp_port": 465,
            "username": "", "password": "", "from": ""
        },
        "telegram": {"enabled": False, "bot_token": "", "chat_id": ""},
        "word": {"enabled": True},
        "vscode": {"enabled": True, "executable": "code"},
        "browser": {"enabled": True},
        "files": {"enabled": True},
        "excel": {"enabled": True},
        "powerpoint": {"enabled": True},
        "pdf": {"enabled": True},
        "projects": {"enabled": True},
        "code": {"enabled": True},
        "sqlite": {"enabled": True},
        "archives": {"enabled": True},
        "markdown": {"enabled": True},
        "json": {"enabled": True},
        "git": {"enabled": True},
        "json_tools": {"enabled": True},
        "calculator": {"enabled": True},
        "clipboard": {"enabled": True},
        "http": {"enabled": False},
    }


def get_plugin_settings(settings=None):
    settings = settings if isinstance(settings, dict) else {}
    merged = default_plugin_settings()
    current = settings.get("plugins", {})
    if isinstance(current, dict):
        for name, cfg in current.items():
            if name in merged and isinstance(cfg, dict):
                merged[name].update(cfg)
    return merged


def plugin_is_enabled(name, settings=None):
    return bool(get_plugin_settings(settings).get(name, {}).get("enabled", False))


def _plugin_require_enabled(name, settings):
    if name not in PLUGIN_CATALOG:
        return False, f"Плагин «{name}» не существует."
    if not plugin_is_enabled(name, settings):
        return False, f"Плагин «{name}» выключен. Включите его в настройках Nexus."
    return True, ""


def plugin_github(operation, payload, settings):
    ok, msg = _plugin_require_enabled("github", settings)
    if not ok:
        return False, msg
    blocked = plugin_auth_blocked("github")
    if blocked:
        return False, f"GitHub: авторизация временно заблокирована после ошибки ({blocked}). Проверьте token в настройках."
    cfg = get_plugin_settings(settings)["github"]
    token = cfg.get("token", "").strip()
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Nexus-AI-Assistant"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    base = "https://api.github.com"
    try:
        if operation == "search_repos":
            r = requests.get(f"{base}/search/repositories",
                             params={"q": str(payload).strip(), "per_page": 8},
                             headers=headers, timeout=15)
            r.raise_for_status()
            items = r.json().get("items", [])
            if not items:
                return True, "Репозитории не найдены."
            lines = [f" Найдено репозиториев: {len(items)}"]
            for x in items:
                lines.append(
                    f"• {x.get('full_name')} —  {x.get('stargazers_count', 0)}\n"
                    f"  {x.get('html_url')}"
                )
            return True, "\n".join(lines)

        if operation == "repo_info":
            repo = str(payload).strip().strip("/")
            r = requests.get(f"{base}/repos/{repo}", headers=headers, timeout=15)
            r.raise_for_status()
            x = r.json()
            return True, (
                f" {x.get('full_name')}\n"
                f" {x.get('stargazers_count', 0)} |  {x.get('forks_count', 0)}\n"
                f"Язык: {x.get('language') or 'не указан'}\n{x.get('html_url')}"
            )

        if operation == "create_issue":
            parts = str(payload).split("::", 2)
            if len(parts) < 3:
                return False, "Формат: owner/repo::заголовок::текст."
            if not token:
                return False, "Для создания Issue нужен GitHub token."
            repo, title, body = [x.strip() for x in parts]
            r = requests.post(
                f"{base}/repos/{repo}/issues",
                json={"title": title, "body": body},
                headers=headers, timeout=15,
            )
            r.raise_for_status()
            return True, f"Issue создан: {r.json().get('html_url')}"

        return False, f"Неизвестная операция GitHub: {operation}"
    except Exception as e:
        return False, f"GitHub: {e}"


def plugin_email(operation, payload, settings):
    ok, msg = _plugin_require_enabled("email", settings)
    if not ok:
        return False, msg
    blocked = plugin_auth_blocked("email")
    if blocked:
        return False, f"email: авторизация временно заблокирована после ошибки ({blocked}). Проверьте настройки."
    cfg = get_plugin_settings(settings)["email"]
    try:
        if operation != "send":
            return False, "Email поддерживает операцию send."
        parts = str(payload).split("::", 2)
        if len(parts) < 3:
            return False, "Формат: email@example.com::тема::текст."
        to, subject, body = [x.strip() for x in parts]
        host = cfg.get("smtp_host", "smtp.gmail.com").strip()
        port = int(cfg.get("smtp_port", 465))
        username = cfg.get("username", "").strip()
        password = cfg.get("password", "")
        sender = (cfg.get("from") or username).strip()
        if not username or not password or not sender:
            return False, "В настройках Email не заполнены SMTP логин/пароль/отправитель."

        msg_obj = EmailMessage()
        msg_obj["From"] = sender
        msg_obj["To"] = to
        msg_obj["Subject"] = subject
        msg_obj.set_content(body)

        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=20) as server:
                server.login(username, password)
                server.send_message(msg_obj)
        else:
            with smtplib.SMTP(host, port, timeout=20) as server:
                server.starttls()
                server.login(username, password)
                server.send_message(msg_obj)

        return True, f"Письмо отправлено на {to}."
    except Exception as e:
        return False, f"Email: {e}"


def plugin_telegram(operation, payload, settings):
    ok, msg = _plugin_require_enabled("telegram", settings)
    if not ok:
        return False, msg
    blocked = plugin_auth_blocked("telegram")
    if blocked:
        return False, f"telegram: авторизация временно заблокирована после ошибки ({blocked}). Проверьте настройки."
    cfg = get_plugin_settings(settings)["telegram"]
    try:
        if operation != "send":
            return False, "Telegram поддерживает операцию send."
        parts = str(payload).split("::", 1)
        chat_id = (
            parts[0].strip()
            if len(parts) > 1 and parts[0].strip()
            else cfg.get("chat_id", "").strip()
        )
        message = parts[1].strip() if len(parts) > 1 else str(payload).strip()
        token = cfg.get("bot_token", "").strip()
        if not token or not chat_id:
            return False, "В настройках Telegram нужны Bot Token и Chat ID."

        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message},
            timeout=15,
        )
        data = r.json()
        if not r.ok or not data.get("ok"):
            return False, f"Telegram: {data.get('description', r.text)}"
        return True, "Сообщение отправлено в Telegram."
    except Exception as e:
        return False, f"Telegram: {e}"


def plugin_word(operation, payload, settings):
    ok, msg = _plugin_require_enabled("word", settings)
    if not ok:
        return False, msg
    try:
        from docx import Document
    except ImportError:
        return False, "Для Word установите python-docx: pip install python-docx"

    try:
        parts = str(payload).split("::", 2)
        if operation == "create":
            if len(parts) < 3:
                return False, "Формат: путь.docx::заголовок::текст."
            path, title, body = [x.strip() for x in parts]
            if not os.path.isabs(path):
                path = os.path.join(os.path.expanduser("~/Desktop"), path)
            if not path.lower().endswith(".docx"):
                path += ".docx"
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

            doc = Document()
            doc.add_heading(title or "Документ Nexus", level=1)
            for paragraph in body.split("\\n"):
                doc.add_paragraph(paragraph)
            doc.save(path)
            return True, make_file_attachment_marker(path, "Готово — Word-документ создан.")

        if operation == "append":
            if len(parts) < 2:
                return False, "Формат: путь.docx::текст."
            path, body = parts[0].strip(), parts[1].strip()
            if not os.path.isfile(path):
                return False, f"Word-файл не найден: {path}"
            doc = Document(path)
            for paragraph in body.split("\\n"):
                doc.add_paragraph(paragraph)
            doc.save(path)
            return True, make_file_attachment_marker(path, "Готово — Word-документ обновлён.")

        return False, f"Неизвестная операция Word: {operation}"
    except Exception as e:
        return False, f"Word: {e}"


def plugin_vscode(operation, payload, settings):
    ok, msg = _plugin_require_enabled("vscode", settings)
    if not ok:
        return False, msg
    executable = get_plugin_settings(settings)["vscode"].get("executable", "code").strip() or "code"

    try:
        if operation in ("open", "open_project"):
            path = os.path.expandvars(os.path.expanduser(str(payload).strip()))
            subprocess.Popen([executable, path])
            return True, f"VS Code открыт: {path}"

        if operation == "new_file":
            parts = str(payload).split("::", 1)
            path = os.path.expandvars(os.path.expanduser(parts[0].strip()))
            content = parts[1] if len(parts) > 1 else ""
            os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content.replace("\\n", "\n"))
            subprocess.Popen([executable, path])
            return True, f"Файл создан и открыт в VS Code: {path}"

        return False, f"Неизвестная операция VS Code: {operation}"
    except FileNotFoundError:
        return False, "Команда VS Code не найдена. Укажите полный путь к Code.exe в настройках."
    except Exception as e:
        return False, f"VS Code: {e}"


def _run_git(repo_path: str, args, timeout=20):
    repo = os.path.abspath(os.path.expanduser(os.path.expandvars(repo_path or ".")))
    if not os.path.isdir(repo):
        return False, f"Папка не найдена: {repo}"
    try:
        proc = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        if proc.returncode != 0:
            return False, err or out or f"git завершился с кодом {proc.returncode}"
        return True, out or "Готово."
    except FileNotFoundError:
        return False, "Git не найден в PATH. Установите Git for Windows."
    except Exception as e:
        return False, f"Git: {e}"


def plugin_git(operation, payload, settings):
    ok, msg = _plugin_require_enabled("git", settings)
    if not ok:
        return False, msg
    parts = str(payload).split("::", 1)
    repo = parts[0].strip() if parts else "."
    extra = parts[1].strip() if len(parts) > 1 else ""
    if operation == "status":
        return _run_git(repo, ["status", "--short", "--branch"])
    if operation == "log":
        return _run_git(repo, ["log", "-n", extra or "10", "--oneline", "--decorate"])
    if operation == "diff":
        return _run_git(repo, ["diff", "--", extra] if extra else ["diff"])
    if operation == "branch":
        return _run_git(repo, ["branch", "--all"])
    if operation == "remote":
        return _run_git(repo, ["remote", "-v"])
    return False, "Git поддерживает status, log, diff, branch и remote."


def plugin_sqlite(operation, payload, settings):
    ok, msg = _plugin_require_enabled("sqlite", settings)
    if not ok:
        return False, msg
    parts = str(payload).split("::", 1)
    db_path = os.path.expanduser(os.path.expandvars(parts[0].strip())) if parts else ""
    query = parts[1].strip() if len(parts) > 1 else ""
    if not db_path or not query:
        return False, "Формат: путь.sqlite::SQL-запрос."
    try:
        os.makedirs(os.path.dirname(os.path.abspath(db_path)) or ".", exist_ok=True)
        with sqlite3.connect(db_path, timeout=10) as conn:
            cur = conn.cursor()
            cur.execute(query)
            if query.lstrip().lower().startswith(("select", "pragma", "with", "explain")):
                rows = cur.fetchmany(200)
                cols = [d[0] for d in (cur.description or [])]
                lines = [" | ".join(map(str, cols))] if cols else []
                lines += [" | ".join("" if v is None else str(v) for v in row) for row in rows]
                return True, "\n".join(lines) or "Запрос выполнен, строк нет."
            conn.commit()
            return True, f"SQL выполнен. Изменено строк: {cur.rowcount if cur.rowcount >= 0 else 'неизвестно'}."
    except Exception as e:
        return False, f"SQLite: {e}"


def plugin_archives(operation, payload, settings):
    ok, msg = _plugin_require_enabled("archives", settings)
    if not ok:
        return False, msg
    parts = str(payload).split("::")
    try:
        if operation == "zip":
            if len(parts) < 2:
                return False, "Формат: архив.zip::файл_или_папка[::ещё_путь...]"
            archive = os.path.abspath(os.path.expanduser(parts[0].strip()))
            sources = [os.path.abspath(os.path.expanduser(x.strip())) for x in parts[1:] if x.strip()]
            os.makedirs(os.path.dirname(archive) or ".", exist_ok=True)
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                for src in sources:
                    if os.path.isdir(src):
                        base = os.path.dirname(src)
                        for root, _, files in os.walk(src):
                            for fn in files:
                                fp = os.path.join(root, fn)
                                zf.write(fp, os.path.relpath(fp, base))
                    elif os.path.isfile(src):
                        zf.write(src, os.path.basename(src))
                    else:
                        return False, f"Не найдено: {src}"
            return True, make_file_attachment_marker(archive, "Готово — ZIP-архив создан.")
        if operation == "list":
            archive = os.path.abspath(os.path.expanduser(parts[0].strip()))
            with zipfile.ZipFile(archive, "r") as zf:
                names = zf.namelist()[:500]
            return True, "\n".join(f"• {n}" for n in names) or "Архив пуст."
        if operation == "extract":
            archive = os.path.abspath(os.path.expanduser(parts[0].strip()))
            dest = os.path.abspath(os.path.expanduser(parts[1].strip() if len(parts) > 1 else os.path.splitext(archive)[0]))
            os.makedirs(dest, exist_ok=True)
            with zipfile.ZipFile(archive, "r") as zf:
                for member in zf.infolist():
                    target = os.path.abspath(os.path.join(dest, member.filename))
                    if not target.startswith(dest + os.sep) and target != dest:
                        return False, "Архив содержит небезопасный путь. Распаковка остановлена."
                zf.extractall(dest)
            return True, f"Архив распакован: {dest}"
        return False, "Archives поддерживает zip, list и extract."
    except Exception as e:
        return False, f"Archives: {e}"


def plugin_markdown(operation, payload, settings):
    ok, msg = _plugin_require_enabled("markdown", settings)
    if not ok:
        return False, msg
    if operation != "create":
        return False, "Markdown поддерживает create."
    parts = str(payload).split("::", 1)
    if len(parts) < 2:
        return False, "Формат: путь.md::содержимое."
    path, body = parts[0].strip(), parts[1]
    if not os.path.isabs(path):
        path = os.path.join(os.path.expanduser("~/Desktop"), path)
    if not path.lower().endswith(".md"):
        path += ".md"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body.replace("\\n", "\n"))
    return True, make_file_attachment_marker(path, "Готово — Markdown-файл создан.")


def plugin_json_tools(operation, payload, settings):
    ok, msg = _plugin_require_enabled("json_tools", settings)
    if not ok:
        return False, msg
    parts = str(payload).split("::", 1)
    if operation == "validate":
        try:
            json.loads(str(payload))
            return True, "JSON корректен."
        except Exception as e:
            return False, f"JSON содержит ошибку: {e}"
    if operation == "format":
        try:
            obj = json.loads(str(payload))
            return True, json.dumps(obj, ensure_ascii=False, indent=2)
        except Exception as e:
            return False, f"JSON: {e}"
    if operation == "file_format":
        if len(parts) < 1:
            return False, "Формат: путь.json[::новый_путь.json]"
        src = os.path.abspath(os.path.expanduser(parts[0].strip()))
        dst = os.path.abspath(os.path.expanduser(parts[1].strip())) if len(parts) > 1 and parts[1].strip() else src
        with open(src, "r", encoding="utf-8") as f:
            obj = json.load(f)
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        return True, make_file_attachment_marker(dst, "Готово — JSON отформатирован.")
    return False, "JSON Tools поддерживает validate, format и file_format."


def _safe_eval_math(expr: str):
    """Безопасный вычислитель арифметики через AST (без eval)."""
    import ast as _ast
    allowed_binops = (_ast.Add, _ast.Sub, _ast.Mult, _ast.Div, _ast.FloorDiv, _ast.Mod, _ast.Pow)
    allowed_unary = (_ast.UAdd, _ast.USub)
    allowed_funcs = {
        "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
        "log": math.log, "abs": abs, "round": round,
    }
    allowed_names = {"pi": math.pi, "e": math.e}

    def _eval(node):
        if isinstance(node, _ast.Expression):
            return _eval(node.body)
        if isinstance(node, _ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, _ast.Num):  # py<3.8
            return node.n
        if isinstance(node, _ast.BinOp) and isinstance(node.op, allowed_binops):
            left, right = _eval(node.left), _eval(node.right)
            if isinstance(node.op, _ast.Add):
                return left + right
            if isinstance(node.op, _ast.Sub):
                return left - right
            if isinstance(node.op, _ast.Mult):
                return left * right
            if isinstance(node.op, _ast.Div):
                return left / right
            if isinstance(node.op, _ast.FloorDiv):
                return left // right
            if isinstance(node.op, _ast.Mod):
                return left % right
            if isinstance(node.op, _ast.Pow):
                if abs(right) > 1000:
                    raise ValueError("Слишком большая степень")
                return left ** right
        if isinstance(node, _ast.UnaryOp) and isinstance(node.op, allowed_unary):
            val = _eval(node.operand)
            return +val if isinstance(node.op, _ast.UAdd) else -val
        if isinstance(node, _ast.Call) and isinstance(node.func, _ast.Name):
            fname = node.func.id
            if fname not in allowed_funcs or node.keywords:
                raise ValueError(f"Функция недоступна: {fname}")
            args = [_eval(a) for a in node.args]
            if len(args) > 2:
                raise ValueError("Слишком много аргументов")
            return allowed_funcs[fname](*args)
        if isinstance(node, _ast.Name) and node.id in allowed_names:
            return allowed_names[node.id]
        raise ValueError("Недопустимое выражение")

    tree = _ast.parse(expr, mode="eval")
    return _eval(tree)


def plugin_calculator(operation, payload, settings):
    ok, msg = _plugin_require_enabled("calculator", settings)
    if not ok:
        return False, msg
    if operation != "calculate":
        return False, "Calculator поддерживает calculate."
    expr = str(payload).strip()
    if not expr or len(expr) > 300 or not re.fullmatch(r"[0-9+\-*/().,% ^a-zA-Z_]+", expr):
        return False, "Недопустимое выражение."
    safe = expr.replace("^", "**").replace("%", "/100")
    try:
        value = _safe_eval_math(safe)
        return True, str(value)
    except Exception as e:
        return False, f"Calculator: {e}"


def plugin_clipboard(operation, payload, settings):
    ok, msg = _plugin_require_enabled("clipboard", settings)
    if not ok:
        return False, msg
    try:
        import pyperclip
    except ImportError:
        return False, "Для Clipboard нужна библиотека pyperclip (pip install pyperclip)."
    if operation == "get":
        try:
            return True, pyperclip.paste() or "(буфер обмена пуст)"
        except Exception as e:
            return False, f"Clipboard: {e}"
    if operation == "set":
        text = str(payload)
        if len(text) > 20000:
            return False, "Слишком длинный текст для буфера обмена (лимит 20000 символов)."
        try:
            pyperclip.copy(text)
            return True, "Текст скопирован в буфер обмена."
        except Exception as e:
            return False, f"Clipboard: {e}"
    return False, "Clipboard поддерживает get и set."


def plugin_http(operation, payload, settings):
    ok, msg = _plugin_require_enabled("http", settings)
    if not ok:
        return False, msg
    if operation not in ("get", "post"):
        return False, "HTTP поддерживает get и post."
    parts = str(payload).split("::", 1)
    url = parts[0].strip()
    body = parts[1] if len(parts) > 1 else ""
    if not re.match(r"^https?://", url, re.IGNORECASE):
        return False, "Укажите полный URL, начинающийся с http:// или https://."
    if any(host in url.lower() for host in ("localhost", "127.0.0.1", "0.0.0.0", "169.254.")):
        return False, "Запросы к локальным/служебным адресам запрещены."
    try:
        with _create_secure_http_client() as client:
            if operation == "get":
                resp = client.get(url, timeout=15)
            else:
                json_body = None
                if body.strip():
                    try:
                        json_body = json.loads(body)
                    except Exception:
                        json_body = None
                resp = client.post(url, timeout=15, json=json_body, content=None if json_body else body)
        text = resp.text or ""
        return True, f"[{resp.status_code}] {text[:4000]}"
    except Exception as e:
        return False, f"HTTP: {e}"


def execute_plugin_action(plugin_name, operation, payload, settings, confirmation_callback=None):
    plugin_name = plugin_name.strip().lower()
    operation = operation.strip().lower()

    if plugin_name not in PLUGIN_CATALOG:
        return f"Неизвестный плагин: {plugin_name}"

    if not plugin_is_enabled(plugin_name, settings):
        return f"Плагин «{plugin_name}» выключен. Включите его в настройках Nexus."

    external_actions = {
        ("email", "send"),
        ("telegram", "send"),
        ("github", "create_issue"),
        ("http", "post"),
    }
    if (plugin_name, operation) in external_actions and confirmation_callback:
        if not confirmation_callback(
                f"Плагин {plugin_name} хочет выполнить внешнее действие «{operation}».\n\n"
                f"{str(payload)[:600]}\n\nРазрешить?"
        ):
            return "Действие отклонено пользователем."

    if plugin_name == "github":
        return plugin_github(operation, payload, settings)[1]
    if plugin_name == "email":
        return plugin_email(operation, payload, settings)[1]
    if plugin_name == "telegram":
        return plugin_telegram(operation, payload, settings)[1]
    if plugin_name == "word":
        return plugin_word(operation, payload, settings)[1]
    if plugin_name == "vscode":
        return plugin_vscode(operation, payload, settings)[1]
    if plugin_name == "git":
        return plugin_git(operation, payload, settings)[1]
    if plugin_name == "sqlite":
        return plugin_sqlite(operation, payload, settings)[1]
    if plugin_name == "archives":
        return plugin_archives(operation, payload, settings)[1]
    if plugin_name == "markdown":
        return plugin_markdown(operation, payload, settings)[1]
    if plugin_name == "json_tools":
        return plugin_json_tools(operation, payload, settings)[1]
    if plugin_name == "calculator":
        return plugin_calculator(operation, payload, settings)[1]
    if plugin_name == "clipboard":
        return plugin_clipboard(operation, payload, settings)[1]
    if plugin_name == "http":
        return plugin_http(operation, payload, settings)[1]
    return f"Неизвестный плагин: {plugin_name}"


def create_text_file(path: str, content: str):
    try:
        path = (path or "").strip().strip('"').strip("'")
        if not path:
            path = "Nexus_file.txt"
        # Если указано только имя, сохраняем на Рабочий стол.
        if not os.path.dirname(path):
            path = os.path.join(FILE_SEARCH_DIRS[0], path)
        path = os.path.abspath(path)
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "x", encoding="utf-8") as f:
            f.write(content or "")
        return True, path
    except Exception as e:
        return False, f"Ошибка создания файла: {e}"


def download_file(url: str, destination: str = ""):
    """Скачивает один публичный HTTP(S)-ресурс, не следуя редиректам и не перезаписывая файлы."""
    import ipaddress
    import socket
    from urllib.parse import unquote, urlsplit

    url = (url or "").strip()
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "Разрешены только полные HTTP(S)-ссылки."
    if parsed.username or parsed.password:
        return False, "Ссылки с встроенными учетными данными не поддерживаются."
    host = parsed.hostname.rstrip(".").lower()
    if host in ("localhost",) or host.endswith((".localhost", ".local", ".internal")):
        return False, "Скачивание с локальных адресов запрещено."
    try:
        addresses = {
            ipaddress.ip_address(info[4][0])
            for info in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        }
        if not addresses or any(not address.is_global for address in addresses):
            return False, "Скачивание разрешено только с публичных интернет-адресов."
    except (OSError, ValueError) as exc:
        return False, f"Не удалось проверить адрес источника: {exc}"

    filename = os.path.basename(unquote(parsed.path.rstrip("/"))) or "download"
    if filename in (".", ".."):
        filename = "download"
    destination = (destination or "").strip().strip('"').strip("'")
    if destination:
        destination_is_dir = os.path.isdir(destination) or destination.endswith((os.sep, "/", "\\"))
        destination = os.path.abspath(os.path.expanduser(os.path.expandvars(destination)))
        if destination_is_dir or os.path.isdir(destination):
            destination = os.path.join(destination, filename)
    else:
        destination = os.path.join(os.path.expanduser("~/Downloads"), filename)
    if os.path.exists(destination):
        return False, f"Файл уже существует; перезапись запрещена: {destination}"

    max_bytes = 100 * 1024 * 1024
    try:
        os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
        with requests.get(url, stream=True, timeout=(10, 30), allow_redirects=False) as response:
            if 300 <= response.status_code < 400:
                return False, "Источник перенаправил запрос; автоматические редиректы запрещены."
            response.raise_for_status()
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > max_bytes:
                return False, "Размер файла превышает лимит 100 МБ."
            total = 0
            try:
                with open(destination, "xb") as output:
                    for chunk in response.iter_content(chunk_size=64 * 1024):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > max_bytes:
                            raise ValueError("Размер файла превышает лимит 100 МБ.")
                        output.write(chunk)
            except Exception:
                try:
                    os.remove(destination)
                except OSError:
                    pass
                raise
        return True, destination
    except Exception as exc:
        return False, f"Ошибка скачивания: {exc}"


def run_local_project(target: str):
    """Запускает поддерживаемую локальную точку входа без shell-команд."""
    import sys

    target = (target or "").strip().strip('"').strip("'")
    if not target:
        return False, "Укажите путь к проекту или точке входа."
    target = os.path.abspath(os.path.expanduser(os.path.expandvars(target)))
    if os.path.isdir(target):
        entrypoints = ("main.py", "index.html", "project.godot")
        target = next(
            (os.path.join(target, name) for name in entrypoints
             if os.path.isfile(os.path.join(target, name))),
            "",
        )
    if not target or not os.path.isfile(target):
        return False, "Проект или поддерживаемая точка входа не найдены."

    extension = os.path.splitext(target)[1].lower()
    cwd = os.path.dirname(target)
    if extension == ".py":
        command = [sys.executable, target]
    elif extension == ".js":
        executable = shutil.which("node")
        if not executable:
            return False, "Для запуска JavaScript установите Node.js."
        command = [executable, target]
    elif extension == ".godot":
        executable = shutil.which("godot") or shutil.which("godot4")
        if not executable:
            return False, "Для запуска игры установите Godot и добавьте его в PATH."
        command = [executable, "--path", cwd]
    elif extension == ".csproj":
        executable = shutil.which("dotnet")
        if not executable:
            return False, "Для запуска .NET-проекта установите .NET SDK."
        command = [executable, "run", "--project", target]
    elif extension in (".html", ".htm", ".exe"):
        try:
            if not open_local_path(target):
                return False, f"Не удалось открыть: {target}"
            return True, f"Открыт проект: {target}"
        except Exception as exc:
            return False, f"Ошибка открытия проекта: {exc}"
    else:
        return False, f"Неподдерживаемая точка входа: {extension or '(без расширения)'}"

    try:
        options = {"cwd": cwd, "shell": False}
        if os.name == "nt":
            options["creationflags"] = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        process = subprocess.Popen(command, **options)
        return True, f"Проект запущен (PID {process.pid}): {target}"
    except Exception as exc:
        return False, f"Ошибка запуска проекта: {exc}"


def rename_file_path(path: str, new_name: str):
    try:
        if not os.path.exists(path):
            return False, f"Не найдено: {path}"
        new_path = os.path.join(os.path.dirname(path), new_name)
        if os.path.exists(new_path):
            return False, f"Файл назначения уже существует: {new_path}"
        os.rename(path, new_path)
        return True, new_path
    except Exception as e:
        return False, f"Ошибка переименования: {e}"


def move_file_path(path: str, destination_dir: str):
    try:
        if not os.path.exists(path):
            return False, f"Не найдено: {path}"
        os.makedirs(destination_dir, exist_ok=True)
        new_path = os.path.join(destination_dir, os.path.basename(path))
        if os.path.exists(new_path):
            return False, f"Файл назначения уже существует: {new_path}"
        shutil.move(path, new_path)
        return True, new_path
    except Exception as e:
        return False, f"Ошибка перемещения: {e}"


def _resolve_creation_path(path: str, default_name: str, extension: str) -> str:
    """Приводит путь, полученный от модели, к абсолютному пути с нужным расширением.
    Если путь без папки — сохраняем на Desktop (как и остальные FILE_* команды)."""
    path = (path or "").strip().strip('"').strip("'")
    if not path:
        path = default_name

    if not os.path.splitext(path)[1]:
        path = path + extension
    elif os.path.splitext(path)[1].lower() != extension:
        path = os.path.splitext(path)[0] + extension

    if not os.path.dirname(path):
        path = os.path.join(FILE_SEARCH_DIRS[0], path)

    return path


def _extract_json_block(text: str):
    """Достаёт первый валидный JSON-объект/массив из ответа модели, даже если
    модель обернула его в markdown-код или добавила лишний текст вокруг."""
    if not text:
        return None
    cleaned = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE).strip()
    start_candidates = [i for i in (cleaned.find("{"), cleaned.find("[")) if i != -1]
    if not start_candidates:
        return None
    start = min(start_candidates)
    for end in range(len(cleaned), start, -1):
        chunk = cleaned[start:end]
        try:
            return json.loads(chunk)
        except (ValueError, json.JSONDecodeError):
            continue
    return None



def _ai_json_for_file(prompt: str, preferred_model=None, temperature: float = 0.7):
    raw = ask_online_ai(prompt, [], preferred_model=preferred_model, temperature=temperature)
    if not raw:
        return None, "ИИ не вернул содержимое файла."
    data = _extract_json_block(strip_reasoning_leak(raw))
    if data is None:
        return None, "ИИ вернул данные не в JSON-формате."
    return data, None


def create_word_docx(path: str, topic: str, preferred_model: str = None,
                     temperature: float = 0.7, image_path: str = None):
    """Создаёт полноценный редактируемый Word .docx: заголовки, абзацы,
    маркированные списки и таблицы. Это отдельный нативный DOCX, а не PDF."""
    if not DOCX_AVAILABLE:
        return False, "для создания Word-файлов нужна библиотека python-docx (pip install python-docx)."
    topic = (topic or "").strip()
    if not topic:
        return False, "не указана тема Word-документа."
    final_path = _resolve_creation_path(path, f"{topic[:40] or 'Документ'}.docx", ".docx")
    prompt = (
        f"Подготовь профессиональный Word-документ на тему «{topic}». "
        "Верни строго JSON без markdown: "
        '{"title":"...","subtitle":"...","sections":[{"heading":"...","paragraphs":["..."],"bullets":["..."]}],'
        '"tables":[{"title":"...","headers":["..."],"rows":[["...","..."]]}]}. '
        "Сделай 3-8 содержательных разделов. Таблицы добавляй только если они полезны. "
        "Пиши на языке запроса пользователя."
    )
    data, err = _ai_json_for_file(prompt, preferred_model, temperature)
    if err or not isinstance(data, dict):
        return False, err or "Неверная структура документа."
    try:
        doc = DocxDocument()
        sec = doc.sections[0]
        sec.top_margin = DocxInches(0.7)
        sec.bottom_margin = DocxInches(0.7)
        sec.left_margin = DocxInches(0.8)
        sec.right_margin = DocxInches(0.8)

        title = doc.add_heading(str(data.get("title") or topic)[:180], level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if data.get("subtitle"):
            p = doc.add_paragraph(str(data["subtitle"]))
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in p.runs:
                run.italic = True

        if image_path and os.path.isfile(image_path):
            try:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.add_run().add_picture(image_path, width=DocxInches(5.8))
            except Exception:
                pass

        for section in data.get("sections", [])[:12]:
            if not isinstance(section, dict):
                continue
            heading = str(section.get("heading") or "").strip()
            if heading:
                doc.add_heading(heading, level=1)
            for para in section.get("paragraphs", [])[:12] or []:
                if str(para).strip():
                    doc.add_paragraph(str(para).strip())
            for bullet in section.get("bullets", [])[:12] or []:
                if str(bullet).strip():
                    doc.add_paragraph(str(bullet).strip(), style="List Bullet")

        for table_data in data.get("tables", [])[:6] or []:
            if not isinstance(table_data, dict):
                continue
            headers = [str(x) for x in (table_data.get("headers") or [])][:12]
            rows = table_data.get("rows") or []
            if not headers:
                continue
            if table_data.get("title"):
                doc.add_heading(str(table_data["title"]), level=2)
            table = doc.add_table(rows=1, cols=len(headers))
            table.style = "Table Grid"
            for i, h in enumerate(headers):
                table.rows[0].cells[i].text = h
            for row in rows[:80]:
                vals = list(row) if isinstance(row, (list, tuple)) else [row]
                cells = table.add_row().cells
                for i in range(len(headers)):
                    cells[i].text = str(vals[i]) if i < len(vals) else ""

        os.makedirs(os.path.dirname(final_path) or ".", exist_ok=True)
        doc.save(final_path)
        return True, final_path
    except Exception as e:
        return False, f"ошибка сборки .docx: {e}"


def create_spreadsheet_xlsx(path: str, topic: str, preferred_model: str = None,
                            temperature: float = 0.7):
    """Создаёт полноценную Excel-книгу: таблица, стили, автофильтр, закрепление
    заголовка, автоширина, формулы/числа и при необходимости график."""
    if not OPENPYXL_AVAILABLE:
        return False, "для создания Excel-файлов нужна библиотека openpyxl (pip install openpyxl)."
    topic = (topic or "").strip()
    if not topic:
        return False, "не указана тема таблицы."
    final_path = _resolve_creation_path(path, f"{topic[:40] or 'Таблица'}.xlsx", ".xlsx")
    prompt = (
        f"Подготовь данные для Excel на тему «{topic}». Верни строго JSON без markdown: "
        '{"workbook_title":"...","sheet_name":"...","headers":["..."],"rows":[[...]],'
        '"summary":["..."],"chart":{"type":"bar|line|pie|none","title":"...","value_column":"..."}}. '
        "Сделай 5-30 строк и 3-12 колонок, если задача это допускает. Числовые значения возвращай числами, "
        "а не строками. Пиши на языке запроса пользователя."
    )
    data, err = _ai_json_for_file(prompt, preferred_model, temperature)
    if err or not isinstance(data, dict):
        return False, err or "Неверная структура Excel."
    try:
        wb = Workbook()
        ws = wb.active
        ws.title = re.sub(r'[\\/*?:\[\]]', '', str(data.get("sheet_name") or "Данные"))[:31] or "Данные"
        headers = [str(x) for x in (data.get("headers") or [])][:30]
        if not headers:
            return False, "ИИ не вернул заголовки таблицы."
        ws.append(headers)
        for row in (data.get("rows") or [])[:500]:
            vals = list(row) if isinstance(row, (list, tuple)) else [row]
            ws.append([vals[i] if i < len(vals) else None for i in range(len(headers))])

        # Профессиональное базовое оформление.
        header_fill = PatternFill("solid", fgColor="1F4E78")
        header_font = XLFont(color="FFFFFF", bold=True)
        thin = Side(style="thin", color="D9E2F3")
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = Border(bottom=thin)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        ws.sheet_view.showGridLines = False
        for col in range(1, ws.max_column + 1):
            letter = get_column_letter(col)
            max_len = max([len(str(ws.cell(r, col).value or "")) for r in range(1, min(ws.max_row, 100) + 1)] + [10])
            ws.column_dimensions[letter].width = min(max(max_len + 2, 10), 38)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)

        summary = data.get("summary") or []
        if summary:
            sm = wb.create_sheet("Сводка")
            sm["A1"] = "Сводка"
            sm["A1"].font = XLFont(bold=True, size=16)
            for i, item in enumerate(summary[:30], 3):
                sm.cell(i, 1, str(item))
                sm.cell(i, 1).alignment = Alignment(wrap_text=True, vertical="top")
            sm.column_dimensions["A"].width = 90

        chart_cfg = data.get("chart") or {}
        chart_type = str(chart_cfg.get("type") or "none").lower()
        if chart_type in ("bar", "line", "pie") and ws.max_row >= 3 and ws.max_column >= 2:
            value_name = str(chart_cfg.get("value_column") or headers[1])
            value_idx = headers.index(value_name) + 1 if value_name in headers else 2
            cats = Reference(ws, min_col=1, min_row=2, max_row=min(ws.max_row, 31))
            vals = Reference(ws, min_col=value_idx, min_row=1, max_row=min(ws.max_row, 31))
            chart = PieChart() if chart_type == "pie" else (LineChart() if chart_type == "line" else BarChart())
            chart.title = str(chart_cfg.get("title") or value_name)[:120]
            chart.add_data(vals, titles_from_data=True)
            chart.set_categories(cats)
            chart.height = 8
            chart.width = 14
            ws.add_chart(chart, f"{get_column_letter(ws.max_column + 2)}2")

        os.makedirs(os.path.dirname(final_path) or ".", exist_ok=True)
        wb.save(final_path)
        return True, final_path
    except Exception as e:
        return False, f"ошибка сборки .xlsx: {e}"


def append_rows_to_spreadsheet(path: str, topic: str, preferred_model: str = None, temperature: float = 0.7):
    """Дозаполняет существующую .xlsx новыми строками на заданную тему —
    добавляет их на активный лист, не трогая уже введённые данные и оформление.
    Если файла ещё нет — создаёт его через create_spreadsheet_xlsx."""
    if not OPENPYXL_AVAILABLE:
        return False, "для работы с Excel нужна библиотека openpyxl (pip install openpyxl)."
    real_path = os.path.abspath(os.path.expanduser(path or ""))
    if not real_path.lower().endswith(".xlsx"):
        return False, "укажите путь к файлу .xlsx."
    if not os.path.isfile(real_path):
        return create_spreadsheet_xlsx(real_path, topic, preferred_model, temperature)
    try:
        wb = openpyxl.load_workbook(real_path)
        ws = wb.active
        headers = [str(c.value) for c in ws[1]] if ws.max_row >= 1 else []
        if not headers:
            return False, "в файле не найдена строка заголовков."
    except Exception as e:
        return False, f"не удалось открыть файл: {e}"
    prompt = (
        f"Дополни таблицу с заголовками {headers} новыми строками на тему «{topic}». "
        'Верни строго JSON без markdown: {"rows":[[...],[...]]}. Значения в том же порядке колонок, '
        "что и заголовки. Числа возвращай числами, а не строками. Добавь 3-20 строк."
    )
    data, err = _ai_json_for_file(prompt, preferred_model, temperature)
    if err or not isinstance(data, dict) or not data.get("rows"):
        return False, err or "ИИ не вернул новые строки."
    try:
        for row in data.get("rows", [])[:200]:
            vals = list(row) if isinstance(row, (list, tuple)) else [row]
            ws.append([vals[i] if i < len(vals) else None for i in range(len(headers))])
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        ws.auto_filter.ref = ws.dimensions
        wb.save(real_path)
        return True, real_path
    except Exception as e:
        return False, f"ошибка дозаполнения .xlsx: {e}"


def create_simple_data_file(path: str, topic: str, fmt: str, preferred_model=None, temperature=0.7):
    """Создаёт TXT/MD/HTML/CSV/JSON из структурированного ответа ИИ."""
    fmt = fmt.lower().lstrip('.')
    ext = '.' + fmt
    final_path = _resolve_creation_path(path, f"Nexus_{fmt}_file.{fmt}", ext)
    prompt = (
        f"Подготовь содержимое файла формата {fmt.upper()} на тему «{topic}». "
        "Верни только JSON вида {\"title\":\"...\",\"content\":\"...\"}. "
        "Содержимое должно быть готовым к сохранению в файл."
    )
    data, err = _ai_json_for_file(prompt, preferred_model, temperature)
    if err or not isinstance(data, dict):
        return False, err or "Не удалось подготовить содержимое."
    content = str(data.get("content") or data.get("title") or topic)
    try:
        os.makedirs(os.path.dirname(final_path) or ".", exist_ok=True)
        if fmt == "json":
            payload = {"title": data.get("title") or topic, "content": content}
            with open(final_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        elif fmt == "html":
            html_content = escape(content).replace("\n", "<br>\n")
            with open(final_path, "w", encoding="utf-8") as f:
                f.write(f"<!doctype html><html><head><meta charset='utf-8'><title>{escape(str(data.get('title') or topic))}</title></head><body><h1>{escape(str(data.get('title') or topic))}</h1><p>{html_content}</p></body></html>")
        elif fmt == "csv":
            with open(final_path, "w", encoding="utf-8-sig", newline="") as f:
                import csv
                writer = csv.writer(f)
                writer.writerow([str(data.get("title") or topic)])
                for line in content.splitlines():
                    writer.writerow([line])
        else:
            with open(final_path, "w", encoding="utf-8") as f:
                f.write(content)
        return True, final_path
    except Exception as e:
        return False, f"ошибка создания .{fmt}: {e}"



# ====================== РАСШИРЕННОЕ СОЗДАНИЕ КОДА И ПРОЕКТОВ ======================
# ВАЖНО: раньше здесь была переменная с именем CODE_FILE_EXTENSIONS (set), которая
# перетирала словарь CODE_FILE_EXTENSIONS, объявленный выше (строка ~1145) и
# используемый в guess_extension()/_inject_copy_buttons(). Из-за этого
# CODE_FILE_EXTENSIONS.get(...) падал с AttributeError: 'set' object has no
# attribute 'get' при любом reload_chat_ui() (в т.ч. при копировании сообщения),
# что роняло UI-поток. Переименовано, чтобы не конфликтовать с словарём выше.
KNOWN_CODE_FILE_SUFFIXES = {
    ".py", ".pyw", ".js", ".jsx", ".ts", ".tsx", ".html", ".htm", ".css", ".scss",
    ".json", ".xml", ".yaml", ".yml", ".sql", ".java", ".kt", ".kts", ".c", ".h",
    ".cpp", ".hpp", ".cs", ".go", ".rs", ".php", ".rb", ".swift", ".dart", ".lua",
    ".sh", ".bash", ".bat", ".cmd", ".ps1", ".vue", ".svelte", ".r", ".m", ".mm",
    ".toml", ".ini", ".cfg", ".dockerfile", ".gradle", ".properties", ".tex"
}


def _clean_generated_code(text: str) -> str:
    text = strip_reasoning_leak(text or "").strip()
    text = re.sub(r"^```[A-Za-z0-9_+.-]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def create_large_code_file(path: str, task: str, preferred_model: str = None,
                           temperature: float = 0.4, max_chars: int = 300000):
    """Создаёт большой кодовый/текстовый файл несколькими последовательными запросами.
    Лимит приложения отсутствует; max_chars — защитный предел одного задания, чтобы
    случайно не заполнить диск бесконечным циклом."""
    task = (task or "").strip()
    if not task:
        return False, "не указано, что должно быть в файле."
    ext = os.path.splitext(path or "")[1].lower()
    if not ext:
        ext = ".txt"
    default_name = "Nexus_code" + ext
    final_path = _resolve_creation_path(path, default_name, ext)

    target = min(max(int(max_chars or 300000), 20000), 1000000)
    chunk_size = 12000
    chunks = []
    previous_tail = ""
    max_parts = max(2, min(100, (target + chunk_size - 1) // chunk_size))

    for part_no in range(1, max_parts + 1):
        if part_no == 1:
            prompt = (
                f"Создай полный файл {os.path.basename(final_path)}. Задача: {task}\n"
                "Это первый фрагмент большого файла. Пиши ТОЛЬКО содержимое файла, без markdown-ограждений, "
                "объяснений и комментариев вне самого файла. Начни с первой строки. "
                f"Генерируй содержательный код, ориентируясь примерно на {chunk_size} символов за фрагмент. "
                "Если файл закончен, в последней строке добавь ровно __NEXUS_END__."
            )
        else:
            prompt = (
                f"Продолжи создание файла {os.path.basename(final_path)} по задаче: {task}\n"
                f"Это фрагмент {part_no}. Пиши ТОЛЬКО следующий непрерывный фрагмент файла, без markdown и объяснений. "
                "Не повторяй уже написанное. Сохраняй синтаксис, имена функций, классов и структуру проекта. "
                f"Последние строки предыдущего фрагмента:\n{previous_tail[-7000:]}\n"
                f"Дай примерно {chunk_size} символов. Если файл полностью закончен, в последней строке добавь ровно __NEXUS_END__."
            )
        raw = ask_online_ai(prompt, [], preferred_model=preferred_model, temperature=temperature)
        piece = _clean_generated_code(raw)
        if not piece:
            return False, f"ИИ не вернул фрагмент {part_no} файла."
        done = "__NEXUS_END__" in piece
        piece = piece.replace("__NEXUS_END__", "").rstrip()
        if piece:
            chunks.append(piece)
            previous_tail = piece
        if done or sum(len(x) for x in chunks) >= target:
            break

    content = "\n".join(chunks).rstrip() + "\n"
    try:
        os.makedirs(os.path.dirname(final_path) or ".", exist_ok=True)
        with open(final_path, "w", encoding="utf-8", newline="") as f:
            f.write(content)
        return True, final_path
    except Exception as e:
        return False, f"ошибка записи большого файла: {e}"


def _generate_project_file_content(rel: str, description: str, purpose: str, manifest: str,
                                   preferred_model: str = None, temperature: float = 0.35,
                                   max_chars: int = 60000):
    """Генерирует содержимое одного файла проекта. В отличие от одиночного
    вызова ИИ, продолжает файл фрагментами (как create_large_code_file), пока
    модель не поставит __NEXUS_END__ или не будет достигнут защитный лимит —
    иначе крупные файлы проекта (например main.py) обрывались бы на первом
    ответе модели."""
    chunk_size = 9000
    max_parts = max(1, min(6, (max_chars + chunk_size - 1) // chunk_size))
    chunks = []
    previous_tail = ""
    for part_no in range(1, max_parts + 1):
        if part_no == 1:
            prompt = (
                f"Создай файл проекта {rel}.\nОписание проекта: {description}\n"
                f"Назначение файла: {purpose}\n"
                f"Структура остальных файлов проекта:\n{manifest}\n\n"
                "Верни ТОЛЬКО полное содержимое этого файла без markdown-ограждений и объяснений. "
                "Код должен быть рабочим и согласованным с остальными файлами. "
                "Если для полноценной реализации файла нужно больше места, чем один ответ — "
                "не обрывай на середине конструкции; заверши последней полной строкой и добавь "
                "в самом конце ровно __NEXUS_END__, если файл действительно закончен."
            )
        else:
            prompt = (
                f"Продолжи файл проекта {rel} (описание проекта: {description}; назначение файла: {purpose}). "
                "Пиши ТОЛЬКО следующий непрерывный фрагмент содержимого файла, без markdown и объяснений, "
                "не повторяя уже написанное. Сохраняй синтаксис и структуру. "
                f"Последние строки предыдущего фрагмента:\n{previous_tail[-5000:]}\n"
                "Если файл полностью закончен, в последней строке добавь ровно __NEXUS_END__."
            )
        raw = ask_online_ai(prompt, [], preferred_model=preferred_model, temperature=temperature)
        piece = _clean_generated_code(raw)
        if not piece:
            break
        done = "__NEXUS_END__" in piece
        piece = piece.replace("__NEXUS_END__", "").rstrip()
        if piece:
            chunks.append(piece)
            previous_tail = piece
        if done or sum(len(x) for x in chunks) >= max_chars:
            break
    return ("\n".join(chunks).rstrip() + "\n") if chunks else ""


def create_project_zip(path: str, description: str, preferred_model: str = None,
                       temperature: float = 0.35, archive: bool = True):
    """Создаёт многофайловый проект в папке и при необходимости упаковывает его в ZIP."""
    description = (description or "").strip()
    if not description:
        return False, "не указано описание проекта."
    if archive:
        final_zip = _resolve_creation_path(path, "Nexus_Project.zip", ".zip")
        project_root = os.path.splitext(final_zip)[0]
        if os.path.exists(final_zip) or os.path.exists(project_root):
            return False, f"Путь уже существует; перезапись запрещена: {final_zip}"
    else:
        project_root = (path or "").strip().strip('"').strip("'") or "Nexus_Project"
        if not os.path.dirname(project_root):
            project_root = os.path.join(FILE_SEARCH_DIRS[0], project_root)
        project_root = os.path.abspath(os.path.expanduser(os.path.expandvars(project_root)))
        final_zip = None
        if os.path.exists(project_root):
            return False, f"Папка уже существует; перезапись запрещена: {project_root}"
    os.makedirs(project_root, exist_ok=False)

    plan_prompt = (
        f"Спроектируй полноценный программный проект по описанию: {description}\n"
        "Верни строго JSON без markdown: {\"name\":\"...\",\"files\":["
        "{\"path\":\"relative/path.ext\",\"purpose\":\"...\"}]} . "
        "Включи только действительно нужные файлы, максимум 30 файлов. "
        "Добавляй README, requirements/package manifest и конфигурацию, если они уместны."
    )
    plan, err = _ai_json_for_file(plan_prompt, preferred_model, temperature)
    if err or not isinstance(plan, dict) or not isinstance(plan.get("files"), list):
        shutil.rmtree(project_root, ignore_errors=True)
        return False, err or "ИИ не смог построить структуру проекта."

    files = [x for x in plan.get("files", [])[:30] if isinstance(x, dict) and x.get("path")]
    if not files:
        shutil.rmtree(project_root, ignore_errors=True)
        return False, "В проекте нет файлов."

    manifest = "\n".join(f"- {x['path']}: {x.get('purpose','')}" for x in files)
    created_files = 0
    for item in files:
        rel = str(item["path"]).replace("\\", "/")
        if os.path.isabs(rel) or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel) or ".." in rel.split("/"):
            continue
        dest = os.path.abspath(os.path.join(project_root, rel))
        project_root_abs = os.path.abspath(project_root)
        try:
            within_project = os.path.normcase(os.path.commonpath((project_root_abs, dest))) == os.path.normcase(project_root_abs)
        except ValueError:
            within_project = False
        if not within_project:
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        content = _generate_project_file_content(
            rel, description, item.get("purpose", ""), manifest,
            preferred_model=preferred_model, temperature=temperature,
        )
        try:
            with open(dest, "w", encoding="utf-8", newline="") as f:
                f.write(content)
        except UnicodeEncodeError:
            with open(dest, "w", encoding="utf-8", errors="replace", newline="") as f:
                f.write(content)
        created_files += 1

    if not created_files:
        shutil.rmtree(project_root, ignore_errors=True)
        return False, "Не удалось создать допустимые файлы проекта."

    if not archive:
        return True, project_root
    try:
        with zipfile.ZipFile(final_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for root, _, names in os.walk(project_root):
                for name in names:
                    full = os.path.join(root, name)
                    arc = os.path.relpath(full, project_root)
                    zf.write(full, arc)
        shutil.rmtree(project_root, ignore_errors=True)
        return True, final_zip
    except Exception as e:
        return False, f"ошибка упаковки проекта: {e}"


def _pptx_add_content_slide(prs, idx, slide_data, total=None):
    """Добавляет один оформленный слайд (используется и при создании, и при
    дозаполнении презентации), чтобы стиль везде был одинаковым."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill; fill.solid(); fill.fore_color.rgb = RGBColor(248, 250, 252)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.16), Inches(7.5))
    bar.fill.solid(); bar.fill.fore_color.rgb = RGBColor(59, 130, 246); bar.line.fill.background()
    title_box = slide.shapes.add_textbox(Inches(0.75), Inches(0.55), Inches(11.5), Inches(0.75))
    tp = title_box.text_frame.paragraphs[0]
    tp.text = str(slide_data.get("title") or f"Слайд {idx}")[:100]
    tp.font.size = Pt(27); tp.font.bold = True; tp.font.color.rgb = RGBColor(15, 23, 42)
    body = slide.shapes.add_textbox(Inches(0.9), Inches(1.55), Inches(11.3), Inches(4.9))
    tf = body.text_frame; tf.clear(); tf.word_wrap = True
    for j, bullet in enumerate((slide_data.get("bullets") or [])[:7]):
        p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
        p.text = str(bullet)[:260]; p.font.size = Pt(19); p.font.color.rgb = RGBColor(51, 65, 85)
        p.space_after = Pt(12); p.level = 0
    image_path = slide_data.get("image_path")
    if image_path and os.path.isfile(image_path):
        try:
            slide.shapes.add_picture(image_path, Inches(9.6), Inches(1.6), width=Inches(3.0))
        except Exception:
            pass
    foot = slide.shapes.add_textbox(Inches(11.7), Inches(6.85), Inches(0.9), Inches(0.3))
    fp = foot.text_frame.paragraphs[0]
    fp.text = f"{idx}/{total}" if total else str(idx)
    fp.font.size = Pt(10); fp.font.color.rgb = RGBColor(100, 116, 139)
    note = str(slide_data.get("note") or "").strip()
    if note:
        try:
            slide.notes_slide.notes_text_frame.text = note[:1500]
        except Exception:
            pass
    return slide


def create_presentation_pptx(path: str, topic: str, slide_count: int = 8,
                             preferred_model: str = None, temperature: float = 0.7,
                             image_path: str = None):
    """Создаёт редактируемую PowerPoint-презентацию с титульным слайдом,
    единым дизайном, карточками, нумерацией и при необходимости заметками.
    Если пользователь приложил изображение — оно ставится на титульный слайд
    и (при наличии места) в угол каждого слайда с контентом."""
    if not PPTX_AVAILABLE:
        return False, "для создания презентаций нужна библиотека python-pptx (pip install python-pptx)."
    topic = (topic or "").strip()
    if not topic:
        return False, "не указана тема презентации."
    slide_count = max(3, min(20, int(slide_count or 8)))
    final_path = _resolve_creation_path(path, f"{topic[:40].strip() or 'Презентация'}.pptx", ".pptx")
    prompt = (
        f"Составь профессиональную презентацию на тему «{topic}» из {slide_count} содержательных слайдов плюс титульный. "
        "Верни строго JSON без markdown: {\"title\":\"...\",\"subtitle\":\"...\",\"slides\":["
        "{\"title\":\"...\",\"bullets\":[\"...\"],\"note\":\"...\"}]}. "
        "На каждом слайде 3-5 коротких пунктов. Пиши на языке запроса пользователя."
    )
    data, err = _ai_json_for_file(prompt, preferred_model, temperature)
    if err or not isinstance(data, dict) or not data.get("slides"):
        return False, err or "ИИ вернул план презентации в неверном формате."
    try:
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)
        # Титульный слайд.
        title_slide = prs.slides.add_slide(prs.slide_layouts[6])
        bg = title_slide.background.fill
        bg.solid(); bg.fore_color.rgb = RGBColor(15, 23, 42)
        box = title_slide.shapes.add_textbox(Inches(0.9), Inches(1.65), Inches(11.5), Inches(2.0))
        tf = box.text_frame; tf.clear()
        p = tf.paragraphs[0]; p.text = str(data.get("title") or topic)[:120]; p.font.size = Pt(34); p.font.bold = True; p.font.color.rgb = RGBColor(255, 255, 255)
        sub = title_slide.shapes.add_textbox(Inches(0.95), Inches(3.75), Inches(10.8), Inches(1.0))
        sp = sub.text_frame.paragraphs[0]; sp.text = str(data.get("subtitle") or "Создано Nexus")[:180]; sp.font.size = Pt(18); sp.font.color.rgb = RGBColor(203, 213, 225)
        if image_path and os.path.isfile(image_path):
            try:
                title_slide.shapes.add_picture(image_path, Inches(9.9), Inches(0.5), height=Inches(1.6))
            except Exception:
                pass

        slides = data.get("slides", [])[:slide_count]
        for idx, slide_data in enumerate(slides, 1):
            if not isinstance(slide_data, dict):
                continue
            _pptx_add_content_slide(prs, idx, slide_data, total=len(slides))
        os.makedirs(os.path.dirname(final_path) or ".", exist_ok=True)
        prs.save(final_path)
        return True, final_path
    except Exception as e:
        return False, f"ошибка сборки .pptx: {e}"


def append_slides_to_presentation(path: str, topic: str, slide_count: int = 3,
                                  preferred_model: str = None, temperature: float = 0.7):
    """Дозаполняет существующую .pptx новыми слайдами на заданную тему,
    сохраняя стиль create_presentation_pptx. Если файла ещё нет — создаёт его."""
    if not PPTX_AVAILABLE:
        return False, "для работы с презентациями нужна библиотека python-pptx (pip install python-pptx)."
    real_path = os.path.abspath(os.path.expanduser(path or ""))
    if not real_path.lower().endswith(".pptx"):
        return False, "укажите путь к файлу .pptx."
    if not os.path.isfile(real_path):
        return create_presentation_pptx(real_path, topic, slide_count, preferred_model, temperature)
    slide_count = max(1, min(15, int(slide_count or 3)))
    prompt = (
        f"Составь ДОПОЛНИТЕЛЬНЫЕ {slide_count} слайда(ов) к уже существующей презентации, "
        f"продолжающие тему «{topic}». Верни строго JSON без markdown: "
        '{"slides":[{"title":"...","bullets":["..."],"note":"..."}]}. '
        "На каждом слайде 3-5 коротких пунктов. Пиши на языке запроса пользователя."
    )
    data, err = _ai_json_for_file(prompt, preferred_model, temperature)
    if err or not isinstance(data, dict) or not data.get("slides"):
        return False, err or "ИИ вернул новые слайды в неверном формате."
    try:
        prs = Presentation(real_path)
        new_slides = data.get("slides", [])[:slide_count]
        start_idx = len(prs.slides) + 1
        for offset, slide_data in enumerate(new_slides):
            if not isinstance(slide_data, dict):
                continue
            _pptx_add_content_slide(prs, start_idx + offset, slide_data)
        prs.save(real_path)
        return True, real_path
    except Exception as e:
        return False, f"ошибка дозаполнения .pptx: {e}"


def _register_pdf_cyrillic_font():
    """
    Стандартные встроенные шрифты reportlab (Helvetica и т.п.) не содержат
    кириллицу — русский текст в PDF превратился бы в нечитаемую кашу.
    Ищем системный TTF-шрифт с поддержкой кириллицы (Windows обычно имеет
    Arial/Tahoma/Calibri) и регистрируем его в reportlab. Если ничего не
    нашли — возвращаем None, и вызывающий код честно предупредит об этом.
    """
    candidates = [
        ("/System/Library/Fonts/Supplemental/Arial.ttf", "ArialMacNexusPDF"),
        ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "ArialUnicodeMacNexusPDF"),
        ("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf", "LiberationNexusPDF"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuNexusPDF"),
        (r"C:\Windows\Fonts\arial.ttf", "ArialNexusPDF"),
        (r"C:\Windows\Fonts\tahoma.ttf", "TahomaNexusPDF"),
        (r"C:\Windows\Fonts\calibri.ttf", "CalibriNexusPDF"),
        (r"C:\Windows\Fonts\segoeui.ttf", "SegoeUINexusPDF"),
    ]
    for path, font_name in candidates:
        if os.path.isfile(path):
            try:
                pdfmetrics.registerFont(TTFont(font_name, path))
                return font_name
            except Exception:
                continue
    return None


def create_document_pdf(path: str, topic: str, preferred_model: str = None,
                        temperature: float = 0.7, image_path: str = None):
    """
    Генерирует содержимое документа через ИИ (заголовок + разделы текста)
    и собирает оформленный .pdf (reportlab). Если передан image_path
    (пользователь сам приложил картинку к запросу) — вставляет её сверху,
    как в примере "текст + картинка". Никаких изображений через внешние
    сервисы генерации здесь не создаётся — только то, что реально прислал
    пользователь.
    """
    if not REPORTLAB_AVAILABLE:
        return False, "для создания PDF-документов нужна библиотека reportlab (pip install reportlab)."

    topic = (topic or "").strip()
    if not topic:
        return False, "не указана тема документа."

    final_path = _resolve_creation_path(path, f"{topic[:40].strip() or 'Документ'}.pdf", ".pdf")

    prompt = (
        f"Составь содержимое документа на тему «{topic}». "
        "Ответь СТРОГО валидным JSON и больше НИЧЕМ (без markdown, без пояснений, без ```): "
        '{"title": "заголовок документа", "sections": [{"heading": "заголовок раздела", '
        '"body": "текст раздела (2-6 предложений)"}, ...]}. '
        "Пиши по-русски, по делу, разделов должно быть от 2 до 6."
    )
    raw_answer = ask_online_ai(prompt, [], preferred_model=preferred_model, temperature=temperature)
    if not raw_answer:
        return False, "не удалось получить содержимое документа от ИИ."

    data = _extract_json_block(strip_reasoning_leak(raw_answer))
    if not isinstance(data, dict) or not data.get("sections"):
        return False, "ИИ вернул содержимое документа в неверном формате, попробуйте ещё раз."

    font_name = _register_pdf_cyrillic_font()
    base_font = font_name or "Helvetica"

    try:
        parent = os.path.dirname(final_path)
        if parent:
            os.makedirs(parent, exist_ok=True)

        doc = SimpleDocTemplate(
            final_path, pagesize=A4,
            leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "NexusTitle", parent=styles["Title"], fontName=base_font, fontSize=20,
            leading=24, alignment=TA_CENTER, spaceAfter=14,
        )
        heading_style = ParagraphStyle(
            "NexusHeading", parent=styles["Heading2"], fontName=base_font, fontSize=13,
            leading=17, spaceBefore=10, spaceAfter=4,
        )
        body_style = ParagraphStyle(
            "NexusBody", parent=styles["Normal"], fontName=base_font, fontSize=11, leading=15,
        )
        warning_style = ParagraphStyle(
            "NexusWarning", parent=styles["Normal"], fontName=base_font, fontSize=8,
            textColor="#999999", spaceBefore=16,
        )

        story = []

        if image_path and os.path.isfile(image_path):
            try:
                img = RLImage(image_path, width=100 * mm, height=100 * mm, kind="proportional")
                img.hAlign = "CENTER"
                story.append(img)
                story.append(Spacer(1, 10 * mm))
            except Exception:
                pass

        story.append(Paragraph(str(data.get("title") or topic)[:150], title_style))
        story.append(Spacer(1, 6 * mm))

        for section in data.get("sections", [])[:8]:
            if not isinstance(section, dict):
                continue
            heading = str(section.get("heading") or "").strip()
            body = str(section.get("body") or "").strip()
            if heading:
                story.append(Paragraph(heading, heading_style))
            if body:
                story.append(Paragraph(body, body_style))

        if not font_name:
            story.append(Paragraph(
                " Не найден системный шрифт с кириллицей — текст мог отобразиться некорректно.",
                warning_style,
            ))

        doc.build(story)
        return True, final_path
    except Exception as e:
        return False, f"ошибка сборки .pdf: {e}"


# Ноты пентатоники (в полутонах от тоники) — мажорная и минорная звучат
# гармонично при случайном выборе шага, поэтому процедурная мелодия не
# получается диссонирующей набором случайных нот.
_MAJOR_PENTATONIC = (0, 2, 4, 7, 9)
_MINOR_PENTATONIC = (0, 3, 5, 7, 10)

_MUSIC_MOOD_KEYWORDS = {
    "sad": ("груст", "печал", "минор", "sad", "меланхол", "тоск"),
    "calm": ("спокой", "медитац", "релакс", "нежн", "calm", "лиричн", "colыбельн", "убаюк"),
    "energetic": ("энерг", "бодр", "весел", "радост", "танц", "happy", "динамич", "быстр"),
}


def _music_params_from_description(description: str):
    text = (description or "").lower()

    def has_any(keywords):
        return any(kw in text for kw in keywords)

    if has_any(_MUSIC_MOOD_KEYWORDS["sad"]):
        scale, tempo, root = _MINOR_PENTATONIC, 84, 220.0
    elif has_any(_MUSIC_MOOD_KEYWORDS["energetic"]):
        scale, tempo, root = _MAJOR_PENTATONIC, 156, 261.63
    elif has_any(_MUSIC_MOOD_KEYWORDS["calm"]):
        scale, tempo, root = _MAJOR_PENTATONIC, 72, 220.0
    else:
        scale, tempo, root = _MAJOR_PENTATONIC, 108, 246.94

    return scale, tempo, root


def _note_freq(root: float, scale, scale_degree: int, octave_shift: int = 0) -> float:
    semitone = scale[scale_degree % len(scale)] + 12 * (scale_degree // len(scale)) + 12 * octave_shift
    return root * (2 ** (semitone / 12))


def _synth_note(freq: float, duration: float, sample_rate: int, volume: float = 0.5):
    """Синтезирует одну ноту (основной тон + тихая октава сверху) с ADSR-огибающей,
    чтобы звук не был похож на плоский писк генератора."""
    n_samples = max(1, int(sample_rate * duration))
    attack = max(1, int(n_samples * 0.08))
    release = max(1, int(n_samples * 0.25))
    samples = array.array("d", [0.0]) * n_samples

    for i in range(n_samples):
        t = i / sample_rate
        wave_value = math.sin(2 * math.pi * freq * t) + 0.25 * math.sin(2 * math.pi * freq * 2 * t)
        if i < attack:
            env = i / attack
        elif i > n_samples - release:
            env = max(0.0, (n_samples - i) / release)
        else:
            env = 1.0
        samples[i] = wave_value * env * volume

    return samples


def create_music_track(path: str, description: str):
    """Процедурно генерирует короткий мелодичный трек (.wav) на основе описания
    настроения/жанра — без внешних сервисов, полностью локально."""
    description = (description or "").strip()
    final_path = _resolve_creation_path(path, "Трек Nexus.wav", ".wav")

    try:
        sample_rate = 44100
        scale, tempo_bpm, root_freq = _music_params_from_description(description)
        beat_duration = 60.0 / tempo_bpm
        bars = 8
        steps_per_bar = 4
        total_steps = bars * steps_per_bar

        rng = random.Random(description or "nexus")
        melody = array.array("d")
        bass = array.array("d")

        degree = 0
        bass_pattern = [0, 0, 4, 3]  # ступени пентатоники под простую басовую партию
        for step in range(total_steps):
            step_in_bar = step % steps_per_bar
            move = rng.choice([-2, -1, -1, 0, 1, 1, 2])
            degree = max(-2, min(9, degree + move)) if step_in_bar != 0 else degree
            note_duration = beat_duration * rng.choice([0.5, 1.0, 1.0, 1.5])

            melody.extend(_synth_note(_note_freq(root_freq, scale, degree, octave_shift=1),
                                      note_duration, sample_rate, volume=0.35))
            bass.extend(_synth_note(_note_freq(root_freq / 2, scale, bass_pattern[step_in_bar]),
                                    beat_duration, sample_rate, volume=0.22))

        # Выравниваем длины дорожек мелодии и баса и сводим их в одну.
        length = min(len(melody), len(bass))
        mixed = array.array("h", [0]) * length
        peak = 32767
        for i in range(length):
            value = melody[i] + bass[i]
            value = max(-1.0, min(1.0, value))
            mixed[i] = int(value * peak)

        parent = os.path.dirname(final_path)
        if parent:
            os.makedirs(parent, exist_ok=True)

        with wave.open(final_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(mixed.tobytes())

        return True, final_path
    except Exception as e:
        return False, f"ошибка генерации трека: {e}"





# Explicit module dependencies for static analysis and direct imports.
from ..ai import (
    _create_secure_http_client,
    ask_online_ai,
    strip_reasoning_leak,
)
from ..computer_use import (
    open_local_path,
)
from ..memory import (
    _cosine_similarity,
    _embed_text,
    _load_file_embeddings,
    _save_file_embeddings,
)
from ..storage import (
    persist_custom_skill_registry,
    plugin_auth_blocked,
)
