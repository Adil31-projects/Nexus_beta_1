"""Shared imports and application configuration for Nexus."""
from __future__ import annotations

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

import math

import time

from typing import Optional

try:
    from PySide6.QtCore import (
        QEasingCurve, QPoint, QPointF, QRect, QRectF, QSize,
        Qt, QTimer, QVariantAnimation,
    )
    from PySide6.QtGui import (
        QBrush, QColor, QFont, QFontDatabase, QPainter,
        QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient,
        QLinearGradient,
    )
    from PySide6.QtWidgets import (
        QApplication, QFrame, QHBoxLayout, QLabel,
        QProgressBar, QPushButton, QSizePolicy,
        QVBoxLayout, QWidget,
    )
    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False

import os

import re

from dataclasses import dataclass, field

from pathlib import Path

from typing import Callable, Dict, List, Optional

try:
    from PySide6.QtWidgets import (
        QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QComboBox,
        QListWidgetItem, QLabel, QPushButton, QLineEdit,
        QFileDialog, QTextEdit, QWidget,
    )
    from PySide6.QtCore import Qt, Signal
    from PySide6.QtGui import QColor
    _QT = True
except ImportError:
    _QT = False

import copy

import os

import re

import shutil

import subprocess

import tempfile

import threading

import time

import traceback

from pathlib import Path

from typing import Callable, Dict, List, Optional, Tuple

try:
    from PySide6.QtCore import QThread, Signal, Slot, QTimer
    _QT = True
except ImportError:
    _QT = False
    class QThread:  # type: ignore
        pass
    class Signal:  # type: ignore
        def __init__(self, *a): pass

import array

import base64

import copy

import ctypes

import datetime

import difflib

import sqlite3

import json

import uuid

import platform

import hashlib

import importlib.util

import math

import os

import queue

import random

import re

import shutil

import smtplib

import shlex

from email.message import EmailMessage

import subprocess

import ssl

import sys

import tempfile

import threading

import time

import traceback

import wave

import zipfile

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

import markdown

from pygments.formatters import HtmlFormatter

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except Exception:
    pyautogui = None
    PYAUTOGUI_AVAILABLE = False

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

from html import unescape, escape

from PySide6.QtCore import (
    QSize,
    QThread,
    Qt,
    Signal,
    Slot,
    QTimer,
    QEvent,
    QObject,
    QUrl,
    QPointF,
    QRect,
    QPoint,
    QRectF,
    QVariantAnimation,
    QEasingCurve,
)

from PySide6.QtGui import (
    QAction,
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTextDocumentFragment,
    QGuiApplication,
    QKeySequence,
    QShortcut,
)

from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QTextEdit,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
    QSizePolicy,
)

import requests

import httpx

try:
    from spellchecker import SpellChecker
    SPELLCHECKER_AVAILABLE = True
except ImportError:
    SpellChecker = None
    SPELLCHECKER_AVAILABLE = False

import sounddevice as sd

import speech_recognition as sr

from types import SimpleNamespace

from selenium import webdriver

from selenium.webdriver.common.by import By

from selenium.webdriver.common.keys import Keys

try:
    import pyaudiowpatch as pyaudio

    PYAUDIOWPATCH_AVAILABLE = True
except ImportError:
    pyaudio = None
    PYAUDIOWPATCH_AVAILABLE = False

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE

    PPTX_AVAILABLE = True
except ImportError:
    Presentation = None
    Inches = None
    Pt = None
    RGBColor = None
    MSO_SHAPE = None
    PPTX_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

try:
    from docx import Document as DocxDocument
    from docx.shared import Inches as DocxInches, Pt as DocxPt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.section import WD_SECTION
    DOCX_AVAILABLE = True
except ImportError:
    DocxDocument = None
    DocxInches = None
    DocxPt = None
    WD_ALIGN_PARAGRAPH = None
    WD_SECTION = None
    DOCX_AVAILABLE = False

try:
    import openpyxl
    from openpyxl import Workbook
    from openpyxl.styles import Font as XLFont, PatternFill, Alignment, Border, Side
    from openpyxl.chart import BarChart, LineChart, PieChart, Reference
    from openpyxl.utils import get_column_letter
    OPENPYXL_AVAILABLE = True
except ImportError:
    openpyxl = None
    Workbook = None
    XLFont = PatternFill = Alignment = Border = Side = None
    BarChart = LineChart = PieChart = Reference = None
    get_column_letter = None
    OPENPYXL_AVAILABLE = False

try:
    from nexus_pro_tools import (
        execute_pro_action,
        PRO_ACTIONS_PROMPT,
        agent_cursor_show,
        agent_cursor_hide,
        agent_cursor_move,
    )
    NEXUS_PRO_AVAILABLE = True
except ImportError:
    NEXUS_PRO_AVAILABLE = False

    def execute_pro_action(action_type, param):
        return None

    PRO_ACTIONS_PROMPT = ""

    def agent_cursor_show(label=""):
        pass

    def agent_cursor_hide():
        pass

    def agent_cursor_move(x, y, label=""):
        pass

SentenceTransformer = None
SENTENCE_TRANSFORMERS_AVAILABLE = (
    importlib.util.find_spec("sentence_transformers") is not None
)

DEBUG = True
MAX_HISTORY = 28  # Оптимизированный контекст: меньше задержка, при этом сохраняется длинная история.

# Проверка не пытается "узнать личность" человека на изображении.
# Она оценивает только визуально проверяемые требования:
# количество людей/объектов, половые признаки, одежду, цвета, композицию,
# наличие текста и соответствие сцены.

# ИИ-клиент создаётся динамически из настроек (провайдер + API-ключ + модель).
# Все запросы к удалённым API выполняются через HTTPS с проверкой сертификата и
# минимальной версией TLS 1.2. Это шифрует сообщения Nexus <-> API-сервер
# при передаче по сети и защищает от обычного перехвата трафика.
ai_client = None
ai_provider_id = "groq"                   # активный провайдер (ключ из AI_PROVIDERS)
ai_default_model = "openai/gpt-oss-20b"  # быстрый вариант по умолчанию



MIME_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "bmp": "image/bmp",
}

# ====================== ВЛОЖЕНИЯ ФАЙЛОВ В ЧАТЕ ======================
FILE_ATTACHMENT_PREFIX = "FILE_ATTACHMENT::"


def _encode_file_attachment_path(path: str) -> str:
    raw = os.path.abspath(path or "").encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_file_attachment_path(encoded: str) -> str:
    encoded = (encoded or "").strip()
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode((encoded + padding).encode("ascii")).decode("utf-8")


def make_file_attachment_marker(path: str, caption: str = "Готово — файл создан.") -> str:
    """Служебный маркер: GUI превращает его в карточку настоящего файла."""
    return f"{FILE_ATTACHMENT_PREFIX}{_encode_file_attachment_path(path)}::{caption}"


# Актуальные модели Groq на сентябрь 2026 (цепочка fallback работает только для провайдера Groq;
# у остальных провайдеров используется модель, выбранная в настройках). Не добавляем сюда
# decommissioned ID, иначе Nexus может получить 404/400 и ошибочно
# показывать это как проблему API-ключа.
VISION_MODELS = [
    "qwen/qwen3.8-27b",
]

TEXT_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-safeguard-20b",
    "qwen/qwen3.8-27b",
    "minimaxai/minimax-m2.7",
]

MODEL_LABELS = {
    "openai/gpt-oss-120b": "GPT-OSS 120B",
    "openai/gpt-oss-20b": "GPT-OSS 20B",
    "openai/gpt-oss-safeguard-20b": "GPT-OSS Safeguard 20B",
    "qwen/qwen3.8-27b": "Qwen3.8 27B",
}

# Модели, на которые Groq ответил 404 для текущего API-ключа/проекта (доступ к модели
# закрыт в настройках проекта). Nexus пропускает их и не тратит время на повторные
# запросы. Список сбрасывается при смене ключа.
_UNAVAILABLE_MODELS = set()

CODE_FILE_EXTENSIONS = {
    "python": "py", "py": "py",
    "javascript": "js", "js": "js", "jsx": "jsx",
    "typescript": "ts", "ts": "ts", "tsx": "tsx",
    "html": "html", "htm": "html",
    "css": "css", "scss": "scss",
    "json": "json", "yaml": "yaml", "yml": "yaml",
    "java": "java", "kotlin": "kt", "swift": "swift",
    "c": "c", "cpp": "cpp", "c++": "cpp", "h": "h",
    "csharp": "cs", "cs": "cs", "c#": "cs",
    "bash": "sh", "sh": "sh", "shell": "sh", "powershell": "ps1", "ps1": "ps1",
    "sql": "sql", "php": "php", "go": "go", "golang": "go",
    "rust": "rs", "rs": "rs", "ruby": "rb", "rb": "rb",
    "xml": "xml", "markdown": "md", "md": "md",
    "dockerfile": "Dockerfile", "ini": "ini", "toml": "toml",
}

PROGRAMS = {
    "блокнот": "notepad.exe",
    "калькулятор": "calc.exe",
    "paint": "mspaint.exe",
    "проводник": "explorer.exe",
    "командная строка": "cmd.exe",
    "cmd": "cmd.exe",
    "vscode": r"C:\Users\osapa\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "код": r"C:\Users\osapa\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "pycharm": r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\JetBrains\PyCharm 2026.2.lnk",
    "pycharm64": r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\JetBrains\PyCharm 2026.2.lnk",
    "пайчарм": r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\JetBrains\PyCharm 2026.2.lnk",
    "диспетчер задач": r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\System Tools\Task Manager.lnk",
    "telegram": r"C:\Users\osapa\OneDrive\Рабочий стол\Телега.lnk",
    "телеграм": r"C:\Users\osapa\OneDrive\Рабочий стол\Телега.lnk",
    "steam": r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Steam\Steam.lnk",
    "стим": r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Steam\Steam.lnk",
    "firefox": r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Firefox.lnk",
    "youtube": "https://www.youtube.com",
    "ютуб": "https://www.youtube.com",
    "chatgpt": "https://chatgpt.com",
    "google": "https://www.google.com",
    "переводчик": "https://www.translate.google.ru/?sl=auto&tl=ru&op=translate",
    "тикток": "https://www.TikTok.com",
    "tiktok": "https://www.TikTok.com",
    "инстаграм": "https://www.Instagram.com",
    "instagram": "https://Instagram.com",
    "фейсбук": "https://www.facebook.com",
    "facebook": "https://www.facebook.com",
    'wikipedia': "https://www.wikipedia.com",
    'википедия': "https://www.wikipedia.com",
    'chees': "https://www.chess.com/home",
    'чиском': "https://www.chess.com/home",
    'ческом': "https://www.chess.com/home",
    'шахматы': "https://www.chess.com/home",
    'клод': "https://www.claude.com",
    'claude': "https://www.claude.com",
}


APP_DIR = Path(__file__).resolve().parent.parent


def _resource_path(*parts) -> str:
    """Путь к файлу-ресурсу (иконки и т.п.), который лежит РЯДОМ со скриптом.

    При обычном запуске (python Nexus_1_5.py) — это папка со скриптом, как и раньше.
    При запуске из exe, собранного PyInstaller-ом в режиме --onefile, все ресурсы
    распаковываются во временную папку sys._MEIPASS — без этой проверки иконки и
    прочие приложенные файлы просто не находились бы внутри exe.
    """
    base = getattr(sys, "_MEIPASS", None) or str(APP_DIR)
    return os.path.join(base, *parts)


def _user_data_dir() -> str:
    """Папка для ПОЛЬЗОВАТЕЛЬСКИХ данных (настройки, история чатов, картинки).

    В отличие от ресурсов, эти файлы приложение создаёт и перезаписывает само,
    поэтому им нужна постоянная папка, а не временная папка распаковки exe
    (та удаляется при каждом закрытии программы, и все данные терялись бы).
    При обычном запуске из .py-файла путь совпадает с папкой скрипта — как и раньше,
    так что для текущего пользователя ничего не меняется.
    """
    if getattr(sys, "frozen", False):
        home = os.path.expanduser("~")
        system = platform.system()
        if system == "Windows":
            base = os.environ.get("LOCALAPPDATA") or home
            path = os.path.join(base, "Nexus")
        elif system == "Darwin":
            path = os.path.join(home, "Library", "Application Support", "Nexus")
        else:
            base = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
            path = os.path.join(base, "Nexus")
        os.makedirs(path, exist_ok=True)
        return path
    return str(APP_DIR)


BASE_DIR = _user_data_dir()
ICON_PATH = _resource_path("Nexus_minimalistic_white.png")
LIGHT_ICON_PATH = _resource_path("Nexus_minimalistic_dark.png")
ICON_APP = _resource_path("Nexus_minimalistic_white.png")


def _icon_path_for_theme(theme: str) -> str:
    if theme == "Светлая" and os.path.exists(LIGHT_ICON_PATH):
        return LIGHT_ICON_PATH
    return ICON_PATH
DATA_FILE = os.path.join(BASE_DIR, "nexus_data.json")
IMAGES_DIR = os.path.join(BASE_DIR, "generated_images")
os.makedirs(IMAGES_DIR, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════
# ====================== ГЕНЕРАЦИЯ ИЗОБРАЖЕНИЙ ИИ ======================
# ═══════════════════════════════════════════════════════════════════════
#
# Поддерживаемые провайдеры (без Windows-библиотек рисования):
#   • OpenAI DALL·E 3 / DALL·E 2  — ключ начинается на sk-
#   • Stability AI (Stable Diffusion) — ключ начинается на sk-
#   • fal.ai (FLUX, Stable Diffusion XL, пр.) — ключ KEY_ID:SECRET
#   • Любой OpenAI-совместимый провайдер (Custom)
#
# Схема работы:
#   1. Пользователь нажимает кнопку «Создать изображение» (или пишет
#      запрос, начинающийся с «нарисуй», «создай изображение» и т.п.)
#   2. Открывается ImageGenDialog — диалог с полем промпта и настройками
#   3. ImageGenWorker выполняет запрос в фоновом потоке
#   4. Результат (PNG) сохраняется в IMAGES_DIR и встраивается в чат
#      как специальный маркер IMAGE_GEN_PREFIX — render в reload_chat_ui
# ═══════════════════════════════════════════════════════════════════════


IMAGE_GEN_PREFIX = "NEXUS_IMAGE::"

# Ключевые слова для автоопределения запроса на генерацию
IMAGE_GEN_TRIGGERS = (
    "нарисуй", "нарисуйте", "создай изображение", "создай картинку",
    "сгенерируй изображение", "сгенерируй картинку", "generate image",
    "draw me", "create image", "make an image", "создай арт",
    "нарисуй мне", "изображение:", "картинку:", "покажи картинку",
)

IMAGE_GEN_SIZES = ["1024x1024", "1792x1024", "1024x1792", "512x512"]
IMAGE_GEN_STYLES = ["vivid", "natural"]
IMAGE_GEN_QUALITIES = ["standard", "hd"]



SYSTEM_COMMAND_MARKERS = (
    "OPEN:", "CLOSE:", "MEMORY_SAVE:", "MEMSAVEGLOBAL::",
    "MEMORY_FORGET_LAST:", "MEMORY_FORGET:", "VOLUME:",
    "CLOSE_TAB:", "CLOSE_BROWSER:", "SWITCH_WINDOW:", "LOCK_PC:", "SHUTDOWN_PC:", "RESTART_PC:",
    "FILE_SEARCH:", "OPEN_FILE:", "FILE_READ:", "FILE_CREATE:", "FILE_RENAME:", "FILE_MOVE:",
    "OPEN_URL:", "PAGE_SUMMARY:", "PRESENTATION_CREATE:", "PRESENTATION_APPEND:", "MUSIC_CREATE:",
    "DOCUMENT_CREATE:", "SPREADSHEET_CREATE:", "SPREADSHEET_APPEND:", "PROJECT_CREATE:", "CODE_CREATE:",
    "DOWNLOAD:", "PROJECT_RUN:",
)



__all__ = [name for name in globals() if not name.startswith("__")]
