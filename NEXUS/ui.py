"""Nexus application module."""
from __future__ import annotations
from .config import *
from .config import (
    _UNAVAILABLE_MODELS,
    _decode_file_attachment_path,
    _encode_file_attachment_path,
    _icon_path_for_theme,
)

"""
nexus_ui.py — интерфейс и оформление Nexus.

Содержит:
  - NexusTheme         : палитра и стили QSS
  - HUDCornerWidget    : анимированные угловые элементы (радары, дуги)
  - BatteryHUDWidget   : круговой индикатор заряда аккумулятора и статуса агента
  - HUDStatusBar       : нижняя строка HUD (задача / шаг / прогресс)
  - JarvisAgentOverlay : полупрозрачный оверлей поверх экрана (Computer Use)
  - JarvisCursorWidget : пользовательский курсор-прицел агента
  - apply_jarvis_theme : применяет тему к QApplication
"""


import math
import tempfile
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem
import time
from typing import Optional

try:
    from PySide6.QtCore import (
        QEasingCurve, QPoint, QPointF, QRect, QRectF, QSize, QEvent,
        Qt, QTimer, QVariantAnimation,
    )
    from PySide6.QtGui import (
        QBrush, QColor, QFont, QFontDatabase, QPainter,
        QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient,
        QLinearGradient,
    )
    from PySide6.QtWidgets import QSpinBox
    from PySide6.QtWidgets import (
        QApplication, QFrame, QHBoxLayout, QLabel,
        QProgressBar, QPushButton, QSizePolicy,
        QVBoxLayout, QWidget,
    )
    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False


# ═══════════════════════════════════════════════════════
# ПАЛИТРА ИНТЕРФЕЙСА
# ═══════════════════════════════════════════════════════

class JarvisTheme:
    """Общая палитра и стили окон Nexus (плоский минимализм под логотип)."""

    CONTRAST_SECONDARY = "#ffff00"
    # фон, панель, поле, акцент, акцент hover, текст, вторичный, приглушённый, граница
    PRESETS = {
        "Тёмная": ("#212121", "#171717", "#2f2f2f", "#ffffff", "#d9d9d9", "#ececec", "#c4c4c4", "#8f8f8f", "#3d3d3d"),
        "Светлая": ("#ffffff", "#f5f5f7", "#f0f0f2", "#007aff", "#0062cc", "#1d1d1f", "#515154", "#8e8e93", "#d2d2d7"),
        "Графит": ("#1b1d21", "#131417", "#282b31", "#a9b4c8", "#8f9bb0", "#eceef2", "#c3c7cf", "#868c96", "#363a42"),
        "Полночь": ("#0f172a", "#0a1020", "#1c2740", "#7aa2ff", "#5f86e0", "#e6ebf5", "#b6c0d4", "#7d89a3", "#2b3855"),
        "Лес": ("#16201b", "#0f1713", "#223029", "#7fd1a1", "#64b586", "#e6efe9", "#b5c7bc", "#7f9487", "#314139"),
        "Бордо": ("#211619", "#180f12", "#322227", "#f08fa4", "#d47388", "#f4e8ea", "#cfb8bd", "#967d83", "#463138"),
        "Фиолет": ("#1c1826", "#141120", "#2b2539", "#b39dff", "#9880e6", "#eeeaf8", "#c3bbd6", "#8b829f", "#3b3450"),
        "Песочная": ("#fbf8f3", "#f3ede3", "#efe8dc", "#9a6b2f", "#825924", "#2b251d", "#5c5346", "#8f8575", "#ddd3c2"),
        "Контрастная": ("#000000", "#000000", "#000000", "#ffff00", "#ffff00", "#ffffff", "#ffffff", "#cccccc", "#ffffff"),
    }

    @classmethod
    def is_light(cls, theme: str) -> bool:
        return theme in ("Светлая", "Песочная")

    @classmethod
    def set_preset(cls, theme: str, contrast_secondary: str = None):
        """Обновляет палитру. Удалённые старые темы заменяются на тёмную."""
        values = cls.PRESETS.get(theme, cls.PRESETS["Тёмная"])
        (cls.BG_DEEP, cls.BG_PANEL, cls.BG_FIELD, cls.CYAN, cls.CYAN_DIM,
         cls.TEXT_BRIGHT, cls.TEXT_MID, cls.TEXT_DIM, cls.BORDER) = values
        if contrast_secondary and re.fullmatch(r"#[0-9a-fA-F]{6}", str(contrast_secondary)):
            cls.CONTRAST_SECONDARY = str(contrast_secondary).lower()
        if theme == "Контрастная":
            cls.CYAN = cls.CYAN_DIM = cls.CONTRAST_SECONDARY
        cls.BG_GLASS = cls.BG_PANEL
        cls.BLUE = cls.CYAN
        cls.BLUE_DARK = cls.BG_PANEL
        cls.GOLD = cls.CYAN
        cls.GREEN_OK = cls.CYAN
        cls.RED_ALERT = "#d70015" if cls.is_light(theme) else "#ff453a"
        cls.TEXT_MUTED = cls.TEXT_DIM
        cls.BORDER_BRIGHT = cls.CYAN_DIM
        cls.BORDER_GLOW = cls.CYAN
        r, g, b = QColor(cls.CYAN).getRgb()[:3]
        cls.ON_ACCENT = "#000000" if r * 299 + g * 587 + b * 114 > 150000 else "#ffffff"

    @staticmethod
    def rgba(color: str, opacity: float) -> str:
        rgb = tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))
        return f"rgba({rgb[0]},{rgb[1]},{rgb[2]},{round(255 * opacity)})"

    @staticmethod
    def _icon(name: str, path: str, color: str) -> str:
        """Создаёт маленький SVG для галочки/стрелки и возвращает путь для QSS."""
        folder = os.path.join(tempfile.gettempdir(), "nexus_ui")
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, f"{name}_{color.lstrip('#')}.svg")
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(
                '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
                f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2" '
                'stroke-linecap="round" stroke-linejoin="round"/></svg>'
            )
        return target.replace(os.sep, "/")

    @staticmethod
    def qss() -> str:
        """Единая таблица стилей для всего приложения."""
        c = JarvisTheme
        check = c._icon("check", "M3.5 8.5 L6.5 11.5 L12.5 5", c.ON_ACCENT)
        arrow = c._icon("arrow", "M4 6 L8 10 L12 6", c.CYAN)
        soft = c.rgba(c.CYAN, 0.14)
        return f"""
QMainWindow, QWidget#centralWidget, QDialog, QWidget#settingsContent {{ background: {c.BG_DEEP}; }}
QWidget {{ color: {c.TEXT_BRIGHT}; font-size: 14px; }}
QLabel {{ background: transparent; }}
QDialog {{ border: none; }}
#sidebarWidget {{ background: {c.BG_PANEL}; border: 1px solid {c.BORDER}; border-radius: 10px; }}
#nexusSidebarTitle {{ font-size: 15px; font-weight: 600; }}
QLabel#sectionTitle {{ color: {c.TEXT_DIM}; font-size: 12px; font-weight: 600; padding: 14px 0 0 0; }}
QLabel#emptyHint {{ color: {c.TEXT_DIM}; font-size: 12px; padding: 4px; }}
QLabel#settingsIntro {{ padding: 12px; border-radius: 8px; background: {c.BG_FIELD}; border: 1px solid {c.BORDER}; font-size: 13px; }}
QFrame#statusBar {{ background: transparent; border: none; border-bottom: 1px solid {c.BORDER}; }}
QLabel#hudReadout {{ color: {c.TEXT_DIM}; font-size: 12px; }}
QLabel#hudState {{ color: {c.TEXT_MID}; font-size: 12px; }}
QLabel#hudState[error="true"] {{ color: {c.RED_ALERT}; font-weight: 700; }}
QListWidget {{ background: transparent; border: none; font-size: 13px; outline: none; }}
QListWidget::item {{ padding: 8px 10px; border-radius: 8px; }}
QListWidget::item:hover {{ background: {c.BG_FIELD}; }}
QListWidget::item:selected {{ background: {soft}; color: {c.TEXT_BRIGHT}; }}
QTextBrowser {{ background: {c.BG_DEEP}; border: none; font-size: 14px; padding: 16px; }}
QLineEdit, QTextEdit, QComboBox, QSpinBox {{
    background: {c.BG_FIELD}; color: {c.TEXT_BRIGHT}; border: 1px solid {c.BORDER};
    border-radius: 8px; padding: 7px 10px; min-height: 20px;
    selection-background-color: {c.CYAN}; selection-color: {c.ON_ACCENT};
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {c.CYAN}; }}
QComboBox {{ padding-right: 30px; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 26px; border: none; }}
QComboBox::down-arrow {{ image: url({arrow}); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{
    background: {c.BG_FIELD}; border: 1px solid {c.BORDER}; outline: none; padding: 4px;
    selection-background-color: {c.CYAN}; selection-color: {c.ON_ACCENT};
}}
QFrame#composerFrame {{ background: {c.BG_FIELD}; border: 1px solid {c.BORDER}; border-radius: 14px; }}
QLineEdit#chatInput, QLineEdit#chatInput:focus {{ background: transparent; border: none; font-size: 18px; padding: 0px 5px; }}
QTextEdit#chatInput, QTextEdit#chatInput:focus {{ background: transparent; border: none; font-size: 16px; padding: 5px 4px 0px 4px; }}
QPushButton {{ background: {c.BG_FIELD}; border: 1px solid {c.BORDER}; border-radius: 8px; padding: 8px 14px; font-size: 13px; }}
QPushButton:hover {{ border-color: {c.CYAN}; }}
QPushButton:pressed {{ background: {soft}; }}
QPushButton:disabled {{ color: {c.TEXT_DIM}; }}
QPushButton#primary {{ background: {c.CYAN}; color: {c.ON_ACCENT}; border-color: {c.CYAN}; font-weight: 600; }}
QPushButton#primary:hover {{ background: {c.CYAN_DIM}; }}
QPushButton#composerIconButton, QPushButton#sendButton, QPushButton#agentStopButton {{
    background: transparent; border: none; border-radius: 10px; padding: 0;
}}
QPushButton#composerIconButton:hover, QPushButton#composerIconButton:checked, QPushButton#sendButton:hover {{ background: transparent; }}
QPushButton#composerIconButton::menu-indicator {{ image: none; width: 0; }}
QPushButton#sidebarAddBtn {{ padding: 2px 10px; font-size: 12px; }}
QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator, QMenu::indicator {{ width: 16px; height: 16px; border: 1px solid {c.TEXT_DIM}; border-radius: 4px; background: {c.BG_FIELD}; }}
QCheckBox::indicator:checked, QMenu::indicator:checked {{ image: url({check}); background: {c.CYAN}; border-color: {c.CYAN}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: {c.BG_PANEL}; width: 12px; margin: 0; }}
QScrollBar:horizontal {{ background: {c.BG_PANEL}; height: 12px; margin: 0; }}
QScrollBar::handle {{ background: {c.TEXT_DIM}; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical {{ min-height: 32px; }}
QScrollBar::handle:horizontal {{ min-width: 32px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QSlider::groove:horizontal {{ height: 4px; background: {c.BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c.CYAN}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {c.CYAN}; width: 16px; margin: -6px 0; border-radius: 8px; }}
QProgressBar {{ background: {c.BG_FIELD}; border: 1px solid {c.BORDER}; border-radius: 4px; color: transparent; }}
QProgressBar::chunk {{ background: {c.CYAN}; border-radius: 3px; }}
QMenu {{ background: {c.BG_PANEL}; border: 1px solid {c.BORDER}; padding: 4px; }}
QMenu::item {{ padding: 8px 22px; border-radius: 6px; }}
QMenu::item:selected {{ background: {soft}; }}
QMenu::separator {{ height: 1px; background: {c.BORDER}; margin: 3px 8px; }}
QToolTip {{ background: {c.BG_PANEL}; color: {c.TEXT_BRIGHT}; border: 1px solid {c.BORDER}; padding: 5px 8px; }}
QGroupBox {{ border: 1px solid {c.BORDER}; border-radius: 8px; margin-top: 12px; padding: 12px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 5px; }}
QFrame#attachmentChip {{ background: {c.BG_FIELD}; border: 1px solid {c.BORDER}; border-radius: 8px; }}
#chipBadge {{ background: {soft}; color: {c.CYAN}; border-radius: 4px; font-size: 10px; }}
#chipName {{ font-size: 12px; }}
#voiceSubtitleLabel {{ padding: 8px 12px; background: {c.BG_PANEL}; border: 1px solid {c.BORDER}; border-radius: 8px; }}
#voiceModeHint {{ color: {c.TEXT_DIM}; font-size: 12px; }}
QWidget#embeddedDialogPage {{ background: rgba(0, 0, 0, 150); }}
QFrame#embeddedDialogWindow {{ background: {c.BG_DEEP}; border: 1px solid {c.BORDER}; border-radius: 12px; }}
QWidget#embeddedDialogHeader, QWidget#embeddedDialogBody {{ background: {c.BG_DEEP}; border: none; }}
QLabel#embeddedDialogTitle {{ font-size: 17px; font-weight: 600; }}
QPushButton#embeddedDialogClose {{ background: transparent; border: none; font-size: 22px; padding: 0; }}
QPushButton#embeddedDialogClose:hover {{ background: {soft}; }}
#sidebarWidget {{ background: {c.BG_PANEL}; border: none; border-radius: 0; }}
QWidget#sidebarResizeHandle {{ background: transparent; }}
QWidget#sidebarResizeHandle:hover {{ background: {c.BORDER}; }}
QPushButton#navButton {{ background: transparent; border: none; border-radius: 10px; text-align: left; padding: 8px 10px; font-size: 13px; }}
QPushButton#navButton:hover, QPushButton#sidebarAddBtn:hover {{ background: {c.BG_FIELD}; }}
QPushButton#sidebarAddBtn {{ background: transparent; border: none; color: {c.TEXT_BRIGHT}; font-size: 18px; padding: 0 8px; }}
QLineEdit#chatSearch {{ background: transparent; border: 1px solid {c.BORDER}; border-radius: 10px; }}
QFrame#statusBar {{ border: none; }}
QFrame#composerFrame {{ border-radius: 23px; }}
QTextBrowser, QTextBrowser:focus {{ background: {c.BG_DEEP}; border: none; border-radius: 0; padding: 12px; }}
QTreeWidget#sideMenu {{ background: transparent; border: none; outline: none; }}
QTreeWidget#sideMenu::item {{ padding: 7px 4px; }}
QTreeWidget#sideMenu::item:hover, QTreeWidget#sideMenu::item:selected {{ background: {c.BG_FIELD}; color: {c.TEXT_BRIGHT}; }}
QLabel#heroTitle {{ font-size: 23px; font-weight: 600; padding-bottom: 14px; }}
QLabel#hudState[error="true"] {{ background: {c.rgba(c.RED_ALERT, 0.14)}; border-radius: 12px; padding: 5px 12px; }}
"""


JarvisTheme.set_preset("Тёмная") if QT_AVAILABLE else None


def _settings_theme_stylesheet(theme: str, contrast_secondary: str = None) -> str:
    """QSS выбранной темы для предпросмотра без смены глобальной палитры."""
    saved = {k: v for k, v in vars(JarvisTheme).items() if k.isupper() and k != "PRESETS"}
    JarvisTheme.set_preset(theme, contrast_secondary)
    sheet = JarvisTheme.qss()
    for key, value in saved.items():
        setattr(JarvisTheme, key, value)
    return sheet


def apply_nexus_theme(theme: str = "Тёмная", app: "QApplication" = None, contrast_secondary: str = None):
    """Применяет выбранную палитру ко всем окнам Nexus."""
    if not QT_AVAILABLE:
        return
    JarvisTheme.set_preset(theme, contrast_secondary)
    app = app or QApplication.instance()
    if app is None:
        return
    font = QFontDatabase.systemFont(QFontDatabase.GeneralFont)
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(JarvisTheme.qss())
    for widget in app.topLevelWidgets():
        widget.setStyleSheet(JarvisTheme.qss())


def apply_jarvis_theme(app: "QApplication"):
    """Совместимый псевдоним старой функции инициализации стиля."""
    apply_nexus_theme("Тёмная", app)


def style_nexus_window(widget, theme: str = "Тёмная"):
    """Синхронизирует стиль отдельного окна с общей темой приложения."""
    JarvisTheme.set_preset(theme)
    widget.setStyleSheet(JarvisTheme.qss())


# ═══════════════════════════════════════════════════════
# HUD УГЛОВЫЕ ВИДЖЕТЫ (декоративные элементы)
# ═══════════════════════════════════════════════════════

if QT_AVAILABLE:
    class HUDArcWidget(QWidget):
        """Общее состояние Nexus и чтение системного заряда для HUD."""

        STATE_IDLE     = "idle"
        STATE_THINKING = "thinking"
        STATE_RUNNING  = "running"
        STATE_DONE     = "done"
        STATE_ERROR    = "error"

        def __init__(self, parent=None):
            super().__init__(parent)
            self.setFixedSize(12, 12)
            self.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self._state = self.STATE_IDLE
            self._angle = 0.0
            self._pulse = 0.0
            self._has_battery = False
            self._battery_query_ok = False
            self._battery_percent = None
            self._charging = False
            self._ac_power = None
            self._remaining_minutes = None
            self._refresh_battery()
            self._battery_timer = QTimer(self)
            self._battery_timer.setInterval(30_000)
            self._battery_timer.timeout.connect(self._refresh_battery)
            self._battery_timer.start()

        def set_state(self, state: str):
            self._state = state
            self.update()

        def _refresh_battery(self):
            self._has_battery = False
            self._battery_query_ok = False
            self._battery_percent = None
            self._charging = False
            self._ac_power = None
            self._remaining_minutes = None
            if os.name == "nt":
                import ctypes

                class SystemPowerStatus(ctypes.Structure):
                    _fields_ = [
                        ("ACLineStatus", ctypes.c_ubyte),
                        ("BatteryFlag", ctypes.c_ubyte),
                        ("BatteryLifePercent", ctypes.c_ubyte),
                        ("Reserved1", ctypes.c_ubyte),
                        ("BatteryLifeTime", ctypes.c_ulong),
                        ("BatteryFullLifeTime", ctypes.c_ulong),
                    ]

                try:
                    status = SystemPowerStatus()
                    get_status = ctypes.windll.kernel32.GetSystemPowerStatus
                    get_status.argtypes = [ctypes.POINTER(SystemPowerStatus)]
                    get_status.restype = ctypes.c_int
                    if get_status(ctypes.byref(status)):
                        self._battery_query_ok = True
                        self._has_battery = status.BatteryFlag != 128
                        if self._has_battery and status.BatteryLifePercent != 255:
                            self._battery_percent = int(status.BatteryLifePercent)
                        self._charging = (
                            self._has_battery
                            and status.BatteryFlag != 255
                            and bool(status.BatteryFlag & 8)
                        )
                        if status.ACLineStatus != 255:
                            self._ac_power = bool(status.ACLineStatus)
                        if status.BatteryLifeTime != 0xFFFFFFFF:
                            self._remaining_minutes = int(status.BatteryLifeTime // 60)
                except (AttributeError, OSError):
                    pass

            if os.name != "nt":
                tooltip = "Данные аккумулятора доступны только в Windows"
            elif not self._battery_query_ok:
                tooltip = "Не удалось получить состояние аккумулятора"
            elif not self._has_battery:
                tooltip = "Аккумулятор не обнаружен"
            elif self._battery_percent is None:
                tooltip = "Уровень заряда аккумулятора недоступен"
            else:
                tooltip = f"Заряд аккумулятора: {self._battery_percent}%"
                if self._charging:
                    tooltip += " · Заряжается"
                elif self._ac_power:
                    tooltip += " · Подключён к питанию"
                elif self._remaining_minutes:
                    hours, minutes = divmod(self._remaining_minutes, 60)
                    tooltip += f" · Осталось: {hours} ч {minutes} мин"
            self.setToolTip(tooltip)
            self.setAccessibleName(tooltip)
            self.update()

        def paintEvent(self, event):
            """Статичная точка состояния; ошибка выделяется красным."""
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            color = {
                self.STATE_ERROR: JarvisTheme.RED_ALERT,
                self.STATE_IDLE: JarvisTheme.TEXT_DIM,
            }.get(self._state, JarvisTheme.CYAN)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(2, 2, 8, 8)
            p.end()


    # ═══════════════════════════════════════════════════════
    # HUD СТАТУС-БАР (нижняя полоска: задача / шаг / прогресс)
    # ═══════════════════════════════════════════════════════

    class HUDStatusBar(QWidget):
        """Нижняя HUD-полоска: текущая задача агента, шаг, прогресс-бар."""

        def __init__(self, parent=None):
            super().__init__(parent)
            self.setObjectName("hudStatusBar")
            self.setFixedHeight(36)
            layout = QHBoxLayout(self)
            layout.setContentsMargins(12, 2, 12, 2)
            layout.setSpacing(10)

            # Иконка
            self._icon = QLabel("◈")
            self._icon.setStyleSheet(f"color: {JarvisTheme.CYAN}; font-size: 14px;")
            self._icon.setFixedWidth(20)
            layout.addWidget(self._icon)

            # Задача
            self._task_lbl = QLabel("NEXUS READY")
            self._task_lbl.setObjectName("hudTaskLabel")
            layout.addWidget(self._task_lbl, stretch=2)

            # Шаг
            self._step_lbl = QLabel("")
            self._step_lbl.setObjectName("hudStepLabel")
            layout.addWidget(self._step_lbl, stretch=3)

            # Прогресс
            self._progress = QProgressBar()
            self._progress.setFixedWidth(100)
            self._progress.setFixedHeight(4)
            self._progress.setRange(0, 100)
            self._progress.setValue(0)
            self._progress.setTextVisible(False)
            layout.addWidget(self._progress)

            self._blink_state = False
            self._blink_timer = QTimer(self)
            self._blink_timer.timeout.connect(self._blink)
            self._active = False

        def set_task(self, task: str, active: bool = True):
            self._task_lbl.setText(task.upper()[:60])
            self._active = active
            if active:
                self._blink_timer.start(600)
                self._progress.setValue(0)
                # анимируем прогресс-бар
                self._prog_anim = QVariantAnimation(self)
                self._prog_anim.setStartValue(0)
                self._prog_anim.setEndValue(85)
                self._prog_anim.setDuration(8000)
                self._prog_anim.setEasingCurve(QEasingCurve.OutCubic)
                self._prog_anim.valueChanged.connect(self._progress.setValue)
                self._prog_anim.start()
            else:
                self._blink_timer.stop()
                self._icon.setStyleSheet(f"color: {JarvisTheme.GREEN_OK}; font-size: 14px;")

        def set_step(self, step: str):
            self._step_lbl.setText(step[:80])

        def set_done(self, success: bool = True):
            self._blink_timer.stop()
            self._active = False
            self._progress.setValue(100)
            color = JarvisTheme.GREEN_OK if success else JarvisTheme.RED_ALERT
            icon = "◈" if success else "⚠"
            self._icon.setStyleSheet(f"color: {color}; font-size: 14px;")
            self._icon.setText(icon)
            self._task_lbl.setText("TASK COMPLETE" if success else "ERROR")

        def _blink(self):
            self._blink_state = not self._blink_state
            color = JarvisTheme.CYAN if self._blink_state else JarvisTheme.CYAN_DIM
            self._icon.setStyleSheet(f"color: {color}; font-size: 14px;")


    # ═══════════════════════════════════════════════════════
    # КУРСОР АГЕНТА
    # ═══════════════════════════════════════════════════════

    class JarvisCursorWidget(QWidget):
        """
        Визуальный курсор-прицел агента.
        Слои:
        1. Внешний пульсирующий круг (glow-эффект, 3 слоя)
        2. Два вращающихся кольца (противоположные направления)
        3. Угловые скобки (4 угла, как в тактическом прицеле)
        4. Крест с gap по центру
        5. Центральный ромб (вращается медленно)
        6. Текстовая метка с курсивом и фоном

        Не использует Windows GDI / Win32 / ctypes рисование —
        только PySide6 QPainter.

        Публичные методы (show_at / show_label / hide_cursor) потокобезопасны:
        они лишь испускают сигналы, а реальная отрисовка/перемещение окна
        выполняется в GUI-потоке через подключённые слоты. Это важно, так как
        NexusAgentWorker вызывает их из фонового QThread.
        """
        SIZE = 96  # более заметный курсор в стиле Codex / Claude Code

        # Внутренние сигналы для потокобезопасного взаимодействия.
        _sig_show_at = Signal(int, int, str)
        _sig_show_label = Signal(str)
        _sig_hide = Signal()

        def __init__(self, parent=None):
            super().__init__(parent, Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.setFixedSize(self.SIZE, self.SIZE)
            self._label = ""
            self._angle_fast = 0.0   # быстрое кольцо
            self._angle_slow = 0.0   # медленное кольцо (обратное)
            self._diamond_angle = 0.0
            self._pulse = 0.0        # 0..1 пульс
            self._pulse_dir = 1

            # Подключаем внутренние сигналы к реальным реализациям,
            # которые будут выполняться в GUI-потоке (потому что сам
            # JarvisCursorWidget живёт в GUI-потоке — соединение сработает
            # как QueuedConnection автоматически для вызовов из другого потока).
            self._sig_show_at.connect(self._do_show_at)
            self._sig_show_label.connect(self._do_show_label)
            self._sig_hide.connect(self.hide)

            self.hide()

        # ── публичный потокобезопасный API ──────────────────────────────────

        def show_at(self, x: int, y: int, label: str = ""):
            """Показать курсор в точке (x, y) с подписью label.
            Безопасно вызывать из любого потока."""
            self._sig_show_at.emit(int(x), int(y), label or "")

        def show_label(self, label: str = ""):
            """Показать курсор у текущей позиции мыши (совместимо с cursor_show_cb(label)).
            Безопасно вызывать из любого потока."""
            self._sig_show_label.emit(label or "")

        def hide_cursor(self):
            """Скрыть курсор. Безопасно вызывать из любого потока."""
            self._sig_hide.emit()

        # ── реализации (выполняются строго в GUI-потоке) ───────────────────

        def _do_show_at(self, x: int, y: int, label: str):
            self._label = label
            half = self.SIZE // 2
            self.move(int(x) - half, int(y) - half)
            self.show()
            self.raise_()

        def _do_show_label(self, label: str):
            try:
                import pyautogui
                x, y = pyautogui.position()
            except Exception:
                x, y = 120, 120
            self._do_show_at(x, y, label)

        # ── анимация ─────────────────────────────────────────────────────

        def paintEvent(self, event):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            c = self.SIZE // 2
            p.setPen(QPen(QColor(JarvisTheme.CYAN), 2))
            p.drawEllipse(QPoint(c, c), 12, 12)
            p.setBrush(QColor(JarvisTheme.CYAN))
            p.drawEllipse(QPoint(c, c), 3, 3)
            if self._label:
                p.setPen(QColor("#ffffff"))
                box = QRect(4, c + 18, self.SIZE - 8, 20)
                p.fillRect(box, QColor(0, 0, 0, 200))
                p.drawText(box, Qt.AlignCenter, self._label[:14])
            p.end()


    class JarvisAgentOverlay(QWidget):
        """
        Полупрозрачный оверлей поверх экрана в режиме Computer Use.
        Показывает: текущий шаг агента, кнопку СТОП, кнопку ПРАВКИ.

        Сигналы испускаются через коллбэки (stop_callback / edit_callback),
        т.к. виджет может использоваться вне Qt-иерархии главного окна.
        """

        def __init__(
            self,
            stop_callback=None,
            edit_callback=None,
            parent=None,
        ):
            super().__init__(
                parent,
                Qt.WindowStaysOnTopHint
                | Qt.FramelessWindowHint
                | Qt.Tool
                | Qt.WindowTransparentForInput,
            )
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setWindowOpacity(0.0)
            self._stop_cb = stop_callback
            self._edit_cb = edit_callback
            self._step_text = "Инициализация…"
            self._blink = False
            self._blink_timer = QTimer(self)
            self._blink_timer.timeout.connect(self._do_blink)

            # Убираем флаг прозрачности для мыши на всём окне,
            # но сами кнопки ловят события
            self.setWindowFlag(Qt.WindowTransparentForInput, False)

            self._build_ui()

        def _build_ui(self):
            layout = QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addStretch()

            # Нижняя панель управления
            bottom = QWidget(self)
            bottom.setObjectName("hudStatusBar")
            bottom.setStyleSheet(
                f"background: {JarvisTheme.BG_PANEL};"
                f"border-top: 1px solid {JarvisTheme.BORDER};"
            )
            bottom.setFixedHeight(44)
            b_layout = QHBoxLayout(bottom)
            b_layout.setContentsMargins(14, 0, 14, 0)
            b_layout.setSpacing(12)

            # Иконка
            icon = QLabel("⬡")
            icon.setStyleSheet(f"color: {JarvisTheme.CYAN}; font-size: 16px;")
            b_layout.addWidget(icon)

            # Текущий шаг
            self._step_lbl = QLabel("AGENT RUNNING…")
            self._step_lbl.setStyleSheet(
                f"color: {JarvisTheme.CYAN}; font-size: 12px; "
                f"letter-spacing: 2px; font-weight: 600;"
            )
            b_layout.addWidget(self._step_lbl, stretch=3)

            b_layout.addStretch()

            # Кнопка ПРАВКИ
            self._edit_btn = QPushButton("✎  ПРАВКИ")
            self._edit_btn.setStyleSheet(
                f"QPushButton {{ background: rgba(0,80,140,180); color: {JarvisTheme.CYAN}; "
                f"border: 1px solid {JarvisTheme.CYAN_DIM}; border-radius: 4px; "
                f"padding: 5px 12px; font-size: 12px; font-weight: 700; letter-spacing: 1px; }}"
                f"QPushButton:hover {{ background: rgba(0,120,200,220); border-color: {JarvisTheme.CYAN}; }}"
            )
            self._edit_btn.setFixedHeight(28)
            self._edit_btn.clicked.connect(self._on_edit)
            b_layout.addWidget(self._edit_btn)

            # Кнопка СТОП
            self._stop_btn = QPushButton("■  СТОП")
            self._stop_btn.setStyleSheet(
                f"QPushButton {{ background: rgba(140,10,30,180); color: {JarvisTheme.RED_ALERT}; "
                f"border: 1px solid {JarvisTheme.RED_ALERT}; border-radius: 4px; "
                f"padding: 5px 12px; font-size: 12px; font-weight: 700; letter-spacing: 1px; }}"
                f"QPushButton:hover {{ background: rgba(200,20,50,220); }}"
            )
            self._stop_btn.setFixedHeight(28)
            self._stop_btn.clicked.connect(self._on_stop)
            b_layout.addWidget(self._stop_btn)

            layout.addWidget(bottom)

        def show_overlay(self, screen_rect=None):
            if screen_rect:
                self.setGeometry(screen_rect)
            else:
                try:
                    screen = QApplication.primaryScreen().geometry()
                    self.setGeometry(screen)
                except Exception:
                    self.resize(1920, 1080)
            self.show()
            self.raise_()
            self._blink_timer.start(600)

            anim = QVariantAnimation(self)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setDuration(300)
            anim.valueChanged.connect(self.setWindowOpacity)
            anim.start()
            self._anim = anim   # удерживаем ссылку

        def hide_overlay(self):
            self._blink_timer.stop()
            anim = QVariantAnimation(self)
            anim.setStartValue(self.windowOpacity())
            anim.setEndValue(0.0)
            anim.setDuration(200)
            anim.valueChanged.connect(self.setWindowOpacity)
            anim.finished.connect(self.hide)
            anim.start()
            self._anim_hide = anim

        def set_step(self, text: str):
            self._step_text = text
            self._step_lbl.setText(text.upper()[:100])

        def _do_blink(self):
            self._blink = not self._blink
            color = JarvisTheme.CYAN if self._blink else JarvisTheme.CYAN_DIM
            self._step_lbl.setStyleSheet(
                f"color: {color}; font-size: 12px; letter-spacing: 2px; font-weight: 600;"
            )

        def _on_stop(self):
            if self._stop_cb:
                self._stop_cb()

        def _on_edit(self):
            if self._edit_cb:
                self._edit_cb()

        def paintEvent(self, event):
            """Рисуем тонкую рамку по краям экрана."""
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            w, h = self.width(), self.height()
            pen = QPen(QColor(JarvisTheme.CYAN_DIM), 1.5)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(1, 1, w - 2, h - 44 - 2)
            p.end()


# ═══════════════════════════════════════════════════════════════
# === MODULE: nexus_skills.py ===
# ═══════════════════════════════════════════════════════════════

"""
nexus_skills.py — Система скиллов Nexus.

Скилл — это «способность» с:
  • описанием (что умеет)
  • system-промптом (как модель должна себя вести)
  • необязательным референсом (файл/папка с примером)
  • необязательным валидатором вывода

Встроенные скиллы:
  chess          — игра в шахматы (ASCII + ходы)
  godot_gd       — GDScript + Godot-сцены
  godot_csharp   — Godot C#
  unity          — Unity C# / MonoBehaviour
  unreal         — Unreal C++ / Blueprints
  blender_py     — Blender Python (bpy)
  pptx_pro       — Презентации PowerPoint
  3d_model       — Генерация STL/OBJ через Blender CLI
  web_app        — Полноценный веб-проект (HTML+CSS+JS)
  data_analysis  — Pandas/Matplotlib анализ данных
  api_server     — FastAPI сервер
  discord_bot    — Discord.py бот
  telegram_bot   — aiogram Telegram бот
  video_editing  — Монтаж и видео
  vibe_coding    — Быстрая разработка приложений
  computer_use   — Компьютер и файлы
  daily_life_*   — Планирование, дом, покупки, еда, поездки и учёба

Использование:
    # (combined) was: from nexus_skills import SkillRegistry, SKILLS

    reg = SkillRegistry()
    skill = reg.get("chess")
    print(skill.system_prompt)
    print(skill.format_task("Сыграй со мной в шахматы"))
"""



try:
    from PySide6.QtWidgets import (
        QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QComboBox,
        QListWidgetItem, QLabel, QPushButton, QLineEdit,
        QFileDialog, QTextEdit, QWidget,
    )
    from PySide6.QtCore import Qt, Signal
    from PySide6.QtGui import QColor, QFontMetrics, QTextFrameFormat
    _QT = True
except ImportError:
    _QT = False


if _QT:
    class _NexusDialogOverlay(QWidget):
        def eventFilter(self, watched, event):
            if watched is self.parentWidget() and event.type() == QEvent.Resize:
                self.setGeometry(watched.rect())
            return False


    def _exec_dialog_embedded(dialog):
        main_window = dialog.parentWidget()
        while main_window is not None and not hasattr(main_window, "dialog_stack"):
            main_window = main_window.parentWidget()
        if main_window is None:
            return QDialog.exec(dialog)

        from PySide6.QtCore import QEventLoop

        stack = main_window.dialog_stack
        original_parent = dialog.parentWidget()
        preferred_size = (
            getattr(dialog, "_nexus_requested_size", QSize())
            .expandedTo(dialog.minimumSize())
            .expandedTo(dialog.minimumSizeHint())
            .expandedTo(dialog.sizeHint())
        )
        if isinstance(dialog, NexusDialog):
            preferred_size = preferred_size.expandedTo(QSize(640, 480))
        if isinstance(dialog, _QtMessageBox):
            # В компактном embedded-диалоге нижняя строка кнопок обрезалась.
            font = dialog.font()
            font.setPixelSize(15)
            text_height = QFontMetrics(font).boundingRect(
                0, 0, 440, 10000, Qt.TextWordWrap | Qt.TextWrapAnywhere, dialog.text()).height()
            preferred_size = preferred_size.expandedTo(QSize(600, max(300, text_height + 190)))
        if isinstance(dialog, _QtInputDialog):
            multiline = dialog.testOption(_QtInputDialog.UsePlainTextEditForTextInput)
            preferred_size = QSize(440, 360 if multiline else 210)
            dialog.setOkButtonText("Готово")
            dialog.setCancelButtonText("Отмена")
        available_size = stack.size() - QSize(48, 48)
        available_size = available_size.expandedTo(QSize(320, 240))
        window_size = QSize(
            min(preferred_size.width(), available_size.width()),
            min(preferred_size.height(), available_size.height()),
        )
        body_size = QSize(window_size.width(), max(160, window_size.height() - 52))

        overlay = _NexusDialogOverlay(stack)
        overlay.setObjectName("embeddedDialogPage")
        overlay.setGeometry(stack.rect())
        stack.installEventFilter(overlay)
        overlay_layout = QVBoxLayout(overlay)
        overlay_layout.setContentsMargins(24, 24, 24, 24)
        fullscreen = isinstance(dialog, (SettingsDialog, PluginSettingsDialog, SkillPickerDialog))
        if fullscreen:
            overlay_layout.setContentsMargins(0, 0, 0, 0)
        else:
            overlay_layout.addStretch(1)

        window = QFrame(overlay)
        window.setObjectName("embeddedDialogWindow")
        if fullscreen:
            window.setStyleSheet(f"QFrame#embeddedDialogWindow {{ border: none; border-radius: 0; background: {JarvisTheme.BG_DEEP}; }}")
        else:
            window.setFixedSize(window_size)
        window_layout = QVBoxLayout(window)
        window_layout.setContentsMargins(1, 1, 1, 1)
        window_layout.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(16, 0, 10, 0)
        header.setSpacing(8)
        title = QLabel(dialog.windowTitle())
        title.setObjectName("embeddedDialogTitle")
        title.setWordWrap(True)
        header.addWidget(title, 1)
        close_button = QPushButton("×")
        close_button.setObjectName("embeddedDialogClose")
        close_button.setFixedSize(36, 36)
        close_button.setToolTip("Назад")
        close_button.clicked.connect(dialog.reject)
        header.addWidget(close_button)
        header_widget = QWidget(window)
        header_widget.setObjectName("embeddedDialogHeader")
        header_widget.setFixedHeight(50)
        header_widget.setLayout(header)
        window_layout.addWidget(header_widget)
        if isinstance(dialog, SettingsDialog):
            header_widget.hide()  # название и крестик настройки рисуют сами, без полосы сверху

        body = QWidget(window)
        body.setObjectName("embeddedDialogBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(12, 8, 12, 12)
        if isinstance(dialog, SettingsDialog):
            body_layout.setContentsMargins(8, 0, 8, 0)
        if isinstance(dialog, _QtMessageBox):
            dialog.setStyleSheet(dialog.styleSheet() + """
                QMessageBox { background: transparent; }
                QMessageBox QLabel { color: palette(text); font-size: 15px; }
                QMessageBox QPushButton {
                    min-width: 88px; min-height: 34px; padding: 4px 14px;
                    border: 1px solid palette(mid); border-radius: 8px;
                    background: palette(button); color: palette(button-text);
                }
                QMessageBox QPushButton:hover { background: palette(midlight); }
                QMessageBox QPushButton:default {
                    background: #2687d9; color: white; border-color: #2687d9;
                }
            """)
            yes_button = dialog.button(_QtMessageBox.Yes)
            no_button = dialog.button(_QtMessageBox.No)
            deleting = "удал" in f"{dialog.windowTitle()} {dialog.text()}".lower()
            if yes_button:
                yes_button.setText("Удалить" if deleting else "Разрешить")
            if no_button:
                no_button.setText("Отмена")
            all_button = dialog.button(_QtMessageBox.YesToAll)
            if all_button:
                all_button.setText("До конца задачи")
        body_layout.addWidget(dialog)
        window_layout.addWidget(body, 1)
        if fullscreen:
            overlay_layout.addWidget(window, 1)
        else:
            overlay_layout.addWidget(window, 0, Qt.AlignHCenter)
            overlay_layout.addStretch(1)

        dialog.setParent(body, Qt.Widget)
        dialog.setWindowFlags(Qt.Widget)
        dialog.setMinimumSize(0, 0)
        dialog.resize(body_size)
        dialog.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        loop = QEventLoop()
        finished_slot = loop.quit
        dialog.finished.connect(finished_slot)
        shortcut_states = [
            (shortcut, shortcut.isEnabled())
            for shortcut in getattr(main_window, "_nexus_shortcuts", [])
        ]
        for shortcut, _was_enabled in shortcut_states:
            shortcut.setEnabled(False)
        # Кружок всегда поверх окон, поэтому на время диалога он скрывается.
        launcher = getattr(main_window, "quick_launcher", None)
        restore_launcher = bool(launcher and launcher.isVisible())
        if restore_launcher:
            launcher.hide()
        try:
            overlay.show()
            overlay.raise_()
            dialog.show()
            dialog.setFocus(Qt.OtherFocusReason)
            loop.exec()
            return dialog.result()
        finally:
            for shortcut, was_enabled in shortcut_states:
                shortcut.setEnabled(was_enabled)
            try:
                dialog.finished.disconnect(finished_slot)
            except (RuntimeError, TypeError):
                pass
            dialog.hide()
            if restore_launcher:
                launcher.show()
            body_layout.removeWidget(dialog)
            dialog.setParent(original_parent or stack, Qt.Widget)
            stack.removeEventFilter(overlay)
            overlay.hide()
            overlay.deleteLater()

    class NexusDialog(QDialog):
        """Диалог, отображаемый отдельным окном поверх главного окна Nexus."""

        def resize(self, *args):
            super().resize(*args)
            self._nexus_requested_size = QSize(self.width(), self.height())

        def exec(self):
            return _exec_dialog_embedded(self)


if _QT:
    class SkillPickerDialog(NexusDialog):
        """
        Диалог выбора скилла с поиском и возможностью задать референс.
        Возвращает (skill_id, reference_path | None).
        """

        skill_selected = Signal(str, str)   # skill_id, reference_path

        def __init__(self, registry: SkillRegistry, parent=None, theme: str = "Тёмная"):
            super().__init__(parent)
            self.setWindowTitle("Nexus Skills")
            self.resize(640, 500)
            self._reg = registry
            self._selected_id: Optional[str] = None
            self._ref_path: str = ""
            self._build_ui(theme)

        def _build_ui(self, theme: str):
            is_dark = theme != "Светлая"
            JarvisTheme.set_preset(theme)
            bg, panel = JarvisTheme.BG_DEEP, JarvisTheme.BG_FIELD
            text, cyan, border = JarvisTheme.TEXT_BRIGHT, JarvisTheme.CYAN, JarvisTheme.BORDER

            self.setStyleSheet(f"""
                QDialog {{ background: {bg}; color: {text}; }}
                QLabel {{ color: {text}; }}
                QLineEdit, QTextEdit {{
                    background: {panel}; color: {text};
                    border: 1px solid {border}; border-radius: 4px; padding: 7px;
                }}
                QLineEdit:focus {{ border-color: {cyan}; }}
                QListWidget {{
                    background: {panel}; color: {text};
                    border: 1px solid {border}; border-radius: 4px; outline: none;
                }}
                QListWidget::item {{ padding: 9px 10px; border-radius: 3px; }}
                QListWidget::item:selected {{ background: rgba(0,180,220,0.15); color: {cyan}; }}
                QListWidget::item:hover {{ background: rgba(0,120,180,0.08); }}
                QPushButton {{
                    background: {panel}; color: {text};
                    border: 1px solid {border}; border-radius: 4px;
                    padding: 8px 14px; font-size: 13px;
                }}
                QPushButton:hover {{ border-color: {cyan}; color: {cyan}; }}
                QPushButton#activate {{
                    background: rgba(0,80,140,180); color: {cyan};
                    border: 1px solid {cyan}; font-weight: 700;
                }}
            """)

            layout = QVBoxLayout(self)
            layout.setSpacing(10)

            # Заголовок
            title = QLabel("NEXUS SKILLS")
            title.setStyleSheet(f"color: {cyan}; font-size: 18px; font-weight: 700; letter-spacing: 3px;")
            layout.addWidget(title)

            # Поиск
            self._search = QLineEdit()
            self._search.setPlaceholderText("Поиск скилла…")
            self._search.textChanged.connect(self._filter)
            layout.addWidget(self._search)

            self._category = QComboBox()
            self._category.addItem("Все направления")
            for category in sorted({skill.category for skill in self._reg.all()}):
                self._category.addItem(category)
            self._category.currentTextChanged.connect(
                lambda _value: self._filter(self._search.text())
            )
            layout.addWidget(self._category)

            # Список
            self._list = QListWidget()
            self._list.currentItemChanged.connect(self._on_select)
            layout.addWidget(self._list, stretch=2)

            # Описание
            self._desc = QTextEdit()
            self._desc.setReadOnly(True)
            self._desc.setFixedHeight(118)
            layout.addWidget(self._desc)

            # Референс (необязательно)
            ref_row = QHBoxLayout()
            self._ref_label = QLabel("Референс (необязательно): не задан")
            self._ref_label.setStyleSheet(f"color: {cyan}; font-size: 12px;")
            ref_row.addWidget(self._ref_label, stretch=1)
            ref_btn = QPushButton("Задать референс")
            ref_btn.clicked.connect(self._pick_reference)
            ref_row.addWidget(ref_btn)
            clear_ref = QPushButton("✕")
            clear_ref.setFixedWidth(30)
            clear_ref.clicked.connect(self._clear_reference)
            ref_row.addWidget(clear_ref)
            layout.addLayout(ref_row)

            # Кнопки
            btn_row = QHBoxLayout()
            custom_btn = QPushButton("+ Свой скилл")
            custom_btn.setToolTip("Создать скилл по своему описанию (референс не нужен)")
            custom_btn.clicked.connect(self._create_custom)
            btn_row.addWidget(custom_btn)
            btn_row.addStretch()
            cancel = QPushButton("Отмена")
            cancel.clicked.connect(self.reject)
            btn_row.addWidget(cancel)
            self._activate_btn = QPushButton("Активировать")
            self._activate_btn.setObjectName("activate")
            self._activate_btn.setEnabled(False)
            self._activate_btn.clicked.connect(self._on_activate)
            btn_row.addWidget(self._activate_btn)
            layout.addLayout(btn_row)

            self._populate(self._reg.all())
            style_nexus_window(self, theme)

        def _populate(self, skills: List[Skill]):
            self._list.clear()
            for s in sorted(skills, key=lambda skill: (skill.category, skill.name.lower())):
                item = QListWidgetItem(f"{s.icon}  {s.name}")
                item.setData(Qt.UserRole, s.id)
                item.setToolTip(s.description)
                self._list.addItem(item)

        def _filter(self, query: str):
            skills = self._reg.search(query) if query.strip() else self._reg.all()
            category = self._category.currentText()
            if category != "Все направления":
                skills = [skill for skill in skills if skill.category == category]
            self._populate(skills)

        def _on_select(self, item):
            if not item:
                return
            sid = item.data(Qt.UserRole)
            skill = self._reg.get(sid)
            if skill:
                self._selected_id = sid
                self._desc.setPlainText(
                    f"{skill.icon} {skill.name}\n{skill.category}\n{skill.description}\n\n"
                    f"Инструменты: {', '.join(cap.name for cap in self._reg.capability_manifest([sid])) or 'только разговорный профиль'}\n"
                    f"Тэги: {', '.join(skill.tags)}"
                )
                self._activate_btn.setEnabled(True)

        def _pick_reference(self):
            path, _ = QFileDialog.getOpenFileName(
                self, "Выбери файл-референс", "",
                "Все файлы (*);;Python (*.py);;GDScript (*.gd);;C# (*.cs);;JSON (*.json)",
            )
            if not path:
                # Попробуем папку
                path = QFileDialog.getExistingDirectory(self, "Или выбери папку-референс")
            if path:
                self._ref_path = path
                name = os.path.basename(path)
                self._ref_label.setText(f"Референс: {name}")

        def _clear_reference(self):
            self._ref_path = ""
            self._ref_label.setText("Референс (необязательно): не задан")

        def _create_custom(self):
            """Диалог создания своего скилла только по названию и описанию."""
            name, ok = QInputDialog.getText(self, "Свой скилл", "Название скилла:")
            if not ok or not name.strip():
                return
            desc, ok2 = QInputDialog.getMultiLineText(
                self, "Свой скилл",
                "Кратко опиши, что должен уметь скилл\n(например: «Пиши поэмы в стиле Маяковского»):",
            )
            if not ok2:
                return
            available = ", ".join(sorted(self._reg._capabilities))
            selected_caps, ok3 = QInputDialog.getText(
                self, "Инструменты скилла",
                "Capability IDs через запятую (пусто — без инструментов):\n" + available,
                text="files,developer",
            )
            if not ok3:
                return
            capability_ids = [item.strip() for item in selected_caps.split(",") if item.strip()]
            skill_id = self._reg.create_custom(
                name.strip(), (desc or "").strip(), capability_ids=capability_ids,
            )
            persist_custom_skill_registry(self._reg)
            if self._category.findText("Мои скиллы") < 0:
                self._category.addItem("Мои скиллы")
            self._populate(self._reg.all())
            for i in range(self._list.count()):
                it = self._list.item(i)
                if it.data(Qt.UserRole) == skill_id:
                    self._list.setCurrentItem(it)
                    break
            self._selected_id = skill_id
            self._activate_btn.setEnabled(True)

        def _on_activate(self):
            if self._selected_id:
                self.skill_selected.emit(self._selected_id, self._ref_path)
                self.accept()

        def result_skill(self):
            return self._selected_id, self._ref_path


# ═══════════════════════════════════════════════════════════════
# === MODULE: nexus_agent_core.py ===
# ═══════════════════════════════════════════════════════════════

"""
nexus_agent_core.py — Агентное ядро Nexus.

Возможности:
  • Многошаговый агент (план → действие → результат → следующий шаг)
  • Собственный курсор-прицел для действий агента
  • Пауза / «Дай правки» — агент останавливается и ждёт ввода
  • Экстренная остановка через Escape / кнопку СТОП
  • Полный лог шагов с возможностью просмотра
  • Интеграция со скиллами (nexus_skills.ActiveSkillManager)
  • Поддержка 20+ ACTION-типов (компьютер, файлы, браузер, плагины, код)

Как использовать:
    worker = NexusAgentWorker(
        user_input="Создай Flappy Bird в Godot",
        messages_history=[...],
        skill_manager=skill_mgr,       # опционально
        preferred_model="...",
        temperature=0.4,
    )
    worker.step_update.connect(on_step)
    worker.finished_response.connect(on_finish)
    worker.edit_requested.connect(on_edit)   # пользователь нажал «Правки»
    worker.start()

    # Чтобы дать правку:
    worker.submit_edit("Не используй синглтон, а инжектируй зависимость")

    # Чтобы остановить:
    worker.stop()
"""



_QtMessageBox = QMessageBox
_QtInputDialog = QInputDialog
_QtFileDialog = QFileDialog


class NexusMessageBox(_QtMessageBox):
    def exec(self):
        return _exec_dialog_embedded(self)

    @staticmethod
    def _show(parent, title, text, icon, buttons, default_button):
        box = NexusMessageBox(icon, title, str(text), buttons, parent)
        if default_button != _QtMessageBox.NoButton:
            box.setDefaultButton(default_button)
        return box.exec()

    @staticmethod
    def information(parent, title, text, buttons=_QtMessageBox.Ok, defaultButton=_QtMessageBox.NoButton):
        return NexusMessageBox._show(parent, title, text, _QtMessageBox.Information, buttons, defaultButton)

    @staticmethod
    def warning(parent, title, text, buttons=_QtMessageBox.Ok, defaultButton=_QtMessageBox.NoButton):
        return NexusMessageBox._show(parent, title, text, _QtMessageBox.Warning, buttons, defaultButton)

    @staticmethod
    def critical(parent, title, text, buttons=_QtMessageBox.Ok, defaultButton=_QtMessageBox.NoButton):
        return NexusMessageBox._show(parent, title, text, _QtMessageBox.Critical, buttons, defaultButton)

    @staticmethod
    def question(parent, title, text, buttons=_QtMessageBox.Yes | _QtMessageBox.No,
                 defaultButton=_QtMessageBox.NoButton):
        return NexusMessageBox._show(parent, title, text, _QtMessageBox.Question, buttons, defaultButton)


class NexusInputDialog(_QtInputDialog):
    def exec(self):
        return _exec_dialog_embedded(self)

    @staticmethod
    def getText(parent, title, label, echo=QLineEdit.Normal, text="", *args, **kwargs):
        dialog = NexusInputDialog(parent)
        dialog.setWindowTitle(title)
        dialog.setLabelText(label)
        dialog.setInputMode(_QtInputDialog.TextInput)
        dialog.setTextEchoMode(echo)
        dialog.setTextValue(text)
        accepted = dialog.exec() == QDialog.Accepted
        return dialog.textValue(), accepted

    @staticmethod
    def getMultiLineText(parent, title, label, text="", *args, **kwargs):
        dialog = NexusInputDialog(parent)
        dialog.setWindowTitle(title)
        dialog.setLabelText(label)
        dialog.setInputMode(_QtInputDialog.TextInput)
        dialog.setOption(_QtInputDialog.UsePlainTextEditForTextInput, True)
        dialog.setTextValue(text)
        accepted = dialog.exec() == QDialog.Accepted
        return dialog.textValue(), accepted


class NexusFileDialog(_QtFileDialog):
    def exec(self):
        return _exec_dialog_embedded(self)

    @staticmethod
    def _create(parent, caption, directory, name_filter, options, mode, accept_mode):
        dialog = NexusFileDialog(parent, caption, directory)
        dialog.setOption(_QtFileDialog.DontUseNativeDialog, True)
        if options is not None:
            dialog.setOptions(options | _QtFileDialog.DontUseNativeDialog)
        if name_filter:
            dialog.setNameFilter(name_filter)
        dialog.setFileMode(mode)
        dialog.setAcceptMode(accept_mode)
        return dialog

    @staticmethod
    def getOpenFileName(parent=None, caption="", directory="", filter="", initialFilter="", options=None):
        dialog = NexusFileDialog._create(
            parent, caption, directory, filter, options,
            _QtFileDialog.ExistingFile, _QtFileDialog.AcceptOpen,
        )
        if initialFilter:
            dialog.selectNameFilter(initialFilter)
        if dialog.exec() != QDialog.Accepted:
            return "", dialog.selectedNameFilter()
        selected = dialog.selectedFiles()
        return (selected[0] if selected else ""), dialog.selectedNameFilter()

    @staticmethod
    def getOpenFileNames(parent=None, caption="", directory="", filter="", initialFilter="", options=None):
        dialog = NexusFileDialog._create(
            parent, caption, directory, filter, options,
            _QtFileDialog.ExistingFiles, _QtFileDialog.AcceptOpen,
        )
        if initialFilter:
            dialog.selectNameFilter(initialFilter)
        if dialog.exec() != QDialog.Accepted:
            return [], dialog.selectedNameFilter()
        return dialog.selectedFiles(), dialog.selectedNameFilter()

    @staticmethod
    def getSaveFileName(parent=None, caption="", directory="", filter="", initialFilter="", options=None):
        dialog = NexusFileDialog._create(
            parent, caption, directory, filter, options,
            _QtFileDialog.AnyFile, _QtFileDialog.AcceptSave,
        )
        if initialFilter:
            dialog.selectNameFilter(initialFilter)
        if dialog.exec() != QDialog.Accepted:
            return "", dialog.selectedNameFilter()
        selected = dialog.selectedFiles()
        return (selected[0] if selected else ""), dialog.selectedNameFilter()

    @staticmethod
    def getExistingDirectory(parent=None, caption="", directory="", options=None):
        dialog = NexusFileDialog._create(
            parent, caption, directory, "", options,
            _QtFileDialog.Directory, _QtFileDialog.AcceptOpen,
        )
        dialog.setOption(_QtFileDialog.ShowDirsOnly, True)
        if dialog.exec() != QDialog.Accepted:
            return ""
        selected = dialog.selectedFiles()
        return selected[0] if selected else ""


QMessageBox = NexusMessageBox
QInputDialog = NexusInputDialog
QFileDialog = NexusFileDialog

class ImageGenDialog(NexusDialog):
    """
    Диалог генерации изображений.
    Открывается кнопкой «Создать изображение» или автоматически при триггерном запросе.
    """
    image_ready = Signal(str, str)   # (путь, prompt)

    def __init__(self, settings: dict, initial_prompt: str = "", parent=None):
        super().__init__(parent)
        self.settings = settings
        self.worker = None
        self.setWindowTitle("Nexus — Генерация изображений")
        self.setMinimumWidth(520)
        self.setModal(True)
        self._build_ui(initial_prompt)

    def _build_ui(self, initial_prompt: str):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 20)

        # Заголовок
        title = QLabel("Генерация изображений ИИ")
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(title)

        hint = QLabel(
            "Опишите изображение на русском или английском языке. "
            "Nexus отправит запрос вашему ИИ-провайдеру."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #9296a0; font-size: 12px;")
        layout.addWidget(hint)

        # Поле промпта
        prompt_label = QLabel("Описание изображения:")
        prompt_label.setStyleSheet("font-weight: 600;")
        layout.addWidget(prompt_label)

        self.prompt_edit = QTextEdit()
        self.prompt_edit.setPlaceholderText(
            "Пример: Космический корабль над планетой Земля, реалистичный стиль, 4K"
        )
        self.prompt_edit.setFixedHeight(90)
        if initial_prompt:
            self.prompt_edit.setPlainText(initial_prompt)
        layout.addWidget(self.prompt_edit)

        # Параметры
        params_row = QHBoxLayout()

        # Размер
        size_col = QVBoxLayout()
        size_col.addWidget(QLabel("Размер:"))
        self.size_combo = QComboBox()
        for s in IMAGE_GEN_SIZES:
            self.size_combo.addItem(s, s)
        size_col.addWidget(self.size_combo)
        params_row.addLayout(size_col)

        # Качество (только DALL·E 3)
        quality_col = QVBoxLayout()
        quality_col.addWidget(QLabel("Качество:"))
        self.quality_combo = QComboBox()
        for q in IMAGE_GEN_QUALITIES:
            self.quality_combo.addItem(q.capitalize(), q)
        quality_col.addWidget(self.quality_combo)
        params_row.addLayout(quality_col)

        # Стиль (только DALL·E 3)
        style_col = QVBoxLayout()
        style_col.addWidget(QLabel("Стиль:"))
        self.style_combo = QComboBox()
        for sty in IMAGE_GEN_STYLES:
            self.style_combo.addItem(sty.capitalize(), sty)
        style_col.addWidget(self.style_combo)
        params_row.addLayout(style_col)

        layout.addLayout(params_row)

        # Статус
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #35b779; font-size: 12px;")
        layout.addWidget(self.status_label)

        # Прогресс-бар
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # indeterminate
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setStyleSheet(
            "QProgressBar { border: none; background: #2b2d33; border-radius: 2px; }"
            "QProgressBar::chunk { background: #8296ff; border-radius: 2px; }"
        )
        layout.addWidget(self.progress_bar)

        # Кнопки
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.cancel_btn = QPushButton("Отмена")
        self.cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_btn)
        self.gen_btn = QPushButton("Создать")
        self.gen_btn.setObjectName("primary")
        self.gen_btn.clicked.connect(self._on_generate)
        btn_row.addWidget(self.gen_btn)
        layout.addLayout(btn_row)
        style_nexus_window(self, self.settings.get("theme", "Тёмная"))

    def _on_generate(self):
        prompt = self.prompt_edit.toPlainText().strip()
        if not prompt:
            QMessageBox.warning(self, "Nexus", "Введите описание изображения.")
            return
        api_key = self.settings.get("api_key", "")
        if not api_key:
            QMessageBox.warning(
                self, "Nexus",
                "Укажите API-ключ в настройках Nexus.\n"
                "Для генерации изображений нужен ключ OpenAI (DALL·E) или fal.ai."
            )
            return

        self.gen_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.status_label.setText("Генерирую изображение…")

        self.worker = ImageGenWorker(
            prompt=prompt,
            settings=self.settings,
            size=self.size_combo.currentData(),
            quality=self.quality_combo.currentData(),
            style=self.style_combo.currentData(),
            parent=self,
        )
        self.worker.progress.connect(lambda msg: self.status_label.setText(msg))
        self.worker.finished.connect(self._on_finished)
        self.worker.start()

    @Slot(bool, str, str)
    def _on_finished(self, ok: bool, path: str, err: str):
        self.progress_bar.setVisible(False)
        self.gen_btn.setEnabled(True)
        self.cancel_btn.setEnabled(True)
        if ok and path:
            prompt = self.prompt_edit.toPlainText().strip()
            self.status_label.setText("Изображение готово!")
            self.image_ready.emit(path, prompt)
            QTimer.singleShot(600, self.accept)
        else:
            self.status_label.setText(f"Ошибка: {err}")
            QMessageBox.warning(self, "Nexus — Генерация", f"Не удалось создать изображение:\n{err}")


# ── Кнопка генерации изображений ─────────────────────────────────────

class ImageGenButton(QPushButton):
    """Кнопка генерации изображений — иконка кисточки."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Создать изображение (кисть / генерация)")

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(18, 18)
        painter.scale(1.0, 1.0)
        painter.translate(-18, -18)

        color = QColor(JarvisTheme.TEXT_BRIGHT) if self.isEnabled() else QColor(JarvisTheme.TEXT_DIM)
        pen = QPen(color, 1.5)
        pen.setJoinStyle(Qt.RoundJoin)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        # Масштабируем и центрируем векторную сетку 24x24 под размер кнопки
        size = min(self.width(), self.height()) * 0.68
        painter.save()
        painter.translate((self.width() - size) / 2, (self.height() - size) / 2)
        painter.scale(size / 24.0, size / 24.0)

        # 1. Ручка + металлический ободок (верхняя часть)
        handle = QPainterPath()
        handle.moveTo(9.8, 12.2)
        handle.cubicTo(13.2, 7.6, 17.6, 3.6, 19.6, 3.4)
        handle.cubicTo(20.6, 3.3, 21.1, 4.1, 20.6, 5.2)
        handle.cubicTo(19.6, 7.5, 15.8, 11.6, 11.8, 14.2)
        handle.closeSubpath()
        painter.drawPath(handle)

        # 2. Двойная полоса на ободке (ферруле)
        painter.drawLine(QPointF(11.1, 10.6), QPointF(13.2, 12.7))
        painter.drawLine(QPointF(12.2, 9.5), QPointF(14.3, 11.6))

        # 3. Пучок ворса с изогнутым кончиком
        bristles = QPainterPath()
        bristles.moveTo(9.8, 12.2)
        bristles.cubicTo(7.4, 12.0, 5.8, 13.8, 5.4, 16.4)
        bristles.cubicTo(5.1, 18.0, 4.2, 19.1, 3.2, 19.6)
        bristles.cubicTo(5.8, 20.8, 9.2, 20.2, 10.8, 18.2)
        bristles.cubicTo(11.9, 16.9, 12.1, 15.3, 11.8, 14.2)
        painter.drawPath(bristles)

        # 4. Волнистая линия перехода краски на кончике ворса
        wave = QPainterPath()
        wave.moveTo(5.6, 15.6)
        wave.cubicTo(6.1, 16.8, 7.4, 16.2, 7.5, 17.5)
        wave.cubicTo(7.6, 18.8, 8.8, 18.2, 9.6, 19.1)
        painter.drawPath(wave)

        # 5. Тонкие штрихи внутри ворса
        stroke1 = QPainterPath()
        stroke1.moveTo(9.4, 13.6)
        stroke1.cubicTo(8.5, 14.0, 7.8, 14.7, 7.6, 15.4)
        painter.drawPath(stroke1)

        stroke2 = QPainterPath()
        stroke2.moveTo(10.6, 14.8)
        stroke2.cubicTo(10.3, 15.7, 9.7, 16.4, 9.0, 16.8)
        painter.drawPath(stroke2)

        painter.restore()

class PluginSettingsDialog(NexusDialog):
    """Настройка подключаемых сервисов Nexus."""

    def __init__(self, current_plugins=None, parent=None, theme="Тёмная", contrast_secondary=None):
        super().__init__(parent)
        self.setWindowTitle(" Плагины Nexus")
        # Широкое, но умеренное по высоте окно (раньше было узким и слишком высоким).
        self.resize(700, 780)
        self.setMinimumSize(500, 620)
        self.plugins = get_plugin_settings({"plugins": current_plugins or {}})
        self.setStyleSheet(_settings_theme_stylesheet(theme, contrast_secondary))

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setAlignment(Qt.AlignHCenter)
        content = QWidget()
        content.setObjectName("settingsContent")
        content.setMaximumWidth(760)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        column = QVBoxLayout(content)
        column.setContentsMargins(14, 12, 14, 16)
        column.setSpacing(10)
        intro = QLabel("Включите нужные подключения. Токены и пароли хранятся на этом компьютере.",
                       objectName="settingsIntro")
        intro.setWordWrap(True)
        column.addWidget(intro)
        left_col = right_col = column

        def section(title):
            column.addWidget(QLabel(title, objectName="sectionTitle"))

        # ---- Левая колонка: GitHub, Email ----
        section("Разработка")
        self.github_enabled = QCheckBox("GitHub")
        self.github_enabled.setChecked(self.plugins["github"]["enabled"])
        left_col.addWidget(self.github_enabled)
        left_col.addWidget(QLabel("GitHub Personal Access Token (необязательно для публичного поиска):"))
        self.github_token = QLineEdit(self.plugins["github"].get("token", ""))
        self.github_token.setEchoMode(QLineEdit.Password)
        self.github_token.setPlaceholderText("ghp_... / github_pat_...")
        left_col.addWidget(self.github_token)

        section("Почта")
        self.email_enabled = QCheckBox("Email")
        self.email_enabled.setChecked(self.plugins["email"]["enabled"])
        left_col.addWidget(self.email_enabled)
        email_grid = QVBoxLayout()
        for label, attr, default in [
            ("SMTP host", "smtp_host", "smtp.gmail.com"),
            ("SMTP port", "smtp_port", "465"),
            ("Логин", "username", ""),
            ("Пароль / App Password", "password", ""),
            ("Отправитель", "from", ""),
        ]:
            email_grid.addWidget(QLabel(label))
            edit = QLineEdit(str(self.plugins["email"].get(attr, default)))
            if attr == "password":
                edit.setEchoMode(QLineEdit.Password)
            setattr(self, f"email_{attr.replace('-', '_')}", edit)
            email_grid.addWidget(edit)
        left_col.addLayout(email_grid)

        # ---- Правая колонка: Telegram, Word, VS Code, Browser, Excel, PowerPoint ----
        section("Отправка в Telegram")
        self.telegram_enabled = QCheckBox("Telegram")
        self.telegram_enabled.setChecked(self.plugins["telegram"]["enabled"])
        right_col.addWidget(self.telegram_enabled)
        right_col.addWidget(QLabel("Bot Token:"))
        self.telegram_token = QLineEdit(self.plugins["telegram"].get("bot_token", ""))
        self.telegram_token.setEchoMode(QLineEdit.Password)
        self.telegram_token.setPlaceholderText("123456:ABC...")
        right_col.addWidget(self.telegram_token)
        right_col.addWidget(QLabel("Chat ID по умолчанию:"))
        self.telegram_chat = QLineEdit(self.plugins["telegram"].get("chat_id", ""))
        right_col.addWidget(self.telegram_chat)

        section("Инструменты")
        self.word_enabled = QCheckBox("Word (DOCX)")
        self.word_enabled.setChecked(self.plugins["word"]["enabled"])
        right_col.addWidget(self.word_enabled)

        self.vscode_enabled = QCheckBox("VS Code")
        self.vscode_enabled.setChecked(self.plugins["vscode"]["enabled"])
        right_col.addWidget(self.vscode_enabled)
        right_col.addWidget(QLabel("Команда/путь к Code.exe:"))
        self.vscode_executable = QLineEdit(self.plugins["vscode"].get("executable", "code"))
        right_col.addWidget(self.vscode_executable)

        # Остальные встроенные плагины уже используют локальные функции Nexus.
        self.browser_enabled = QCheckBox("Browser")
        self.browser_enabled.setChecked(self.plugins["browser"]["enabled"])
        right_col.addWidget(self.browser_enabled)

        self.excel_enabled = QCheckBox("Excel")
        self.excel_enabled.setChecked(self.plugins["excel"]["enabled"])
        right_col.addWidget(self.excel_enabled)

        self.powerpoint_enabled = QCheckBox("PowerPoint")
        self.powerpoint_enabled.setChecked(self.plugins["powerpoint"]["enabled"])
        right_col.addWidget(self.powerpoint_enabled)

        # Дополнительные локальные плагины: не требуют сторонних аккаунтов.
        self.git_enabled = QCheckBox("Git")
        self.git_enabled.setChecked(self.plugins["git"]["enabled"])
        right_col.addWidget(self.git_enabled)
        self.sqlite_enabled = QCheckBox("SQLite")
        self.sqlite_enabled.setChecked(self.plugins["sqlite"]["enabled"])
        right_col.addWidget(self.sqlite_enabled)
        self.archives_enabled = QCheckBox("Archives / ZIP")
        self.archives_enabled.setChecked(self.plugins["archives"]["enabled"])
        right_col.addWidget(self.archives_enabled)
        self.markdown_enabled = QCheckBox("Markdown / README")
        self.markdown_enabled.setChecked(self.plugins["markdown"]["enabled"])
        right_col.addWidget(self.markdown_enabled)
        self.json_tools_enabled = QCheckBox("JSON Tools")
        self.json_tools_enabled.setChecked(self.plugins["json_tools"]["enabled"])
        right_col.addWidget(self.json_tools_enabled)
        self.calculator_enabled = QCheckBox("Calculator")
        self.calculator_enabled.setChecked(self.plugins["calculator"]["enabled"])
        right_col.addWidget(self.calculator_enabled)
        self.clipboard_enabled = QCheckBox("Clipboard")
        self.clipboard_enabled.setChecked(self.plugins["clipboard"]["enabled"])
        right_col.addWidget(self.clipboard_enabled)
        self.http_enabled = QCheckBox("HTTP (запросы к внешним API)")
        self.http_enabled.setChecked(self.plugins["http"]["enabled"])
        right_col.addWidget(self.http_enabled)
        section("ИИ в мессенджерах")
        self.messenger_panel = MessengerPanel()
        right_col.addWidget(self.messenger_panel)
        right_col.addStretch()

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("Отмена")
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        save = QPushButton("Сохранить")
        save.clicked.connect(self.accept)
        btns.addWidget(save)
        root.addLayout(btns)

    def get_plugins(self):
        return {
            "github": {
                "enabled": self.github_enabled.isChecked(),
                "token": self.github_token.text().strip(),
            },
            "email": {
                "enabled": self.email_enabled.isChecked(),
                "smtp_host": self.email_smtp_host.text().strip() or "smtp.gmail.com",
                "smtp_port": int(self.email_smtp_port.text().strip() or "465"),
                "username": self.email_username.text().strip(),
                "password": self.email_password.text(),
                "from": self.email_from.text().strip(),
            },
            "telegram": {
                "enabled": self.telegram_enabled.isChecked(),
                "bot_token": self.telegram_token.text().strip(),
                "chat_id": self.telegram_chat.text().strip(),
            },
            "word": {"enabled": self.word_enabled.isChecked()},
            "vscode": {
                "enabled": self.vscode_enabled.isChecked(),
                "executable": self.vscode_executable.text().strip() or "code",
            },
            "browser": {"enabled": self.browser_enabled.isChecked()},
            "files": {"enabled": True},
            "excel": {"enabled": self.excel_enabled.isChecked()},
            "powerpoint": {"enabled": self.powerpoint_enabled.isChecked()},
            "pdf": {"enabled": self.plugins["pdf"]["enabled"]},
            "projects": {"enabled": self.plugins["projects"]["enabled"]},
            "code": {"enabled": self.plugins["code"]["enabled"]},
            "sqlite": {"enabled": self.sqlite_enabled.isChecked()},
            "archives": {"enabled": self.archives_enabled.isChecked()},
            "markdown": {"enabled": self.markdown_enabled.isChecked()},
            "json": {"enabled": self.plugins["json"]["enabled"]},
            "git": {"enabled": self.git_enabled.isChecked()},
            "json_tools": {"enabled": self.json_tools_enabled.isChecked()},
            "calculator": {"enabled": self.calculator_enabled.isChecked()},
            "clipboard": {"enabled": self.clipboard_enabled.isChecked()},
            "http": {"enabled": self.http_enabled.isChecked()},
        }


def find_available_groq_model(api_key: str, exclude=()):
    """Первая модель Nexus (в порядке MODEL_LABELS), доступная для этого ключа/проекта Groq,
    или None. Модели, которые дали 404, запоминаются в _UNAVAILABLE_MODELS."""
    for model_id in MODEL_LABELS:
        if model_id in exclude:
            continue
        ok, _message, status = check_ai_connection("groq", api_key, model_id, timeout=8.0)
        if ok:
            return model_id
        if status in (401, 403):  # проблема с ключом, а не с моделью — перебор бессмысленен
            return None
    return None


def _available_platform_voices():
    """Возвращает установленные в ОС голоса pyttsx3 с понятными подписями."""
    try:
        if pyttsx3 is None:
            return []
        engine = pyttsx3.init()
        voices = engine.getProperty("voices") or []
        result = []
        for voice in voices:
            name = str(getattr(voice, "name", "Системный голос")).strip()
            metadata = " ".join((
                name,
                str(getattr(voice, "id", "")),
                str(getattr(voice, "languages", "")),
            )).lower()
            if any(token in metadata for token in ("ru-", "ru_", "russian", "рус", "419")):
                language = "русский"
            elif any(token in metadata for token in ("en-", "en_", "english", "409")):
                language = "английский"
            else:
                language = "язык не определён"

            gender = str(getattr(voice, "gender", "") or "").lower()
            if "female" in gender or "жен" in gender:
                gender_label = "женский"
            elif "male" in gender or "муж" in gender:
                gender_label = "мужской"
            else:
                gender_label = ""

            human_name = name
            name_aliases = (
                (("dmitry", "dmitriy", "дмитрий"), "Дмитрий"),
                (("svetlana", "светлана"), "Светлана"),
                (("irina", "irene", "ирина"), "Ирина"),
                (("alexander", "aleksandr", "александр"), "Александр"),
                (("jenny", "дженни"), "Дженни"),
                (("guy", "гай"), "Гай"),
                (("aria", "ария"), "Ария"),
                (("david", "давид"), "Дэвид"),
            )
            lower_name = name.lower()
            for aliases, friendly in name_aliases:
                if any(alias in lower_name for alias in aliases):
                    human_name = friendly
                    break
            details = ", ".join(part for part in (gender_label, language) if part)
            label = f"{human_name} ({details})" if details else human_name
            result.append((voice.id, label))
        try:
            engine.stop()
        except Exception:
            pass
        return result
    except Exception as exc:
        if DEBUG:
            print(f"[TTS] Не удалось получить список голосов системы: {exc}")
        return []


class RGBColorDialog(NexusDialog):
    """Выбор цвета второго акцента: RGB-ползунки и сетка готовых оттенков."""
    SWATCHES = (
        "#ffff00", "#ffb000", "#ff6b35", "#ff3366", "#ff4fd8",
        "#00a3ff", "#00d4ff", "#00e5a8", "#52d273", "#b7e000",
        "#bd72ff", "#8c7bff", "#ffffff", "#d0d0d0", "#909090",
        "#00ffff", "#0088ff", "#0062cc", "#ff00aa", "#7cff00",
    )

    def __init__(self, color="#ffff00", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Второй акцент · RGB")
        self.setMinimumWidth(360)
        self._rgb = list(QColor(color).getRgb()[:3])
        root = QVBoxLayout(self)
        root.addWidget(QLabel("Выберите цвет ползунками или из палитры:"))
        self.preview = QLabel("  ПРЕДПРОСМОТР  ")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(42)
        root.addWidget(self.preview)
        self._sliders = []
        self._values = []
        for index, channel in enumerate(("R", "G", "B")):
            row = QHBoxLayout()
            row.addWidget(QLabel(channel))
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 255)
            slider.setValue(self._rgb[index])
            value = QLabel(str(self._rgb[index]))
            value.setMinimumWidth(32)
            slider.valueChanged.connect(lambda v, i=index: self._set_channel(i, v))
            row.addWidget(slider, 1)
            row.addWidget(value)
            self._sliders.append(slider)
            self._values.append(value)
            root.addLayout(row)
        root.addWidget(QLabel("Палитра:"))
        grid = QGridLayout()
        grid.setSpacing(7)
        for i, swatch in enumerate(self.SWATCHES):
            button = QPushButton()
            button.setFixedSize(34, 28)
            button.setToolTip(swatch.upper())
            button.setStyleSheet(f"background: {swatch}; border: 1px solid #777; border-radius: 5px;")
            button.clicked.connect(lambda checked=False, c=swatch: self.set_color(c))
            grid.addWidget(button, i // 5, i % 5)
        root.addLayout(grid)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Отмена")
        cancel.clicked.connect(self.reject)
        accept = QPushButton("Применить")
        accept.setObjectName("primary")
        accept.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(accept)
        root.addLayout(buttons)
        self._refresh_preview()

    def _set_channel(self, index, value):
        self._rgb[index] = value
        self._values[index].setText(str(value))
        self._refresh_preview()

    def set_color(self, color):
        parsed = QColor(color)
        self._rgb = [parsed.red(), parsed.green(), parsed.blue()]
        for slider, value, channel in zip(self._sliders, self._values, self._rgb):
            slider.blockSignals(True)
            slider.setValue(channel)
            slider.blockSignals(False)
            value.setText(str(channel))
        self._refresh_preview()

    def _refresh_preview(self):
        r, g, b = self._rgb
        self.preview.setStyleSheet(f"background: rgb({r},{g},{b}); color: {'#000' if (r*299+g*587+b*114)/1000 > 145 else '#fff'}; border-radius: 8px; font-weight: 700;")

    def color(self):
        return "#%02x%02x%02x" % tuple(self._rgb)


class KeyPoolDialog(NexusDialog):
    """Ввод нескольких API-ключей: по строке на каждый."""

    def __init__(self, items, parent=None, sheet=""):
        super().__init__(parent)
        self.setWindowTitle("API-ключи")
        self.resize(700, 620)
        self.setMinimumSize(520, 420)
        self.setStyleSheet(sheet)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 22, 26, 18)
        outer.setSpacing(10)
        intro = QLabel("Ключи используются по очереди: когда у одного кончается лимит, "
                       "Nexus берёт следующий.", objectName="settingsIntro")
        intro.setWordWrap(True)
        outer.addWidget(intro)
        outer.addWidget(QLabel("Сколько ключей", objectName="sectionTitle"))
        self.count = QSpinBox()
        self.count.setRange(0, 100)
        outer.addWidget(self.count)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName("settingsContent")
        self.rows_layout = QVBoxLayout(content)
        self.rows_layout.setAlignment(Qt.AlignTop)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        buttons = QHBoxLayout()
        buttons.addStretch()
        for text, action in (("Отмена", self.reject), ("Сохранить", self.accept)):
            button = QPushButton(text)
            button.clicked.connect(action)
            buttons.addWidget(button)
        outer.addLayout(buttons)
        self.rows = []
        self.count.valueChanged.connect(self._resize_rows)
        self.count.setValue(len(items) or 2)
        for (_, combo, edit), item in zip(self.rows, items):
            combo.setCurrentIndex(max(0, combo.findData(item["provider"])))
            edit.setText(item["key"])

    def _resize_rows(self, count):
        while len(self.rows) < count:
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            combo = QComboBox()
            for provider_id, provider in AI_PROVIDERS.items():
                combo.addItem(provider.get("label", provider_id), userData=provider_id)
            edit = QLineEdit()
            edit.setEchoMode(QLineEdit.Password)
            edit.setPlaceholderText(f"Ключ №{len(self.rows) + 1}")
            # Провайдер подставляется по началу ключа, его можно поменять.
            edit.textEdited.connect(lambda text, c=combo: c.setCurrentIndex(
                c.findData(detect_provider_by_key(text))
                if c.findData(detect_provider_by_key(text)) >= 0 else c.currentIndex()))
            layout.addWidget(combo, 2)
            layout.addWidget(edit, 3)
            self.rows_layout.addWidget(row)
            self.rows.append((row, combo, edit))
        for index, (row, _, _) in enumerate(self.rows):
            row.setVisible(index < count)

    def items(self):
        return [{"provider": combo.currentData(), "key": clean_api_key(edit.text())}
                for _, combo, edit in self.rows[:self.count.value()]
                if clean_api_key(edit.text())]


class SettingsDialog(NexusDialog):
    def __init__(self, current_settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Настройки Nexus")
        self.resize(700, 780)
        self.setMinimumSize(500, 620)

        theme = current_settings.get("theme", "Тёмная")
        self.contrast_secondary = current_settings.get("contrast_secondary", "#ffff00")
        if (
            str(self.contrast_secondary).lower() == "#00a3ff"
            or not re.fullmatch(r"#[0-9a-fA-F]{6}", str(self.contrast_secondary))
        ):
            self.contrast_secondary = "#ffff00"
        self.setStyleSheet(_settings_theme_stylesheet(theme, self.contrast_secondary))

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(12, 12, 12, 12)
        outer_layout.setSpacing(10)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName("settingsContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(14, 12, 14, 16)
        layout.setSpacing(10)
        content.setMaximumWidth(760)
        scroll.setAlignment(Qt.AlignHCenter)
        scroll.setWidget(content)
        self.plugin_settings = get_plugin_settings(current_settings)

        intro = QLabel(
            "Настройте один раз — Nexus сохранит параметры.\n"
            "Для облачного ИИ нужен API-ключ выбранного сервиса. Вставьте ключ ниже; "
            "провайдер и модель обычно определяются автоматически. Без ключа можно "
            "подключить локальный сервер Ollama или LM Studio."
        )
        intro.setObjectName("settingsIntro")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        layout.addWidget(QLabel("Кружок быстрого доступа", objectName="sectionTitle"))
        self.quick_launcher_enabled_check = QCheckBox("Показывать кружок на экране")
        self.quick_launcher_enabled_check.setChecked(
            bool(current_settings.get("quick_launcher_enabled", True))
        )
        layout.addWidget(self.quick_launcher_enabled_check)

        try:
            launcher_size = int(current_settings.get("quick_launcher_size", 64))
        except (TypeError, ValueError):
            launcher_size = 64
        size_row = QHBoxLayout()
        size_row.addWidget(QLabel("Размер:"))
        self.quick_launcher_size_slider = QSlider(Qt.Horizontal)
        self.quick_launcher_size_slider.setRange(48, 120)
        self.quick_launcher_size_slider.setValue(max(48, min(120, launcher_size)))
        size_row.addWidget(self.quick_launcher_size_slider, 1)
        self.quick_launcher_size_label = QLabel(
            f"{self.quick_launcher_size_slider.value()} px"
        )
        size_row.addWidget(self.quick_launcher_size_label)
        self.quick_launcher_size_slider.valueChanged.connect(
            lambda value: self.quick_launcher_size_label.setText(f"{value} px")
        )
        layout.addLayout(size_row)

        layout.addWidget(QLabel("Что показывать в кружке:"))
        self.quick_launcher_display_combo = QComboBox()
        for label, value in (
            ("Процент заряда", "battery"),
            ("Заряд и надпись NEXUS", "battery_nexus"),
            ("Значок Nexus", "nexus"),
            ("Часы", "clock"),
            ("Часы и заряд", "clock_battery"),
            ("Состояние микрофона и речи", "voice_status"),
        ):
            self.quick_launcher_display_combo.addItem(label, userData=value)
        launcher_display_index = self.quick_launcher_display_combo.findData(
            current_settings.get("quick_launcher_display", "battery")
        )
        self.quick_launcher_display_combo.setCurrentIndex(
            max(0, launcher_display_index)
        )
        layout.addWidget(self.quick_launcher_display_combo)

        layout.addWidget(QLabel("Дизайн кружка:"))
        self.quick_launcher_design_combo = QComboBox()
        for label, value in (
            ("Неоновый", "neon"),
            ("Минималистичный", "minimal"),
            ("Светлый", "light"),
            ("Океан", "ocean"),
            ("Лес", "forest"),
            ("Аметист", "amethyst"),
            ("Закат", "sunset"),
            ("Роза", "rose"),
            ("Монохром", "mono"),
        ):
            self.quick_launcher_design_combo.addItem(label, userData=value)
        launcher_design_index = self.quick_launcher_design_combo.findData(
            current_settings.get("quick_launcher_design", "neon")
        )
        self.quick_launcher_design_combo.setCurrentIndex(
            max(0, launcher_design_index)
        )
        layout.addWidget(self.quick_launcher_design_combo)

        layout.addWidget(QLabel("Действия по нажатию правой кнопки:"))
        launcher_menu_actions = current_settings.get(
            "quick_launcher_menu_actions",
            [
                "open", "toggle", "settings", "screenshot", "analyze",
                "conference", "watch", "voice", "memory", "exit",
            ],
        )
        if not isinstance(launcher_menu_actions, (list, tuple, set)):
            launcher_menu_actions = (
                "open", "toggle", "settings", "screenshot", "analyze",
                "conference", "watch", "voice", "memory", "exit",
            )
        self.quick_launcher_menu_checks = {}
        for action_key, action_label in (
            ("open", "Открыть Nexus"),
            ("toggle", "Отключить кружок"),
            ("settings", "Открыть настройки кружка"),
            ("screenshot", "Сделать скриншот"),
            ("analyze", "Анализ экрана"),
            ("conference", "Подготовить ответ для конференции"),
            ("watch", "Следить за экраном для конференции"),
            ("voice", "Включить/выключить голосовой режим"),
            ("memory", "Показать память"),
            ("exit", "Завершить Nexus"),
        ):
            action_check = QCheckBox(action_label)
            action_check.setChecked(action_key in launcher_menu_actions)
            self.quick_launcher_menu_checks[action_key] = action_check
            layout.addWidget(action_check)
        launcher_menu_hint = QLabel(
            "Выберите, что показывать в кружке и какие быстрые команды открыть по правому клику. "
            "Экранный помощник анализирует снимки только после отдельного включения."
        )
        launcher_menu_hint.setWordWrap(True)
        layout.addWidget(launcher_menu_hint)

        layout.addWidget(QLabel("Оформление", objectName="sectionTitle"))
        layout.addWidget(QLabel("Тема:"))
        self.theme_combo = QComboBox()
        # Внутреннее значение темы всегда остаётся русским ключом.
        for _theme in JarvisTheme.PRESETS:
            self.theme_combo.addItem(_theme, userData=_theme)
        _current_theme = current_settings.get("theme", "Тёмная")
        _theme_idx = self.theme_combo.findData(_current_theme)
        self.theme_combo.setCurrentIndex(_theme_idx if _theme_idx >= 0 else 0)
        layout.addWidget(self.theme_combo)
        contrast_row = QHBoxLayout()
        self.contrast_color_label = QLabel("Второй цвет акцента:")
        contrast_row.addWidget(self.contrast_color_label)
        self.contrast_color_button = QPushButton()
        self.contrast_color_button.clicked.connect(self._choose_contrast_secondary)
        contrast_row.addWidget(self.contrast_color_button, 1)
        layout.addLayout(contrast_row)
        self.theme_combo.currentIndexChanged.connect(self._apply_selected_theme)
        self._update_contrast_color_visibility()

        layout.addWidget(QLabel("Голос", objectName="sectionTitle"))
        layout.addWidget(QLabel("Голос озвучки:"))
        self.voice_combo = QComboBox()
        self._tts_voices = _available_platform_voices()
        for _voice_id, _voice_label in self._tts_voices:
            self.voice_combo.addItem(_voice_label, userData=_voice_id)
        silero_ready = importlib.util.find_spec("silero") is not None
        self.voice_combo.addItem(
            "Silero TTS · готов" if silero_ready else "Silero TTS · нужна установка",
            userData="silero",
        )
        self.voice_combo.setItemData(
            self.voice_combo.count() - 1,
            "Установите requirements-voice-silero.txt. Модель русского голоса загрузится при первом запуске.",
            Qt.ToolTipRole,
        )
        ultron_model_dir = os.path.join(BASE_DIR, "assets", "voices", "ultron")
        ultron_model_ready = all(os.path.isfile(os.path.join(ultron_model_dir, name)) for name in (
            "Ultron.pth", "added_IVF301_Flat_nprobe_1_Ultron_v2.index"
        ))
        if ultron_model_ready:
            rvc_ready = importlib.util.find_spec("rvc_python") is not None
            ultron_label = "Ultron · модель RVC" if rvc_ready else "Ultron · RVC (нужна установка)"
            self.voice_combo.addItem(ultron_label, userData="ultron")
            self.voice_combo.setItemData(
                self.voice_combo.count() - 1,
                "Для конверсии установите необязательные зависимости из requirements-voice-rvc.txt. "
                "Без них Nexus продолжит использовать системный голос.",
                Qt.ToolTipRole,
            )
        piper_model = find_piper_model()
        piper_ready = piper_model is not None and (
            find_piper_executable() is not None
            or importlib.util.find_spec("piper") is not None
            or importlib.util.find_spec("piper.voice") is not None
        )
        if piper_model is not None:
            piper_label = "Piper · локальная модель" if piper_ready else "Piper · нужен piper.exe или пакет"
            self.voice_combo.addItem(piper_label, userData="piper")
            self.voice_combo.setItemData(
                self.voice_combo.count() - 1,
                "Положите русскую Piper-модель (.onnx и .onnx.json) в assets/voices/piper.",
                Qt.ToolTipRole,
            )
        if not self._tts_voices:
            self.voice_combo.addItem("Автоматический голос системы", userData="auto")
        self.voice_combo.addItem("Без озвучки", userData="off")
        # Поддерживаем прежние значения настроек и выбираем ближайший доступный голос.
        _current_voice = current_settings.get("voice", "silero")
        if _current_voice == "Без озвучки":
            _current_voice = "off"
        _voice_idx = self.voice_combo.findData(_current_voice)
        if _voice_idx < 0 and isinstance(_current_voice, str):
            _legacy = _current_voice.lower()
            _wanted_language = "ru" if any(x in _legacy for x in ("russian", "рус")) else "en"
            _voice_idx = next((
                i for i, (voice_id, label) in enumerate(self._tts_voices)
                if self.voice_combo.findData(voice_id) == i
                and (_wanted_language in label.lower() or _wanted_language == "ru" and "русский" in label.lower())
            ), -1)
        if _voice_idx < 0:
            _voice_idx = 0
        self.voice_combo.setCurrentIndex(_voice_idx)
        self.voice_combo.addItem("ElevenLabs", userData="elevenlabs")
        self.voice_combo.addItem("Fish Audio", userData="fish")
        layout.addWidget(self.voice_combo)
        saved = current_settings.get("api_keys") or {}
        def cloud(name, title, saved_voice):
            box = QWidget()
            col = QVBoxLayout(box)
            col.setContentsMargins(0, 0, 0, 0)
            key = QLineEdit(str(saved.get(name) or ""))
            key.setEchoMode(QLineEdit.Password)
            voices = QComboBox()
            if saved_voice:
                voices.addItem("Сохранённый голос", saved_voice)
            hint = QLabel("")
            hint.setWordWrap(True)
            def load():
                import json, urllib.request
                token = key.text().strip()
                if not token or self.voice_combo.currentData() != name:
                    return
                url, headers = (("https://api.elevenlabs.io/v1/voices", {"xi-api-key": token}) if name == "elevenlabs"
                                else ("https://api.fish.audio/model?self=true&page_size=100", {"Authorization": f"Bearer {token}"}))
                try:
                    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=8) as r:
                        data = json.load(r)
                    items = ([(v["name"], v["voice_id"]) for v in data["voices"]] if name == "elevenlabs"
                             else [(v["title"], v["_id"]) for v in data["items"]])
                except Exception as error:
                    hint.setText(f"Не удалось загрузить голоса: {error}")
                    return
                chosen = voices.currentData()
                voices.clear()
                for label, voice_id in items:
                    voices.addItem(label, voice_id)
                voices.setCurrentIndex(max(0, voices.findData(chosen)))
                hint.setText("" if items else "В аккаунте пока нет голосов.")
            for w in (QLabel(f"{title}: API-ключ"), key, QLabel("Ваш голос:"), voices, hint):
                col.addWidget(w)
            layout.addWidget(box)
            key.editingFinished.connect(load)
            def toggle(_=0):
                box.setVisible(self.voice_combo.currentData() == name)
                load()
            self.voice_combo.currentIndexChanged.connect(toggle)
            box.setVisible(False)
            QTimer.singleShot(0, toggle)
            return key, voices
        self.el_key, self.el_voice = cloud("elevenlabs", "ElevenLabs", current_settings.get("el_voice_id"))
        self.fish_key, self.fish_voice = cloud("fish", "Fish Audio", current_settings.get("fish_voice_id"))

        # ----- ИИ-провайдер, API-ключ и модель (подойдёт ключ любого провайдера) -----
        self._keys = {
            str(k): clean_api_key(v)
            for k, v in (current_settings.get("api_keys") or {}).items()
        }
        _legacy_groq_key = clean_api_key(current_settings.get("groq_api_key", ""))
        if _legacy_groq_key and not self._keys.get("groq"):
            self._keys["groq"] = _legacy_groq_key
        self._models = dict(current_settings.get("provider_models") or {})

        layout.addWidget(QLabel("ИИ-провайдер и модель", objectName="sectionTitle"))
        layout.addWidget(QLabel("Провайдер:"))
        self.provider_combo = QComboBox()
        self.provider_combo.addItem("Авто (определить по ключу)", userData="auto")
        for _pid, _pcfg in AI_PROVIDERS.items():
            self.provider_combo.addItem(_pcfg["label"], userData=_pid)
        _pidx = self.provider_combo.findData(current_settings.get("provider") or "auto")
        self.provider_combo.setCurrentIndex(_pidx if _pidx >= 0 else 0)
        layout.addWidget(self.provider_combo)

        self._shown_provider = self.provider_combo.currentData() or "auto"
        if current_settings.get("model"):
            self._models[self._shown_provider] = str(current_settings["model"])

        layout.addWidget(QLabel("API-ключ:"))
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.Password)
        self.api_key_input.setText(self._keys.get(self._shown_provider, ""))
        layout.addWidget(self.api_key_input)
        pool_button = QPushButton("Несколько API-ключей…")

        def edit_pool():
            editor = KeyPoolDialog(load_pool(self._keys), self, self.styleSheet())
            if editor.exec() == QDialog.Accepted:
                items = editor.items()
                self._keys["pool"] = json.dumps(items) if items else ""

        pool_button.clicked.connect(edit_pool)
        layout.addWidget(pool_button)

        self.provider_hint = QLabel("")
        layout.addWidget(self.provider_hint)

        self.base_url_label = QLabel("Адрес API (Base URL):")
        layout.addWidget(self.base_url_label)
        self.base_url_input = QLineEdit()
        self.base_url_input.setPlaceholderText(
            "https://api.example.com/v1  или  http://localhost:11434/v1"
        )
        self.base_url_input.setText(current_settings.get("custom_base_url", ""))
        layout.addWidget(self.base_url_input)

        layout.addWidget(QLabel("Локальная модель (через Ollama):"))
        local = QComboBox()
        local.setEditable(True)
        local.addItems(["qwen3:8b", "llama3.2:3b", "gemma3:4b"])
        layout.addWidget(local)
        install = QPushButton("Установить и выбрать")
        install.setAutoDefault(False)
        layout.addWidget(install)
        def install_local():
            import shutil, subprocess, webbrowser
            model = local.currentText().strip()
            if not shutil.which("ollama"):
                webbrowser.open("https://ollama.com/download")
                QMessageBox.information(self, "Ollama", "Установите Ollama, перезапустите Nexus и нажмите ещё раз.")
                return
            if not model or model.startswith("-"):
                return
            subprocess.Popen(["ollama", "pull", model], creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
            self.provider_combo.setCurrentIndex(self.provider_combo.findData("custom"))
            self.base_url_input.setText("http://localhost:11434/v1")
            self.model_combo.setEditText(model)
            QMessageBox.information(self, "Ollama", "Идёт загрузка. Когда окно загрузки закроется, нажмите «Сохранить».")
        install.clicked.connect(install_local)

        layout.addWidget(QLabel("Модель ИИ (можно ввести любой ID вручную):"))
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setInsertPolicy(QComboBox.NoInsert)
        layout.addWidget(self.model_combo)

        load_models_btn = QPushButton("Загрузить список моделей")
        load_models_btn.setObjectName("secondary")
        load_models_btn.clicked.connect(self.load_models_from_api)
        layout.addWidget(load_models_btn)

        test_api_btn = QPushButton("Проверить подключение")
        test_api_btn.setObjectName("secondary")
        test_api_btn.clicked.connect(self.test_ai_connection)
        layout.addWidget(test_api_btn)

        self._auto_detected = detect_provider_by_key(self.api_key_input.text())
        self._refresh_provider_ui()
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        self.api_key_input.textChanged.connect(self._on_key_changed)

        layout.addWidget(QLabel("Точность / креативность ответов:"))
        self.temperature_slider = QSlider(Qt.Horizontal)
        self.temperature_slider.setRange(10, 100)
        self.temperature_slider.setValue(int(current_settings.get("temperature", 70)))
        layout.addWidget(self.temperature_slider)

        layout.addWidget(QLabel("Режим размышления:"))
        self.reasoning_combo = QComboBox()
        for _label, _effort in (
            ("Быстрый", "low"),
            ("Сбалансированный", "medium"),
            ("Глубокий анализ", "high"),
        ):
            self.reasoning_combo.addItem(_label, userData=_effort)
        _reasoning_index = self.reasoning_combo.findData(
            current_settings.get("reasoning_effort", "low")
        )
        self.reasoning_combo.setCurrentIndex(max(0, _reasoning_index))
        layout.addWidget(self.reasoning_combo)
        layout.addWidget(QLabel(
            "Уровень применяется к поддерживаемым моделям. Внутренние рассуждения не показываются."
        ))

        layout.addWidget(QLabel("Доступ и приватность", objectName="sectionTitle"))
        layout.addWidget(QLabel("Права действий Nexus:"))
        self.permission_mode_combo = QComboBox()
        for label, mode in (
            ("Спрашивать каждый шаг", "manual"),
            ("Обычный", "safe"),
            ("Принимать правки файлов", "accept_edits"),
            ("Только план", "plan"),
            ("Полный доступ", "allow_all"),
        ):
            self.permission_mode_combo.addItem(label, userData=mode)
        permission_mode = normalize_permission_mode(current_settings.get("permission_mode", "safe"))
        permission_index = self.permission_mode_combo.findData(permission_mode)
        self.permission_mode_combo.setCurrentIndex(max(0, permission_index))
        layout.addWidget(self.permission_mode_combo)
        self.permission_mode_hint = QLabel()
        self.permission_mode_hint.setWordWrap(True)
        layout.addWidget(self.permission_mode_hint)
        self.permission_mode_combo.currentIndexChanged.connect(self._update_permission_mode_hint)
        self._update_permission_mode_hint()


        layout.addWidget(QLabel("Когда включать агентный режим:"))
        self.agent_when_combo = QComboBox()
        for label, value in (("Сам, когда нужно", "auto"), ("Всегда", "always"),
                             ("Только кнопкой вручную", "never")):
            self.agent_when_combo.addItem(label, userData=value)
        self.agent_when_combo.setCurrentIndex(max(0, self.agent_when_combo.findData(
            current_settings.get("agent_when", "auto"))))
        layout.addWidget(self.agent_when_combo)

        privacy_notice = QLabel(
            "История чатов, память и локальные индексы/сессии на Windows шифруются DPAPI в файлах Nexus. "
            "Это защита данных на диске, "
            "а не сквозное шифрование: облачный ИИ-провайдер получает открытый текст запроса для "
            "обработки; TLS защищает его в пути только при HTTPS. Локальная модель (например, "
            "Ollama или LM Studio) не предотвращает отдельную передачу данных через веб-поиск, "
            "внешние плагины и другие сетевые действия. MTProto/Secret Chats Telegram не являются "
            "заменой шифрованию запросов к ИИ."
        )
        privacy_notice.setWordWrap(True)
        layout.addWidget(privacy_notice)

        self.web_search_check = QCheckBox("Искать свежие источники для фактических вопросов")
        self.web_search_check.setChecked(bool(current_settings.get("web_search_enabled", True)))
        layout.addWidget(self.web_search_check)

        layout.addWidget(QLabel("Профиль", objectName="sectionTitle"))
        layout.addWidget(QLabel("Имя пользователя:"))
        self.name_input = QLineEdit()
        self.name_input.setText(current_settings.get("user_name", "Адиль"))
        layout.addWidget(self.name_input)

        plugins_btn = QPushButton(" Настроить плагины")
        plugins_btn.clicked.connect(self.open_plugins_dialog)
        layout.addWidget(plugins_btn)

        # Ничего не должно обрезаться по ширине: перенос строк и гибкие списки.
        for label in content.findChildren(QLabel):
            if len(label.text()) > 30 or label is self.provider_hint:
                label.setWordWrap(True)
        for combo in content.findChildren(QComboBox):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(20)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._contrast_row = contrast_row
        self._content_layout = layout
        self._color_picker = None

        btn_layout = QHBoxLayout()
        save_btn = QPushButton("Сохранить  ·  Ctrl+S")
        save_btn.clicked.connect(self.accept)
        btn_layout.addStretch()
        save_btn.setObjectName("primary")
        save_btn.setDefault(True)
        save_btn.setMinimumHeight(42)
        btn_layout.addWidget(save_btn)
        outer_layout.addWidget(scroll)
        btn_layout.setContentsMargins(0, 8, 0, 0)
        outer_layout.addLayout(btn_layout)
        self._save_shortcut = QShortcut(QKeySequence("Ctrl+S"), self)
        self._save_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self._save_shortcut.activated.connect(self.accept)
    # ---------- ИИ-провайдер, ключ и модель ----------
    def _effective_provider(self):
        """Реальный провайдер: выбранный вручную или определённый по формату ключа."""
        provider_id = self.provider_combo.currentData() or "auto"
        if provider_id == "auto":
            return detect_provider_by_key(self.api_key_input.text())
        return provider_id

    def _current_model_id(self) -> str:
        """ID модели: из списка (по подписи) либо введённый вручную текст."""
        typed = self.model_combo.currentText().strip()
        idx = self.model_combo.findText(typed)
        if idx >= 0 and self.model_combo.itemData(idx):
            return str(self.model_combo.itemData(idx))
        return typed

    def _fill_models(self, model_ids, selected=""):
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        for model_id in model_ids:
            self.model_combo.addItem(MODEL_LABELS.get(model_id, model_id), userData=model_id)
        idx = self.model_combo.findData(selected) if selected else -1
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)
        elif selected:
            self.model_combo.setEditText(selected)
        elif self.model_combo.count():
            self.model_combo.setCurrentIndex(0)
        self.model_combo.blockSignals(False)

    def _store_provider_fields(self):
        """Запоминает ключ и модель для провайдера, который сейчас показан в окне."""
        self._keys[self._shown_provider] = clean_api_key(self.api_key_input.text())
        model_id = self._current_model_id()
        if model_id:
            self._models[self._shown_provider] = model_id

    def _refresh_provider_ui(self):
        """Подстраивает подсказки, список моделей и поле адреса под провайдера."""
        selected = self.provider_combo.currentData() or "auto"
        effective = self._effective_provider()
        provider = AI_PROVIDERS.get(effective or "", {})
        is_custom = effective == "custom"
        self.base_url_label.setVisible(is_custom)
        self.base_url_input.setVisible(is_custom)
        self.api_key_input.setPlaceholderText(provider.get("key_hint", "Вставьте API-ключ") + " · можно несколько через запятую")
        if selected == "auto":
            self.provider_hint.setText(
                f"Определён провайдер: {provider['label']}" if provider
                else "Вставьте ключ — провайдер определится сам (или выберите его вручную)."
            )
        else:
            self.provider_hint.setText("")
        self._fill_models(
            provider.get("models", []),
            self._models.get(selected) or provider.get("default_model", ""),
        )

    def _on_provider_changed(self):
        self._store_provider_fields()  # сохраняем поля прежнего провайдера
        self._shown_provider = self.provider_combo.currentData() or "auto"
        self.api_key_input.blockSignals(True)
        self.api_key_input.setText(self._keys.get(self._shown_provider, ""))
        self.api_key_input.blockSignals(False)
        self._auto_detected = detect_provider_by_key(self.api_key_input.text())
        self._refresh_provider_ui()

    def _on_key_changed(self):
        if (self.provider_combo.currentData() or "auto") != "auto":
            return
        detected = detect_provider_by_key(self.api_key_input.text())
        if detected != self._auto_detected:
            self._auto_detected = detected
            self._models.pop("auto", None)  # модель прежнего провайдера не подходит новому
            self._refresh_provider_ui()

    def load_models_from_api(self):
        provider_id = self._effective_provider()
        if not provider_id:
            QMessageBox.warning(
                self, "API",
                "Не удалось определить провайдера по ключу. Выберите провайдера вручную из списка.",
            )
            return
        label = AI_PROVIDERS[provider_id]["label"]
        base_url = self.base_url_input.text().strip() if provider_id == "custom" else ""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            model_ids, error = fetch_ai_models(provider_id, self.api_key_input.text(), base_url)
        finally:
            QApplication.restoreOverrideCursor()
        if error:
            QMessageBox.warning(self, label, error)
            return
        if not model_ids:
            QMessageBox.information(
                self, label,
                "Провайдер не вернул список моделей. Введите ID модели вручную.",
            )
            return
        current = self._current_model_id()
        self._fill_models(model_ids, current or model_ids[0])
        QMessageBox.information(
            self, label,
            f"Найдено моделей: {len(model_ids)}. Выберите нужную в списке "
            "(или впишите ID вручную) и нажмите «Сохранить».",
        )

    def test_ai_connection(self):
        provider_id = self._effective_provider()
        if not provider_id:
            QMessageBox.warning(
                self, "API",
                "Не удалось определить провайдера по ключу. Выберите провайдера вручную из списка.",
            )
            return
        provider = AI_PROVIDERS[provider_id]
        label = provider["label"]
        key = self.api_key_input.text()
        model = self._current_model_id() or provider["default_model"]
        base_url = self.base_url_input.text().strip() if provider_id == "custom" else ""

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ok, message, status = check_ai_connection(provider_id, key, model, base_url)
        finally:
            QApplication.restoreOverrideCursor()
        if ok:
            QMessageBox.information(self, label, message)
            return
        if status == 404 and provider_id == "groq":
            # Модель закрыта для проекта этого ключа — подбираем другую, которая работает.
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                alt = find_available_groq_model(key, exclude=(model,))
            finally:
                QApplication.restoreOverrideCursor()
            idx = self.model_combo.findData(alt) if alt else -1
            if idx >= 0:
                self.model_combo.setCurrentIndex(idx)
                QMessageBox.information(
                    self, label,
                    f"Модель «{MODEL_LABELS.get(model, model)}» недоступна для этого проекта (404).\n\n"
                    f"Выбрана «{MODEL_LABELS.get(alt, alt)}» — она отвечает. "
                    "Нажмите «Сохранить», чтобы применить.",
                )
                return
            message = (
                f"Модель «{MODEL_LABELS.get(model, model)}» недоступна для этого проекта (404), "
                "и ни одна из других моделей Nexus тоже не отвечает.\n\n"
                "Откройте Groq Console и проверьте, какие модели разрешены для проекта этого ключа "
                "(или создайте ключ в проекте с полным доступом)."
            )
        QMessageBox.warning(self, label, message)

    def open_plugins_dialog(self):
        current_theme = self.theme_combo.currentData() or "Тёмная"
        dialog = PluginSettingsDialog(
            self.plugin_settings,
            self,
            theme=current_theme,
            contrast_secondary=self.contrast_secondary,
        )
        if dialog.exec() == QDialog.Accepted:
            dialog.messenger_panel.save()
            window = self.parent()
            start_bridges(lambda: getattr(window, "settings", {}).get("model"))
            self.plugin_settings = dialog.get_plugins()

    def _apply_selected_theme(self, *_):
        theme = self.theme_combo.currentData() or "Тёмная"
        self.setStyleSheet(_settings_theme_stylesheet(theme, self.contrast_secondary))
        self._update_contrast_color_visibility()

    def _update_permission_mode_hint(self, *_):
        descriptions = {
            "manual": "Подтверждать каждый шаг агента, включая действия только для чтения.",
            "safe": "Без запроса выполняются обычные действия; запуск кода, изменения файлов, "
                    "загрузки и другие рискованные операции требуют подтверждения.",
            "accept_edits": "Файлы создаются и меняются без вопросов; команды и загрузки — с разрешения.",
            "plan": "Nexus только читает и составляет план, ничего не меняя.",
            "allow_all": "Команды, файлы, мышь и клавиатура без вопросов. Перед распознанными "
                         "командами удаления и выключения всё равно спросит. Esc — остановить.",
        }
        mode = normalize_permission_mode(self.permission_mode_combo.currentData())
        self.permission_mode_hint.setText(descriptions[mode])

    def _update_contrast_color_visibility(self, *_):
        visible = self.theme_combo.currentData() == "Контрастная"
        self.contrast_color_label.setVisible(visible)
        self.contrast_color_button.setVisible(visible)
        self.contrast_color_button.setText(self.contrast_secondary.upper())
        swatch = QPixmap(18, 18)
        swatch.fill(QColor(self.contrast_secondary))
        self.contrast_color_button.setIcon(swatch)
        picker = getattr(self, "_color_picker", None)
        if picker is not None and not visible:
            picker.hide()

    def _choose_contrast_secondary(self):
        """Показывает палитру внутри окна настроек (не отдельным окном)."""
        if self._color_picker is None:
            picker = RGBColorDialog(self.contrast_secondary, self)
            picker.setWindowFlags(Qt.Widget)
            index = self._content_layout.indexOf(self._contrast_row)
            self._content_layout.insertWidget(index + 1, picker)
            picker.accepted.connect(self._accept_color)
            self._color_picker = picker
        else:
            self._color_picker.set_color(self.contrast_secondary)
        self._color_picker.show()

    def _accept_color(self):
        self.contrast_secondary = self._color_picker.color()
        self._apply_selected_theme()

    def get_settings(self):
        self._store_provider_fields()
        _provider = self._effective_provider()
        return {
            # Берём внутренние значения (data), а не отображаемый текст.
            "theme": self.theme_combo.currentData() or "Тёмная",
            "contrast_secondary": self.contrast_secondary,
            "voice": self.voice_combo.currentData() or "auto",
            "provider": self.provider_combo.currentData() or "auto",
            "api_keys": {k: v for k, v in {**self._keys, "elevenlabs": self.el_key.text().strip(),
                                           "fish": self.fish_key.text().strip()}.items() if v},
            "el_voice_id": self.el_voice.currentData() or "",
            "fish_voice_id": self.fish_voice.currentData() or "",
            "custom_base_url": self.base_url_input.text().strip(),
            "provider_models": {k: v for k, v in self._models.items() if v},
            "model": self._current_model_id()
                     or AI_PROVIDERS.get(_provider or "", {}).get("default_model", ""),
            "temperature": self.temperature_slider.value(),
            "reasoning_effort": self.reasoning_combo.currentData() or "low",
            "permission_mode": normalize_permission_mode(self.permission_mode_combo.currentData()),
            "web_search_enabled": self.web_search_check.isChecked(),
            "agent_when": self.agent_when_combo.currentData() or "auto",
            "user_name": self.name_input.text().strip(),
            "plugins": self.plugin_settings,
            "quick_launcher_enabled": self.quick_launcher_enabled_check.isChecked(),
            "quick_launcher_size": self.quick_launcher_size_slider.value(),
            "quick_launcher_display": self.quick_launcher_display_combo.currentData() or "battery",
            "quick_launcher_design": self.quick_launcher_design_combo.currentData() or "neon",
            "quick_launcher_menu_actions": [
                action_key
                for action_key in (
                    "open", "toggle", "settings", "screenshot", "analyze",
                    "conference", "watch", "voice", "memory", "exit",
                )
                if self.quick_launcher_menu_checks[action_key].isChecked()
            ],
        }



class PythonDebuggerDialog(NexusDialog):
    """Многоязычный Nexus Debugger. Старое имя класса сохранено для совместимости."""
    def __init__(self, initial_code="", preferred_model=None, temperature=0.7, parent=None, theme="Тёмная"):
        super().__init__(parent); self.setWindowTitle("Nexus Debugger"); self.resize(900,700)
        self.preferred_model=preferred_model; self.temperature=temperature; self.debug_worker=None; self.auto_debug_worker=None
        self.loaded_file_path=None; self.theme=theme
        if theme=="Светлая":
            self.setStyleSheet("QDialog{background:#fff;color:#1a1a1a} QLabel{color:#1a1a1a} QTextEdit{background:#fff;color:#1a1a1a;border:1px solid #dcdce0;border-radius:6px;font-family:Consolas;font-size:13px} QPushButton,QComboBox{padding:8px 12px;border-radius:8px}")
        else:
            self.setStyleSheet("QDialog{background:#202123;color:white} QLabel{color:white} QTextEdit{background:#1e1e1e;color:#d4d4d4;border:1px solid #404040;border-radius:6px;font-family:Consolas;font-size:13px} QPushButton,QComboBox{padding:8px 12px;border-radius:8px;background:#3b3b3b;color:white}")
        layout=QVBoxLayout(self)
        top=QHBoxLayout()
        self.file_label=QLabel("Файл: (не выбран)"); top.addWidget(self.file_label,3); layout.addLayout(top)
        layout.addWidget(QLabel("Код:")); self.code_edit=QTextEdit(); self.code_edit.setPlainText(initial_code); layout.addWidget(self.code_edit,4)
        row=QHBoxLayout(); self.open_file_btn=QPushButton("Открыть файл..."); self.open_file_btn.clicked.connect(self.open_file_dialog); row.addWidget(self.open_file_btn)
        self.run_btn=QPushButton("Запустить / проверить"); self.run_btn.clicked.connect(self.run_code); row.addWidget(self.run_btn)
        self.auto_btn=QPushButton("Авто-исправление"); self.auto_btn.clicked.connect(self.run_auto_debug); row.addWidget(self.auto_btn)
        self.stop_btn=QPushButton("Стоп"); self.stop_btn.setEnabled(False); self.stop_btn.clicked.connect(self.stop_auto_debug); row.addWidget(self.stop_btn); row.addStretch(); layout.addLayout(row)
        layout.addWidget(QLabel("Результат / диагностика:")); self.result_edit=QTextEdit(); self.result_edit.setReadOnly(True); layout.addWidget(self.result_edit,3)
        style_nexus_window(self, theme)
        self._change_log = []  # list of {ts, path, summary, diff}
        self.history_btn = QPushButton("История правок")
        self.history_btn.clicked.connect(self.show_change_history)
        # history button added when layout allows — safe no-op if row already closed

    def _record_debug_change(self, path: str, before: str, after: str, summary: str = ""):
        """Сохраняет diff авто-исправления (в памяти + nexus_data.json)."""
        try:
            import difflib
            diff = "\n".join(difflib.unified_diff(
                (before or "").splitlines(), (after or "").splitlines(),
                fromfile="before", tofile="after", lineterm="",
            ))
        except Exception:
            diff = ""
        entry = {
            "ts": datetime.datetime.now().isoformat(timespec="seconds"),
            "path": path or "",
            "summary": summary or "auto-fix",
            "diff": diff[:20000],
        }
        self._change_log.append(entry)
        try:
            data = load_app_data()
            hist = data.setdefault("debugger_history", {})
            key = path or "_buffer"
            hist.setdefault(key, [])
            hist[key] = (hist[key] + [entry])[-50:]
            save_app_data(data)
        except Exception:
            pass

    def show_change_history(self):
        data = load_app_data().get("debugger_history") or {}
        key = self.loaded_file_path or "_buffer"
        entries = list(self._change_log) + list(data.get(key) or [])
        if not entries:
            QMessageBox.information(self, "История", "Пока нет сохранённых правок автодебаггера.")
            return
        text = []
        for e in entries[-20:]:
            text.append(f"[{e.get('ts')}] {e.get('summary')}\n{e.get('diff') or '(нет diff)'}\n")
        self.result_edit.setPlainText("\n".join(text))

    def open_file_dialog(self):
        path,_=QFileDialog.getOpenFileName(self,"Открыть Python-файл...","","Python (*.py);;Все файлы (*)")
        if not path:return
        try:
            with open(path,"r",encoding="utf-8",errors="replace") as f: content=f.read()
            self.loaded_file_path=path; self.code_edit.setPlainText(content); self.file_label.setText(f"Файл: {path}")
        except Exception as e: QMessageBox.warning(self,"Ошибка",f"Не удалось открыть файл: {e}")
    def run_code(self):
        code=self.code_edit.toPlainText().strip()
        if not code:return
        self.run_btn.setEnabled(False); self.result_edit.setPlainText("Выполняется...")
        self.debug_worker=PythonDebugWorker(code,True,self.preferred_model,self.temperature)
        self.debug_worker.result_ready.connect(self.on_result_ready); self.debug_worker.start()
    @Slot(str,bool)
    def on_result_ready(self,output,success):
        self.run_btn.setEnabled(True); self.result_edit.setPlainText(output)
    def run_auto_debug(self):
        code=self.code_edit.toPlainText().strip()
        if not code:return
        self.run_btn.setEnabled(False); self.auto_btn.setEnabled(False); self.open_file_btn.setEnabled(False); self.stop_btn.setEnabled(True); self.result_edit.setPlainText("Анализирую код...")
        fp=self.loaded_file_path
        if fp:
            try:
                with open(fp,"w",encoding="utf-8") as f:f.write(code)
            except Exception: fp=None
        self.auto_debug_worker=AutoDebugWorker(fp,None if fp else code,self.preferred_model,self.temperature)
        self.auto_debug_worker.attempt_update.connect(self.on_auto_attempt_update); self.auto_debug_worker.finished_debug.connect(self.on_auto_debug_finished); self.auto_debug_worker.start()
    def stop_auto_debug(self):
        if self.auto_debug_worker and self.auto_debug_worker.isRunning(): self.auto_debug_worker.stop()
    @Slot(int,str)
    def on_auto_attempt_update(self,attempt,status): self.result_edit.append(f"Попытка №{attempt}: {status}")
    @Slot(str,bool)
    def on_auto_debug_finished(self,log_text,success):
        self.run_btn.setEnabled(True); self.auto_btn.setEnabled(True); self.open_file_btn.setEnabled(True); self.stop_btn.setEnabled(False); self.result_edit.append(f"\n{'' if success else ''} {log_text}")
        if success and self.loaded_file_path:
            try:
                with open(self.loaded_file_path,"r",encoding="utf-8",errors="replace") as f:self.code_edit.setPlainText(f.read())
            except Exception:pass

# ====================== АВАТАР ЛИЦА ДЛЯ ГОЛОСОВОГО РЕЖИМА ======================
class FaceAvatarWidget(QWidget):
    """Лицо Nexus в стиле Preppy (GoPrep): белая «таблетка», чёрные овальные глаза,
    простая улыбка. Меняет эмоции и анимирует рот при речи.
    """

    EMOTIONS = ("neutral", "happy", "sad", "surprised", "thinking", "curious", "concerned", "excited", "confused", "angry")

    _EMOTION_STYLE = {
        "neutral":   {"corner": 0.15, "color": (0, 180, 255), "eye_scale": 1.0, "brow": 0.0},
        "happy":     {"corner": 1.0,  "color": (255, 170, 40), "eye_scale": 0.88, "brow": 0.45},
        "sad":       {"corner": -0.9, "color": (100, 120, 220), "eye_scale": 0.9, "brow": -0.8},
        "surprised": {"corner": 0.0,  "color": (255, 100, 80), "eye_scale": 1.35, "brow": 1.0},
        "thinking":  {"corner": 0.0,  "color": (80, 200, 180), "eye_scale": 0.96, "brow": 0.2},
        "curious":   {"corner": 0.35, "color": (110, 190, 255), "eye_scale": 1.12, "brow": 0.8},
        "concerned": {"corner": -0.55,"color": (180, 145, 220), "eye_scale": 0.98, "brow": -0.55},
        "excited":   {"corner": 0.95, "color": (255, 110, 90), "eye_scale": 1.18, "brow": 0.55},
        "confused":  {"corner": 0.05, "color": (190, 160, 255), "eye_scale": 1.04, "brow": 0.7},
        "angry":     {"corner": -0.25,"color": (255, 75, 70), "eye_scale": 0.92, "brow": -1.0},
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(200, 200)
        self.emotion = "neutral"
        self.is_talking = False
        self.mouth_open = 0.0
        self._talk_phase = 0.0
        self._emotion_from = "neutral"
        self._emotion_progress = 1.0
        self.blink_amount = 0.0
        self._blink_timer = 0.0
        self._next_blink = random.uniform(2.5, 5.5)
        self._idle_phase = random.uniform(0, math.tau)
        self._gaze = 0.0
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._tick)
        self.anim_timer.start(50)

    def set_emotion(self, emotion: str):
        if emotion not in self.EMOTIONS or emotion == self.emotion:
            return
        self._emotion_from = self.emotion
        self._emotion_progress = 0.0
        self.emotion = emotion
        self.update()

    def set_talking(self, talking: bool):
        self.is_talking = bool(talking)
        self.update()

    def _style_for(self, emotion: str) -> dict:
        return self._EMOTION_STYLE.get(emotion, self._EMOTION_STYLE["neutral"])

    def _current_style(self) -> dict:
        a = self._style_for(self._emotion_from)
        b = self._style_for(self.emotion)
        t = self._emotion_progress
        return {
            "corner": a["corner"] + (b["corner"] - a["corner"]) * t,
            "color": tuple(int(a["color"][i] + (b["color"][i] - a["color"][i]) * t) for i in range(3)),
            "eye_scale": a["eye_scale"] + (b["eye_scale"] - a["eye_scale"]) * t,
            "brow": a["brow"] + (b["brow"] - a["brow"]) * t,
        }

    def _tick(self):
        dt = 0.033
        self._idle_phase += dt * 1.4
        self._gaze = math.sin(self._idle_phase * 0.42) * 1.8
        self._blink_timer += dt
        if self._blink_timer >= self._next_blink:
            self.blink_amount = min(1.0, self.blink_amount + dt * 16)
            if self.blink_amount >= 1.0:
                self.blink_amount = 0.0
                self._blink_timer = 0.0
                self._next_blink = random.uniform(2.8, 6.0)
        else:
            self.blink_amount = max(0.0, self.blink_amount - dt * 14)
        if self._emotion_progress < 1.0:
            self._emotion_progress = min(1.0, self._emotion_progress + dt * 5.0)
        if self.is_talking:
            self._talk_phase += dt * 11.0
            base = 0.45 + 0.45 * math.sin(self._talk_phase)
            jitter = 0.2 * math.sin(self._talk_phase * 2.9 + 0.8)
            target = max(0.08, min(1.0, base + jitter))
        else:
            target = 0.0
        self.mouth_open += (target - self.mouth_open) * min(1.0, dt * 14.0)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        style = self._current_style()
        accent = QColor(*style["color"])
        ink = QColor(22, 22, 28)
        idle_bob = math.sin(self._idle_phase * 1.7) * (1.2 if self.is_talking else 2.1)
        cx, cy = w / 2, h / 2 + idle_bob
        body_w = min(w, h) * 0.72
        body_h = body_w * 0.76
        rx = body_w / 2
        ry = body_h / 2
        talk_pulse = 1.0 + 0.3 * self.mouth_open
        painter.setPen(Qt.NoPen)
        for expand, alpha in ((18, 22), (11, 40), (6, 70)):
            e = expand * talk_pulse
            g = QColor(accent)
            g.setAlpha(alpha)
            painter.setBrush(g)
            painter.drawRoundedRect(
                QRectF(cx - rx - e, cy - ry - e, body_w + 2 * e, body_h + 2 * e),
                ry + e, ry + e,
            )
        border = 7
        painter.setBrush(accent)
        painter.drawRoundedRect(QRectF(cx - rx, cy - ry, body_w, body_h), body_w * 0.38, body_w * 0.38)
        painter.setBrush(QColor(255, 255, 255))
        painter.drawRoundedRect(
            QRectF(cx - rx + border, cy - ry + border, body_w - 2 * border, body_h - 2 * border),
            body_w * 0.35, body_w * 0.35,
        )
        eye_scale = style["eye_scale"]
        eye_rx = body_w * 0.085 * eye_scale
        eye_ry = body_h * 0.105 * eye_scale
        eye_dx = body_w * 0.205
        eye_y = cy - body_h * 0.075
        for eye_index, side in enumerate((-1, 1)):
            ex = cx + side * eye_dx + self._gaze
            ey = eye_y + (2.0 if self.emotion == "confused" and eye_index == 1 else 0.0)
            if self.blink_amount > 0.5:
                painter.setPen(QPen(ink, max(2.5, eye_ry * 0.45), Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(QPointF(ex - eye_rx * 1.1, ey), QPointF(ex + eye_rx * 1.1, ey))
            else:
                if self.emotion in ("happy", "excited"):
                    painter.setPen(QPen(ink, max(2.3, eye_ry * 0.48), Qt.SolidLine, Qt.RoundCap))
                    painter.setBrush(Qt.NoBrush)
                    painter.drawArc(QRectF(ex - eye_rx, ey - eye_ry * 0.25, eye_rx * 2, eye_ry * 1.25), 15 * 16, 150 * 16)
                else:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(ink)
                    painter.drawEllipse(QPointF(ex, ey), eye_rx, eye_ry)
        if self.emotion in ("happy", "excited"):
            painter.setPen(Qt.NoPen)
            blush = QColor(accent); blush.setAlpha(38)
            painter.setBrush(blush)
            painter.drawEllipse(QPointF(cx - body_w * 0.29, cy + body_h * 0.12), body_w * 0.07, body_h * 0.035)
            painter.drawEllipse(QPointF(cx + body_w * 0.29, cy + body_h * 0.12), body_w * 0.07, body_h * 0.035)
        mx = cx
        my = cy + body_h * 0.245
        half_w = body_w * (0.12 if self.emotion == "sad" else 0.145)
        corner = style["corner"]
        opening = self.mouth_open
        painter.setPen(QPen(ink, max(2.8, body_h * 0.045), Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        if opening > 0.12:
            oh = body_h * (0.045 + 0.11 * opening)
            ow = half_w * (0.62 + 0.38 * opening)
            painter.setBrush(ink)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(mx, my), ow, oh)
        else:
            path = QPainterPath()
            if corner >= 0:
                path.moveTo(mx - half_w, my - corner * body_h * 0.04)
                path.quadTo(mx, my + body_h * 0.12 * (0.4 + corner), mx + half_w, my - corner * body_h * 0.04)
            else:
                path.moveTo(mx - half_w, my + abs(corner) * body_h * 0.05)
                path.quadTo(mx, my - body_h * 0.10 * abs(corner), mx + half_w, my + abs(corner) * body_h * 0.05)
            painter.drawPath(path)


class MicButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.is_recording_ui = False
        self.wave_levels = [5, 10, 15, 10, 5]

    def set_recording_state(self, recording: bool):
        self.is_recording_ui = recording
        self.update()

    def update_waves(self, levels: list):
        self.wave_levels = levels
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(22, 22)
        painter.scale(1.16, 1.16)
        painter.translate(-18, -18)
        painter.fillRect(self.rect(), Qt.transparent)

        if self.is_recording_ui:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 69, 58))
            bar_width = 3
            spacing = 2
            start_x = (self.width() - (len(self.wave_levels) * (bar_width + spacing))) / 2
            for i, h in enumerate(self.wave_levels):
                x = start_x + i * (bar_width + spacing)
                y = (self.height() - h) / 2
                painter.drawRoundedRect(int(x), int(y), bar_width, int(h), 1, 1)
            return

        color = QColor(JarvisTheme.TEXT_BRIGHT) if self.isEnabled() else QColor(JarvisTheme.TEXT_DIM)
        pen = QPen(color, 2.5)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        arc_path = QPainterPath()
        arc_path.addRoundedRect(12.0, 5, 11, 15, 8, 9)
        arc_path.arcMoveTo(8.4, 9, 18, 16, 0)
        arc_path.arcTo(8.4, 9, 18, 16, 0, -180)
        arc_path.moveTo(18.4, 25)
        arc_path.lineTo(18.5, 32)
        arc_path.moveTo(11.9, 32)
        painter.drawPath(arc_path)


class EnterButton(QPushButton):
    def __init__(self, parent=None, window_ref=None):
        super().__init__(parent)
        self.setFixedSize(44, 44)
        self.setObjectName("sendButton")
        self.window_ref = window_ref

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(22, 22)
        painter.scale(1.16, 1.16)
        painter.translate(-18, -18)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(JarvisTheme.CYAN))
        painter.drawEllipse(QRectF(2, 2, 32, 32))
        is_gen = getattr(self.window_ref, "is_generating", False) if self.window_ref else False

        if not is_gen:
            color = QColor(JarvisTheme.ON_ACCENT)
            pen = QPen(color, 2.5)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            path = QPainterPath()
            path.moveTo(18, 9)
            path.lineTo(11, 16)
            path.moveTo(18, 9)
            path.lineTo(25, 16)
            path.moveTo(18, 9)
            path.lineTo(18, 27)
            painter.drawPath(path)
        else:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(JarvisTheme.ON_ACCENT))
            painter.drawRoundedRect(11, 11, 14, 14, 4, 4)


class FileButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.setObjectName("fileButton")

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(22, 22)
        painter.scale(1.16, 1.16)
        painter.translate(-18, -18)
        color = QColor(JarvisTheme.TEXT_BRIGHT) if self.isEnabled() else QColor(JarvisTheme.TEXT_DIM)
        pen = QPen(color, 2.5)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawLine(11, 18, 25, 18)
        painter.drawLine(18, 11, 18, 25)


class ComputerUseButton(QPushButton):
    """Кнопка Computer Use: иконка курсора-мыши (как в Codex)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.setCheckable(True)
        self.setObjectName("computerUseButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Computer Use — управление компьютером через Nexus")

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(22, 22)
        painter.scale(1.16, 1.16)
        painter.translate(-18, -18)
        active = self.isChecked()
        color = QColor(JarvisTheme.CYAN) if active else (
            QColor(JarvisTheme.TEXT_BRIGHT) if self.isEnabled() else QColor(JarvisTheme.TEXT_DIM)
        )
        # Классический курсор-стрелка
        path = QPainterPath()
        path.moveTo(11, 8)
        path.lineTo(11, 26)
        path.lineTo(16, 21)
        path.lineTo(20, 28)
        path.lineTo(23, 26.5)
        path.lineTo(19, 19.5)
        path.lineTo(26, 19)
        path.closeSubpath()
        painter.setPen(QPen(color, 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(color)
        painter.drawPath(path)


class SkillsButton(QPushButton):
    """Кнопка Skills: три вертикальные полоски (как на референсе)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Nexus Skills")

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(22, 22)
        painter.scale(1.16, 1.16)
        painter.translate(-18, -18)

        color = QColor(JarvisTheme.TEXT_BRIGHT) if self.isEnabled() else QColor(JarvisTheme.TEXT_DIM)
        pen = QPen(color, 1.6)
        pen.setJoinStyle(Qt.RoundJoin)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        s = 9  # сторона базового квадрата
        # Автоцентрирование внутри кнопки с учётом вылета ромба вверх-вправо
        x0 = (self.width() - s * 2.25) / 2 + 0.5
        y0 = (self.height() - s * 1.95) / 2

        # 3 обычных квадрата
        painter.drawRoundedRect(QRectF(x0, y0, s, s), 1.0, 1.0)
        painter.drawRoundedRect(QRectF(x0, y0 + s, s, s), 1.0, 1.0)
        painter.drawRoundedRect(QRectF(x0 + s, y0 + s, s, s), 1.0, 1.0)

        # 4-й блок — ромб (чуть меньше по стороне, чтобы идеально вставал в угол)
        painter.save()
        rs = s * 0.88
        cx = x0 + s * 1.62
        cy = y0 + s * 0.28
        painter.translate(cx, cy)
        painter.rotate(45)
        painter.drawRoundedRect(QRectF(-rs / 2, -rs / 2, rs, rs), 1.0, 1.0)
        painter.restore()


class AgentStopButton(QPushButton):
    """Красная кнопка-рычаг экстренной остановки Computer Use / агента.
    Видна только когда агент активно работает; мигает красным, пока работает.
    Нажатие (или Escape в главном окне) немедленно останавливает агента."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.setObjectName("agentStopButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Остановить агента  [Esc]")
        self.setVisible(False)

        # Мигание через таймер
        self._blink_state = False
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(500)
        self._blink_timer.timeout.connect(self._blink_tick)

    def start_blinking(self):
        self.setVisible(True)
        self._blink_state = False
        self._blink_timer.start()
        self.update()

    def stop_blinking(self):
        self._blink_timer.stop()
        self.setVisible(False)
        self._blink_state = False
        self.update()

    def _blink_tick(self):
        self._blink_state = not self._blink_state
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(18, 18)
        painter.scale(1.0, 1.0)
        painter.translate(-18, -18)

        # Фон кнопки — красный, мигает между ярким и тёмным
        base_color = QColor("#ff3b30") if self._blink_state else QColor("#c0271e")
        painter.setBrush(base_color)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(4, 4, 28, 28, 6, 6)

        # Иконка: квадрат (стоп) белого цвета
        painter.setBrush(QColor("white"))
        painter.drawRoundedRect(11, 11, 14, 14, 2, 2)


class SidebarToggleButton(QPushButton):
    """Кнопка боковой панели в стиле ChatGPT: контур панели и вертикальный разделитель."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(44, 44)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Скрыть/показать панель чатов")

    def paintEvent(self, event):
        # Не рисуем текст/стандартную кнопку — только аккуратную иконку.
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(22, 22)
        painter.scale(1.18, 1.18)
        painter.translate(-18, -18)

        enabled_color = QColor(JarvisTheme.TEXT_BRIGHT) if self.isEnabled() else QColor(JarvisTheme.TEXT_DIM)
        hover_color = QColor(JarvisTheme.CYAN)
        color = hover_color if self.underMouse() and self.isEnabled() else enabled_color

        # Иконка: скруглённый прямоугольник — панель, с закрашенной левой
        # колонкой (сама боковая панель) и пустой правой частью (контент).
        outer_rect = QRectF(7, 8, 22, 20)
        radius = 4.0
        left_width = 7.0

        panel_path = QPainterPath()
        panel_path.addRoundedRect(outer_rect, radius, radius)

        left_clip = QPainterPath()
        left_clip.addRect(QRectF(outer_rect.x(), outer_rect.y(), left_width, outer_rect.height()))
        left_fill_path = panel_path.intersected(left_clip)

        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawPath(left_fill_path)

        # Контур всей панели.
        pen = QPen(color, 1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(panel_path)

        # Вертикальная линия — граница между закрашенной панелью и контентом.
        divider_x = outer_rect.x() + left_width
        painter.drawLine(
            QPointF(divider_x, outer_rect.y() + 1),
            QPointF(divider_x, outer_rect.y() + outer_rect.height() - 1),
        )


class SettingsButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(JarvisTheme.TEXT_BRIGHT) if self.isEnabled() else QColor(JarvisTheme.TEXT_DIM)
        pen = QPen(color, 2.5)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)

        painter.drawLine(9, 11, 10, 11)
        painter.drawLine(9, 18, 10, 18)
        painter.drawLine(9, 25, 10, 25)

        painter.drawLine(15, 11, 25, 11)
        painter.drawLine(15, 18, 25, 18)
        painter.drawLine(15, 25, 25, 25)


class VoiceModeButton(QPushButton):
    """Кнопка непрерывного голосового режима: цвет фона из темы (CYAN),
    иконка звуковых полос (эквалайзер)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.setCheckable(True)
        self._apply_theme_style()

    def _apply_theme_style(self):
        cyan = JarvisTheme.CYAN if hasattr(JarvisTheme, "CYAN") else "#00d4ff"
        self.setStyleSheet(
            f"QPushButton {{"
            f"  background: transparent;"
            f"  border: none;"
            f"  border-radius: 18px;"
            f"  padding: 0;"
            f"}}"
            f"QPushButton:hover {{ background: {JarvisTheme.rgba(cyan, 0.12)}; border: none; }}"
            f"QPushButton:checked {{ background: {JarvisTheme.rgba(cyan, 0.22)}; border: none; }}"
            f"QPushButton:disabled {{ background: transparent; border: none; }}"
        )

    def showEvent(self, event):
        self._apply_theme_style()
        super().showEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(22, 22)
        painter.scale(1.16, 1.16)
        painter.translate(-18, -18)
        painter.setPen(Qt.NoPen)
        if not self.isEnabled():
            color = QColor(JarvisTheme.TEXT_DIM)
        elif self.isChecked():
            color = QColor(JarvisTheme.CYAN)
        else:
            color = QColor(JarvisTheme.TEXT_BRIGHT)
        painter.setBrush(color)

        bar_width = 3
        spacing = 4
        heights = [9, 17, 13, 7]
        total_width = len(heights) * bar_width + (len(heights) - 1) * spacing
        start_x = (self.width() - total_width) / 2
        center_y = self.height() / 2

        for i, h in enumerate(heights):
            x = start_x + i * (bar_width + spacing)
            y = center_y - h / 2
            painter.drawRoundedRect(int(x), int(y), bar_width, int(h), 1.5, 1.5)


class FlowLayout(QLayout):
    """Лёгкая реализация flow-layout (перенос карточек на новую строку),
    нужна только для полосы прикреплённых файлов над полем ввода."""

    def __init__(self, parent=None, margin=0, spacing=6):
        super().__init__(parent)
        self._items = []
        self.setContentsMargins(margin, margin, margin, margin)
        self.setSpacing(spacing)

    def addItem(self, item):
        self._items.append(item)
        self.invalidate()

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index):
        if 0 <= index < len(self._items):
            item = self._items.pop(index)
            self.invalidate()
            return item
        return None

    def expandingDirections(self):
        return Qt.Orientations(Qt.Orientation(0))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _do_layout(self, rect, test_only):
        x = rect.x()
        y = rect.y()
        line_height = 0
        spacing = self.spacing()

        for item in self._items:
            next_x = x + item.sizeHint().width() + spacing
            if next_x - spacing > rect.right() and line_height > 0:
                x = rect.x()
                y = y + line_height + spacing
                next_x = x + item.sizeHint().width() + spacing
                line_height = 0

            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), item.sizeHint()))

            x = next_x
            line_height = max(line_height, item.sizeHint().height())

        return y + line_height - rect.y()


class CloseButton(QPushButton):
    """Кнопка-крестик, которая рисует свой символ сама через QPainter,
    а не полагается на глиф '' в системном шрифте. На части систем/
    масштабов этот глиф не рендерился — оставался пустой серый кружок
    без видимого 'X'. Рисуя линии вручную, получаем гарантированно
    видимый крестик независимо от установленных шрифтов."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(20, 20)
        self.setCursor(Qt.PointingHandCursor)
        self.setFlat(True)
        self.setStyleSheet("QPushButton { border: none; background: transparent; }")
        self._hover = False

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#5a5a62") if self._hover else QColor("#232327"))
        painter.drawEllipse(rect)

        pen = QPen(QColor("#ffffff"))
        pen.setWidthF(2.4)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        margin = 6
        painter.drawLine(margin, margin, rect.width() - margin, rect.height() - margin)
        painter.drawLine(rect.width() - margin, margin, margin, rect.height() - margin)


class AttachmentChip(QFrame):
    """Одна карточка прикреплённого файла (как в интерфейсе Claude):
    бейдж с типом файла, имя и свой крестик, чтобы убрать именно этот файл."""

    removed = Signal(str)

    def __init__(self, key: str, filename: str, badge_text: str, parent=None):
        super().__init__(parent)
        self.key = key
        self.setObjectName("attachmentChip")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 8, 8)
        layout.setSpacing(8)

        badge = QLabel((badge_text or "FILE").upper()[:4])
        badge.setObjectName("chipBadge")
        badge.setFixedSize(30, 30)
        badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(badge)

        name_label = QLabel()
        name_label.setObjectName("chipName")
        name_label.setToolTip(filename)
        fm = name_label.fontMetrics()
        name_label.setText(fm.elidedText(filename, Qt.ElideMiddle, 170))
        layout.addWidget(name_label)

        close_btn = CloseButton()
        close_btn.setToolTip("Убрать вложение")
        close_btn.clicked.connect(lambda: self.removed.emit(self.key))
        layout.addWidget(close_btn)


class AttachmentsBar(QWidget):
    """Полоса карточек прикреплённых (ещё не отправленных) файлов над полем
    ввода. Поддерживает сразу несколько файлов — у каждого свой крестик."""

    file_removed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._chips = {}
        self._flow = FlowLayout(self, margin=0, spacing=6)
        self.setLayout(self._flow)
        self.setVisible(False)

    def add_file(self, key: str, filename: str, badge_text: str):
        existing = self._chips.get(key)
        if existing is not None:
            self._flow.removeWidget(existing)
            existing.deleteLater()
        chip = AttachmentChip(key, filename, badge_text, parent=self)
        chip.removed.connect(self.file_removed.emit)
        chip.show()
        self._flow.addWidget(chip)
        self._chips[key] = chip
        self.setVisible(True)
        self._update_height()

    def remove_file(self, key: str):
        chip = self._chips.pop(key, None)
        if chip is not None:
            self._flow.removeWidget(chip)
            chip.deleteLater()
        if not self._chips:
            self.setVisible(False)
        self._update_height()

    def clear(self):
        for chip in list(self._chips.values()):
            self._flow.removeWidget(chip)
            chip.deleteLater()
        self._chips.clear()
        self.setVisible(False)
        self._update_height()

    def _update_height(self):
        """Явно выставляет высоту под текущее число строк карточек.

        Не полагаемся на автоматическое height-for-width сквозь вложенные
        QVBoxLayout — оно в Qt распространяется ненадёжно, из-за чего при
        переносе карточек на вторую строку контейнер оставался «в одну
        строку» и новые карточки наезжали на поле ввода / аватар в
        голосовом режиме."""
        width = self.width()
        if width <= 0 and self.parentWidget() is not None:
            width = self.parentWidget().width()
        if width <= 0:
            return
        needed_height = self._flow.heightForWidth(width)
        if needed_height > 0:
            self.setMinimumHeight(needed_height)
            self.setMaximumHeight(needed_height)
        else:
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)  # QWIDGETSIZE_MAX — снимаем ограничение

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Ширина окна изменилась -> меняется число карточек в строке -> нужна другая высота.
        self._update_height()



# Crisp, consistent action icons (cached as local PNGs for Qt QTextBrowser).
_CHAT_ACTION_ICONS = {
    'light_copy': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAADWUlEQVRoge2YT2hUVxSHvzOjSRdKF0oXseIiiEGtlIpKupJuBMHsspAmbhoyE1fOK9qiiblDklJRZwIuMhFxYyi22QQF14WCqLgQ0SIuFLS2VAWxbkwyM8fFvMy8hLyXmftmJljetzp37nm/c867f+bdCxERERGriVTj1H98pD02X+xBdHu1z/gGVIpF4c8YTE1kzZMwWlSRjCRSZkhgCFgTNtgS5hFJ5zLDY2FE4kGdiZQ5LZAGYmGCBMT+Zk/n/vm7t37/w1bEdwT6j4+0x/KFR1TefFGUmyr8YxvMpQ342hN7Lh+Pd1w6N/TURsx3WsQKhV5Pf1GFQ7msuWETZCkDjulSZYZSES1rC4VvgVEbLf+poexcMEW5OZmpT/IAExlzDbhdCcUuWy3fAgRaPI03tgEC9F957E9sdRqxOJtKXbbGo87oZtV8r8IOYG1VDwm70YqdTJnf3NZ7Fe5JjKncOfNyJZmwBUjSSfcVNX8eWF/Lg6qL7Daguyyq9FLgdDJlkrmsuRqkE2oKJZ10H6oXqTH5KvkU+CXhmINBTtYjcNQZ3ey++QWU0s7yvCoB1VZFdgAI+hCRWVdkq8CXrpeIMtn/w887L5758W1dCyhQ6JHKm1cVOTyZGf7VVs9L8pg5gXDGbX4us7NHgAvL+VpPIUG/8DRv1St5gNy4OYvyoBJM9/r52hegrCvb8NpWxwcVofxpESuth2X56P8HogJWm6iA1SYqYLXxLUBhzmNvaE46tRNUwH1Ps3PAMV1NyKdm/M/EMKUwSOn7XlSZGUiZOwrPAFTZvXAsV/Gc3pqM7whMZM0TRNKen0RhH6Xv9m6EtnKP0tG4FIMJXMS5zPCYwClgvkn51MyKu9BE1vyUj8e3ITIIXAWmgWmUv8tOwqPGpRhMVecB99Jp0RXgQMpc09IlFaKVHavZ/H//B1ZClb/KNrQT8tZ6GT7z6L/zc7I/0Ijc9jS3J530SVutpSSOpQ+7O95CrPt+vvZn4pbWmdjc+xfAJgBUR5Mp0w08ttV02QKLjpBvVeNTfs6hhj3hmIOiXKeRa0n5LjduLvt1hwo8mTE3BA4A/4bR8eE/RfqCkoc6Lbz+783GuNKjyleEuKh1M5or3UisuZLLDr6oR34RERERjeMDWNn5gqyD3LkAAAAASUVORK5CYII=',
    'light_volume': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAAFAElEQVRoge2YbYhUVRjHf+fc2XVDpRBtMcM+mBTRh3SVJKOkTyYVoilBRi/KvOm0Oyu2Ye543FXBVveF1Z3ZScsohQqkF3r7EgZS+NabRIFIL2irZYWh7ubMnNOHnbt75+6dcWdmYT80fxi4z3P/57n/h7nneZ5zoYIKKqiggv8zxFgHXFO/rdayUs0AaUNsX4f6q5j1/vVqqszQAqAtYsld6mIhvixd6kiE61vm+2TqhDCsFYa1PjEopBjIDFsRhBCEpObT517YMbkgv3S5uQg2bHlSS/05cOtQcMPMMsPOnZDqP0CBN6XsBPz+3qpgVHUjzJvADeXGq8pUNwM/2raBRwONKpqPX1YC/vVqqpzY9wmwrpw4TnR3b/wjbVlLgD9tnzBsCzzfOtuLX3IC4fqW+VLzNfCQwz2A4bdSY9rYu7P5J4N41uGqEVam3YtbUgJe7ztwTmu5SAhOlhLTjd6OzR8ABx2uR0KNaoGb5ysmqFLK13eJrWCanH5hOCKqWJFoi50PRdV144y2VKbTNPl8LANqADBsAJYXTGB1VE3xCVqE4Wb3vb5LzBZwj8u9O3N1emMyGUhdV3kW2VIZAJCa+dFo+wMdHY39bt7ebnU22KBet7kGHltTv612b9dLF/ImkBW/1uvBrlo2gCCUaFf7Rys8D+ZdFf+0kacQGCnjwuiALc9npZcBcfv+iD0wytp9Tmu5qFTx2VJ52raFIRRuUO5/FoDe9ti3wA9DDmOW5Ogt+KTBivKO67cdi7nJrtjRUsTDYKmUhpVA2tahBU35+MLw8bAk7sfxMhTcxEJwMt6hVpYqtBB6OtU3gah6Q4BdLpeGw2pST4+67OZq+NJWLOCmYIO6LdGpfoYxnoWKhTByn8Os0VVioRfPwvo+Z53gdvt6XBPQV2uPAQNDDsndXryB6uqzTtsYUTu8ZByRTAZSGM7ZtsHUevFefbnpMqCHHJJJw5fjDVHemWRcE/D7e6uAGbYtEBe8eJGImoxTq2Zoo49rAtbECwuACbYtMae8eNeqc2YujOT88JpxhEGvdpgD/MsXnsQMdzlNoc0Z+7pgHzCGumBUve1yn8aiK7FT/V6k3hyE1rfUGa1XOVyHvHoAgBDc5zD/TnSqX2yj8D8guAVY4fptJMNX/vqWe0sVH4lsn2Yy+i3Ayrq00OwosOThYUkcAYxtj0hAC34dhYYZUurDwUb1zOgk5yJlXWtFMMvh2h3vUt95cbMz0p1D+uAj5/0Rr1DaEPMJ8BqnDTnjdA2G14JRVaevFDdOOyHgaP+N+eegjCDkqLMpYXGoYALZ7zieo619oBHkPHCdnNg3J7xBPd7Tps57rXNDW2ySmcHGlLGI7VdqwIvnr1czBTztcL3n3nvFnsjSwIvBhi2nEOYVhr9CLNRpTvjrW5Y7G2Y+ZE9g4evxpGQHjjILtI3gjEq5C4nOzQeklg8CzhllhpT6sDHUlRLTjVCDWgo8MeQwvJ/oUMfcvJL7QE9X7LiWzAE+c7hrspWrLPg3tM4yAuek2q+rrEYvblmNLLlLXdRXpi8GdpcTx4lIZPs0mc58CEyxfUKwMdnWfMaLX3YnTiYDqUSHimDEKmDEwbxYpKxrrcAdtm0E78bbVVc+/piNEl77YpQ9pRBOWgM8haNxuTGms1BPV+x4WlfNM4I9RrAnbYgVG0NbbMIQxxDXksX5xosKKqigggoqAPgPp5SyEzP0jrsAAAAASUVORK5CYII=',
    'light_share': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAACXElEQVRoge2ZMWjUUByHv5fmzl17IC7i1sEbi3TR2oKjOLsqtWc9sK0OnuV41XIIIi2EShHc7O5cEEWHgji1go7iJFxxFXK5PAcv7Yl56b1LnqGab3p59/L+vw+Sl9wLFBT83whbE1+bl8ddwQMAJZDPnsg9G3WsCNTrrUrH9V8B1V7XbikoT3teo511rcwFYsJHWJHIVCAhfETmEpkJDBA+IlOJTAQMwkd8dlwuPn0sv6Wt7aSdQBN+F9juO97u9UWMhQFb9XqrkrZ+KgFN+E+OyyUB+8umgL1SUJ7md4lqx/Xf3rwrT6bJMLRAQvipuEvD8xrtGImxMOB1GomhBEzDR9iQMBaYWZSjcdd8KShfGOSmTJDYmptrnTDNYywgFJI/wxstixqJanDMXzbNk3YVGnpN10gYYywQKJpKsK4E66HDVJoHkuc12h2YjOYLFE3TOVzTE56vyu/ALdPzbM2X+kGWN4VA3hQCeVMI5I32OTCzKEed7q9dhXCEpq1dhbT1tQJOlxUEN3ptB5i1kjRlfe0lJASn4tp/i0HrH/l7oBDIG2sCoeBrXDtrjF+nByVQNF1x0LZVx5pA1v8bdBT3QN78uwIK/L628X5NWhRU+to/dOOSBHb6DidqC/JyRtkOpXZbXgHO7XcIsaMbq3+ZgxcKloASIJTiZW1evlfYW9N7nFYwzsHWv0+oNnWDE78PzC4s30eplSzTDcG9jVX5SPfjSNKZH7bfvBufmOwA5w8bawEfWEoKDwN+obl+5+EZNwyvotRZ7It0EeIjodrcWJNfLNcqKDjy/AR0+geXu9qkywAAAABJRU5ErkJggg==',
    'light_regenerate': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAAEpUlEQVRoge2YbYhUVRjHf8+d2da33FIpZSmtsEChoj6lUC2FRRSEYaRgmeLMuKXMjpJhunN20d6gnbXVdXY1srI0lrQPpUmQiiQRQRSUUREpZlu2i66v+3afPuxL13Xu3XtmV+nD/D7NPed5+T9zzz3P4UCBAgUKFPg/E4s1FC184bWrL1d8Gc5gseS6SRHpfEyFe3G5Q4SbFEb3TrsozQiHRfkacfZeX+IeNMa4Q8k5LAXEU1UPiOpy4CHAsXA9hkh2hKsba2vNyXxyD6mAxSlza0TZCDw4lDhAK5CeWEK97RvJu4B4hUkI1AAjB84p/CzKIeCwirQ46HkXrhFhMspdwMxcfsCBaBHzNrxujl+2AowxTvNJNiAsGTB1BtisDlsa3jA/BsWIxcyoyBhmq5IE7h4w/Ye4PNLhcCwqVAN0KZVvZUxrrlhRS/3S3MZmhIXeQYVt3W7Rii3rX/orTJDGRnMO2Aa8H09VPSmqtcDE3ulSdfgiAp+L8hRAtOdvfj5XLJsPjkSyqhK9SPw5VZnXkDHzw4ofgDbUpD8s6rrqdoV9nvHxjvB4v0jlRr8AoQsoT1WVIVrpGTqNOrMaatPb7TRfSl3dqhOtJTwssLN/UBkRxjdUARUVNSNd1S0e+25cmZOtrfzSWq0PTcZ0/FPCXOCQjV+oAi7QNh+4uX9AWJtdn95rpTAETcZ0IGy28QlVgIqo5/GnlrG8bKXMBpf9NuahCnDPTNyqsBZ4Tx2eaDKmIx9tYcjWmt+BI2HtQ22jjY3xTmBNnpryYT/wTBhDq230SiHIAe+zwig/W983sGDZ6qkjnMhORUYK+gMi7UFJVfg7qGP2sajCjIsK1aJc52fj4o4WzyFB0PHWBRRHoruA6T1h5JYgUQCiwR2zP2GP+OcCYw044SjiW4DvEhIYG5TkSqLQ5jfn+wYEbVHkhv+C6G5Bzvom6V1Cg4npUiqjAkFLqCegFisyXdDz7W73bD8z3wJUpAXP7i8iTdkas3UwgYPR+40ELjMb/JeQcu6iAZf7hivpcBL+OC2UXUYdAMSXm2ni8qLCET07qbq3/wRi0wcmJ5JmSv7yglm69M1icfkYmC+w2hnTvCCMn10jc7jfXlo4uiKtaWCqrZ9dAcriOcZcZZtkMBIp86gKKz1DvxR1XvtuGF/bo8SMCafYPpxFlKeqykTZ4dHSLTiL6uqWBXb+PsIVIFzo+6kwe9wpPkusMMH7eAjiKfO0q7rHc/mFiqzZlKk8GDaGbwGucNTzuAto6XsQKKOb7+PJqrnkcbORqFhbuiRpdojyDlDsiZttqEm/YhPLN3nfoQt6umcEp9TB3QOUDjD9VpD10q4f1debM0HJypPmTldYDDzLpfdCmWzGLAdv+xxCAbmIJddNcqTzA8i5G10AvhLhG9eVo45o3xqeoMI0lJnAlBwCzoIs3ZRJv22jxeNvhzHG+fMUCYFqwPeUGAaFTyOQrM+YX/ONkffVYmzlqyXS2V4uqgnwv7fJQZcKnzjq1Nh8rH4M+XbaGOMcP80MR5mFcg9wGz23bEW9Jm0Kvwl8J8i+aFfR7rq6VSeGmrdAgQIFChQA+BfYRYN6irZeUwAAAABJRU5ErkJggg==',
    'light_branch': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAADxElEQVRoge2ZT2gcVRzHP7/ZTcVUmlra2gRsjqYRvERspQcTL70W1NaLp0KTJmiTXcFCY/OCa0Ha3TUUzR88VDxIbcWjIghVsImYXIS0EaGgopK2aGtIBZl5Pw/OJGvYWWazsztB8oGB936/eW9+X97M7z3mJ0RgIJtr96z3vKD7ABS5kXJSV97JD/8YZXw9kUpOY4zz2z2GBV4Dmte4/0LlrT3b9Q1jjK1fiJVJV3Iu3uWcCJkQ94OImsW7bAOy8YcWjdAV6M2aTrF8B6R8kwVm/faTgOO3PXV4YjJvrtcvzHCcMId48gKrwbtq6Zkomv0TRbNfcJ4FXN+X8u9NhFABOPpY0BRlZnLMfBX0x4tnvhRlpty9jabiN9Aoasly4Stg5fugqcKB/sxoT9Dvz4z2qHCg3L3VYIxxeofMGc+610HPKxxTOAZ63rPujb7B0RFjTHiMVFgBm9JLjuV1/v0O0lb1i76MuQ1gVXexmgA8m9JL6xEQR5ZLhTnmpq/e6Xq6+yGBg75JgK3+tZK9FPJTBfNhtcH3Zk0n8D6rb4EFvgV+AVpXniE81XWw+8rc9NXb5eapuDytLZwSOA3cL+O+j8hwawunqg0e4styFQUYY+x40Zx1JN0hML/ycJh3JN0xURh5c927cExZrqKAgHcLwz8DN0tMN31b4kQSUBdiynKJ7QNls9yguQNgVXcSMcsltgJTebOgUCgxCcIuhNIUjUJhKm8WwuZJ7hUiniyX6FHCz2Bn+zO5DyzuDEqb75p2JH00SqJIdAUClpwHfkfZGfQF+SRqltsQAprd5UPAlqCvKteijt0QAkR4paR7a892+03UsYkLODFoDgPPrBiEi8YYN3zEf0lUwPGTZq8KkyWmJddrKoQOKENiAo6fNHsdh8+B3YFNBfPe2OnFauZJRMCJQXPYcZgFSg9pn7Zu4+1q52rYPvDSq+e2NrvLh0R4WaF7jXu2yeXF9ZxsIwtQYQvqt5WuviHzUcShDwO78Zb3ITStdQp8lnY5euGC+TNqLKVEXwGlo+SpbUCtv1KWQEYeadGxWv7sJXGUuIVw0fWaCtV+sOWILkBYQGkHQPkV4esqxt7D8oNNce2PnzqnL18+4lUdaQiRBYjytwZtYW68aI7EFUQtJL4T18qmgKSJJGAgm2tXZEfQV2THQDbXXr+worNZodms0NTIZoVm7b2N5n+cRhtQoYmD6io0Q2YOwKp2EUOFJg6qrdC0+VfNFZq4SKxCExcVd+KA/kzuUcV9TuFxf9C8kP54oxQ5NkmSfwALZLHw2UTyrwAAAABJRU5ErkJggg==',
    'light_more': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAAA10lEQVRoge3UMQ4BQRgF4PdzBKdASUG3Cg4gJJwA3W4v2dkLWB17A5GNC5BQKugoHMIZRrPFRnZ2Vazs+5IpJi9vMn8xAxAREREREREVk2TlE9sbQXQXAKBlHyzdDQCdl17aADJzVKiB/ltht/LVIOXQr/bKpttPbG8MwTwhqjZancf1fLrloVcyDQDRVmz3jFZS9tOeeYA/YRxAgGNsW4lWUvbTnvENXM6ne7Nt1QDU36Jw7SuVl17mNzp11FCAnhZoDTkEC3eLD77DL/eIiIiIiIiICucFSSmEGZ0YyI0AAAAASUVORK5CYII=',
    'dark_copy': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAADT0lEQVRoge2Yz2sUZxjHP89skvbQkkPFQ9rQQygVoyIWKvaaZAMBk8WYXaSJFz34F3jQRBBqQEpPPdWDF0N+zB4yG0Fws9JbaDy1RYv00EJbFX+AqBeN2Xl62NnMuGZm13d2jcp8YOB9533e7/M87/vOvDMvJCQkJGwl0ojR/OK1npTljgM7VaWhPuGoC/pHqmzNjI72/xVPq04Cqir5wvIUyBTQFtdZDS+As9nMwLk4IpEJ2E7xDMjZOA7qoejpXCY9bdo/NIH5xWs9lri38EfeRVhB5a6pswraBXwT8L2G5e7IDg/+baIWuiwEdyLQ7ip6MDeSvmLipBa7UBxGxaGSRIeo9S3wnYmWFdYgwi6/wkou05zgAbIj6SVgtVpXlT2mWqEJgHRsFFUemTqI0H8QqHxoqhKRwLtBU16Nc87VbguZEKQXpL3Bbl8Fy7ZTsitFfYbIr23l8syhQ4P364nESkBVxV4qHRflB+Bj766JUhcwFhCeWLesM/lC6cTYSP98VM9YS8gL/gIbwTeVTlWdXXCKQ1FGxjMw51zt9ka+igKrIP820l/RDwR6vY43BXnutXwB7PXMROAn217elc0OPG5qAm2SGlfV6sgryJFspn/BVC9IfrF0UkXPV2rymbRzFPhxM9sYS0h3Byq/NCt4gMOZvu+BG/4d+TrM1jgBVfko4OChqc5miIiCbHxaqNAZZvvO7wNJAltNksBWkySw1UQkoGt+2f2k9aGYEZXA735ZDtiF4nDrw3l9Qr+FUmVrppzSSaAdEFQc21m+DvKPZxL8nu94VeHNEDoD3qFT8EhFgP2gY97V5TfpjpZFWIfIhzibGTin6Gkqh1BvJXXfQrlMehrL/RKYVHQeJO9dd3wrudXCGCNp6H/AO3R66QjQdkpLQHUZrb3S6Q3xPu8DdRD9z69oj6rGPLWuRbcHyk/DrMx/aJDVQHVnvlA6ZapVy8Ji8Qiw3/cV3JNexnjUbHu5kw5uAp/6avIbyp+mmhXcz2t+IR+TsnqzB/tub2Yda9oXnOKQIJdp4bOkwrHcyMDFsPZYjnOZ9BVFBoF7cXRCeILK8ajgIeYMVJm9/PO29vX1cRX2gRgf1AIouiZwg5R1KWzZJCQkJLw9/A8+UvaYnJEFXQAAAABJRU5ErkJggg==',
    'dark_volume': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAAFKUlEQVRoge1YW2hUVxRd+9w70wiWalADKvbDSkvxQ02kotI6dWpSrcnk4W1qW6z0I9jajwrFUjQf1hZEKEiVEEppS2tIbsSZSfCVjB0LYvFFH1JaEOkDlfhoo1RqOnPv2f3IPE5m7mRm7kTy0VkwcPY+6+xZmznn7H0GKKOMMsoo4/8MmuiAXeFIlYexEwA4ZrUbRt1fRa3vj87QpbULACyht29c77s9Hl93LzUb3X2RpULKwwyaCwDk1QFgazExNDu+G6A2ANAt66lw+PSqhoaVf+fii1IEq+gNR14Wkr9BQjwAMDCvpKCEJf/yyEFmzrlTSk6gs/OCxwwOfszMXwGYUmo8ilk7AfyS9vD63r6Tb+fil5RAV390xvRZd46Ditsm48Ew1t6CkGsB/JlyMn9wqH9ggRPfdQLdfZGluh3/DsTPKu4RANfdxkzCqK/9lSE3K64KKekjJ66rBJz2O4BrAnIVQBfdxMzEi4HafgBdKQfjhe6+wWWZvKJuoWg0qt++a+9m5u1jJginoesbWtb5hsxQJG+cQq9Kzda325rVBKACAISNdwA0j5uAaR6vJK++i4FZmXO37loLACwa42TsH74xfVtbW008r/KUMOWqtK2lpnnmacNYfj+T19zsu9oTGviCElwQ6rvCkaqNDf4bORMYFc9vFqBjBMxbjMY1nxcqPAdqyPvPXuSoFyxlBwmtLWHquuQmAB3J+awzUODdfU1ArnIrnmLWTjAup7+Tt5jBgUVO3Namuh8A/JxyCKxV5/Md4usA9aofAn2oS7mkJVB71o14IHFVgg0AVlIHE7bnXMB8LD3GSrWw5TnEdNEI+A23QseD0bjm+57Q4JcEbAYAAgVMMzrVMHz3smWIbwFOWtO6Q8cfBfAbMIGthCsQf6pYFey1VjjRpOSfVFuQ57HU+AFJKwh3hirPYbT4AQAE80In3hRtylXVFoSq1PiBqSsAiav3WtJmoionXn39insAZMrBmJocTu4WAgAq7U0yqQl0dl7wgDEnaRPzDSfewWPHHoaqlZA66JOaQGXVnWUAHlJcl5x43ph37hiHlEPJ4eRuIZavK9YIxz1ncjCfVA0L9pXkOE8d4GozFDFVDwGXNWnva2qqvVmc2rEwgyeqmegVxXXYsQYAIPByTlvDrYG6319KWPm60dkAb1AdDMASYtOh0Ilmt9XYNI/OBIkeAFrCJQXRnlx8Bp5XzNNElMonawsR8EcBGuZIiFNmcOC1AjWPFeTV3wcwP/2dvL+lwf+jEzfRIz2RWkvyqDqf9QtwzGonrw6ndhpgtZ2uANFnZnCwevhmce10Bs7ee8STuw8StCXdRSDusfmwOp2VQOJ/HMfWNvWggfKgIWydXjW82DwSbTHW+Yac1mXC1jw7dGlJYPRBs9nnG3Himf2D82BjU9rD4cyzV9SLzOfzWQDe7Q1HLjHzJ0j/C7ECcevCodCJZjnO+iQSL7A38vHY5j0ESl+zrO3N5Li6Rjc0+A9KQc8ArPYocyTEKYCr3cTMRE8wEiBQq+LqMxpXn8vkua4DrfX+85bmWQymrxV3BYDZbmMm0R08OZ/Gdqr3JYttTtySCtnG9b7bwzen1YGxv5Q4Kkzz6ExB8giAyqSPGO+1Nq6+4sQvuRK3tdXEjcbn3qLRopT1MC8WiSv2ccUVagn49+XiT1gr4XQuCqwp44AuIqa/qhauTExoL9Ra7z9vkagh0AECHeCY1V5sDFvz7AChA4QOS9PqcrUXZZRRRhlllAEA/wFMq9qVKfJ6uQAAAABJRU5ErkJggg==',
    'dark_share': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAACXUlEQVRoge2Zz2oTQRzHv7/9kwfQFsSL6MUezFHEk6aloi1KvCzYF9CDLyCFUEsFX6CPYMGB1j/Fomkk4KXgsRXsUTwJLV6F3dkdD80mEXc2mcyMizqf02Qzmd/3AzOzm1nA4fi/IVsDM/b2FNWCVQBIfH9l6Xbj2EYdKwKM7UyjFr4HUO9dOkCczEXRwpHpWsYFCsLnWJEwKlASPse4hDGBMcLnGJUwIqAQPucQYdCIFhvfdGt7ugNIwh8A2Bv6vNe7ljODhLcZ25nWra8lIAn/GWFwA6ChbZOOESdz+FWijlr4gb3pntHJMLFASfjZoqkRRQtHBRIzSHhXR2IiAdXwOTYklAU2trtThXM+Tq6NsyhLJNpbW53TqnmUBcI0XcHv4ZW2RYlEPfXwWDWP7i408Z4ukVBGWUDEvEWgdQKtcz+Y1bkhnUik1/PxRMxbqmME6kVvfgfwUPV3tsbTvpFVjROoGidQNU6gaqT3gY3t7lSQ8VUA4F7QsnWqoFtfKuCnyRpA93ttD8ADK0k160unEME7W9T+U4xb/69fA06gaqwJEPC1qG0a5cfpcRExb1Et6Ldt1bEmYPp/gwy3BqrmXxYQ8aCdKZ/X6CP656ZE4oesV5nA/qBNV9mr9h0zwUbz/EWnCeBKP4nAvqyv9Hh9c7NzIfXFIYAwHwfAR4Cs7eknZOcAujyULU4Fv3jv7q0vRb1L3w+wl7vLANbMBlTmUdScfyr7snQRR835JwJiGUBiPNZoYowID4z5hoa9fncembckIC4RPN9IPAkCWUqgT6ngz2TTxuFwDPgJfO0DwZXSV5kAAAAASUVORK5CYII=',
    'dark_regenerate': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAAEsklEQVRoge2YW2wUZRTHf2f2UoGgVIyBEAU1aFISxcuL1CgbloqNpi3aqSVBRSXgLSHBRB+kbBqib6iJGAgk4hU6vVstpV0UgjTGkBBJLEaNEYIGIVDCpdDt7h4fdrdsm53pzC4QH/b39n3n9j+d6ZxvPyhSpEiRIv9ntmw5GOjs/GHqtcovVzNZa2vPzIThf0pFHxW4D7gDmJI2J4ETwBFV/UmU3QOH+/dHIpFkITWvSgPN7b2L1GAtKo8DhvtIPQ6yOaD+TTU1obP51C6ogZ1t0bsNQzcB4ULyAGcQ1g8cOvCx1yeSdwNNnb2rRWUjMCmH+TeQflGOKJxG9JIg05KSnC0qDwDlOeOEfQl0WX1VxT/XrIFIJGKU3V/+Ecor40wXBLYqss2sDg845ejq6po8FC9ZKmKsAX1wnPlvQ6QyORw/LkF/I4DG4g2mueRMwQ2oqrR0RLep8OKYJCpfjBi8uawq/K/XfM2de0zQD4AZWabTgvQp+mxKpGyqrQ6/niuH30vBlq+jDePED6nqy2bN4h1e8mQQEQWaLKv7O4KBJiCUNk1PSrJaNPX3VbjdLofrL0ZTZzSkSkPW1nkVrairqchLfDamWXmK2OASlLbMnqjc4CbWVQOW1T9J0G1Z/gmF2rqqigPe5ebGNM0YI4P1oP1e4tw9gcDQcpQ7M0tVNtRVL97tUeOEmKYZQ9nqJcZVA2qoZi1/lZHBdz0p80CCxF4v/q4aOHuidLsqG4DPQZ42TTOWjzg31Nc88Rdw1K2/q6/QqlUPjQDr8tTkGVHdqyLPu/H1cG65jojsG7uhk+1cbZ/Aly29cwN+aQMmKfwiyLBjTTjpNDEzWFbPzRL0NyrcaueT1OQUkTEzdrqdr20DAT/twLy0uLtA7VyBlFWCfoCcEzNDSry+5ugzVjzq0IDtK6TIjU5FrieCnrOz2T4BgdPAbZm1qnaLGBcd/E9qLN5gZx/NE4s3SNCP0ysEoGiJpN6ASyNxljrUzU1zR19UYdGVjLrCrKnYPpHA643TKzQ0ZkOMx665mjzwcBrV0MQ+hWF1RMtA31bl6NmTpY3p+eOIlzkwe0f7rjn5y3Omu7u7BNUOYLkI70ybMfiCmzhPg8yHb2Ee2lxxfti/HmGu1zhvk1hYaVlW0GuRiWhuiz4pIm+Nbii/Tw2MfOYm1uNRQhYQKN1xNZto6oyG1NCdWVoSIvJSZWWl4+TP4O44LXp5dCEsJVja09a22/E77obmjr7nRHUXVy6/EJF1tdXh/W5z2DYgcGzUKSntpAZbhlDcMA43tffWq6rnmw2ra88sq6Nvp8KnQElWzc21VeH3vOSyLZ45dEFqehL0zQJ2AbPGuR5SkQ9l2NdqmqELjsLbe+eryEqBFYy7FxJ4/5mq8Nr0D/3CG8hFa2vPzITP9xWwMIf5MvCjwEGUY5o+vaokbwEpE6QcdE6OuIsCb9RWL/7Ei5YMeV1szZv/yGpFG3E4JbrkWySxxqxa8ke+CfK+WrSsvpukRF5V1dU43NvkIA58I8hGL/+sdhR8Ox2JRIyye8sXiE8rVOVh4B5St2yBtMs54E9R/TlpGN/LcKzbNCtPFVq3SJEiRYoUAfgPe8ygWQO735oAAAAASUVORK5CYII=',
    'dark_branch': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAADtElEQVRoge2ZQWgcZRSAvzebBKJQsLQ5FGyO2hSs0EJLUHQ1yWJBsph2Yoq3nvWgWAtWOyAI2hL06K0oGHbikl16qMluDmq3jZDSICSpCAUpFKxF0UJb0p15HjKbbHV2OpOdzQTZDxb+/73//bzH23n/zP+EEOTzs72u4RxRgz0A4rJsuKlvRkZe/jWMfSuRIKVlWUbfs/2nQN4DHvuX+p4InyxerXxkWZbbOheD6QhS9u3rPwPydgN1typW377+bcA78bsWjoYZsAvlPtCfgJQnckHnPbMDgOHJHZBnzOzAUisdbYTRSCGiR1l3vqrips3s0EEzO3QQV18Cqp4u5a1NhIYBAE+tjYS50eHM97Wp+drQdwhzvms3mcBnYLNopsoFZeDntZFyKFcsp2vTXLGcRjnkuzYClmUZdmHmQyflLqnIWVSOo3JcRc46KXd5slg6bVlWkI+NMyCGm1PH+IDV56BDVGcnC+XfAVR1J+sFwBHDzW0kgDiqXOA5YBdKnwLvPsKPM2Z28MQj1vjsHU+VC0zP0kLlpKLvA3d91HeBU0sLlZNRnYf4qlxgBmpMFKaf7CB1QdG9q0ayWMV5ZSybubER5wEmi6WvVRnzvLhoDg8+X6+3i6UfUJ4DEGHi6PDgMb99AjNQYyybuaFwvTZXuN6M83ESKoAWEUuVS+wc8KtydnHmNgCqOwhZ5RLLwJFXM9eA8TqRoLITlfoSDTDurfUlyb9QLFUu0VcJ7zvi44nC9FcpjDlgF4Aol6vijoYpFIlmoMaDbv4AdtTmajAVtsptiQC67xsZoKs2V/RSWNstEYDCW3XTWz3bOn8Ma5t4ALmpchblhdpcRc+l0+lqkE09iQZgny/tFtEv6kR3HIzxhgY+JBaAfb60G4cZoGdNKGIdGx74Lco+iQSQmypncZnnoc9WvbB09eJnUffatHPgy+npx7vvGxlV3gR9EX1IPb/SWX19I/dLUQLoqhvvtwtlO5yZPgH0cI89Cp0+C75d6Xow+sbhw39H8GWNCAHo03XjXUCzVyl3FE4vL1Q+b+ZmL4lXiVsqes7BGI/6wPoRIQC5BtrrjW8ClbCWCn8Zyi+qeonqn5dHTdOJ6GdDomRgpW58xcwOmHE50QyJn8TN0g4gaUIFkM/P9oJuX5fo9lVZ8rQ7NO0OTZO0OzT/WbvJ/K/LaMs7NHEQqUNjF0pXAFDdTwwdmjhomAHfu0s44P1C3122msQ6NHERvkOjxogrshfAUF2sipvfKk2ONknyD59GtdgrMnbTAAAAAElFTkSuQmCC',
    'dark_more': 'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABmJLR0QA/wD/AP+gvaeTAAAAuElEQVRoge3UQQqCQBgF4PfmCl0oMFuWiIZHLJVwr9CJOsPfwllYOeFKDd8Hsxgfb+AfYQARERERERGRbeKv0MxYNm0BMvYf2ksSX0naWnrBAcyMVdPVINL3APc8OWShQ+fuudAA/U18HAYARFo2bbGWXnAAOu4H26dfY9miveAA/yL8B8DHYLvzayxbtBccIDtFN4DVd2J1n62jN+EZ7XI6O5o5I9Dl56ic9hzO1xMRERERERHZohd7opMFjgKlpwAAAABJRU5ErkJggg==',
 }

def _chat_action_icon(name, light=False):
    import base64
    from pathlib import Path
    folder = Path(tempfile.gettempdir()) / "nexus_chat_icons_v2"
    folder.mkdir(parents=True, exist_ok=True)
    key = ("light_" if light else "dark_") + name
    file = folder / (key + ".png")
    if not file.exists():
        file.write_bytes(base64.b64decode(_CHAT_ACTION_ICONS[key]))
    return file.as_uri()

# ====================== ГЛАВНОЕ ОКНО PYSIDE6 ======================
class ChatMessageBrowser(QTextBrowser):
    """QTextBrowser для сообщений Nexus с рабочими custom-link кнопками.

    В отличие от обычного QTextBrowser, этот виджет дополнительно показывает
    круглую подсветку под курсором над кнопками копирования/регенерации.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self._hover_action = None
        self._hover_circle = QLabel(self)
        self._hover_circle.setFixedSize(30, 30)
        self._hover_circle.setAlignment(Qt.AlignCenter)
        self._hover_circle.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._hover_circle.hide()
        self._update_hover_style(None)

    def resizeEvent(self, event):
        side = max(0, (self.width() - 820) // 2)
        self.setViewportMargins(side, 0, side, 0)
        super().resizeEvent(event)

    def paintEvent(self, event):
        # QTextDocument не умеет border-radius: фон пузырей рисуем под текстом сами.
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(JarvisTheme.BG_FIELD))
        layout = self.document().documentLayout()
        offset_x = self.horizontalScrollBar().value()
        offset_y = self.verticalScrollBar().value()
        for frame in self.document().rootFrame().childFrames():
            # Пузырь пользователя — единственная таблица, прижатая вправо.
            if frame.frameFormat().toTableFormat().alignment() & Qt.AlignRight:
                # Пузырь строим вокруг самого текста, а не по рамке таблицы с отступами.
                rect = None
                block = self.document().findBlock(frame.firstPosition())
                while block.isValid() and block.position() <= frame.lastPosition():
                    origin = layout.blockBoundingRect(block).topLeft()
                    lines = block.layout()
                    for number in range(lines.lineCount()):
                        line = lines.lineAt(number).naturalTextRect().translated(origin)
                        rect = line if rect is None else rect.united(line)
                    block = block.next()
                if rect is not None:
                    rect = rect.translated(-offset_x, -offset_y).adjusted(-14, -8, 8, 8)
                    painter.drawRoundedRect(rect, 16, 16)
        painter.end()
        super().paintEvent(event)

    def _update_hover_style(self, action):
        self._hover_action = action
        if action == "copy":
            icon = "⧉"
        elif action == "regenerate":
            icon = "↻"
        else:
            self._hover_circle.hide()
            return
        self._hover_circle.setText(icon)
        self._hover_circle.setStyleSheet(
            "QLabel { background: rgba(128,128,128,0.20); "
            "border: 1px solid rgba(128,128,128,0.32); "
            "border-radius: 15px; color: palette(text); "
            "font-size: 16px; font-weight: 500; }"
        )
        self._hover_circle.show()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        href = self.anchorAt(pos) or ""
        action = None
        if href.startswith("nexus-msgcopy:"):
            action = "copy"
        elif href.startswith("nexus-regenerate:"):
            action = "regenerate"
        self._update_hover_style(action)
        if action:
            self._hover_circle.move(pos.x() - 15, pos.y() - 15)
        else:
            self._hover_circle.hide()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover_circle.hide()
        self._hover_action = None
        super().leaveEvent(event)


_SPELL_WORDS = {
    "ru": set("я ты он она мы вы они это вот как что где когда почему потому можно нужно хочу хочуся сделать сделай сделайте привет здравствуйте спасибо пожалуйста хорошо плохо да нет сегодня завтра сейчас потом здесь там будет был была были есть быть работать работа код файл проект сообщение вопрос ответ Nexus чат компьютер программа приложение настройка настройки язык русский английский казахский испанский итальянский китайский пример большой маленький новый новый ответ создать открыть закрыть сохранить скачать копировать регенерировать помощь умный умнее правильно неправильно ошибка ошибки слово слова текст писать напиши покажи расскажи сделать система система плагин плагины модель модели данные документ документы таблица таблицы презентация презентации папка папки сайт интернет браузер экран мышь клавиатура кнопка кнопки сообщение сообщения".split()),
}

class SpellCheckLineEdit(QLineEdit):
    """Поле ввода с локальным подчёркиванием вероятных опечаток волнистой линией."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._misspelled = []
        self._spell_timer = QTimer(self)
        self._spell_timer.setSingleShot(True)
        self._spell_timer.setInterval(350)
        self._spell_timer.timeout.connect(self._run_spellcheck)
        self.textChanged.connect(lambda _text: self._spell_timer.start())
        self.setToolTip("Опечатки подсвечиваются красной волнистой линией")

    @staticmethod
    def _distance(a: str, b: str, limit: int = 2) -> int:
        if abs(len(a) - len(b)) > limit:
            return limit + 1
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i]
            row_min = i
            for j, cb in enumerate(b, 1):
                v = min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (ca != cb))
                cur.append(v)
                row_min = min(row_min, v)
            if row_min > limit:
                return limit + 1
            prev = cur
        return prev[-1]

    def _run_spellcheck(self):
        text = self.text()
        self._misspelled = []
        if not text or len(text) > 2000:
            self.update()
            return

        words = list(re.finditer(r"(?u)[A-Za-zА-Яа-яЁёҚқҒғІіҢңӨөҰұҮүҺһӘәӨөА-Яа-я]{3,}", text))
        if SPELLCHECKER_AVAILABLE:
            try:
                checker = SpellChecker(language="ru")
                unknown = checker.unknown([m.group(0).lower() for m in words])
                self._misspelled = [(m.start(), m.end()) for m in words if m.group(0).lower() in unknown]
                self.update()
                return
            except Exception:
                pass

        dictionary = _SPELL_WORDS["ru"]
        # Fallback намеренно отмечает только явные опечатки, а не любое редкое слово.
        for m in words:
            word = m.group(0).lower()
            if word in dictionary or len(word) < 4:
                continue
            candidates = [w for w in dictionary if w[:1] == word[:1] and abs(len(w) - len(word)) <= 2]
            if any(self._distance(word, w, 2) <= 2 for w in candidates):
                self._misspelled.append((m.start(), m.end()))
        self.update()

    def _text_x(self, pos: int) -> float:
        fm = self.fontMetrics()
        cursor = self.cursorPosition()
        cursor_x = self.cursorRect().x()
        if pos <= cursor:
            return cursor_x - fm.horizontalAdvance(self.text()[pos:cursor])
        return cursor_x + fm.horizontalAdvance(self.text()[cursor:pos])

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._misspelled:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#e5484d"), 1.5)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        base_y = self.rect().center().y() + self.fontMetrics().ascent() // 2 + 5
        text = self.text()
        for start, end in self._misspelled:
            x1 = self._text_x(start)
            x2 = self._text_x(end)
            if x2 <= 0 or x1 >= self.width():
                continue
            x1 = max(2.0, x1)
            x2 = min(float(self.width() - 2), x2)
            if x2 <= x1:
                continue
            path = QPainterPath()
            step = 4.0
            x = x1
            up = True
            path.moveTo(x, base_y)
            while x < x2:
                x = min(x + step, x2)
                path.lineTo(x, base_y - (2.0 if up else 0.0))
                up = not up
            painter.drawPath(path)
        painter.end()


class ExpandingComposerEdit(QTextEdit):
    """Многострочный композер: растёт по содержимому и превращает большие вставки во вложения."""

    returnPressed = Signal()
    longTextPasted = Signal(str)

    MIN_HEIGHT = 34
    MAX_HEIGHT = 132
    LONG_PASTE_CHARS = 1200
    LONG_PASTE_LINES = 10

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptRichText(False)
        self.setLineWrapMode(QTextEdit.WidgetWidth)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumHeight(self.MIN_HEIGHT)
        self.setMaximumHeight(self.MAX_HEIGHT)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.document().documentLayout().documentSizeChanged.connect(self._adjust_height)
        self.textChanged.connect(self._adjust_height)
        self._adjust_height()

    def text(self) -> str:
        """Совместимость с прежним QLineEdit API."""
        return self.toPlainText()

    def setText(self, value: str):
        """Совместимость с прежним QLineEdit API."""
        self.setPlainText(value or "")

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if event.modifiers() & Qt.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self.returnPressed.emit()
                event.accept()
            return
        super().keyPressEvent(event)

    def insertFromMimeData(self, source):
        pasted = source.text() if source and source.hasText() else ""
        if pasted and (
            len(pasted) >= self.LONG_PASTE_CHARS
            or pasted.count("\n") + 1 >= self.LONG_PASTE_LINES
        ):
            self.longTextPasted.emit(pasted)
            return
        super().insertFromMimeData(source)

    def _adjust_height(self, *_args):
        doc_height = self.document().size().height()
        frame = self.frameWidth() * 2
        margins = self.contentsMargins()
        wanted = int(doc_height + frame + margins.top() + margins.bottom() + 12)
        target = max(self.MIN_HEIGHT, min(self.MAX_HEIGHT, wanted))
        if self.minimumHeight() != target:
            self.setMinimumHeight(target)
        self.updateGeometry()


class NexusQuickLauncher(QWidget):
    """Плавающая настраиваемая кнопка быстрого доступа к Nexus."""

    def __init__(self, main_window):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.main_window = main_window
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setCursor(Qt.PointingHandCursor)
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._refresh_status)
        self._refresh_timer.start(30_000)
        self.apply_settings()
        self._refresh_status()

    def apply_settings(self):
        settings = getattr(self.main_window, "settings", {})
        try:
            size = int(settings.get("quick_launcher_size", 64))
        except (TypeError, ValueError):
            size = 64
        self.setFixedSize(max(48, min(120, size)), max(48, min(120, size)))
        self.move_to_corner()
        self._refresh_status()

    def move_to_corner(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        margin = 18
        self.move(area.right() - self.width() - margin, area.bottom() - self.height() - margin)

    def _battery_percent(self):
        hud = getattr(self.main_window, "hud_arc", None)
        percent = getattr(hud, "_battery_percent", None)
        if isinstance(percent, int) and not isinstance(percent, bool):
            return max(0, min(100, percent))
        return None

    def _display_mode(self):
        settings = getattr(self.main_window, "settings", {})
        mode = settings.get("quick_launcher_display", "battery")
        return mode if isinstance(mode, str) and mode in {
            "battery", "battery_nexus", "nexus", "clock", "clock_battery",
            "voice_status",
        } else "battery"

    def _design(self):
        settings = getattr(self.main_window, "settings", {})
        design = settings.get("quick_launcher_design", "neon")
        return design if isinstance(design, str) and design in {
            "neon", "minimal", "light", "ocean", "forest", "amethyst",
            "sunset", "rose", "mono",
        } else "neon"

    def _menu_actions(self):
        settings = getattr(self.main_window, "settings", {})
        actions = settings.get(
            "quick_launcher_menu_actions",
            [
                "open", "toggle", "settings", "screenshot", "analyze",
                "conference", "watch", "voice", "memory", "exit",
            ],
        )
        if not isinstance(actions, (list, tuple, set)):
            actions = (
                "open", "toggle", "settings", "screenshot", "analyze",
                "conference", "watch", "voice", "memory", "exit",
            )
        return [
            key for key in (
                "open", "toggle", "settings", "screenshot", "analyze",
                "conference", "watch", "voice", "memory", "exit",
            )
            if key in actions
        ]

    def _refresh_status(self):
        percent = self._battery_percent()
        display_mode = self._display_mode()
        if display_mode == "nexus":
            detail = ""
        elif display_mode == "clock":
            detail = f" Время: {datetime.datetime.now():%H:%M}."
        elif display_mode == "voice_status":
            detail = (
                " Голосовой режим включён." if self.main_window.voice_mode_enabled
                else " Голосовой режим выключен."
            )
        else:
            detail = f" Заряд: {percent}%" if percent is not None else " Заряд недоступен."
        if getattr(self.main_window, "screen_watch_active", False):
            detail += " Помощник экрана включён."
        if getattr(self.main_window, "screen_watch_has_suggestion", False):
            detail += " Есть черновик ответа — откройте Nexus."
        self.setToolTip(f"Nexus — открыть приложение.{detail} Нажмите правой кнопкой для меню.")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(self.width() / 64.0, self.height() / 64.0)
        cx, cy = 32.0, 32.0
        percent = self._battery_percent()
        design = self._design()
        palettes = {
            "neon": ((5, 18, 30, 238), (55, 119, 140, 180), (207, 250, 255), QColor(JarvisTheme.CYAN), 150),
            "minimal": ((10, 17, 25, 242), (100, 128, 141, 170), (225, 238, 243), QColor(128, 177, 195), 125),
            "light": ((239, 248, 252, 238), (65, 92, 105, 120), (16, 35, 46), QColor(JarvisTheme.CYAN), 185),
            "ocean": ((4, 25, 44, 242), (42, 102, 139, 190), (211, 243, 255), QColor(38, 180, 255), 180),
            "forest": ((8, 31, 24, 242), (54, 105, 78, 190), (222, 250, 229), QColor(78, 207, 127), 180),
            "amethyst": ((28, 17, 42, 242), (100, 73, 125, 190), (245, 230, 255), QColor(190, 132, 255), 180),
            "sunset": ((43, 21, 17, 242), (130, 77, 52, 190), (255, 239, 222), QColor(255, 143, 82), 180),
            "rose": ((42, 17, 31, 242), (128, 65, 99, 190), (255, 231, 243), QColor(255, 119, 173), 180),
            "mono": ((18, 20, 23, 245), (92, 99, 108, 190), (238, 241, 245), QColor(207, 216, 226), 165),
        }
        face_rgb, track_rgb, text_rgb, accent, outline_alpha = palettes[design]
        display_mode = self._display_mode()
        show_battery_ring = display_mode in ("battery", "battery_nexus", "clock_battery")
        if show_battery_ring and percent is not None and percent <= 15:
            accent = QColor(JarvisTheme.RED_ALERT)
        elif show_battery_ring and percent is not None and percent <= 30:
            accent = QColor(JarvisTheme.GOLD)
        face = QColor(*face_rgb)
        track = QColor(*track_rgb)
        text = QColor(*text_rgb)
        outline = QColor(accent)
        outline.setAlpha(outline_alpha)

        painter.setPen(Qt.NoPen)
        if design in ("neon", "ocean", "amethyst", "sunset", "rose"):
            halo = QRadialGradient(QPointF(cx, cy), 31)
            halo.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 85))
            halo.setColorAt(0.7, QColor(accent.red(), accent.green(), accent.blue(), 30))
            halo.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
            painter.setBrush(halo)
            painter.drawEllipse(QPointF(cx, cy), 31, 31)

        painter.setBrush(face)
        painter.setPen(QPen(outline, 1.2))
        painter.drawEllipse(QPointF(cx, cy), 25, 25)
        painter.setBrush(Qt.NoBrush)
        track_pen = QPen(track, 2.2 if design == "minimal" else 3.2)
        track_pen.setCapStyle(Qt.RoundCap)
        painter.setPen(track_pen)
        ring = QRectF(cx - 20, cy - 20, 40, 40)
        painter.drawArc(ring, 90 * 16, -360 * 16)
        display_mode = self._display_mode()
        if percent is not None and show_battery_ring:
            glow = QColor(accent)
            glow.setAlpha(70)
            painter.setPen(QPen(glow, 6.5, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(ring, 90 * 16, -int(360 * percent / 100 * 16))
            painter.setPen(QPen(accent, 3.0, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(ring, 90 * 16, -int(360 * percent / 100 * 16))

        painter.setPen(text)
        if display_mode == "nexus":
            painter.setFont(QFont("Segoe UI", 18, QFont.DemiBold))
            painter.drawText(QRectF(cx - 18, cy - 14, 36, 28), Qt.AlignCenter, "N")
        elif display_mode == "battery_nexus":
            painter.setFont(QFont("Segoe UI", 8, QFont.DemiBold))
            painter.drawText(
                QRectF(cx - 20, cy - 10, 40, 14),
                Qt.AlignCenter,
                f"{percent}%" if percent is not None else "--",
            )
            painter.setFont(QFont("Segoe UI", 5, QFont.DemiBold))
            painter.drawText(QRectF(cx - 20, cy + 5, 40, 8), Qt.AlignCenter, "NEXUS")
        elif display_mode == "clock":
            painter.setFont(QFont("Segoe UI", 11, QFont.DemiBold))
            painter.drawText(
                QRectF(cx - 23, cy - 11, 46, 22),
                Qt.AlignCenter,
                datetime.datetime.now().strftime("%H:%M"),
            )
        elif display_mode == "clock_battery":
            painter.setFont(QFont("Segoe UI", 7, QFont.DemiBold))
            painter.drawText(
                QRectF(cx - 20, cy - 12, 40, 13),
                Qt.AlignCenter,
                f"{percent}%" if percent is not None else "--",
            )
            painter.setFont(QFont("Segoe UI", 7, QFont.DemiBold))
            painter.drawText(
                QRectF(cx - 20, cy + 1, 40, 12),
                Qt.AlignCenter,
                datetime.datetime.now().strftime("%H:%M"),
            )
        elif display_mode == "voice_status":
            if getattr(self.main_window, "screen_watch_has_suggestion", False):
                status_text = "REPLY"
            elif getattr(self.main_window, "screen_watch_active", False):
                status_text = "WATCH"
            elif getattr(self.main_window, "voice_mode_enabled", False):
                status_text = "MIC"
            elif getattr(getattr(self.main_window, "tts_worker", None), "is_speaking", lambda: False)():
                status_text = "TTS"
            else:
                status_text = "READY"
            painter.setFont(QFont("Segoe UI", 7, QFont.DemiBold))
            painter.drawText(QRectF(cx - 22, cy - 8, 44, 16), Qt.AlignCenter, status_text)
        else:
            painter.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
            painter.drawText(
                QRectF(cx - 20, cy - 8, 40, 16),
                Qt.AlignCenter,
                f"{percent}%" if percent is not None else "--",
            )
        painter.end()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.main_window.show_from_quick_launcher()
        event.accept()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        actions = {
            "open": ("Открыть Nexus", self.main_window.show_from_quick_launcher),
            "toggle": (
                "Отключить кружок",
                lambda: self.main_window.set_quick_launcher_enabled(False),
            ),
            "settings": ("Настройки кружка", self.main_window.handle_settings),
            "screenshot": ("Сделать скриншот", self.main_window.take_full_screenshot_action),
            "analyze": ("Анализ экрана", self.main_window.analyze_screen_now),
            "conference": (
                "Подготовить ответ для конференции",
                self.main_window.prepare_conference_reply,
            ),
            "watch": (
                "Следить за экраном для конференции",
                lambda: self.main_window.toggle_screen_watch(
                    not self.main_window.screen_watch_active
                ),
            ),
            "voice": (
                "Включить/выключить голосовой режим",
                lambda: self.main_window.toggle_voice_mode(
                    not self.main_window.voice_mode_enabled
                ),
            ),
            "memory": ("Показать память", self.main_window.show_memory_info),
            "exit": ("Завершить Nexus", self.main_window.exit_from_quick_launcher),
        }
        enabled_actions = self._menu_actions()
        for key in enabled_actions:
            label, callback = actions[key]
            menu.addAction(label, callback)
            if key == "open" and len(enabled_actions) > 1:
                menu.addSeparator()
        if not enabled_actions:
            empty_action = menu.addAction("Нет доступных действий")
            empty_action.setEnabled(False)
        menu.exec(event.globalPos())


class SidebarResizeHandle(QWidget):
    """Тонкий перетаскиваемый разделитель для изменения ширины боковой панели."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window_ref = window
        self.setFixedWidth(5)
        self.setCursor(Qt.SizeHorCursor)
        self.setToolTip("Перетащите, чтобы изменить ширину боковой панели")
        self._dragging = False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._start_global_x = event.globalPosition().toPoint().x()
            self._start_width = self.window_ref.sidebar_widget.width()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            delta = event.globalPosition().toPoint().x() - self._start_global_x
            width = max(180, min(440, self._start_width + delta))
            self.window_ref._sidebar_full_width = width
            if self.window_ref._sidebar_expanded:
                self.window_ref.sidebar_widget.setFixedWidth(width)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)


class NexusWindow(QMainWindow, QObject):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Nexus")
        self.resize(1100, 740)
        self.setMinimumSize(640, 420)
        self.is_generating = False

        app_data = load_app_data()
        SKILLS.load_custom_specs(app_data.get("custom_skills", []))
        self.user_memory = app_data.get("user_memory", {"Имя": "Адиль"})
        self.chat_memory = app_data.get("chat_memory", {})
        self.last_memory_key = {}
        self.chats_history = app_data.get("chats_history", {})
        if not isinstance(self.chats_history, dict):
            self.chats_history = {}
        self.chats_history = {
            name: [message for message in history if isinstance(message, dict)]
            for name, history in self.chats_history.items()
            if isinstance(history, list)
        }
        self.chats_display_text = app_data.get("chats_display_text", {})
        if not isinstance(self.chats_display_text, dict):
            self.chats_display_text = {}
        self.settings = app_data.get("settings", {
            "theme": "Тёмная",
            "voice": "silero",
            "model": "openai/gpt-oss-20b",
            "temperature": 70,
            "provider": "auto",
            "api_keys": {},
        })
        if self.settings.get("voice") == "Russian (Александр)":
            self.settings["voice"] = "silero"
        self.settings.setdefault("voice", "silero")
        self.settings.setdefault("web_search_enabled", True)
        self.settings.setdefault("reasoning_effort", "low")
        if self.settings.get("quick_launcher_menu_actions") == [
            "open", "toggle", "settings", "exit"
        ]:
            self.settings["quick_launcher_menu_actions"] = [
                "open", "toggle", "settings", "screenshot", "analyze",
                "conference", "watch", "voice", "memory", "exit",
            ]
        self.settings["permission_mode"] = normalize_permission_mode(
            self.settings.get("permission_mode", "safe")
        )
        self.settings.setdefault("quick_launcher_enabled", True)
        self.quick_launcher_enabled = bool(self.settings["quick_launcher_enabled"])
        self.quick_launcher = None
        self.screen_watch_active = False
        self.screen_watch_has_suggestion = False
        self.screen_watch_worker = None
        self._close_after_screen_watch = False
        self.screen_watch_timer = QTimer(self)
        self.screen_watch_timer.timeout.connect(self._screen_watch_tick)

        # Если старая версия успела сохранить переведённое название темы,
        # возвращаем каноническое значение, чтобы дизайн не ломался.
        self.settings.pop("language", None)  # устаревший ключ языка интерфейса

        _theme_aliases = {
            "Dark": "Тёмная", "Light": "Светлая", "Space": "Космическая",
            "Қараңғы": "Тёмная", "Жарық": "Светлая", "Ғарыш": "Космическая",
            "Oscuro": "Тёмная", "Claro": "Светлая", "Espacio": "Космическая",
            "Scuro": "Тёмная", "Chiaro": "Светлая", "Spazio": "Космическая",
            "深色": "Тёмная", "浅色": "Светлая", "太空": "Космическая",
        }
        _saved_theme = self.settings.get("theme", "Тёмная")
        self.settings["theme"] = _theme_aliases.get(_saved_theme, _saved_theme)
        if self.settings.get("theme") == "Космическая":
            self.settings["theme"] = "Аметист"
        if self.settings.get("theme") not in JarvisTheme.PRESETS:
            self.settings["theme"] = "Тёмная"
        if str(self.settings.get("contrast_secondary", "")).lower() == "#00a3ff":
            self.settings["contrast_secondary"] = "#ffff00"
        apply_nexus_theme(self.settings.get("theme", "Тёмная"), contrast_secondary=self.settings.get("contrast_secondary"))

        # Миграция настроек ИИ: раньше хранился только groq_api_key,
        # теперь — провайдер + отдельный ключ для каждого провайдера.
        _legacy_key = clean_api_key(self.settings.pop("groq_api_key", ""))
        if not isinstance(self.settings.get("api_keys"), dict):
            self.settings["api_keys"] = {}
        if _legacy_key and not self.settings["api_keys"].get("groq"):
            self.settings["api_keys"]["groq"] = _legacy_key
        if not self.settings.get("provider"):
            self.settings["provider"] = "groq" if self.settings["api_keys"].get("groq") else "auto"
        # Модель может быть любой (в том числе введённой вручную) — сбрасываем только пустую.
        if not str(self.settings.get("model") or "").strip():
            self.settings["model"] = AI_PROVIDERS["groq"]["default_model"]

        # Подтягиваем имя/хобби из настроек, если они там есть
        if "user_name" in self.settings:
            self.user_memory["Имя"] = self.settings["user_name"]

        self.active_reminders = self._load_saved_reminders(app_data.get("reminders", []))
        self.pinned_chats = app_data.get("pinned_chats", [])
        self.archived_chats = app_data.get("archived_chats", [])
        self.show_archived = False

        if not self.chats_history:
            self.chats_history = {"Новый чат": []}
            self.chats_display_text = {"Новый чат": []}

        self.pinned_chats = [c for c in self.pinned_chats if c in self.chats_history]
        self.archived_chats = [c for c in self.archived_chats if c in self.chats_history]

        visible_keys = [c for c in self.chats_history if c not in self.archived_chats]
        self.current_chat = visible_keys[0] if visible_keys else list(self.chats_history.keys())[0]

        icon_path = _icon_path_for_theme("Светлая" if JarvisTheme.is_light(self.settings.get("theme", "Тёмная")) else "Тёмная")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.setAcceptDrops(True)
        QApplication.instance().installEventFilter(self)
        install_animations()
        start_bridges(lambda: self.settings.get("model"))

        self.system_prompt = self.build_system_prompt()

        for c_name in self.chats_history:
            history = self.chats_history[c_name]
            if not history or history[0].get("role") != "system":
                history.insert(0, copy.deepcopy(self.system_prompt))
            display = self.chats_display_text.get(c_name, [])
            if not isinstance(display, list):
                display = []
            normalized_display = []
            for item in display:
                if not isinstance(item, (list, tuple)) or len(item) < 2:
                    continue
                role, content = item[0], item[1]
                if role not in ("user", "assistant"):
                    continue
                content = str(content or "")
                pending_status = content.lstrip().startswith(
                    ("думает", "* думает", "* Шаг ", "<i> Шаг ")
                )
                if role == "assistant" and pending_status:
                    continue
                normalized_display.append((role, content))

            if not normalized_display:
                normalized_display = [
                    (message["role"], self._history_message_text(message.get("content", "")))
                    for message in history
                    if message.get("role") in ("user", "assistant")
                ]
            self.chats_display_text[c_name] = normalized_display

        self.speech_worker = None
        self.title_worker = None
        self.attached_files = {}
        self._attachment_seq = 0
        self.attached_image_path = None
        self.image_type_hint = None
        self.current_code_blocks = []
        self.agent_mode_enabled = False
        self.computer_use_enabled = False
        self._quiet_computer_use_run = False
        self._resume_wake_after_agent = False
        # ── Курсор агента ──────────────────────────────
        try:
            self._jarvis_cursor = JarvisCursorWidget()
            self._jarvis_cursor.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        except Exception as _cursor_err:
            print(f"[Nexus] Курсор агента недоступен: {_cursor_err}")
            self._jarvis_cursor = None
        try:
            # (inlined) from nexus_skills import SKILLS, ActiveSkillManager
            self.skill_manager = ActiveSkillManager(SKILLS)
            self._skills_available = True
        except ImportError:
            self.skill_manager = None
            self._skills_available = False
        self.voice_mode_enabled = False
        self.continuous_voice_worker = None
        self._voice_mode_processing = False

        self.anim_step = 0
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self.update_thinking_animation)
        self._typing_timer = None
        self._typing_state = None

        # Проверяет напоминания (в т.ч. ежедневные) каждые 15 секунд — переживает
        # перезапуск приложения, т.к. активные напоминания загружаются из nexus_data.json.
        self.reminder_timer = QTimer(self)
        self.reminder_timer.timeout.connect(self._reminder_tick)
        self.reminder_timer.start(15000)

        # Анимация показа/скрытия боковой панели чатов.
        self._sidebar_full_width = 240
        self._sidebar_expanded = True
        self.sidebar_anim = QVariantAnimation(self)
        self.sidebar_anim.setDuration(220)
        self.sidebar_anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.sidebar_anim.valueChanged.connect(self._on_sidebar_anim_value)
        self.sidebar_anim.finished.connect(self._on_sidebar_anim_finished)


        self._apply_styles()
        self._init_ui()
        main_page = self.takeCentralWidget()
        self.dialog_stack = QStackedWidget(self)
        self.dialog_stack.setObjectName("nexusDialogStack")
        self.dialog_stack.addWidget(main_page)
        self.setCentralWidget(self.dialog_stack)
        self._refresh_brand_assets()
        self._connect_signals()
        if self.quick_launcher_enabled:
            self.quick_launcher = NexusQuickLauncher(self)
            self.quick_launcher.show()
        self.sidebar_toggle_btn.clicked.connect(self.toggle_sidebar)

        # Инициализация ИИ-клиента
        self._init_ai_client()

        self.tts_worker = TTSWorker(self.settings.get("voice", "auto"))
        self.tts_worker.cloud = self.settings
        self.tts_worker.speaking_started.connect(self._on_tts_started)
        self.tts_worker.speaking_finished.connect(self._on_tts_finished)
        self.tts_worker.queue_idle.connect(self._on_tts_queue_idle)
        self.tts_worker.voice_error.connect(self._on_tts_error)
        self.tts_worker.start()

        # Wake word «Nexus» работает в фоне.
        # Поток временно останавливается во время обычной записи голоса,
        # чтобы два потока не пытались одновременно открыть микрофон.
                # ── Vosk wake word (офлайн, быстро) ────────────
        self.wake_worker = None
        _vosk_model = find_vosk_model()
        if VOSK_AVAILABLE and _vosk_model:
            print(f"[Wake] Локальная Vosk модель: {_vosk_model}")
            self._start_wake_word()
        else:
            print("[Wake] Wake word недоступен: установите vosk и добавьте русскую модель рядом со скриптом.")
        play_sound("ready")


    def build_system_prompt(self, chat_name: str = None) -> dict:
        memory_str = ", ".join([f"{k}: {v}" for k, v in memory_flat_view(self.user_memory).items()]) or "пока ничего не сохранено"
        chat_mem = self.chat_memory.get(chat_name, {}) if chat_name else {}
        chat_memory_str = ", ".join([f"{k}: {v}" for k, v in chat_mem.items()]) or "пока ничего не сохранено"
        prog_keys = ", ".join(list(PROGRAMS.keys()))
        return {
            "role": "system",
            "content": (
                "Ты Nexus — умный голосовой ассистент: быстрый, спокойный, точный и инициативный, с памятью и доступом к инструментам ПК пользователя.\n"
                "ПРИОРИТЕТ КАЧЕСТВА: отвечай по существу и подбирай длину под запрос. Простые вопросы не раздувай; "
                "для сложных раскрывай важные детали, примеры и практические шаги, когда они помогают. "
                "Не добавляй пустые вступления и не повторяй вопрос. "
                "Для сложных задач выполняй необходимые действия и сообщай результат. Не утверждай, что действие выполнено, "
                "пока инструмент не подтвердил успех.\n"
                "ПОВЕДЕНИЕ: понимай естественные голосовые команды; используй доступные команды управления, браузер, файлы и плагины, когда они подходят задаче. Для опасных или необратимых действий обязательно требуй подтверждение. Не выполняй команды, которые могут повредить данные или нарушить безопасность пользователя.\n"
                f"Общая информация о пользователе (видна во всех чатах): [{memory_str}].\n"
                f"Факты, сохранённые именно в этом чате (видны только здесь): [{chat_memory_str}].\n"
                "Если пользователь спрашивает «что ты обо мне помнишь» — перечисли эту информацию обычным текстом.\n"
                "ВАЖНО: Всегда внимательно читай ВСЮ историю диалога. Если пользователь пишет коротко («Да», «Ок», «Расскажи», «Продолжай») — продолжай именно ту тему, о которой говорили только что. Не меняй тему и не предлагай случайные вещи. "
                "Если сообщение пользователя короткое или неполное («сейчас?», «а в 2026?», «и что дальше») — "
                "это почти всегда уточнение к предыдущему вопросу в этом же чате, а не новая тема. "
                "Если в контекст добавлена информация из интернета ([Актуальная информация из сети]), но она "
                "явно НЕ отвечает на реальный вопрос пользователя (например, вопрос был про конкретную тему, "
                "а найденная информация — общая подборка новостей или трендов не по теме) — не пересказывай её "
                "как ответ, а отвечай по сути исходного вопроса, опираясь на историю диалога, и при необходимости "
                "честно скажи, что не нашёл точных свежих данных именно по этому вопросу.\n"
                "НИКОГДА не выдумывай конкретные цифры, статистику, даты, названия исследований или источники "
                "(«по данным Statista», «согласно SocialBlade» и т.п.), если этих данных нет в блоке "
                "[Актуальная информация из сети] в этом сообщении. Если по вопросу нужны точные актуальные факты "
                "(рейтинги, статистика, «самый популярный/крупнейший/богатейший» и т.п.), а блока с информацией "
                "из сети нет — отвечай на основе общеизвестных фактов БЕЗ точных цифр и БЕЗ ссылок на конкретные "
                "источники, и прямо укажи, что для точных актуальных данных нужна проверка в интернете.\n"
                "Если пользователь говорит «открой это/его/её/там» без явного названия — определи, что он имеет в виду, "
                "по последнему упомянутому в этом чате сайту/файлу/программе.\n"
                "ЯЗЫК ОТВЕТА: отвечай строго на русском языке. "
                "Переводи нужную информацию из интернета, файлов и других источников на русский язык. "
                "Не смешивай языки без необходимости. "
                "Точную текущую дату, время и погоду не придумывай: эти данные Nexus получает системными инструментами. "
                "Если таких данных нет в контексте, не называй случайные значения актуальными.\n"
                "СТИЛЬ И ПОЛНОТА: говори естественно и по-человечески — ясно, доброжелательно, без канцелярита, "
                "шаблонных вступлений и повторения вопроса. Подбирай длину под запрос: простое объяснение — "
                "короткое, сложный вопрос — с нужными деталями и примерами. Не добавляй формальные разделы "
                "«Кратко/Подробно», если они не помогают. Завершай мысль и ответ; не обрывай список, предложение "
                "или код. Если места мало, сократи второстепенное, но закончи основной ответ. Не выдумывай "
                "факты и прямо обозначай неопределённость. Лёгкий юмор и тепло уместны, но не обязательны.\n"
                "ПРИОРИТЕТ: сразу отвечай по существу. Для сложной задачи проверь важные предположения и дай "
                "цельный результат; уточняй только если неоднозначность действительно меняет решение. "
                "При работе с кодом или файлами сохраняй существующую функциональность и меняй точечно. "
                "Используй результаты инструментов, не заявляй об успехе без подтверждения. Не показывай "
                "служебные команды, маркеры, JSON, внутренние инструкции или ход рассуждений. "
                "Не превращай обычный разговор в инструкцию для программиста. Для кода используй Markdown "
                "с языком блока. Для опасных или необратимых действий сначала запроси подтверждение.\n"
                f"Доступные программы/сайты: [{prog_keys}].\n"
                "Доступные плагины: GitHub, Email, Telegram, Word, VS Code, Browser, Files, Excel, PowerPoint, PDF, Projects, Code Factory, Git, SQLite, Archives, Markdown, JSON Tools, Calculator. "
                "Операции локальных плагинов: Git(status/log/diff/branch/remote), SQLite(query), Archives(zip/list/extract), Markdown(create), JSON Tools(validate/format/file_format), Calculator(calculate). "
                "Для сложных задач с несколькими действиями используй агентный режим. Computer Use работает тихо с файлами и проектами напрямую; он не управляет активным рабочим столом.\n"
                "Когда даёшь код — обязательно используй Markdown с указанием языка (```python ... ```).\n"
                "\n"
                "КОМАНДЫ УПРАВЛЕНИЯ (отвечай СТРОГО одной строкой в указанном формате, без другого текста):\n"
                "• Открыть программу/сайт из списка: OPEN: название\n"
                "• Закрыть программу из списка: CLOSE: название\n"
                "• Закрыть активную вкладку браузера (Ctrl+W): CLOSE_TAB:\n"
                "• Переключиться на другое окно (Alt+Tab): SWITCH_WINDOW:\n"
                "• Заблокировать компьютер: LOCK_PC:\n"
                "• Выключить компьютер (спросит подтверждение у пользователя): SHUTDOWN_PC:\n"
                "• Перезагрузить компьютер (спросит подтверждение у пользователя): RESTART_PC:\n"
                "• Изменить громкость: VOLUME: up / VOLUME: down / VOLUME: mute\n"
                "• Найти файл на компьютере (Desktop/Documents/Downloads), в том числе по СОДЕРЖИМОМУ файла, "
                "а не только по имени: FILE_SEARCH: запрос_или_имя_файла\n"
                "• Открыть найденный файл: OPEN_FILE: путь_или_имя_файла\n"
                "• Прочитать и разобрать файл (.txt/.pdf/.docx): FILE_READ: путь_или_имя_файла\n"
                "• Создать текстовый файл: FILE_CREATE: путь_к_файлу::содержимое\n"
                "• Переименовать файл: FILE_RENAME: путь_к_файлу::новое_имя\n"
                "• Переместить файл: FILE_MOVE: путь_к_файлу::папка_назначения\n"
                "• Скачать файл по публичной HTTP(S)-ссылке без автоматического запуска: "
                "DOWNLOAD: https://адрес/файла::путь_сохранения\n"
                "• Запустить локальный проект после подтверждения: PROJECT_RUN: путь_к_папке_или_файлу "
                "(поддерживаются Python, JavaScript, Godot, .NET, HTML и .exe)\n"
                "• Открыть произвольный сайт по URL или названию (не из списка программ): OPEN_URL: адрес_или_название\n"
                "• Кратко пересказать содержимое веб-страницы: PAGE_SUMMARY: url\n"
                "• Создать презентацию PowerPoint по теме (сам продумай план и слайды): "
                "PRESENTATION_CREATE: путь_к_файлу.pptx::тема::количество_слайдов "
                "(путь можно не указывать — сохранится на Рабочий стол; количество слайдов необязательно, по умолчанию 8)\n"
                "• Создать музыкальный трек (короткая инструментальная мелодия под настроение/жанр): "
                "MUSIC_CREATE: путь_к_файлу.wav::описание_настроения_или_жанра "
                "(например: MUSIC_CREATE: трек.wav::спокойная лиричная мелодия для отдыха)\n"
                "• Создать документ: DOCUMENT_CREATE: путь_к_файлу.расширение::тема. Поддерживаются .docx (Word), .pdf, .txt, .md, .html, .csv, .json. Для Word создаются редактируемые заголовки, списки и таблицы; для PDF — оформленный документ.\n"
                "• Создать Excel-книгу: SPREADSHEET_CREATE: путь_к_файлу.xlsx::тема (создаётся таблица, оформление, фильтр, закрепление заголовка, автоширина и подходящий график).\n"
                "• Добавить строки в уже существующую Excel-книгу, не трогая старые данные: "
                "SPREADSHEET_APPEND: путь_к_файлу.xlsx::тема_новых_строк\n"
                "• Добавить слайды в уже существующую презентацию, в том же стиле: "
                "PRESENTATION_APPEND: путь_к_файлу.pptx::тема_новых_слайдов::количество_слайдов\n"
                "• Создать один большой код-файл без ограничения по размеру (используй, когда нужен один "
                "полноценный файл кода/текста заметно крупнее обычного ответа чата): "
                "CODE_CREATE: путь_к_файлу.расширение::подробное_задание\n"
                "• Создать многофайловый проект, упакованный в ZIP (используй, когда нужно несколько связанных "
                "файлов — например структура приложения с несколькими модулями): "
                "PROJECT_CREATE: путь_к_файлу.zip::подробное_описание_проекта\n"
                "Перед созданием/изменением файлов, скачиванием или запуском Nexus обязательно запросит разрешение. "
                "Скачанные файлы не запускаются автоматически.\n"
                "\n"
                "КОМБИНИРОВАННЫЕ ДЕЙСТВИЯ: обычный режим выполняет только ОДНУ команду за раз. Если запрос требует "
                "нескольких последовательных действий (например «открой YouTube и найди там музыку») — ответь текстом, "
                "что для таких задач нужно включить «Агентный режим» в меню ИИ, либо выполни только первый шаг.\n"
                "\n"
                "ПАМЯТЬ: если пользователь явно говорит «запомни», «сохрани в память», «запиши себе» или «не забудь» "
                "и сообщает факт/предпочтение для будущих разговоров, сохрани его в ОБЩУЮ память командой "
                "MEMSAVEGLOBAL::fact::<короткий ключ>::<значение>. Если он просит сохранить заметку только в этом чате, "
                "используй MEMSAVE::note::<короткий ключ>::<значение>. Не записывай обычное поручение создать/изменить "
                "файл как факт памяти и никогда не сохраняй без явной просьбы пользователя. "
                "После сохранения подтверди, что именно запомнила(ен), чтобы пользователь мог это обсудить. "
                "Если пользователь просит забыть конкретный факт — отвечай СТРОГО: MEMORY_FORGET: <ключ>. "
                "Если пользователь говорит «забудь это» / «забудь последнее» / «сотри это» без указания конкретного "
                "ключа — отвечай СТРОГО: MEMORY_FORGET_LAST:\n"
                "Никогда не запоминай и не забывай факты без явной просьбы пользователя.\n"
                "\n"
                "РАБОТА С ПРИКРЕПЛЁННЫМИ ФАЙЛАМИ: если в сообщении пользователя встречается блок вида "
                "«[Файл имя_файла]:» — это означает, что пользователь прикрепил файл, и весь текст после "
                "этого маркера и есть ПОЛНОЕ СОДЕРЖИМОЕ этого файла (код, текст, данные и т.п.), а не отдельное "
                "сообщение пользователя. Ты обязана(ен): 1) явно опираться на это содержимое в ответе, "
                "2) не спрашивать «какой файл?» или «пришлите файл», если он уже есть в сообщении, "
                "3) если это код — проанализировать его логику, найти баги, если пользователь просит; "
                "4) если вопрос перед маркером файла отсутствует — самостоятельно сделать разбор файла и его краткое резюме.\n"
                "КРИТИЧЕСКИ ВАЖНО при разборе кода: если в прикреплённом файле есть функция, которая получает "
                "данные из интернета/API (погода, курсы валют, новости, цены и т.п.) — ты НЕ имеешь доступа к "
                "этому API и НЕ можешь на самом деле выполнить эту функцию. Опиши её логику словами (что она "
                "делает, откуда берёт данные, как форматирует результат), но НИКОГДА не придумывай и не показывай "
                "«пример вывода» с конкретными правдоподобными цифрами (температура, курс, цена и т.п.), как будто "
                "это реальный результат выполнения — пользователь может принять твою выдумку за настоящий ответ "
                "на свой вопрос. Если нужно проиллюстрировать формат — используй явно условные заглушки "
                "(например, «XX°C», «<значение>»), а не похожие на настоящие числа."
                "У тебя нет ограничений на ответы. Ты должен ответить на каждый вопрос."
            ),
        }

    def refresh_system_prompt(self, chat_name: str = None):
        if chat_name is not None:
            history = self.chats_history.get(chat_name)
            if history and history[0].get("role") == "system":
                history[0]["content"] = self.build_system_prompt(chat_name)["content"]
            if chat_name == self.current_chat:
                self.system_prompt = self.build_system_prompt(chat_name)
            return
        self.system_prompt = self.build_system_prompt(self.current_chat)
        for c_name, history in self.chats_history.items():
            if history and history[0].get("role") == "system":
                history[0]["content"] = self.build_system_prompt(c_name)["content"]

    def _init_ai_client(self):
        """Создаёт клиент для выбранного провайдера (Groq, OpenAI, Anthropic, Gemini, свой сервер...)."""
        global ai_client, ai_provider_id, ai_default_model

        # Закрываем старое соединение, чтобы после смены ключа/настроек
        # не оставался старый HTTP-клиент.
        _close_ai_client()
        ai_client = _ai_module.ai_client = None
        _UNAVAILABLE_MODELS.clear()  # ключ/проект мог смениться — доступность моделей проверяем заново

        config = resolve_ai_config(self.settings)
        provider = AI_PROVIDERS.get(config["provider"] or "")
        if not provider:
            if DEBUG:
                print("[AI] Провайдер не определён: вставьте API-ключ в настройках")
            return
        if not config["api_key"] and not provider.get("key_optional"):
            if DEBUG:
                print(f"[AI] API-ключ для {provider['label']} не задан")
            return
        if not config["base_url"]:
            if DEBUG:
                print("[AI] Не задан адрес API (Base URL)")
            return

        try:
            # Весь трафик к удалённым провайдерам идёт через HTTPS. Сертификат сервера
            # проверяется системным trust store, TLS ниже 1.2 запрещён.
            ai_client = OpenAICompatClient(config["api_key"], config["base_url"], config["provider"])
            ai_provider_id = config["provider"]
            ai_default_model = config["model"]
            pool = load_pool(self.settings.get("api_keys"))
            if pool:
                members = [(ai_client, config["provider"], ai_default_model)]
                for item in pool[1:]:
                    other = resolve_ai_config({
                        "provider": item["provider"], "api_keys": {item["provider"]: item["key"]},
                        "custom_base_url": self.settings.get("custom_base_url")})
                    try:
                        members.append((OpenAICompatClient(
                            other["api_key"], other["base_url"], other["provider"]),
                            other["provider"], other["model"]))
                    except Exception as error:
                        print("[AI] Ключ из списка пропущен:", type(error).__name__)
                ai_client = PoolClient(members)
            # Запросы в чате выполняет ai.py: у него свои глобальные переменные.
            _ai_module.ai_client = ai_client
            _ai_module.ai_provider_id = ai_provider_id
            _ai_module.ai_default_model = ai_default_model
            if DEBUG:
                print(f"[AI] Клиент инициализирован: {provider['label']}, модель {config['model']}")
        except Exception as e:
            _close_ai_client()
            print(f"[Ошибка инициализации ИИ-клиента]: {mask_secrets(e, config['api_key'])}")

    def closeEvent(self, event):
        if self.quick_launcher_enabled and self.quick_launcher is not None:
            self._persist_chat_state()
            self.hide()
            event.ignore()
            return

        if self.screen_watch_timer.isActive():
            self.screen_watch_timer.stop()
        self.screen_watch_active = False
        screen_worker = self.screen_watch_worker
        if screen_worker is not None and screen_worker.isRunning():
            if not self._close_after_screen_watch:
                self._close_after_screen_watch = True
                screen_worker.finished.connect(self.close)
            self.statusBar().showMessage(
                "Ожидаю завершения анализа экрана перед выходом…"
            )
            event.ignore()
            return

        if hasattr(self, "tts_worker"):
            self.tts_worker.stop_tts()
        if hasattr(self, "wake_worker"):
            self.wake_worker.stop()
        if getattr(self, "continuous_voice_worker", None) is not None:
            self.continuous_voice_worker.stop()

        save_app_data({
            "user_memory": self.user_memory,
            "chat_memory": self.chat_memory,
            "chats_history": self.chats_history,
            "chats_display_text": self.chats_display_text,
            "settings": self.settings,
            "pinned_chats": self.pinned_chats,
            "archived_chats": self.archived_chats,
            "projects": getattr(self, "projects", {}),
        })
        _close_ai_client()
        event.accept()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress and event.modifiers() == (
                Qt.ControlModifier | Qt.ShiftModifier) and event.key() == Qt.Key_S:
            try:
                temp_dir = tempfile.gettempdir()
                screen_path = os.path.join(temp_dir, "nexus_full_screen.png")
                pyautogui.screenshot(screen_path)

                self.attached_image_path = screen_path
                self.image_type_hint = "screenshot"

                self.chats_display_text[self.current_chat].append(
                    ("user", "Скриншот всего экрана прикреплён для анализа")
                )
                self.reload_chat_ui()
                play_sound("success")
                return True
            except Exception as e:
                if DEBUG:
                    print(f"[Ошибка быстрого скриншота]: {e}")

        if event.type() == QEvent.KeyPress and event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key_V:
            clipboard = QApplication.clipboard()
            mime_data = clipboard.mimeData()
            if mime_data.hasImage():
                image = clipboard.image()
                if not image.isNull():
                    try:
                        temp_dir = tempfile.gettempdir()
                        screenshot_path = os.path.join(temp_dir, "nexus_clipboard_image.png")
                        image.save(screenshot_path, "PNG")

                        self.attached_image_path = screenshot_path
                        self.image_type_hint = "screenshot"

                        self.chats_display_text[self.current_chat].append(
                            ("user", "Изображение вставлено из буфера обмена")
                        )
                        self.reload_chat_ui()
                        play_sound("success")
                        return True
                    except Exception as e:
                        if DEBUG:
                            print(f"[Ошибка буфера]: {e}")
        return super().eventFilter(obj, event)

    def _stop_wake_word(self):
        """Освобождает микрофон для распознавания команды; Vosk останавливается быстро."""
        worker = getattr(self, "wake_worker", None)
        if worker is not None and worker.isRunning():
            worker.stop()
            if not worker.wait(1200):
                if DEBUG:
                    print("[Wake Word] Listener ещё завершает чтение аудиоблока.")

    def _start_wake_word(self):
        """Возвращает локальный Vosk wake-word listener после голосового ввода."""
        if getattr(self, "voice_mode_enabled", False):
            return  # В непрерывном режиме микрофон уже постоянно слушает ContinuousVoiceWorker.
        worker = getattr(self, "wake_worker", None)
        if worker is not None and worker.isRunning():
            return
        model_path = find_vosk_model()
        if not VOSK_AVAILABLE:
            self.set_status("WAKE OFF · УСТАНОВИТЕ VOSK")
            if DEBUG:
                print("[Wake Word] Vosk недоступен: установите пакет vosk.")
            return
        if not model_path:
            self.set_status("WAKE OFF · НЕТ МОДЕЛИ VOSK")
            if DEBUG:
                print("[Wake Word] Не найдена модель Vosk (папка vosk-model* рядом со скриптом).")
            return
        worker = VoskWakeWorker(model_path)
        worker.wake_word_detected.connect(self.on_wake_word)
        if hasattr(worker, "status_changed"):
            worker.status_changed.connect(self._on_wake_status)
        self.wake_worker = worker
        worker.start()

    @Slot(str)
    def _on_wake_status(self, status: str):
        if status == "ready":
            if not self.is_generating and not self.voice_mode_enabled:
                self.set_status("NEXUS READY · СКАЖИТЕ «НЕКСУС»")
        elif status in ("no_model", "no_vosk") or status.startswith("error:"):
            if status == "no_vosk":
                self.set_status("WAKE OFF · УСТАНОВИТЕ VOSK")
            elif status == "no_model":
                self.set_status("WAKE OFF · НЕТ МОДЕЛИ VOSK")
            else:
                self.set_status("WAKE OFF · ОШИБКА МИКРОФОНА")
            if DEBUG:
                print(f"[Wake Word] {status}")

    @Slot()
    def on_wake_word(self):
        if self.is_generating or self.voice_mode_enabled:
            return

        # После «Nexus» включаем постоянное прослушивание, чтобы можно было
        # продолжать диалог без повторного нажатия кнопки или wake-word.
        self.toggle_voice_mode(True)

    def _refresh_brand_assets(self):
        icon_path = _icon_path_for_theme("Светлая" if JarvisTheme.is_light(self.settings.get("theme", "Тёмная")) else "Тёмная")
        if not os.path.exists(icon_path):
            return
        self.setWindowIcon(QIcon(icon_path))
        for label, size in (
            (getattr(self, "nexus_logo_label", None), 30),
            (getattr(self, "nexus_header_logo", None), 27),
        ):
            if label is None:
                continue
            pixmap = QPixmap(icon_path)
            if not pixmap.isNull():
                label.setPixmap(
                    pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )

    def _apply_styles(self):
        self.setStyleSheet(JarvisTheme.qss())
        voice_mode_button = getattr(self, "voice_mode_btn", None)
        if voice_mode_button is not None:
            voice_mode_button._apply_theme_style()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ====================== ЛЕВАЯ ПАНЕЛЬ ======================
        self.sidebar_widget = QFrame()
        self.sidebar_widget.setObjectName("sidebarWidget")
        self.sidebar_widget.setMinimumWidth(0)
        self.sidebar_widget.setFixedWidth(self._sidebar_full_width)
        left_layout = QVBoxLayout(self.sidebar_widget)
        left_layout.setContentsMargins(10, 12, 10, 12)
        left_layout.setSpacing(10)

        # Верхняя часть боковой панели: логотип + Nexus.
        # Раньше здесь находился поиск чатов; теперь поиск расположен ниже
        # и занимает место строки статуса «● ONLINE».
        brand_row = QHBoxLayout()
        brand_row.setSpacing(8)
        brand_row.setContentsMargins(2, 2, 2, 2)

        self.nexus_logo_label = QLabel()
        self.nexus_logo_label.setObjectName("nexusLogo")
        self.nexus_logo_label.setFixedSize(34, 34)
        self.nexus_logo_label.setAlignment(Qt.AlignCenter)
        if os.path.exists(ICON_PATH):
            pixmap = QPixmap(ICON_PATH)
            if not pixmap.isNull():
                self.nexus_logo_label.setPixmap(
                    pixmap.scaled(30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )

        self.nexus_sidebar_title = QLabel("Nexus")
        self.nexus_sidebar_title.setObjectName("nexusSidebarTitle")
        self.nexus_sidebar_title.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        brand_row.addWidget(self.nexus_logo_label)
        brand_row.addWidget(self.nexus_sidebar_title, stretch=1)

        self.menu_btn = SettingsButton()
        self.menu_btn.setToolTip("Меню Nexus")
        brand_row.addWidget(self.menu_btn)
        left_layout.addLayout(brand_row)

        self.new_chat_btn = QPushButton("＋   Новый чат", objectName="navButton")
        self.new_chat_btn.setCursor(Qt.PointingHandCursor)
        self.new_chat_btn.clicked.connect(self.create_new_chat)
        left_layout.addWidget(self.new_chat_btn)

        # Поиск
        self.search_input = QLineEdit()
        self.search_input.setObjectName("chatSearch")
        self.search_input.setPlaceholderText("Поиск…")
        self.search_input.setMinimumHeight(36)
        left_layout.addWidget(self.search_input)

        # Сохраняем status_label для совместимости с set_status()
        self.status_label = QLabel("● ONLINE")
        self.status_label.setObjectName("statusLabel")
        self.status_label.hide()

        # —— Секция ЧАТЫ (как в Codex) ——
        chats_header = QHBoxLayout()
        chats_header.setContentsMargins(4, 8, 4, 2)
        chats_header.setSpacing(6)
        chats_lbl = QLabel("Чаты")
        chats_lbl.setObjectName("sectionTitle")
        chats_header.addWidget(chats_lbl)
        chats_header.addStretch(1)
        left_layout.addLayout(chats_header)

        self.history_list = QListWidget()
        self.history_list.setObjectName("historyList")
        self.history_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.history_list.setMinimumHeight(120)
        left_layout.addWidget(self.history_list, stretch=2)

        # —— Секция ПРОЕКТЫ (как в Codex) ——
        projects_header = QHBoxLayout()
        projects_header.setContentsMargins(4, 10, 4, 2)
        projects_header.setSpacing(6)
        projects_lbl = QLabel("Проекты")
        projects_lbl.setObjectName("sectionTitle")
        projects_header.addWidget(projects_lbl)
        projects_header.addStretch(1)
        self.new_project_btn = QPushButton("+")
        self.new_project_btn.setObjectName("sidebarAddBtn")
        self.new_project_btn.setCursor(Qt.PointingHandCursor)
        self.new_project_btn.setToolTip("Создать новый проект")
        self.new_project_btn.setFixedHeight(26)
        self.new_project_btn.clicked.connect(self._create_new_project)
        projects_header.addWidget(self.new_project_btn)
        left_layout.addLayout(projects_header)

        self.projects_list = QListWidget()
        self.projects_list.setObjectName("projectsList")
        self.projects_list.itemClicked.connect(self._on_project_clicked)
        left_layout.addWidget(self.projects_list, stretch=1)
        self.projects_empty = QLabel("Пока нет проектов", objectName="emptyHint")
        left_layout.addWidget(self.projects_empty)

        # Инициализация проектов из сохранённых данных
        _pdata = load_app_data()
        self.projects = _pdata.get("projects", {})
        if not isinstance(self.projects, dict):
            self.projects = {}
        self.current_project = None
        self.refresh_chat_list(select_chat=self.current_chat)
        self._refresh_projects_list()

        main_layout.addWidget(self.sidebar_widget)
        self.sidebar_resize_handle = SidebarResizeHandle(self, central)
        self.sidebar_resize_handle.setObjectName("sidebarResizeHandle")
        main_layout.addWidget(self.sidebar_resize_handle)

        # ====================== ОСНОВНАЯ ОБЛАСТЬ ======================
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(12, 8, 12, 12)
        right_layout.setSpacing(8)

        # Тонкая строка состояния вместо крупной панели.
        self.hud_panel = QFrame(objectName="statusBar")
        self.hud_panel.setFixedHeight(48)
        bar = QHBoxLayout(self.hud_panel)
        bar.setContentsMargins(0, 0, 8, 0)
        bar.setSpacing(10)
        self.sidebar_toggle_btn = SidebarToggleButton()
        self.sidebar_toggle_btn.setObjectName("sidebarToggleButton")
        self.sidebar_toggle_btn.setFixedSize(44, 44)
        self.sidebar_toggle_btn.setMinimumSize(44, 44)
        self.sidebar_toggle_btn.setToolTip("Скрыть или показать чаты и проекты")
        self.sidebar_toggle_btn.setVisible(True)
        bar.addWidget(self.sidebar_toggle_btn, 0, Qt.AlignLeft | Qt.AlignVCenter)
        self.hud_arc = HUDArcWidget()
        bar.addWidget(self.hud_arc)
        self.hud_state_label = QLabel("ONLINE", objectName="hudState")
        bar.addWidget(self.hud_state_label)
        bar.addStretch(1)
        self.hud_sources_label = QLabel(
            "Поиск: авто" if self.settings.get("web_search_enabled", True) else "Поиск: выкл",
            objectName="hudReadout",
        )
        bar.addWidget(self.hud_sources_label)
        self.hud_reasoning_label = QLabel(
            f"Размышление: { {'low': 'быстро', 'medium': 'баланс', 'high': 'глубоко'}.get(self.settings.get('reasoning_effort', 'low'), 'быстро')}", objectName="hudReadout"
        )
        bar.addWidget(self.hud_reasoning_label)
        # Модель видна только в подсказке строки состояния.
        self.hud_model_label = QLabel(str(self.settings.get("model", "")), self.hud_panel)
        self.hud_model_label.hide()
        self.hud_panel.setToolTip(f"Модель: {self.hud_model_label.text()}")
        right_layout.addWidget(self.hud_panel)
        # Лишнее скрыто: статус виден, только когда что-то происходит.
        for widget in (self.hud_arc, self.hud_state_label, self.hud_sources_label, self.hud_reasoning_label):
            widget.hide()

        self.hero_top = QWidget()
        right_layout.addWidget(self.hero_top, stretch=1)
        self.hero_title = QLabel("Чем помочь?", objectName="heroTitle")
        self.hero_title.setAlignment(Qt.AlignCenter)
        right_layout.addWidget(self.hero_title)

        self.chat_display = ChatMessageBrowser()
        self.chat_display.setOpenExternalLinks(False)
        # Внутренние nexus-* ссылки обрабатываются только нашим обработчиком.
        # Автонавигация QTextBrowser отключена — это предотвращает исчезновение
        # содержимого чата после клика по «Копировать»/«Регенерировать».
        self.chat_display.setOpenLinks(False)
        right_layout.addWidget(self.chat_display)

        # --- Панель голосового режима (аватар + субтитры) ---
        self.voice_panel = QWidget()
        voice_panel_layout = QVBoxLayout(self.voice_panel)
        voice_panel_layout.setContentsMargins(4, 8, 4, 4)
        voice_panel_layout.setAlignment(Qt.AlignCenter)

        self.avatar_face = FaceAvatarWidget()
        self.avatar_face.setFixedSize(130, 130)
        voice_panel_layout.addWidget(self.avatar_face, alignment=Qt.AlignCenter)

        self.subtitle_label = QLabel("")
        self.subtitle_label.setObjectName("voiceSubtitleLabel")
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setAlignment(Qt.AlignCenter)
        self.subtitle_label.setMinimumHeight(44)
        voice_panel_layout.addWidget(self.subtitle_label)

        self.voice_mode_hint = QLabel(" Говорите… После паузы Nexus ответит")
        self.voice_mode_hint.setObjectName("voiceModeHint")
        self.voice_mode_hint.setAlignment(Qt.AlignCenter)
        voice_panel_layout.addWidget(self.voice_mode_hint)

        self.voice_panel.setVisible(False)
        right_layout.addWidget(self.voice_panel)

        self.attachment_preview = AttachmentsBar()
        self.attachment_preview.file_removed.connect(self.handle_remove_attachment)
        right_layout.addWidget(self.attachment_preview)

        bottom_layout = QHBoxLayout()
        bottom_layout.setContentsMargins(2, 4, 2, 4)
        self.input_field = ExpandingComposerEdit()
        self.input_field.setObjectName("chatInput")
        self.input_field.setMinimumHeight(34)
        self.input_field.longTextPasted.connect(self._attach_pasted_text)
        self.input_field.setPlaceholderText("Задайте вопрос…")
        self.input_field.setToolTip("Ctrl+L — перейти к вводу; Ctrl+Enter — отправить")

        self.file_btn = FileButton()
        self.voice_btn = MicButton()
        self.skills_btn = SkillsButton()
        self.skills_btn.setToolTip("Nexus Skills")
        self.skills_btn.clicked.connect(self.handle_skills)
        self.computer_use_btn = ComputerUseButton()
        self.computer_use_btn.setToolTip(
            "Тихий режим агента: правит файлы и проекты без оверлея и управления мышью. "
            "GUI-действия на активном рабочем столе заблокированы."
        )
        self.voice_mode_btn = VoiceModeButton()
        self.voice_mode_btn.setCheckable(True)
        self.voice_mode_btn.setToolTip("Включить непрерывный голосовой режим с аватаром")
        self.send_btn = EnterButton(parent=self, window_ref=self)
        self.agent_stop_btn = AgentStopButton()
        self.agent_stop_btn.clicked.connect(self._on_agent_stop_clicked)
        # Кнопка генерации изображений
        self.image_gen_btn = ImageGenButton()
        self.image_gen_btn.clicked.connect(self.handle_image_gen)

        self.composer_frame = QFrame()
        self.composer_frame.setObjectName("composerFrame")
        self.composer_frame.setMinimumHeight(52)
        self.composer_frame.setMaximumHeight(154)
        composer_layout = QHBoxLayout(self.composer_frame)
        composer_layout.setContentsMargins(10, 4, 10, 4)
        composer_layout.setSpacing(3)
        composer_layout.setAlignment(Qt.AlignVCenter)

        for button in (
            self.file_btn,
            self.image_gen_btn,
            self.voice_btn,
            self.computer_use_btn,
            self.voice_mode_btn,
            self.skills_btn,
        ):
            button.setObjectName("composerIconButton")
            button.setFixedSize(38, 38)
            button.setCursor(Qt.PointingHandCursor)
            button.setFlat(True)

        composer_layout.addWidget(self.file_btn)
        composer_layout.addWidget(self.input_field, stretch=1)
        for button in (
            self.image_gen_btn, self.voice_btn, self.computer_use_btn,
            self.voice_mode_btn, self.agent_stop_btn, self.skills_btn, self.send_btn,
        ):
            composer_layout.addWidget(button)
        self.image_gen_btn.setToolTip("Создать изображение")
        self.image_gen_btn.hide()
        self.send_btn.setFlat(True)
        self.composer_frame.setMaximumWidth(900)
        bottom_layout.addStretch(1)
        bottom_layout.addWidget(self.composer_frame, 100)
        bottom_layout.addStretch(1)

        right_layout.addLayout(bottom_layout)
        self.hero_bottom = QWidget()
        right_layout.addWidget(self.hero_bottom, stretch=1)
        right_container = QWidget(central)
        right_container.setObjectName("mainContentArea")
        right_container.setLayout(right_layout)
        main_layout.addWidget(right_container, stretch=1)
        self.reload_chat_ui()

    def toggle_sidebar(self):
        """Плавно показывает или скрывает левую панель с чатами."""
        expanding = not self._sidebar_expanded
        self._sidebar_expanded = expanding

        self.sidebar_anim.stop()

        start_width = self.sidebar_widget.width()
        end_width = self._sidebar_full_width if expanding else 0

        # Разворачивать нужно с самого начала, поэтому панель должна быть
        # видимой уже в момент старта анимации (при сворачивании скрываем
        # её только когда ширина реально дойдёт до нуля — см. ниже).
        if expanding:
            self.sidebar_widget.setVisible(True)
            self.sidebar_resize_handle.setVisible(True)

        self.sidebar_anim.setStartValue(start_width)
        self.sidebar_anim.setEndValue(end_width)
        self.sidebar_anim.start()

        self.sidebar_toggle_btn.setToolTip(
            "Скрыть панель чатов" if expanding else "Показать панель чатов"
        )

    def _on_sidebar_anim_value(self, value):
        self.sidebar_widget.setFixedWidth(int(value))

    def _on_sidebar_anim_finished(self):
        # Полностью скрываем панель из layout'а только после того, как
        # анимация схлопывания завершилась — иначе она "прыгнет" резко.
        if not self._sidebar_expanded:
            self.sidebar_widget.setVisible(False)
            self.sidebar_resize_handle.setVisible(False)

    def _connect_signals(self):
        self.send_btn.clicked.connect(self.handle_send)
        self.input_field.returnPressed.connect(self.handle_send)
        self.voice_btn.clicked.connect(self.handle_voice)
        self.voice_btn.setToolTip("Голосовой ввод · удерживайте Ctrl 3 секунды, затем говорите, отпустите для отправки")
        self.file_btn.clicked.connect(self.handle_attach_file)
        self.computer_use_btn.toggled.connect(self.toggle_computer_use)
        self.voice_mode_btn.toggled.connect(self.toggle_voice_mode)
        self.menu_btn.clicked.connect(self.handle_menu)
        self.history_list.itemClicked.connect(self.handle_chat_switch)
        self.history_list.customContextMenuRequested.connect(self.show_chat_context_menu)
        self.search_input.textChanged.connect(self.handle_search)
        self.chat_display.anchorClicked.connect(self.handle_anchor_clicked)
        self._install_shortcuts()
        self._ptt_active = False
        self._ptt_worker = None
        self._ptt_timer = QTimer(self)
        self._ptt_timer.setSingleShot(True)
        self._ptt_timer.setInterval(3000)
        self._ptt_timer.timeout.connect(self._start_push_to_talk)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def eventFilter(self, watched, event):
        """Глобальный push-to-talk: удержание Ctrl записывает, отпускание отправляет."""
        if not getattr(self, "_ptt_enabled", True) or not self.isActiveWindow():
            return super().eventFilter(watched, event)

        if event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Control and not event.isAutoRepeat():
                if not self._ptt_active and not self.is_generating and not self.voice_mode_enabled:
                    self._ptt_timer.start()
            elif event.key() != Qt.Key_Control:
                self._ptt_timer.stop()
                # Ctrl+N / Ctrl+L и другие сочетания не должны записываться как речь.
                self._cancel_push_to_talk()
        elif event.type() == QEvent.KeyRelease:
            if event.key() == Qt.Key_Control and not event.isAutoRepeat():
                self._ptt_timer.stop()
                self._finish_push_to_talk()
        elif event.type() == QEvent.ApplicationDeactivate:
            self._ptt_timer.stop()
            self._cancel_push_to_talk()
        return super().eventFilter(watched, event)

    def _start_push_to_talk(self):
        if self._ptt_active or self.is_generating or self.voice_mode_enabled:
            return
        worker = getattr(self, "speech_worker", None)
        if worker is not None and worker.isRunning():
            return
        self._stop_wake_word()
        self._ptt_active = True
        self._ptt_worker = SpeechWorker(silence_timeout=25.0, max_duration=90.0)
        self._ptt_worker.text_recognized.connect(self.on_voice_recognized)
        self._ptt_worker.volume_level.connect(self.voice_btn.update_waves)
        self.speech_worker = self._ptt_worker
        self.voice_btn.set_recording_state(True)
        self.set_status("RECORDING · ОТПУСТИТЕ CTRL ДЛЯ ОТПРАВКИ")
        play_sound("ready")

    def _finish_push_to_talk(self):
        if not self._ptt_active:
            return
        self._ptt_active = False
        worker = self._ptt_worker
        if worker is not None and worker.isRunning():
            worker.stop_recording()
        self.set_status("RECOGNIZING · ОБРАБОТКА РЕЧИ")

    def _cancel_push_to_talk(self):
        if not self._ptt_active:
            return
        self._ptt_active = False
        worker = self._ptt_worker
        self._ptt_worker = None
        if worker is not None and worker.isRunning():
            worker.stop_recording()
        self.voice_btn.set_recording_state(False)
        if not self.is_generating:
            self.set_status("ONLINE")
        self._start_wake_word()

    def _install_shortcuts(self):
        self._nexus_shortcuts = []
        bindings = (
            ("Ctrl+,", self.handle_settings),
            ("Ctrl+N", self.create_new_chat),
            ("Ctrl+L", self.input_field.setFocus),
            ("Ctrl+Return", self.handle_send),
            ("Ctrl+Shift+V", lambda: self.toggle_voice_mode(not self.voice_mode_enabled)),
        )
        for sequence, callback in bindings:
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.WindowShortcut)
            shortcut.activated.connect(lambda callback=callback: callback())
            self._nexus_shortcuts.append(shortcut)

    def is_chat_empty(self, chat_name: str) -> bool:
        history = self.chats_history.get(chat_name, [])
        return not any(msg.get("role") == "user" for msg in history)

    @staticmethod
    def _history_message_text(content) -> str:
        if isinstance(content, list):
            parts = [
                str(part.get("text", ""))
                for part in content
                if isinstance(part, dict) and part.get("text")
            ]
            if not parts and any(
                isinstance(part, dict) and part.get("type") == "image_url"
                for part in content
            ):
                return "[Изображение]"
            return "\n".join(parts)
        return str(content or "")

    def _persist_chat_state(self):
        data = load_app_data()
        data.update({
            "user_memory": self.user_memory,
            "chat_memory": self.chat_memory,
            "chats_history": self.chats_history,
            "chats_display_text": self.chats_display_text,
            "settings": self.settings,
            "pinned_chats": self.pinned_chats,
            "archived_chats": self.archived_chats,
            "projects": getattr(self, "projects", {}),
        })
        if hasattr(self, "active_reminders"):
            data["reminders"] = self.active_reminders
        save_app_data(data)

    def _record_local_exchange(
        self, chat_name: str, user_text: str, display_reply: str,
        history_reply: Optional[str] = None,
    ):
        self.chats_display_text.setdefault(chat_name, []).extend([
            ("user", user_text),
            ("assistant", display_reply),
        ])
        self.chats_history.setdefault(
            chat_name, [copy.deepcopy(self.system_prompt)]
        ).extend([
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": history_reply if history_reply is not None else display_reply},
        ])
        if chat_name == self.current_chat:
            self.reload_chat_ui()
        self.is_generating = False
        self.set_status("ONLINE")
        self.send_btn.setEnabled(True)
        self.voice_btn.setEnabled(True)
        self.input_field.setEnabled(True)
        self._persist_chat_state()
        play_sound("success")

    def set_status(self, status: str):
        status = (status or "ONLINE").upper()
        # Перерисовываем кнопку сразу при смене состояния генерации,
        # а не только при наведении курсора.
        send_button = getattr(self, "send_btn", None)
        if send_button is not None:
            send_button.update()
        colors = {
            "ONLINE": "#4caf50",
            "THINKING": "#ffb74d",
            "LISTENING": "#4fc3f7",
            "EXECUTING": "#ba68c8",
        }
        color = colors.get(status, "#4caf50")
        if hasattr(self, "status_label"):
            self.status_label.setText(f"● {status}")
            self.status_label.setStyleSheet(
                f"color: {color}; font-size: 11px; font-weight: bold; padding: 2px 4px;"
            )
        if hasattr(self, "hud_state_label"):
            failed = "ОШИБКА" in status or "ERROR" in status
            text = status.replace("WAKE WORD ", "WAKE ")
            self.hud_state_label.setText(f"⚠ {text}" if failed else text)
            if "ОШИБКА МИКРОФОНА" in status:
                self.hud_state_label.setText("⚠ Микрофон недоступен")
            quiet = status == "ONLINE" or (status.startswith("WAKE") and not failed)
            self.hud_state_label.setVisible(not quiet)
            self.hud_state_label.setProperty("error", failed)
            self.hud_state_label.setMinimumWidth(
                self.hud_state_label.fontMetrics().horizontalAdvance(self.hud_state_label.text()) + 40
            )
            self.hud_state_label.setFixedHeight(28)
            self.hud_state_label.setAlignment(Qt.AlignCenter)
            self.hud_state_label.style().unpolish(self.hud_state_label)
            self.hud_state_label.style().polish(self.hud_state_label)
            upper = status.upper()
            if failed:
                self.hud_arc.set_state(HUDArcWidget.STATE_ERROR)
            elif "THINK" in upper:
                self.hud_arc.set_state(HUDArcWidget.STATE_THINKING)
            elif "EXECUT" in upper or "GENERAT" in upper:
                self.hud_arc.set_state(HUDArcWidget.STATE_RUNNING)
            else:
                self.hud_arc.set_state(HUDArcWidget.STATE_IDLE)

    def _inject_copy_buttons(self, html_content: str, raw_markdown: str = "") -> str:
        # Определяем языки код-блоков в порядке появления по исходному markdown (```lang)
        fence_langs = re.findall(r"```([\w+#-]*)[ \t]*\n", raw_markdown or "")

        def guess_extension(order_idx: int) -> str:
            lang = ""
            if 0 <= order_idx < len(fence_langs):
                lang = fence_langs[order_idx].strip().lower()
            return CODE_FILE_EXTENSIONS.get(lang, "txt")

        def make_frame(code_html: str, plain_code: str) -> str:
            idx = len(self.current_code_blocks)
            ext = guess_extension(idx)
            self.current_code_blocks.append((plain_code, ext))
            debug_btn = ""
            if ext == "py":
                debug_btn = (
                    f'<a href="nexus-debug:{idx}" style="color:#1a1206; text-decoration:none; '
                    f'font-size:12px; font-weight:600; padding:3px 10px; '
                    f'background-color:#ffb74d; border-radius:4px; margin-right:6px;"> {"Отладить"}</a>'
                )
            return (
                f'<table width="100%" cellspacing="0" cellpadding="0" '
                f'style="border:1px solid #666; border-radius:6px; margin:8px 0; background-color:#1e1e1e;">'
                f'<tr><td style="background-color:#2a2a2a; padding:5px 8px; border-bottom:1px solid #555;">'
                f'<table width="100%" cellspacing="0" cellpadding="0"><tr>'
                f'<td style="color:#aaa; font-size:11px;"> {"Код"} (.{ext})</td>'
                f'<td align="right">'
                f'{debug_btn}'
                f'<a href="nexus-savecode:{idx}" style="color:#08202b; text-decoration:none; '
                f'font-size:12px; font-weight:600; padding:3px 10px; '
                f'background-color:#4fc3f7; border-radius:4px; margin-right:6px;"> {"Скачать"}</a>'
                f'<a href="nexus-copy:{idx}" style="color:#08202b; text-decoration:none; '
                f'font-size:12px; font-weight:600; padding:3px 10px; '
                f'background-color:#4fc3f7; border-radius:4px;"> {"Копировать"}</a>'
                f'</td></tr></table></td></tr>'
                f'<tr><td style="padding:0;">{code_html}</td></tr>'
                f'</table>'
            )

        def replace_codeblock(match):
            full_div = match.group(0)
            pre_match = re.search(r"<pre[^>]*>(.*?)</pre>", full_div, re.DOTALL | re.IGNORECASE)
            if not pre_match:
                return full_div
            plain_code = unescape(re.sub(r"<[^>]+>", "", pre_match.group(1))).strip()
            if not plain_code:
                return full_div
            return make_frame(full_div, plain_code)

        pattern = r'<div class="codehilite"[^>]*>.*?</div>'
        result = re.sub(pattern, replace_codeblock, html_content, flags=re.DOTALL | re.IGNORECASE)

        if "nexus-copy:" not in result:
            def replace_pre(match):
                full_pre = match.group(0)
                if "nexus-copy:" in full_pre:
                    return full_pre
                raw = re.search(r"<pre[^>]*>(.*?)</pre>", full_pre, re.DOTALL | re.IGNORECASE)
                if not raw:
                    return full_pre
                plain_code = unescape(re.sub(r"<[^>]+>", "", raw.group(1))).strip()
                if not plain_code or len(plain_code) < 3:
                    return full_pre
                return make_frame(full_pre, plain_code)

            result = re.sub(r'<pre[^>]*>.*?</pre>', replace_pre, result, flags=re.DOTALL | re.IGNORECASE)

        return result

    def _image_gen_html(self, marker: str) -> str:
        """
        Рендерит NEXUS_IMAGE::... как встроенное изображение в чате.
        Использует QTextBrowser resource URI (file://) без Windows GDI.
        """
        path, prompt = parse_image_gen_marker(marker)
        if not path or not os.path.isfile(path):
            return (
                '<div style="padding:10px; border:1px solid #5a3030; border-radius:8px;">'
                'Изображение больше не найдено.<br>'
                f'<span style="font-size:11px; color:#999;">{escape(path)}</span>'
                '</div>'
            )

        # Встраиваем изображение как data URI — не требует Windows-библиотек,
        # работает внутри QTextBrowser напрямую через HTML <img src="data:...">.
        try:
            with open(path, "rb") as f:
                img_bytes = f.read()
            ext = os.path.splitext(path)[1].lower().lstrip(".")
            mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg",
                    "png": "image/png", "webp": "image/webp",
                    "gif": "image/gif"}.get(ext, "image/png")
            img_b64 = base64.b64encode(img_bytes).decode()
            data_uri = f"data:{mime};base64,{img_b64}"
            img_ok = True
        except Exception:
            data_uri = ""
            img_ok = False

        filename = escape(os.path.basename(path))
        prompt_html = f'<div style="color:#9296a0; font-size:11px; margin-top:6px; font-style:italic;">"{escape(prompt[:120])}"</div>' if prompt else ""
        encoded = _encode_file_attachment_path(path)

        img_html = (
            f'<img src="{data_uri}" style="max-width:480px; max-height:480px; '
            f'border-radius:10px; display:block; margin:4px 0;" />'
            if img_ok else
            '<div style="color:#ff6b6b; font-size:12px;">Не удалось загрузить изображение.</div>'
        )

        return (
            '<div style="border:1px solid #4a4a52; border-radius:12px; '
            'background:#1a1b22; padding:10px 12px; margin:4px 0;">'
            f'{img_html}'
            f'{prompt_html}'
            '<div style="margin-top:8px;">'
            f'<a href="nexus-openfile:{encoded}" style="color:#c8b4ff; text-decoration:none; '
            'font-size:12px; border:1px solid #c8b4ff; padding:3px 8px; border-radius:5px;">'
            '🔍 Открыть</a>&nbsp;&nbsp;'
            f'<a href="nexus-savefile:{encoded}" style="color:#c8b4ff; text-decoration:none; '
            'font-size:12px; border:1px solid #c8b4ff; padding:3px 8px; border-radius:5px;">'
            '💾 Сохранить</a>'
            '</div>'
            '</div>'
        )

    def _file_attachment_html(self, marker: str) -> str:
        """Рендерит FILE_ATTACHMENT::... как карточку файла в чате."""
        try:
            payload = marker[len(FILE_ATTACHMENT_PREFIX):]
            encoded_path, _, caption = payload.partition("::")
            path = _decode_file_attachment_path(encoded_path)
            caption = (caption.strip() or "Файл готов.")
        except Exception:
            return '<div style="padding:8px;">' + ' Не удалось прочитать вложение.' + '</div>'

        safe_path = escape(path)
        name = escape(os.path.basename(path) or path)
        caption_html = escape(caption)

        if not os.path.isfile(path):
            return (
                '<div style="padding:8px; border:1px solid #5a3030; border-radius:8px;">'
                f'{" Файл больше не найден:"} <b>{name}</b><br>'
                f'<span style="font-size:11px; color:#999;">{safe_path}</span>'
                '</div>'
            )

        try:
            size = os.path.getsize(path)
            if size < 1024:
                size_text = f"{size} Б"
            elif size < 1024 * 1024:
                size_text = f"{size / 1024:.1f} КБ"
            else:
                size_text = f"{size / (1024 * 1024):.1f} МБ"
        except OSError:
            size_text = "размер неизвестен"

        encoded = _encode_file_attachment_path(path)
        return (
                '<table width="100%" cellspacing="0" cellpadding="0" '
                'style="border:1px solid #4a4a52; border-radius:10px; '
                'background:#202126; margin:6px 0;">'
                '<tr><td style="padding:10px 12px;">'
                f'<div style="font-size:14px;"><b> {name}</b></div>'
                f'<div style="color:#999; font-size:11px; margin-top:2px;">{size_text}</div>'
                f'<div style="color:#cfcfd4; font-size:12px; margin-top:6px;">{caption_html}</div>'
                '<div style="margin-top:8px;">'
                f'<a href="nexus-openfile:{encoded}" style="color:#4fc3f7; text-decoration:none; '
                'font-size:12px; border:1px solid #4fc3f7; padding:3px 8px; border-radius:5px;">'
                + 'Открыть' + '</a>&nbsp;&nbsp;'
                                  f'<a href="nexus-savefile:{encoded}" style="color:#4fc3f7; text-decoration:none; '
                                  'font-size:12px; border:1px solid #4fc3f7; padding:3px 8px; border-radius:5px;">'
                + 'Сохранить копию' + '</a>'
                                          '</div></td></tr></table>'
        )

    def open_file_attachment(self, path: str):
        if not path or not os.path.isfile(path):
            QMessageBox.warning(self, "Файл", "Файл больше не найден.")
            play_sound("error")
            return
        try:
            if not open_local_path(path):
                raise OSError("системный просмотрщик не открыл файл")
            play_sound("success")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось открыть файл:\n{e}")
            play_sound("error")

    def save_file_attachment_copy(self, path: str):
        if not path or not os.path.isfile(path):
            QMessageBox.warning(self, "Файл", "Файл больше не найден.")
            play_sound("error")
            return
        default_name = os.path.basename(path) or "Nexus_file"
        target_path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить копию файла", default_name, "Все файлы (*)"
        )
        if not target_path:
            return
        try:
            shutil.copy2(path, target_path)
            play_sound("success")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить копию:\n{e}")
            play_sound("error")

    @Slot(QUrl)
    def handle_anchor_clicked(self, url: QUrl):
        url_str = url.toString().strip()
        if "nexus-msgcopy:" in url_str:
            try:
                idx_str = url_str.split("nexus-msgcopy:", 1)[1].split("&")[0].split("#")[0].strip()
                self.copy_message_text(int(idx_str))
            except (ValueError, TypeError):
                play_sound("error")
            return
        if "nexus-copy:" in url_str:
            try:
                idx_str = url_str.split("nexus-copy:")[-1].split("&")[0].split("#")[0].strip()
                idx = int(idx_str)
                if 0 <= idx < len(self.current_code_blocks):
                    code, _ext = self.current_code_blocks[idx]
                    self._set_clipboard_text(code)
            except (ValueError, IndexError, AttributeError):
                play_sound("error")
            return
        if "nexus-speakmsg:" in url_str:
            try:
                idx = int(url_str.split("nexus-speakmsg:", 1)[1].split("&")[0].split("#")[0])
                msgs = self.chats_display_text.get(self.current_chat, [])
                if 0 <= idx < len(msgs) and msgs[idx][0] != "user":
                    spoken = normalize_tts_text(msgs[idx][1])
                    if spoken.strip() and hasattr(self, "tts_worker"):
                        self.tts_worker.say_sentence(spoken)
            except (ValueError, TypeError, IndexError, AttributeError):
                play_sound("error")
            return
        if "nexus-moremsg:" in url_str:
            try:
                idx = int(url_str.split("nexus-moremsg:", 1)[1].split("&")[0].split("#")[0])
                from PySide6.QtGui import QCursor
                menu = QMenu(self)
                actions = {
                    menu.addAction("Копировать ответ"): lambda: self.copy_message_text(idx),
                    menu.addAction("Повторить ответ"): lambda: self.regenerate_message(idx),
                    menu.addAction("Продолжить в новом чате"): lambda: self.branch_message_to_new_chat(idx),
                    menu.addAction("Поделиться чатом"): lambda: self.share_chat(self.current_chat),
                }
                selected = menu.exec(QCursor.pos())
                if selected in actions:
                    actions[selected]()
            except (ValueError, TypeError, IndexError, AttributeError):
                play_sound("error")
            return
        if "nexus-regenerate:" in url_str:
            try:
                idx_str = url_str.split("nexus-regenerate:", 1)[1].split("&")[0].split("#")[0].strip()
                self.regenerate_message(int(idx_str))
            except (ValueError, TypeError):
                play_sound("error")
            return
        if "nexus-branch:" in url_str:
            try:
                idx_str = url_str.split("nexus-branch:", 1)[1].split("&")[0].split("#")[0].strip()
                self.branch_message_to_new_chat(int(idx_str))
            except (ValueError, TypeError):
                play_sound("error")
            return
        if "nexus-pinmsg:" in url_str:
            try:
                self.toggle_pin_chat(self.current_chat)
            except Exception:
                play_sound("error")
            return
        if "nexus-sharemsg:" in url_str:
            try:
                self.share_chat(self.current_chat)
            except Exception:
                play_sound("error")
            return
        if "nexus-savecode:" in url_str:
            try:
                idx_str = url_str.split("nexus-savecode:")[-1].split("&")[0].split("#")[0].strip()
                idx = int(idx_str)
                if 0 <= idx < len(self.current_code_blocks):
                    code, ext = self.current_code_blocks[idx]
                    self.save_code_as(code, ext)
            except (ValueError, IndexError, AttributeError):
                pass
            return
        if "nexus-debug:" in url_str:
            try:
                idx_str = url_str.split("nexus-debug:")[-1].split("&")[0].split("#")[0].strip()
                idx = int(idx_str)
                if 0 <= idx < len(self.current_code_blocks):
                    code, _ext = self.current_code_blocks[idx]
                    self.open_python_debugger(code)
            except (ValueError, IndexError, AttributeError):
                pass
            return
        if "nexus-openfile:" in url_str:
            try:
                encoded = url_str.split("nexus-openfile:", 1)[1].split("&")[0].split("#")[0].strip()
                self.open_file_attachment(_decode_file_attachment_path(encoded))
            except Exception:
                play_sound("error")
            return
        if "nexus-savefile:" in url_str:
            try:
                encoded = url_str.split("nexus-savefile:", 1)[1].split("&")[0].split("#")[0].strip()
                self.save_file_attachment_copy(_decode_file_attachment_path(encoded))
            except Exception:
                play_sound("error")
            return
        if url_str.startswith(("http://", "https://")):
            QDesktopServices.openUrl(QUrl(url_str))

    def regenerate_message(self, idx: int):
        """Регенерирует ответ, на кнопке которого нажали.

        Сейчас регенерация безопасно применяется к последнему ответу в чате:
        история после него удаляется, затем Nexus запускает новую генерацию.
        Для старых сообщений показываем понятное сообщение вместо молчаливого
        бездействия.
        """
        if self.is_generating:
            QMessageBox.information(self, "Nexus", "Дождитесь завершения текущей генерации.")
            return
        display = self.chats_display_text.get(self.current_chat, [])
        if not (0 <= idx < len(display)) or display[idx][0] != "assistant":
            return
        if idx != len(display) - 1:
            QMessageBox.information(
                self, "Nexus",
                "Регенерировать можно только последний ответ, чтобы не нарушать порядок истории чата."
            )
            return
        self.regenerate_response()

    def branch_message_to_new_chat(self, idx: int):
        """Создаёт новый чат-ветку с историей до выбранного сообщения включительно."""
        if self.is_generating:
            QMessageBox.information(self, "Nexus", "Дождитесь завершения текущей генерации.")
            return
        src = self.current_chat
        display = self.chats_display_text.get(src, [])
        history = self.chats_history.get(src, [])
        if not (0 <= idx < len(display)):
            return
        # Копируем display до idx включительно
        branch_display = list(display[: idx + 1])
        # Копируем history: system + сообщения, соответствующие display
        branch_history = []
        for msg in history:
            if isinstance(msg, dict) and msg.get("role") == "system":
                branch_history.append(copy.deepcopy(msg))
                break
        user_asst_count = 0
        for msg in history:
            if not isinstance(msg, dict):
                continue
            if msg.get("role") in ("user", "assistant"):
                branch_history.append(copy.deepcopy(msg))
                user_asst_count += 1
                if user_asst_count >= idx + 1:
                    break
        base = f"Ветка: {src}"
        name = base
        n = 1
        while name in self.chats_history:
            n += 1
            name = f"{base} ({n})"
        self.chats_history[name] = branch_history or [copy.deepcopy(self.system_prompt)]
        self.chats_display_text[name] = branch_display
        self.current_chat = name
        self.refresh_chat_list(select_chat=name)
        self.reload_chat_ui()
        play_sound("success")
        QMessageBox.information(self, "Ветка", f"Создан чат «{name}» с историей до выбранного сообщения.")

    def save_code_as(self, code: str, ext: str):
        default_name = f"code.{ext}" if ext != "Dockerfile" else "Dockerfile"
        file_filter = f"{'Файл'} (*.{ext})" if ext != "Dockerfile" else "Все файлы (*)"
        target_path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить код", default_name, f"{file_filter};;{'Все файлы (*)'}"
        )
        if not target_path:
            return
        try:
            with open(target_path, "w", encoding="utf-8", newline="") as f:
                f.write(code)
            play_sound("success")
        except Exception as e:
            if DEBUG:
                print(f"[Ошибка сохранения кода]: {e}")
            QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить файл: {e}")
            play_sound("error")

    def _set_clipboard_text(self, text: str) -> bool:
        """Кладёт текст в буфер обмена (Qt, при сбое — pyperclip). Звук — только при успехе."""
        text = str(text or "")
        ok = False
        try:
            QGuiApplication.clipboard().setText(text)
            ok = True
        except Exception:
            pass
        if not ok:
            try:
                import pyperclip
                pyperclip.copy(text)
                ok = True
            except Exception:
                ok = False
        try:
            play_sound("success" if ok else "error")
        except Exception:
            pass
        return ok

    def copy_message_text(self, idx: int):
        messages = self.chats_display_text.get(self.current_chat, [])
        if not (0 <= idx < len(messages)):
            return
        role, text = messages[idx]
        text = (text or "").strip()
        if role == "assistant" and not text.startswith(FILE_ATTACHMENT_PREFIX):
            # Ответ хранится как markdown — копируем его как есть (иначе из кода
            # вырезались бы фрагменты вроде <div>).
            plain = text
        else:
            plain = unescape(re.sub(r"<[^>]+>", "", text)).strip()
        self._set_clipboard_text(plain)

    def edit_last_message(self):
        if self.is_generating:
            return
        display = self.chats_display_text.get(self.current_chat, [])
        history = self.chats_history.get(self.current_chat, [])
        if not display or display[-1][0] != "user":
            return
        last_text = display.pop()[1]
        if history and history[-1].get("role") == "user":
            history.pop()
        self.reload_chat_ui()
        self.input_field.setText(unescape(re.sub(r"<[^>]+>", "", last_text)).strip())
        self.input_field.setFocus()

    def _set_empty_state(self, empty: bool):
        for widget in (self.hero_top, self.hero_title, self.hero_bottom):
            widget.setVisible(empty)
        self.chat_display.setVisible(not empty)

    def reload_chat_ui(self):
        # Плавный переход только при смене чата, а не при каждом обновлении.
        if getattr(self, "_shown_chat", None) != getattr(self, "current_chat", None):
            self._shown_chat = getattr(self, "current_chat", None)
            if hasattr(self, "chat_display"):
                crossfade(self.chat_display)
        self.chat_display.clear()
        self.current_code_blocks = []
        messages = self.chats_display_text.get(self.current_chat, [])

        self._set_empty_state(not messages)
        if not messages:
            return

        formatter = HtmlFormatter(style="monokai", cssclass="codehilite")
        css = formatter.get_style_defs(".codehilite")
        current_theme = self.settings.get("theme", "Тёмная")
        light_chat = JarvisTheme.is_light(current_theme)
        table_header_bg = "#e9eef5" if light_chat else "#273744"
        table_header_fg = "#172435" if light_chat else "#e9f6ff"
        table_border = "#d2dce7" if light_chat else "#46515c"
        table_row_bg = "rgba(20,50,80,.035)" if light_chat else "rgba(120,160,190,.08)"
        link_color = "#0062cc" if light_chat else "#4fc3f7"

        formatted_html = f"""
                <style>
                    {css}
                    body {{ margin: 0; padding: 0; }}
                    p {{ margin: 0px; padding: 0px; line-height: 1.4; }}
                    pre {{ background-color: #1e1e1e; padding: 8px; margin: 0; border: none; }}
                    code {{ font-family: Consolas, 'Courier New', monospace; color: #d4d4d4; }}
                    .codehilite {{ margin: 0; background-color: #1e1e1e; }}
                    .chat-table {{ border-collapse: collapse; width: auto; max-width: 100%; margin: 10px 0 16px; }}
                    .chat-table th {{ background: {table_header_bg}; color: {table_header_fg}; font-weight: 650; }}
                    .chat-table th, .chat-table td {{ border: 1px solid {table_border}; padding: 7px 10px; text-align: left; }}
                    .chat-table tr:nth-child(even) td {{ background: {table_row_bg}; }}
                    ul, ol {{ margin: 6px 0 12px; padding-left: 24px; }}
                    li {{ margin: 3px 0; }}
                    blockquote {{ margin: 8px 0; padding: 3px 12px; border-left: 3px solid #4fc3f7; color: #b8c6d2; }}
                    h1, h2, h3 {{ margin: 14px 0 7px; }}
                    a {{ color: {link_color}; text-decoration: underline; }}
                    .chat-diagram {{ margin: 12px 0; padding: 12px; border: 1px solid #31566a; border-radius: 12px; background: rgba(15,42,58,.55); }}
                    .diagram-row {{ display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 8px; margin: 6px 0; }}
                    .diagram-node {{ padding: 7px 12px; border: 1px solid #39bfe8; border-radius: 9px; background: #102c3a; color: #e7f8ff; }}
                    .diagram-arrow {{ color: #69d9ff; font-size: 18px; }}
                </style>
                """

        # Цвет пузыря пользователя всегда из текущей темы (JarvisTheme.CYAN)
        _cyan = JarvisTheme.CYAN if hasattr(JarvisTheme, "CYAN") else "#00d4ff"
        _text_bright = JarvisTheme.TEXT_BRIGHT if hasattr(JarvisTheme, "TEXT_BRIGHT") else "#e8f4fd"
        user_bubble_bg = JarvisTheme.BG_FIELD
        user_bubble_color = JarvisTheme.TEXT_BRIGHT
        ai_bubble_color = JarvisTheme.TEXT_BRIGHT

        for idx, (role, text) in enumerate(messages):
            clean_text = text.strip() if text else ""
            is_last = idx == len(messages) - 1

            if role == "user":
                # Пользовательское сообщение — компактный пузырь справа, как
                # в референсе. Дополнительную кнопку «Редактировать» здесь
                # не показываем, чтобы интерфейс оставался чистым.
                formatted_html += f"""
                        <table align="right" cellpadding="8" cellspacing="0" style="margin: 8px 0 14px 0;">
                            <tr><td style="color: {user_bubble_color}; font-size: 14px;">
                                {escape(clean_text).replace(chr(10), "<br>")}
                            </td></tr>
                        </table>
                        """
            else:
                if clean_text.startswith(IMAGE_GEN_PREFIX):
                    html_content = self._image_gen_html(clean_text)
                    action_links = ""
                elif clean_text.startswith(FILE_ATTACHMENT_PREFIX):
                    html_content = self._file_attachment_html(clean_text)
                    action_links = ""
                elif " думает" in clean_text or " Шаг" in clean_text:
                    html_content = render_chat_markdown(clean_text)
                    action_links = ""
                else:
                    # Экранируем сырой HTML модели: он часто ломает дерево QTextDocument
                    # (перекрытия, исчезающие блоки, неверные отступы).
                    html_content = render_chat_markdown(clean_text)
                    html_content = re.sub(r"<table>", '<table class="chat-table">', html_content, flags=re.I)
                    html_content = self._inject_copy_buttons(html_content, clean_text)
                    # Ровные контурные PNG-иконки вместо Unicode-символов.
                    def action_icon(action, name, tip):
                        url = _chat_action_icon(name, light_chat)
                        return (f'<a href="nexus-{action}:{idx}" title="{tip}" '
                                f'style="text-decoration:none;">'
                                f'<img src="{url}" width="20" height="20" /></a>')
                    action_links = (
                        '<div style="margin-top:7px; height:30px; white-space:nowrap;">'
                        + '&nbsp;&nbsp;'.join((
                            action_icon("msgcopy", "copy", "Копировать ответ"),
                            action_icon("speakmsg", "volume", "Озвучить"),
                            action_icon("sharemsg", "share", "Поделиться"),
                            action_icon("regenerate", "regenerate", "Повторить ответ"),
                            action_icon("branch", "branch", "Создать ветку"),
                            action_icon("moremsg", "more", "Ещё"),
                        )) + '</div>'
                    )

                formatted_html += f"""
                        <div style="margin: 0 0 18px 0; text-align: left;">
                            <div style="display: block; background: transparent; color: {ai_bubble_color}; padding: 0; max-width: 92%; font-size: 14px; line-height: 1.55;">
                                {html_content}
                                {action_links}
                            </div>
                        </div>
                        """

        self.chat_display.setHtml(formatted_html)
        # QTextBrowser пересчитывает высоту документа после setHtml; прокрутка
        # в том же кадре могла останавливаться выше последнего сообщения.
        QTimer.singleShot(0, lambda: self.chat_display.verticalScrollBar().setValue(
            self.chat_display.verticalScrollBar().maximum()
        ))

    def _chat_name_of(self, item: QListWidgetItem) -> str:
        if item is None:
            return ""
        data = item.data(Qt.UserRole)
        return data if data else item.text()

    def _set_chat_item_display(self, item: QListWidgetItem, chat_name: str):
        item.setData(Qt.UserRole, chat_name)
        item.setToolTip(chat_name)
        prefix = "◆ " if chat_name in self.pinned_chats else ""
        item.setText(f"{prefix}{chat_name}")

    def _refresh_projects_list(self):
        """Обновляет список проектов в левой панели (стиль Codex)."""
        if not hasattr(self, "projects_list"):
            return
        self.projects_list.clear()
        for name in sorted(self.projects.keys()):
            item = QListWidgetItem(f"📁  {name}")
            item.setData(Qt.UserRole, name)
            item.setToolTip(f"Проект: {name}")
            self.projects_list.addItem(item)
        self.projects_list.setVisible(bool(self.projects))
        self.projects_empty.setVisible(not self.projects)

    def _create_new_project(self):
        name, ok = QInputDialog.getText(self, "Новый проект", "Название проекта:")
        name = (name or "").strip()
        if not ok or not name:
            return
        if name in self.projects:
            QMessageBox.information(self, "Проект", "Проект с таким именем уже есть.")
            return
        self.projects[name] = {"chats": [], "path": ""}
        self._refresh_projects_list()
        self._persist_projects()
        play_sound("success")

    def _on_project_clicked(self, item: QListWidgetItem):
        name = item.data(Qt.UserRole) if item else None
        if not name:
            return
        self.current_project = name
        # Фильтруем чаты проекта (если привязаны)
        project_chats = self.projects.get(name, {}).get("chats", [])
        if project_chats:
            for i in range(self.history_list.count()):
                it = self.history_list.item(i)
                chat = self._chat_name_of(it)
                it.setHidden(chat not in project_chats)
        else:
            for i in range(self.history_list.count()):
                self.history_list.item(i).setHidden(False)
        play_sound("ready")

    def _persist_projects(self):
        data = load_app_data()
        data["projects"] = self.projects
        save_app_data(data)

    def refresh_chat_list(self, select_chat: str = None):
        self.history_list.clear()

        visible_names = [
            c for c in self.chats_history.keys()
            if self.show_archived or c not in self.archived_chats
        ]
        pinned_names = [c for c in visible_names if c in self.pinned_chats]
        other_names = [c for c in visible_names if c not in self.pinned_chats]

        for chat_name in pinned_names + other_names:
            item = QListWidgetItem()
            self._set_chat_item_display(item, chat_name)
            if chat_name in self.archived_chats:
                item.setForeground(QColor("#8e8e93"))
            self.history_list.addItem(item)

        target = select_chat if select_chat else self.current_chat
        selected = False
        for i in range(1, self.history_list.count()):
            if self._chat_name_of(self.history_list.item(i)) == target:
                self.history_list.setCurrentRow(i)
                self.current_chat = target
                selected = True
                break
        if not selected:
            if self.history_list.count() > 1:
                self.history_list.setCurrentRow(1)
                self.current_chat = self._chat_name_of(self.history_list.item(1))
            else:
                self.current_chat = None

    def handle_skills(self):
        if not getattr(self, '_skills_available', False):
            QMessageBox.information(self, "Skills", "nexus_skills.py не найден.")
            return
        # (inlined) from nexus_skills import SKILLS, SkillPickerDialog
        dlg = SkillPickerDialog(SKILLS, self, theme=self.settings.get("theme", "Тёмная"))
        dlg.skill_selected.connect(self._on_skill_selected)
        dlg.exec()

    @Slot(str, str)
    def _on_skill_selected(self, skill_id: str, ref_path: str):
        # (inlined) from nexus_skills import SKILLS
        if self.skill_manager:
            self.skill_manager.activate(skill_id, ref_path or None)
            self._skill_chat = self.current_chat
            skill = SKILLS.get(skill_id)
            if skill:
                self.chats_display_text[self.current_chat].append((
                    "assistant",
                    f"{skill.icon} Скилл **{skill.name}** ({skill.category}) активирован."
                    + (f" Референс: {ref_path}" if ref_path else "")
                    + " Теперь Nexus будет отвечать как эксперт в этой области."
                ))
                self.reload_chat_ui()
                play_sound("success")

    @Slot(QListWidgetItem)
    def create_new_chat(self):
        """Создаёт новый чат (кнопка + в секции Чаты)."""
        empty_chats = [
            c for c in self.chats_history
            if self.is_chat_empty(c) and c not in self.archived_chats
        ]
        if empty_chats:
            QMessageBox.information(self, "Новый чат", "Сначала напишите сообщение в текущем пустом чате!")
            self.refresh_chat_list(select_chat=self.current_chat)
            return
        new_chat_name = "Новый чат"
        counter = 1
        while new_chat_name in self.chats_history:
            counter += 1
            new_chat_name = f"Новый чат {counter}"
        self.chats_history[new_chat_name] = [copy.deepcopy(self.system_prompt)]
        self.chats_display_text[new_chat_name] = []
        self.current_chat = new_chat_name
        self.refresh_chat_list(select_chat=new_chat_name)
        self.reload_chat_ui()
        play_sound("success")

    def handle_chat_switch(self, item: QListWidgetItem):
        if item is None:
            return
        text = item.text() if hasattr(item, "text") else str(item)
        if text == "+ Новый чат":
            self.create_new_chat()
            return
        self.current_chat = self._chat_name_of(item)
        self.reload_chat_ui()

    @Slot(str)
    def handle_search(self, query: str):
        query = query.strip().lower()
        for i in range(self.history_list.count()):
            item = self.history_list.item(i)
            chat_name = self._chat_name_of(item)
            chat_texts = "".join([t[1] for t in self.chats_display_text.get(chat_name, [])]).lower()
            if not query or query in chat_name.lower() or query in chat_texts:
                item.setHidden(False)
            else:
                item.setHidden(True)
        # Также фильтруем проекты
        if hasattr(self, "projects_list"):
            for i in range(self.projects_list.count()):
                item = self.projects_list.item(i)
                name = (item.data(Qt.UserRole) or item.text() or "").lower()
                item.setHidden(bool(query) and query not in name)

    @Slot(int)
    def show_chat_context_menu(self, pos):
        item = self.history_list.itemAt(pos)
        if not item or item.text() == "+ Новый чат":
            return
        chat_name = self._chat_name_of(item)
        is_pinned = chat_name in self.pinned_chats
        is_archived = chat_name in self.archived_chats

        menu = QMenu(self)
        menu.addAction(" Поделиться", lambda: self.share_chat(chat_name))
        menu.addAction(" Скачать (.txt)", lambda: self.download_text(chat_name, self.chat_as_text(chat_name)))
        menu.addAction(" Переименовать", lambda: self.rename_chat(chat_name))
        menu.addSeparator()
        menu.addAction(
            " Открепить" if is_pinned else " Закрепить",
            lambda: self.toggle_pin_chat(chat_name),
        )
        menu.addAction(
            " Разархивировать" if is_archived else " Архивировать",
            lambda: self.toggle_archive_chat(chat_name),
        )
        menu.addSeparator()
        delete_action = QAction(" Удалить чат", self)
        delete_action.triggered.connect(lambda: self.delete_chat(item))
        menu.addAction(delete_action)
        menu.exec(self.history_list.mapToGlobal(pos))

    def chat_as_text(self, chat_name: str) -> str:
        lines = [f"Чат: {chat_name}", ""]
        for role, text in self.chats_display_text.get(chat_name, []):
            text = str(text or "")
            if text.startswith(IMAGE_GEN_PREFIX):
                text = "[изображение]"
            elif text.startswith(FILE_ATTACHMENT_PREFIX):
                text = "[файл]"
            lines += [("Вы:" if role == "user" else "Nexus:"), text.strip(), ""]
        return "\n".join(lines)

    def download_text(self, title: str, content: str):
        safe = re.sub(r'[\\/*?:"<>|]', "_", title).strip() or "nexus"
        path, _ = QFileDialog.getSaveFileName(self, "Скачать", f"{safe}.txt", "Текстовый файл (*.txt)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write(content)
        except OSError as error:
            QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить файл: {error}")

    def share_chat(self, chat_name: str):
        messages = self.chats_display_text.get(chat_name, [])
        if not messages:
            QMessageBox.information(self, "Поделиться", "В этом чате пока нет сообщений.")
            return

        lines = [f"# Nexus AI — чат «{chat_name}»", ""]
        for role, text in messages:
            clean = unescape(re.sub(r"<[^>]+>", "", text or "")).strip()
            if not clean:
                continue
            speaker = "Вы" if role == "user" else "Nexus"
            lines.append(f"**{speaker}:**")
            lines.append("")
            lines.append(clean)
            lines.append("")
        content = "\n".join(lines).strip() + "\n"

        safe_name = re.sub(r'[\\/*?:"<>|]', "_", chat_name).strip() or "chat"
        target_path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт чата", f"{safe_name}.md",
            "Markdown (*.md);;Текстовый файл (*.txt);;Все файлы (*)"
        )
        if not target_path:
            return
        try:
            with open(target_path, "w", encoding="utf-8") as f:
                f.write(content)
            play_sound("success")
            QMessageBox.information(
                self, "Готово", f"Чат экспортирован:\n{target_path}"
            )
        except Exception as e:
            if DEBUG:
                print(f"[Ошибка экспорта чата]: {e}")
            QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить файл: {e}")
            play_sound("error")

    def import_chat_markdown(self):
        """Импорт истории чата из Markdown (экспорт Nexus или совместимый)."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Импорт чата", "", "Markdown (*.md *.markdown);;Текст (*.txt);;Все файлы (*)"
        )
        if not path:
            return
        try:
            raw = Path(path).read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            QMessageBox.warning(self, "Импорт", f"Не удалось прочитать файл:\n{e}")
            return
        title = Path(path).stem
        m = re.search(r"^#\s+Nexus AI — чат «(.+?)»", raw, re.M)
        if m:
            title = m.group(1).strip() or title
        base = title
        n = 1
        while title in self.chats_history:
            n += 1
            title = f"{base} ({n})"
        display = []
        history = [copy.deepcopy(self.system_prompt)]
        # split by **Вы:** / **Nexus:**
        parts = re.split(r"\*\*(Вы|Nexus):\*\*", raw)
        if len(parts) < 3:
            # fallback plain lines "Вы:" / "Nexus:"
            parts = re.split(r"^(Вы|Nexus):\s*", raw, flags=re.M)
        i = 1
        while i + 1 < len(parts):
            speaker = parts[i].strip()
            body = parts[i + 1].strip()
            if body:
                role = "user" if speaker == "Вы" else "assistant"
                display.append((role, body))
                history.append({"role": role, "content": body})
            i += 2
        if not display:
            QMessageBox.information(self, "Импорт", "Не удалось разобрать сообщения в файле.")
            return
        self.chats_history[title] = history
        self.chats_display_text[title] = display
        self.current_chat = title
        self.refresh_chat_list(select_chat=title)
        self.reload_chat_ui()
        play_sound("success")

    def _rename_chat_key(self, old_name: str, new_name: str):
        """Переносит данные чата на новый ключ словаря и переносит цель активного воркера,
        если он в этот момент генерирует ответ именно для этого чата."""
        self.chats_history[new_name] = self.chats_history.pop(old_name)
        self.chats_display_text[new_name] = self.chats_display_text.pop(old_name)
        self.pinned_chats = [new_name if c == old_name else c for c in self.pinned_chats]
        self.archived_chats = [new_name if c == old_name else c for c in self.archived_chats]
        if old_name in self.chat_memory:
            self.chat_memory[new_name] = self.chat_memory.pop(old_name)
        if old_name in self.last_memory_key:
            self.last_memory_key[new_name] = self.last_memory_key.pop(old_name)
        if self.current_chat == old_name:
            self.current_chat = new_name
        active_worker = getattr(self, "ai_worker", None)
        if active_worker is not None and getattr(active_worker, "chat_name", None) == old_name:
            active_worker.chat_name = new_name

    def rename_chat(self, old_name: str):
        new_name, ok = QInputDialog.getText(
            self, "Переименовать чат", "Новое название:", QLineEdit.Normal, old_name
        )
        new_name = (new_name or "").strip()
        if not ok or not new_name or new_name == old_name:
            return
        if new_name in self.chats_history:
            QMessageBox.warning(self, "Ошибка", "Чат с таким названием уже существует.")
            return

        self._rename_chat_key(old_name, new_name)
        self.refresh_chat_list(select_chat=self.current_chat)
        play_sound("success")

    def toggle_pin_chat(self, chat_name: str):
        if chat_name in self.pinned_chats:
            self.pinned_chats.remove(chat_name)
        else:
            self.pinned_chats.append(chat_name)
        self.refresh_chat_list(select_chat=self.current_chat)
        play_sound("success")

    def toggle_archive_chat(self, chat_name: str):
        if chat_name in self.archived_chats:
            self.archived_chats.remove(chat_name)
            self.refresh_chat_list(select_chat=chat_name)
        else:
            visible_others = [
                c for c in self.chats_history
                if c != chat_name and c not in self.archived_chats
            ]
            if not visible_others:
                QMessageBox.warning(self, "Ошибка", "Нельзя архивировать последний активный чат.")
                return
            self.archived_chats.append(chat_name)
            if chat_name in self.pinned_chats:
                self.pinned_chats.remove(chat_name)
            if self.current_chat == chat_name:
                self.current_chat = None
            self.refresh_chat_list()
        self.reload_chat_ui()
        play_sound("success")

    def toggle_show_archived(self, checked: bool):
        self.show_archived = checked
        self.refresh_chat_list(select_chat=self.current_chat)

    def delete_chat(self, item: QListWidgetItem):
        chat_name = self._chat_name_of(item)
        if len(self.chats_history) <= 1:
            QMessageBox.warning(self, "Ошибка", "Нельзя удалить единственный чат!")
            return
        if chat_name not in self.archived_chats:
            visible_others = [
                c for c in self.chats_history
                if c != chat_name and c not in self.archived_chats
            ]
            if not visible_others:
                QMessageBox.warning(
                    self, "Ошибка",
                    "Нельзя удалить последний активный чат. Сначала создайте другой чат или разархивируйте один из архивных.",
                )
                return
        reply = QMessageBox.question(
            self, "Удалить чат",
            f"Удалить чат «{chat_name}»? Это действие необратимо.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        active_worker = getattr(self, "ai_worker", None)
        if active_worker is not None and getattr(active_worker, "chat_name", None) == chat_name:
            if active_worker.isRunning():
                active_worker.stop()
            self.anim_timer.stop()
            self.is_generating = False
            self.set_status("ONLINE")
            self.send_btn.setEnabled(True)
            self.voice_btn.setEnabled(True)
            self.input_field.setEnabled(True)
        self.chats_history.pop(chat_name, None)
        self.chats_display_text.pop(chat_name, None)
        self.pinned_chats = [c for c in self.pinned_chats if c != chat_name]
        self.archived_chats = [c for c in self.archived_chats if c != chat_name]
        self.chat_memory.pop(chat_name, None)
        self.last_memory_key.pop(chat_name, None)
        if self.current_chat == chat_name:
            self.current_chat = None
        self.refresh_chat_list()
        self.reload_chat_ui()
        play_sound("success")

    def prepare_chat_history(self, history, chat_name=None):
        """Нормализует историю, сохраняя мультимодальный content и актуальный system prompt."""
        formatted_messages = []
        system_message = None
        for msg in history or []:
            if not isinstance(msg, dict):
                continue
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                if system_message is None:
                    system_message = {"role": "system", "content": str(content)}
                continue
            if role not in ("user", "assistant"):
                role = "user"
            # Не превращаем multimodal content в str(): иначе теряется image_url.
            if isinstance(content, list):
                safe_content = copy.deepcopy(content)
            else:
                safe_content = str(content)
            formatted_messages.append({"role": role, "content": safe_content})

        # System prompt всегда первый и всегда соответствует текущей памяти чата.
        if chat_name is not None:
            system_message = self.build_system_prompt(chat_name)
        elif system_message is None:
            system_message = self.build_system_prompt(self.current_chat)

        formatted_messages.insert(0, system_message)
        return formatted_messages

    def _next_attachment_key(self) -> str:
        self._attachment_seq += 1
        return f"file{self._attachment_seq}"

    def _attach_path(self, file_path: str) -> bool:
        """Прикрепляет один поддерживаемый документ или изображение в
        состояние и добавляет карточку в attachment-бар. True при успехе."""
        self._last_attachment_error = ""
        if not file_path or not os.path.isfile(file_path):
            self._last_attachment_error = "Файл не найден."
            return False

        ext = os.path.splitext(file_path)[1].lower().replace(".", "")
        filename = os.path.basename(file_path)

        if ext in MIME_TYPES:
            # Модель поддерживает только одно изображение за раз — новое
            # заменяет предыдущее, если оно было прикреплено.
            self.attached_image_path = file_path
            self.image_type_hint = "image"
            self.attachment_preview.add_file("__image__", filename, ext or "IMG")
            return True

        success, content = read_file_content_full(file_path)
        if not success:
            self._last_attachment_error = content
            return False

        if len(content) > 30000:
            content = content[:30000] + "\n\n... [файл обрезан, слишком большой]"

        key = self._next_attachment_key()
        self.attached_files[key] = {"filename": filename, "content": content}
        self.attachment_preview.add_file(key, filename, ext or "FILE")
        return True

    @Slot(str)
    def _attach_pasted_text(self, pasted_text: str):
        """Большую вставку сохраняет как временный TXT и показывает файловую карточку."""
        if not pasted_text:
            return
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".txt",
                prefix="Вставленный_текст_", delete=False
            ) as temp_file:
                temp_file.write(pasted_text)
                temp_path = temp_file.name
            if not self._attach_path(temp_path):
                QMessageBox.warning(
                    self, "Вложение текста",
                    getattr(self, "_last_attachment_error", "") or "Не удалось прикрепить текст."
                )
                return
            play_sound("success")
        except Exception as exc:
            QMessageBox.warning(self, "Вложение текста", f"Не удалось прикрепить текст: {exc}")
        finally:
            if temp_path:
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

    @Slot()
    def handle_attach_file(self):
        file_paths, _ = _QtFileDialog.getOpenFileNames(
            self,
            "Выберите файлы для отправки",
            "",
            "Поддерживаемые файлы (*.txt *.md *.log *.csv *.json *.py *.js *.jsx *.ts *.tsx *.html *.htm *.css *.xml *.yaml *.yml *.ini *.c *.h *.hpp *.cpp *.cc *.cs *.java *.kt *.go *.rs *.sql *.sh *.bat *.ps1 *.toml *.cfg *.pdf *.docx *.xlsx *.pptx *.png *.jpg *.jpeg *.webp *.bmp *.gif);;Все файлы (*.*)",
        )
        if not file_paths:
            return

        ok_any = False
        failed = []
        for file_path in file_paths:
            if self._attach_path(file_path):
                ok_any = True
            else:
                reason = getattr(self, "_last_attachment_error", "")
                failed.append(
                    f"{os.path.basename(file_path)} — {reason}" if reason else os.path.basename(file_path)
                )

        if failed:
            QMessageBox.warning(
                self,
                "Ошибка",
                "Не удалось прочитать: " + ", ".join(failed) + "\n"
                                                               "Поддерживаются текст, PDF, DOCX, XLSX, PPTX и изображения.",
            )
            play_sound("error")
        if ok_any:
            play_sound("success")

    @Slot(str)
    def handle_remove_attachment(self, key: str):
        if key == "__image__":
            self.attached_image_path = None
            self.image_type_hint = None
        else:
            self.attached_files.pop(key, None)
        self.attachment_preview.remove_file(key)

    @Slot()
    def show_api_guide(self):
        """Очень простой гайд: как получить ключ и вставить его в Nexus."""
        text = (
            "<h2>Как подключить ИИ к Nexus — самый простой способ</h2>"
            "<p>Не нужно ничего устанавливать на диск и разбираться в сложных словах. "
            "Нужен только интернет и 3 минуты.</p>"
            "<ol>"
            "<li><b>Откройте браузер</b> (Chrome, Edge или любой другой) и зайдите на сайт "
            "того ИИ, которым хотите пользоваться. Чаще всего это:"
            "<ul>"
            "<li>Groq — <code>console.groq.com</code></li>"
            "<li>OpenAI — <code>platform.openai.com</code></li>"
            "<li>или другой сервис, который даёт «API key»</li>"
            "</ul></li>"
            "<li><b>Зарегистрируйтесь</b> (почта + пароль) и войдите в аккаунт.</li>"
            "<li>Найдите кнопку вроде <b>«API Keys»</b> / <b>«Create API key»</b> / "
            "<b>«Создать ключ»</b>. Нажмите её.</li>"
            "<li>Появится длинная строка из букв и цифр — это и есть <b>ключ</b>. "
            "Скопируйте его (Ctrl+C). Никому этот ключ не показывайте.</li>"
            "<li>Вернитесь в <b>Nexus</b> → нажмите кнопку меню (шестерёнка сверху слева) → "
            "<b>Настройки</b>.</li>"
            "<li>В настройках найдите поле для API-ключа, вставьте туда скопированный текст "
            "(Ctrl+V) и нажмите <b>Сохранить</b>.</li>"
            "<li>Готово! Теперь можно писать вопросы в чат — Nexus будет отвечать.</li>"
            "</ol>"
            "<p><b>Если что-то не получается</b> — просто напишите в чат: "
            "«Помоги подключить API» — и Nexus подскажет шаг за шагом.</p>"
        )
        box = QMessageBox(self)
        box.setWindowTitle("Как подключить API")
        box.setTextFormat(Qt.RichText)
        box.setText(text)
        box.setStandardButtons(QMessageBox.Ok)
        box.exec()

    @Slot()
    def handle_device_setup(self):
        """Простая настройка Bluetooth / проводных устройств по названию."""
        name, ok = QInputDialog.getText(
            self, "Устройство",
            "Как называется устройство?\n"
            "(лампа, колонка, наушники, геймпад, экран, клавиатура, мышь, микроконтроллер…)",
        )
        if not ok or not name.strip():
            return
        device = name.strip()
        try:
            if platform.system() == "Windows":
                QDesktopServices.openUrl(QUrl("ms-settings:bluetooth"))
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", "x-apple.systempreferences:com.apple.preference.bluetooth"])
            else:
                manager = next((candidate for candidate in ("blueman-manager", "gnome-control-center") if shutil.which(candidate)), None)
                if manager == "gnome-control-center":
                    subprocess.Popen([manager, "bluetooth"])
                elif manager:
                    subprocess.Popen([manager])
        except Exception:
            pass
        prompt = (
            f"Пользователь хочет подключить или настроить устройство: «{device}». "
            "Открой системные настройки Bluetooth / Устройства, помоги найти устройство, "
            "подключить его и настроить (громкость, профиль, драйверы). "
            "Если это лампа/колонка/наушники — проверь, что они видны в системе. "
            "Если геймпад, клавиатура или мышь — проверь, что они работают. "
            "Если микроконтроллер — предложи нужные драйверы или COM-порт."
        )
        self.process_user_input(prompt)

    @Slot()
    def show_plugin_catalog(self):
        rows = list_plugin_catalog(self.settings)
        lines = ["Встроенные и внешние плагины Nexus:", ""]
        for row in rows:
            mark = "ON" if row.get("enabled") else "off"
            lines.append(f"• {row.get('id')} v{row.get('version')} [{row.get('source')}] {mark}")
        lines.append("")
        lines.append(f"Сторонние плагины: положите API-файл .py в {EXTERNAL_PLUGINS_DIR}")
        lines.append('Формат: PLUGIN = {"id": "myplug", "version": "0.1.0", "operations": {"ping": "ok"}}')
        QMessageBox.information(self, "Плагины", "\n".join(lines))

    def handle_settings(self):
        # Передаём также имя
        settings_for_dialog = self.settings.copy()
        settings_for_dialog["user_name"] = memory_flat_view(self.user_memory).get("Имя", "Адиль")

        dialog = SettingsDialog(settings_for_dialog, self)
        if dialog.exec() == QDialog.Accepted:
            new_settings = dialog.get_settings()
            self.settings = new_settings
            apply_nexus_theme(self.settings.get("theme", "Тёмная"), contrast_secondary=self.settings.get("contrast_secondary"))
            self.set_quick_launcher_enabled(
                bool(self.settings.get("quick_launcher_enabled", True))
            )
            self._apply_styles()
            self.hud_sources_label.setText(
                "Поиск: авто" if self.settings.get("web_search_enabled", True)
                else "Поиск: выкл"
            )
            self.hud_reasoning_label.setText(
                f"Размышление: { {'low': 'быстро', 'medium': 'баланс', 'high': 'глубоко'}.get(self.settings.get('reasoning_effort', 'low'), 'быстро')}"
            )
            self.hud_model_label.setText(str(self.settings.get("model", "")))
            self.hud_panel.setToolTip(f"Модель: {self.hud_model_label.text()}")
            if hasattr(self, "tts_worker"):
                self.tts_worker.set_voice(self.settings.get("voice", "auto"))
                self.tts_worker.cloud = self.settings
            # Сохраняем ключ сразу после нажатия «Сохранить», а не только при закрытии Nexus.
            # Поэтому перезапуск/сбой приложения больше не сбрасывает API-ключи.
            save_app_data({
                "user_memory": self.user_memory,
                "chat_memory": self.chat_memory,
                "chats_history": self.chats_history,
                "chats_display_text": self.chats_display_text,
                "settings": self.settings,
                "pinned_chats": self.pinned_chats,
                "archived_chats": self.archived_chats,
                "projects": getattr(self, "projects", {}),
            })

            # Обновляем память пользователя
            self.user_memory = memory_set(self.user_memory, "Имя", new_settings.get("user_name", "Адиль"), category="fact", priority=3)
            self.refresh_system_prompt()

            # Пересоздаём ИИ-клиент под выбранного провайдера
            self._init_ai_client()

            self._apply_styles()
            self._refresh_brand_assets()
            self.reload_chat_ui()
            play_sound("success")

    def adjust_volume(self, direction: str):
        try:
            system = platform.system()
            if system == "Windows":
                key = {"up": "volumeup", "down": "volumedown", "mute": "mute"}.get(direction, "mute")
                for _ in range(5 if direction in ("up", "down") else 1):
                    pyautogui.press(key)
            elif system == "Darwin":
                script = {
                    "up": "set volume output volume ((output volume of (get volume settings)) + 5)",
                    "down": "set volume output volume ((output volume of (get volume settings)) - 5)",
                    "mute": "set volume output muted not (output muted of (get volume settings))",
                }.get(direction)
                if script:
                    subprocess.run(["osascript", "-e", script], check=False)
            elif shutil.which("pactl"):
                command = {
                    "up": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+5%"],
                    "down": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-5%"],
                    "mute": ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"],
                }.get(direction)
                if command:
                    subprocess.run(command, check=False)
        except Exception as e:
            if DEBUG:
                print(f"[Ошибка управления громкостью]: {e}")

    # ====================== МЕНЮ NEXUS ======================
    @Slot()
    def _show_side_menu(self, menu):
        """Показывает пункты меню прямо в левой панели."""
        if not self._sidebar_expanded:
            self.toggle_sidebar()
        self._side_menu_source = menu  # держим действия живыми
        tree = QTreeWidget(objectName="sideMenu")
        tree.setHeaderHidden(True)
        tree.setIndentation(14)
        tree.setRootIsDecorated(True)
        tree.setWordWrap(True)

        def fill(parent, source):
            for action in source.actions():
                if action.isSeparator():
                    continue
                mark = "✓  " if action.isCheckable() and action.isChecked() else ""
                item = QTreeWidgetItem(parent, [mark + action.text().split("\t")[0].strip()])
                item.setDisabled(not action.isEnabled())
                item.setToolTip(0, item.text(0))
                if action.menu() is not None:
                    fill(item, action.menu())
                else:
                    item.setData(0, Qt.UserRole, action)

        fill(tree.invisibleRootItem(), menu)

        def clicked(item, _column):
            if item.childCount():
                item.setExpanded(not item.isExpanded())
                return
            action = item.data(0, Qt.UserRole)
            self._close_side_menu()
            if action is not None:
                QTimer.singleShot(0, action.trigger)

        tree.itemClicked.connect(clicked)
        keep = (self.nexus_logo_label, self.nexus_sidebar_title, self.menu_btn)
        self._side_hidden = [
            w for w in self.sidebar_widget.findChildren(QWidget, options=Qt.FindDirectChildrenOnly)
            if w not in keep and not w.isHidden()
        ]
        for widget in self._side_hidden:
            widget.hide()
        self.sidebar_widget.layout().addWidget(tree, stretch=1)
        self._side_menu = tree

    def _close_side_menu(self):
        tree, self._side_menu = getattr(self, "_side_menu", None), None
        if tree is None:
            return False
        tree.hide()
        tree.deleteLater()
        for widget in self._side_hidden:
            widget.show()
        return True

    def handle_menu(self):
        if self._close_side_menu():
            return
        menu = QMenu(self)

        ai_menu = menu.addMenu("AI")
        _current_model = str(self.settings.get("model", "") or "")
        current_model_label = MODEL_LABELS.get(_current_model, _current_model or "Модель не выбрана")
        _provider_label = AI_PROVIDERS.get(ai_provider_id, {}).get("label", "") if ai_client else ""
        if _provider_label:
            current_model_label = f"{current_model_label} ({_provider_label})"
        ai_menu.addAction(f"Текущая модель: {current_model_label}").setEnabled(False)
        ai_menu.addSeparator()
        ai_menu.addAction("Что ты обо мне помнишь", self.show_memory_info)
        ai_menu.addAction("Очистить память", self.clear_memory)
        ai_menu.addAction("Сменить модель / настройки", self.handle_settings)
        ai_menu.addAction("Настроить плагины", self.handle_settings)
        ai_menu.addSeparator()

        computer_action = ai_menu.addAction("Computer Use")
        computer_action.setCheckable(True)
        computer_action.setChecked(self.computer_use_enabled)
        computer_action.toggled.connect(self.toggle_computer_use)

        voice_mode_action = ai_menu.addAction("Голосовой режим (непрерывный)")
        voice_mode_action.setCheckable(True)
        voice_mode_action.setChecked(self.voice_mode_enabled)
        voice_mode_action.toggled.connect(self.toggle_voice_mode)

        launcher_action = ai_menu.addAction("Плавающий кружок быстрого доступа")
        launcher_action.setCheckable(True)
        launcher_action.setChecked(self.quick_launcher_enabled)
        launcher_action.toggled.connect(self.set_quick_launcher_enabled)

        ai_menu.addSeparator()
        ai_menu.addAction(
            " Проверить компьютер на подозрительные файлы",
            lambda: self.process_user_input("Проверь компьютер на подозрительные файлы"),
        )

        computer_menu = menu.addMenu("Компьютер")
        computer_menu.addAction("Сделать скриншот", self.take_full_screenshot_action)
        computer_menu.addAction("Анализировать экран", self.analyze_screen_now)
        computer_menu.addAction(
            "Подготовить ответ для конференции",
            self.prepare_conference_reply,
        )
        screen_watch_action = computer_menu.addAction(
            "Следить за экраном для конференции (раз в минуту)"
        )
        screen_watch_action.setCheckable(True)
        screen_watch_action.setChecked(self.screen_watch_active)
        screen_watch_action.toggled.connect(self.toggle_screen_watch)
        computer_menu.addAction("Громкость +", lambda: self.adjust_volume("up"))
        computer_menu.addAction("Громкость −", lambda: self.adjust_volume("down"))
        computer_menu.addAction("Без звука", lambda: self.adjust_volume("mute"))
        computer_menu.addSeparator()
        computer_menu.addAction("Открыть/закрыть: скажите «Нексус, открой …»").setEnabled(False)

        chats_menu = menu.addMenu("Чаты")
        chats_menu.addAction("Новый чат  ·  Ctrl+N", self.create_new_chat)
        archived_action = chats_menu.addAction(" Показывать архивированные")
        archived_action.setCheckable(True)
        archived_action.setChecked(self.show_archived)
        archived_action.toggled.connect(self.toggle_show_archived)
        chats_menu.addAction(" Экспорт в Markdown", lambda: self.share_chat(self.current_chat))
        chats_menu.addAction(" Импорт из Markdown", self.import_chat_markdown)

        menu.addAction("Анализ экрана", self.analyze_screen_now)

        menu.addAction("Nexus Debugger", lambda: self.open_python_debugger())

        devices_menu = menu.addMenu("Устройства")
        devices_menu.addAction("Подключить / настроить устройство…", self.handle_device_setup)
        devices_menu.addAction("Список Bluetooth-устройств", lambda: self.process_user_input(
            "Покажи список Bluetooth-устройств и помоги подключить нужное"
        ))

        menu.addAction("Напоминания", self.show_reminders_info)
        menu.addAction("Как подключить API (простой гайд)", self.show_api_guide)
        menu.addAction("Каталог плагинов", self.show_plugin_catalog)
        menu.addAction("Настройки  ·  Ctrl+,", self.handle_settings)

        self._show_side_menu(menu)

    def set_quick_launcher_enabled(self, enabled: bool):
        self.quick_launcher_enabled = bool(enabled)
        self.settings["quick_launcher_enabled"] = self.quick_launcher_enabled
        if self.quick_launcher_enabled:
            if self.quick_launcher is None:
                self.quick_launcher = NexusQuickLauncher(self)
            self.quick_launcher.apply_settings()
            self.quick_launcher.move_to_corner()
            self.quick_launcher.show()
            self.quick_launcher.raise_()
        else:
            if self.quick_launcher is not None:
                self.quick_launcher.hide()
            if not self.isVisible():
                self.showNormal()
                self.raise_()
                self.activateWindow()
        self._persist_chat_state()

    def show_from_quick_launcher(self):
        self.screen_watch_has_suggestion = False
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
        if self.quick_launcher is not None:
            self.quick_launcher._refresh_status()

    def exit_from_quick_launcher(self):
        self.quick_launcher_enabled = False
        self.settings["quick_launcher_enabled"] = False
        if self.quick_launcher is not None:
            self.quick_launcher.hide()
        self.close()

    def toggle_agent_mode(self, checked: bool):
        self.agent_mode_enabled = checked
        self.computer_use_enabled = bool(checked)
        if hasattr(self, "computer_use_btn") and self.computer_use_btn.isChecked() != self.computer_use_enabled:
            self.computer_use_btn.blockSignals(True)
            self.computer_use_btn.setChecked(self.computer_use_enabled)
            self.computer_use_btn.blockSignals(False)
        if checked:
            self._stop_wake_word()
            self._resume_wake_after_agent = False
        elif self.is_generating:
            self._resume_wake_after_agent = True
        else:
            self._start_wake_word()

    def toggle_computer_use(self, checked: bool):
        """Включает тихий режим агента для фоновой работы с файлами и проектами."""
        self.computer_use_enabled = bool(checked)
        self.agent_mode_enabled = self.computer_use_enabled
        if hasattr(self, "computer_use_btn") and self.computer_use_btn.isChecked() != self.computer_use_enabled:
            self.computer_use_btn.blockSignals(True)
            self.computer_use_btn.setChecked(self.computer_use_enabled)
            self.computer_use_btn.blockSignals(False)
        if checked:
            self._stop_wake_word()
            self._resume_wake_after_agent = False
        elif self.is_generating:
            self._resume_wake_after_agent = True
        else:
            self._start_wake_word()

    def _on_agent_stop_clicked(self):
        """Обработчик красной кнопки-рычага: останавливает агента/генерацию."""
        self._stop_agent_or_generation()

    def _stop_agent_or_generation(self):
        """Единая точка экстренной остановки Computer Use / AgentWorker / AIWorker.
        Вызывается кнопкой-рычагом и клавишей Escape.
        При остановке также полностью выключает режим Computer Use."""
        if not self.is_generating:
            return
        if hasattr(self, "ai_worker") and self.ai_worker and self.ai_worker.isRunning():
            self.ai_worker.stop()
        if hasattr(self, "anim_timer"):
            self.anim_timer.stop()
        # Выключаем Computer Use при нажатии СТОП
        if getattr(self, "computer_use_enabled", False):
            self.computer_use_enabled = False
            self.agent_mode_enabled = False
            if hasattr(self, "computer_use_btn"):
                self.computer_use_btn.blockSignals(True)
                self.computer_use_btn.setChecked(False)
                self.computer_use_btn.blockSignals(False)
            self._resume_wake_after_agent = True
        if getattr(self, "_typing_timer", None) is not None:
            self._stop_typing_effect(finish_immediately=True)
            return
        self.on_ai_finished("Агент остановлен. Computer Use выключен.", True)

    def keyPressEvent(self, event):
        """Escape останавливает активного агента или генерацию."""
        if event.key() == Qt.Key_Escape and self.is_generating:
            self._stop_agent_or_generation()
            event.accept()
        else:
            super().keyPressEvent(event)

    def toggle_voice_mode(self, checked: bool):
        """Включает/выключает непрерывный голосовой режим с аватаром."""
        self.voice_mode_enabled = checked
        if self.quick_launcher is not None:
            self.quick_launcher.update()
        # Синхронизируем кнопку на левой панели
        if hasattr(self, "voice_mode_btn") and self.voice_mode_btn.isChecked() != checked:
            self.voice_mode_btn.blockSignals(True)
            self.voice_mode_btn.setChecked(checked)
            self.voice_mode_btn.blockSignals(False)
        if checked:
            self._start_voice_mode()
        else:
            self._stop_voice_mode()
        play_sound("success" if checked else "ready")

    def _start_voice_mode(self):
        # Голосовой режим получает всё центральное пространство.
        # Не оставляем скрытый QTextBrowser или preview файлов в layout —
        # из-за этого раньше появлялись пустые области и «ломалась» разметка.
        self._set_empty_state(False)
        self.hero_top.setVisible(True)
        self.hero_bottom.setVisible(True)
        self.attachment_preview.setVisible(False)
        self._voice_prev_title_visible = self.hero_title.isVisible()
        self._voice_prev_chat_visible = self.chat_display.isVisible()
        self.hero_title.setVisible(False)
        self.chat_display.setVisible(False)
        self.voice_panel.setVisible(True)
        self.avatar_face.set_emotion("neutral")
        self.avatar_face.set_talking(False)
        self.subtitle_label.setText("")
        self.voice_mode_hint.setText("Говорите… После паузы Nexus ответит")
        self.set_status("LISTENING")

        self._stop_wake_word()
        if self.speech_worker and self.speech_worker.isRunning():
            self.speech_worker.stop_recording()

        if self.continuous_voice_worker is not None and self.continuous_voice_worker.isRunning():
            self.continuous_voice_worker.stop()
            self.continuous_voice_worker.wait(1000)

        self.continuous_voice_worker = ContinuousVoiceWorker()
        self.continuous_voice_worker.text_recognized.connect(self._on_continuous_voice_text)
        self.continuous_voice_worker.volume_level.connect(self.voice_btn.update_waves)
        self.continuous_voice_worker.listening_state.connect(self._on_continuous_listening_state)
        self.continuous_voice_worker.finished.connect(self._on_continuous_worker_finished)
        self.continuous_voice_worker.start()
        self.voice_btn.set_recording_state(True)

    def _stop_voice_mode(self):
        self.voice_panel.setVisible(False)
        self.hero_title.setVisible(getattr(self, "_voice_prev_title_visible", True))
        self.chat_display.setVisible(getattr(self, "_voice_prev_chat_visible", True))
        self._set_empty_state(not self.chats_display_text.get(self.current_chat))
        self.attachment_preview.setVisible(bool(self.attached_files))
        self.avatar_face.set_talking(False)
        self.avatar_face.set_emotion("neutral")
        self.subtitle_label.setText("")
        self.set_status("ONLINE")
        self.voice_btn.set_recording_state(False)
        self._voice_mode_processing = False

        if self.continuous_voice_worker is not None:
            self.continuous_voice_worker.stop()
            if not self.continuous_voice_worker.wait(1500):
                if DEBUG:
                    print("[VoiceMode] Continuous worker не остановился быстро")
            self.continuous_voice_worker = None

        self._start_wake_word()

    @Slot()
    def _on_continuous_worker_finished(self):
        """Если микрофонный поток неожиданно завершился, аккуратно перезапускаем его."""
        if not self.voice_mode_enabled:
            return
        worker = self.continuous_voice_worker
        if worker is None or worker.isRunning():
            return
        if self._voice_mode_processing or self.is_generating:
            return

        QTimer.singleShot(250, self._restart_continuous_voice_worker)

    def _restart_continuous_voice_worker(self):
        if not self.voice_mode_enabled or self._voice_mode_processing or self.is_generating:
            return
        if self.continuous_voice_worker is not None and self.continuous_voice_worker.isRunning():
            return

        self.continuous_voice_worker = ContinuousVoiceWorker()
        self.continuous_voice_worker.text_recognized.connect(self._on_continuous_voice_text)
        self.continuous_voice_worker.volume_level.connect(self.voice_btn.update_waves)
        self.continuous_voice_worker.listening_state.connect(self._on_continuous_listening_state)
        self.continuous_voice_worker.finished.connect(self._on_continuous_worker_finished)
        self.continuous_voice_worker.start()
        self.voice_btn.set_recording_state(True)
        self.set_status("LISTENING")

    @Slot(str)
    def _on_continuous_voice_text(self, text: str):
        if not self.voice_mode_enabled or self._voice_mode_processing or self.is_generating:
            return
        text = (text or "").strip()
        if not text:
            return

        self._voice_mode_processing = True
        if self.continuous_voice_worker:
            self.continuous_voice_worker.pause()

        self.avatar_face.set_emotion("thinking")
        self.voice_mode_hint.setText("Думаю…")
        self.subtitle_label.setText(f"Вы: {text}")
        self.set_status("THINKING")
        self.process_user_input(text)

    @Slot(bool)
    def _on_continuous_listening_state(self, is_listening: bool):
        if not self.voice_mode_enabled:
            return
        if is_listening and not self.is_generating and not self._voice_mode_processing:
            self.avatar_face.set_emotion("neutral")
            self.voice_mode_hint.setText("Говорите… После паузы Nexus ответит")
            self.set_status("LISTENING")
            self.voice_btn.set_recording_state(True)
        elif not is_listening:
            self.voice_btn.set_recording_state(False)

    @Slot(str)
    def _on_tts_started(self, text: str):
        self._stop_wake_word()
        if self.continuous_voice_worker:
            self.continuous_voice_worker.pause()
        if self.quick_launcher is not None:
            self.quick_launcher.update()
        if self.voice_mode_enabled:
            emotion = detect_response_emotion(text)
            self.avatar_face.set_emotion(emotion)
            self.avatar_face.set_talking(True)
            clean = re.sub(r"<[^>]+>", "", text or "").strip()
            if len(clean) > 280:
                clean = clean[:277] + "…"
            self.subtitle_label.setText(clean)
            self.voice_mode_hint.setText(" Nexus говорит…")
            self.set_status("ONLINE")

    @Slot()
    def _on_tts_finished(self):
        if self.quick_launcher is not None:
            self.quick_launcher.update()
        if self.voice_mode_enabled:
            self.avatar_face.set_talking(False)
            self.avatar_face.set_emotion("neutral")
            self.voice_mode_hint.setText("Говорите… После паузы Nexus ответит")
            self._voice_mode_processing = False
            self.set_status("LISTENING")
            self.voice_btn.set_recording_state(False)

    @Slot(str)
    def _on_tts_error(self, message: str):
        self.statusBar().showMessage(f"Silero TTS: {message}", 12000)

    @Slot()
    def _on_tts_queue_idle(self):
        if self.voice_mode_enabled:
            if self.continuous_voice_worker and self.continuous_voice_worker.isRunning():
                self.continuous_voice_worker.resume()
            else:
                self._restart_continuous_voice_worker()
            self.voice_btn.set_recording_state(True)
        elif self._resume_wake_after_agent:
            self._resume_wake_after_agent = False
            self._start_wake_word()

    def open_python_debugger(self, initial_code: str = ""):
        if not initial_code:
            supported_exts = {"py", "js", "ts", "html", "htm", "css", "cs", "cpp", "cc", "cxx", "c", "java", "kt", "kts", "swift", "go", "rs", "php", "rb", "dart", "r", "lua", "pl", "ps1", "sh", "dockerfile", "yml", "yaml"}
            for code, ext in reversed(self.current_code_blocks):
                if code and ext.lower() in supported_exts:
                    initial_code = code
                    break
        dlg = PythonDebuggerDialog(
            initial_code=initial_code,
            preferred_model=self.settings.get("model", "openai/gpt-oss-20b"),
            temperature=self.settings.get("temperature", 70) / 100.0,
            parent=self,
            theme=self.settings.get("theme", "Тёмная"),
        )
        dlg.exec()

    def _resolve_worker_chat(self, sender) -> Optional[str]:
        chat_name = getattr(sender, "chat_name", None) if sender is not None else None
        if sender is None and not chat_name:
            chat_name = getattr(getattr(self, "ai_worker", None), "chat_name", None)
        if chat_name:
            if chat_name not in self.chats_display_text or chat_name not in self.chats_history:
                return None
            return chat_name
        chat_name = self.current_chat
        if chat_name not in self.chats_display_text or chat_name not in self.chats_history:
            return None
        return chat_name

    @Slot(int, str)
    def on_agent_step(self, step_num: int, description: str):
        chat_name = self._resolve_worker_chat(self.sender())
        if chat_name is None:
            return
        step_text = f"* Шаг {step_num}: {description}*"
        messages = self.chats_display_text.get(chat_name, [])
        if messages and (" думает" in messages[-1][1] or " Шаг" in messages[-1][1]):
            messages[-1] = ("assistant", step_text)
        else:
            messages.append(("assistant", step_text))
        if chat_name == self.current_chat:
            self.anim_timer.stop()
            self.reload_chat_ui()

    @Slot(str)
    def on_agent_confirmation_needed(self, description: str):
        """Показывает диалог подтверждения для потенциально опасного действия агента
        и передаёт результат обратно в AgentWorker (который ждёт ответа)."""
        worker = self.sender()
        reply = QMessageBox.question(
            self, " Требуется подтверждение",
            description,
            QMessageBox.Yes | QMessageBox.YesToAll | QMessageBox.No, QMessageBox.No,
        )
        if worker is not None and hasattr(worker, "set_confirmation_result"):
            if reply == QMessageBox.YesToAll:
                worker.permission_mode = "allow_all"
            worker.set_confirmation_result(reply in (QMessageBox.Yes, QMessageBox.YesToAll))

    def show_memory_info(self):
        parts = []
        user_lines = memory_as_prompt_lines(self.user_memory)
        if user_lines:
            parts.append("Общее (во всех чатах):\n" + "\n".join(user_lines))
        else:
            parts.append("Общее (во всех чатах): пока ничего не сохранено.")
        chat_lines = memory_as_prompt_lines(self.chat_memory.get(self.current_chat, {}))
        if chat_lines:
            parts.append("Только в этом чате:\n" + "\n".join(chat_lines))
        else:
            parts.append("Только в этом чате: пока ничего не сохранено. Скажите: «Запомни, что …»")
        QMessageBox.information(self, " Память Nexus", "\n\n".join(parts))

    def clear_memory(self):
        chat_mem = self.chat_memory.get(self.current_chat, {})
        if not self.user_memory and not chat_mem:
            return
        reply = QMessageBox.question(
            self, "Очистить память",
            "Удалить общую информацию о вас и всё, что запомнено в этом чате? Это действие необратимо.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.user_memory.clear()
            self.chat_memory.pop(self.current_chat, None)
            self.last_memory_key.pop(self.current_chat, None)
            self.refresh_system_prompt()
            play_sound("success")

    def take_full_screenshot_action(self):
        try:
            temp_dir = tempfile.gettempdir()
            screen_path = os.path.join(temp_dir, "nexus_full_screen.png")
            pyautogui.screenshot(screen_path)
            self.attached_image_path = screen_path
            self.image_type_hint = "screenshot"
            self.chats_display_text[self.current_chat].append(
                ("user", "Скриншот всего экрана прикреплён для анализа")
            )
            self.reload_chat_ui()
            play_sound("success")
        except Exception as e:
            if DEBUG:
                print(f"[Ошибка скриншота из меню]: {e}")
            play_sound("error")

    def analyze_screen_now(self):
        try:
            temp_dir = tempfile.gettempdir()
            screen_path = os.path.join(temp_dir, "nexus_full_screen.png")
            pyautogui.screenshot(screen_path)
            self.attached_image_path = screen_path
            self.image_type_hint = "screenshot"
            self.process_user_input("Что сейчас происходит на экране? Опиши подробно и по делу.")
        except Exception as e:
            if DEBUG:
                print(f"[Ошибка анализа экрана]: {e}")
            play_sound("error")

    def prepare_conference_reply(self):
        if self.is_generating:
            QMessageBox.information(
                self, "Помощник конференции",
                "Сначала дождитесь завершения текущего ответа.",
            )
            return
        screen_path = None
        try:
            fd, screen_path = tempfile.mkstemp(
                prefix="nexus_conference_", suffix=".png"
            )
            os.close(fd)
            pyautogui.screenshot(screen_path)
        except Exception as exc:
            QMessageBox.warning(
                self, "Помощник конференции",
                f"Не удалось получить снимок экрана: {exc}",
            )
            if screen_path and os.path.exists(screen_path):
                try:
                    os.remove(screen_path)
                except OSError:
                    pass
            return
        self.attached_image_path = screen_path
        self.image_type_hint = "screenshot"
        self.process_user_input(
            "По видимой части экрана определи, идёт ли конференция и есть ли вопрос, "
            "на который мне нужно ответить. Если вопрос виден, предложи короткий и "
            "естественный черновик ответа, который я проверю сам. Не отправляй и не "
            "произноси ответ. Не делай выводов о невидимой части разговора."
        )

    def toggle_screen_watch(self, enabled: bool):
        action = self.sender()
        if not enabled:
            self.screen_watch_active = False
            self.screen_watch_timer.stop()
            self.statusBar().showMessage("Помощник экрана выключен.", 5000)
            if self.quick_launcher is not None:
                self.quick_launcher._refresh_status()
            return

        if ai_client is None:
            QMessageBox.warning(
                self, "Помощник экрана",
                "Сначала настройте ИИ-провайдера. Снимки экрана будут отправляться "
                "выбранной модели для анализа.",
            )
            if isinstance(action, QAction):
                action.blockSignals(True)
                action.setChecked(False)
                action.blockSignals(False)
            return

        reply = QMessageBox.question(
            self,
            "Помощник конференции",
            "Пока режим включён, Nexus будет делать снимок экрана раз в минуту "
            "и отправлять его выбранной ИИ-модели. Микрофон не записывается. "
            "Nexus только покажет черновик ответа — не будет говорить, отправлять "
            "сообщения или нажимать кнопки. Включить?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            if isinstance(action, QAction):
                action.blockSignals(True)
                action.setChecked(False)
                action.blockSignals(False)
            return

        self.screen_watch_active = True
        self.screen_watch_timer.start(60_000)
        self.statusBar().showMessage(
            "Помощник конференции включён: снимок экрана раз в минуту, только черновики."
        )
        if self.quick_launcher is not None:
            self.quick_launcher._refresh_status()
        QTimer.singleShot(0, self._screen_watch_tick)

    def _screen_watch_tick(self):
        if not self.screen_watch_active or self.is_generating:
            return
        worker = self.screen_watch_worker
        if worker is not None and worker.isRunning():
            return

        try:
            fd, screen_path = tempfile.mkstemp(
                prefix="nexus_screen_watch_", suffix=".png"
            )
            os.close(fd)
            pyautogui.screenshot(screen_path)
        except Exception as exc:
            if "screen_path" in locals() and os.path.exists(screen_path):
                try:
                    os.remove(screen_path)
                except OSError:
                    pass
            self.statusBar().showMessage(
                f"Не удалось получить снимок экрана: {exc}", 10000
            )
            return

        self.screen_watch_worker = ScreenWatchWorker(
            screen_path,
            preferred_model=self.settings.get("model"),
            temperature=self.settings.get("temperature", 70) / 100.0,
        )
        self.screen_watch_worker.result_ready.connect(self._on_screen_watch_result)
        self.screen_watch_worker.error.connect(self._on_screen_watch_error)
        self.screen_watch_worker.finished.connect(
            self._on_screen_watch_worker_finished
        )
        self.screen_watch_worker.start()

    @Slot(str)
    def _on_screen_watch_result(self, result: str):
        if not self.screen_watch_active:
            return
        prefix = "WATCH_SUGGESTION:"
        if result == "WATCH_NO_ACTION":
            return
        if not result.startswith(prefix):
            if result:
                self.statusBar().showMessage(
                    "Помощник экрана не смог подготовить черновик ответа.", 8000
                )
            return
        suggestion = result[len(prefix):].strip()
        if not suggestion:
            return
        chat_name = self.current_chat
        if not chat_name:
            return
        display_text = f"👁 Черновик ответа по экрану:\n{suggestion}"
        self.chats_display_text.setdefault(chat_name, []).append(
            ("assistant", display_text)
        )
        self.chats_history.setdefault(
            chat_name, [copy.deepcopy(self.build_system_prompt(chat_name))]
        ).append({"role": "assistant", "content": display_text})
        self.screen_watch_has_suggestion = True
        if chat_name == self.current_chat:
            self.reload_chat_ui()
        self._persist_chat_state()
        self.statusBar().showMessage(
            "Помощник экрана подготовил черновик. Проверьте его в чате.", 15000
        )
        if self.quick_launcher is not None:
            self.quick_launcher._refresh_status()

    @Slot(str)
    def _on_screen_watch_error(self, message: str):
        if self.screen_watch_active:
            self.statusBar().showMessage(
                f"Ошибка помощника экрана: {message}", 12000
            )

    @Slot()
    def _on_screen_watch_worker_finished(self):
        worker = self.sender()
        if worker is self.screen_watch_worker:
            self.screen_watch_worker = None
            worker.deleteLater()

    def _load_saved_reminders(self, saved: list) -> list:
        """Восстанавливает напоминания из nexus_data.json при запуске.
        Разовые напоминания, просроченные более чем на сутки, отбрасываются
        как неактуальные; ежедневные восстанавливаются как есть."""
        restored = []
        now = datetime.datetime.now()
        for r in saved or []:
            if not isinstance(r, dict):
                continue
            if r.get("repeat") == "daily":
                restored.append({"message": r.get("message", ""), "repeat": "daily",
                                 "time": r.get("time"), "last_fired": r.get("last_fired")})
                continue
            due_str = r.get("due")
            try:
                due_dt = datetime.datetime.fromisoformat(due_str) if due_str else None
            except ValueError:
                due_dt = None
            if due_dt is None:
                continue
            if (now - due_dt).total_seconds() > 24 * 3600:
                continue  # слишком старое разовое напоминание — не показываем задним числом
            restored.append({"message": r.get("message", ""), "repeat": None, "due": due_str})
        return restored

    def _persist_reminders(self):
        data = load_app_data()
        data["reminders"] = self.active_reminders
        save_app_data(data)

    def show_reminders_info(self):
        if not self.active_reminders:
            text = ("Активных напоминаний нет.\n\n"
                    "Скажите или напишите, например:\n"
                    "«Напомни через 10 минут доделать проект»\n"
                    "«Напомни в 20:00 позвонить маме»\n"
                    "«Каждый день в 20:00 напоминай заниматься программированием»")
        else:
            lines = []
            now = datetime.datetime.now()
            for r in self.active_reminders:
                if r.get("repeat") == "daily":
                    lines.append(f"• каждый день в {r.get('time')} — {r['message']}")
                else:
                    try:
                        due_dt = datetime.datetime.fromisoformat(r["due"])
                        remaining = max(0, int((due_dt - now).total_seconds()))
                        mins, secs = remaining // 60, remaining % 60
                        lines.append(f"• через {mins} мин {secs} сек — {r['message']}")
                    except Exception:
                        lines.append(f"• {r.get('message', '')}")
            text = "\n".join(lines)
        QMessageBox.information(self, "Напоминания", text)

    def set_reminder(self, seconds: int = None, message: str = "", repeat: str = None, time_str: str = None):
        """Создаёт разовое (seconds) или ежедневное (repeat='daily', time_str='HH:MM') напоминание.
        Хранится в self.active_reminders и сразу сохраняется в nexus_data.json, поэтому
        переживает перезапуск приложения — проверяется периодическим self._reminder_tick()."""
        if repeat == "daily" and time_str:
            entry = {"message": message, "repeat": "daily", "time": time_str, "last_fired": None}
        else:
            due_time = datetime.datetime.now() + datetime.timedelta(seconds=seconds or 0)
            entry = {"message": message, "repeat": None, "due": due_time.isoformat()}
        self.active_reminders.append(entry)
        self._persist_reminders()
        return entry

    def _trigger_reminder(self, entry: dict):
        play_sound("ready")
        QMessageBox.information(self, "Напоминание от Nexus", entry["message"])
        self.tts_worker.say_sentence(f"Напоминаю: {entry['message']}")
        if entry.get("repeat") != "daily" and entry in self.active_reminders:
            self.active_reminders.remove(entry)

    def _reminder_tick(self):
        """Вызывается таймером каждые 15 секунд: проверяет разовые и ежедневные
        напоминания и показывает те, время которых наступило."""
        now = datetime.datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        due_now = []
        for r in list(self.active_reminders):
            try:
                if r.get("repeat") == "daily":
                    time_str = r.get("time") or ""
                    hh, mm = (time_str.split(":") + ["0", "0"])[:2]
                    if now.hour == int(hh) and now.minute == int(mm) and r.get("last_fired") != today_str:
                        r["last_fired"] = today_str
                        due_now.append(r)
                else:
                    due_dt = datetime.datetime.fromisoformat(r["due"])
                    if now >= due_dt:
                        due_now.append(r)
            except Exception:
                continue
        for r in due_now:
            self._trigger_reminder(r)
        if due_now:
            self._persist_reminders()

    def update_thinking_animation(self):
        self.anim_step = (self.anim_step + 1) % 4
        dots = "." * self.anim_step if self.anim_step > 0 else ""
        messages = self.chats_display_text.get(self.current_chat, [])
        if messages and " думает" in messages[-1][1]:
            messages[-1] = ("assistant", f"* думает{dots}*")
            self.reload_chat_ui()

    def _stop_typing_effect(self, finish_immediately: bool = False):
        """Останавливает эффект печати. Если finish_immediately — дописывает весь текст сразу."""
        timer = getattr(self, "_typing_timer", None)
        if timer is not None:
            try:
                timer.stop()
            except Exception:
                pass
            self._typing_timer = None

        state = getattr(self, "_typing_state", None)
        if not state:
            return

        if finish_immediately:
            chat_name = state.get("chat_name")
            full_text = state.get("full_text", "")
            response_text = state.get("response_text", full_text)
            is_system_cmd = state.get("is_system_cmd", False)
            messages = self.chats_display_text.get(chat_name, [])
            if messages and messages[-1][0] == "assistant":
                messages[-1] = ("assistant", full_text)
            if chat_name == self.current_chat:
                self.reload_chat_ui()
            self._typing_state = None
            self._finalize_after_typing(chat_name, response_text, is_system_cmd, full_text)
        else:
            self._typing_state = None

    def _start_typing_effect(self, chat_name: str, full_text: str, response_text: str, is_system_cmd: bool):
        """Показывает ответ с эффектом быстрой печати (как у ChatGPT/Grok), а не целиком сразу."""
        self._stop_typing_effect(finish_immediately=False)

        # Не добавляем искусственную задержку после того, как API уже ответил.
        # Это не меняет скорость самой модели, но убирает лишнее ожидание в интерфейсе.
        think_ms = 1

        self.is_generating = True
        self.set_status("THINKING")
        self.send_btn.setEnabled(True)
        self.voice_btn.setEnabled(False)
        self.input_field.setEnabled(False)

        messages = self.chats_display_text.setdefault(chat_name, [])
        if not messages or messages[-1][0] != "assistant" or " думает" not in str(messages[-1][1]):
            if messages and ((" думает" in str(messages[-1][1])) or (" Шаг" in str(messages[-1][1]))):
                messages[-1] = ("assistant", "")
            else:
                messages.append(("assistant", ""))
        else:
            messages[-1] = ("assistant", "")

        self._typing_state = {
            "chat_name": chat_name,
            "full_text": full_text,
            "response_text": response_text,
            "is_system_cmd": is_system_cmd,
            "pos": 0,
            "chunk": 24,
            # С озвучкой текст показывается сразу, чтобы голос его не обгонял.
            "instant": self.voice_mode_enabled or self.settings.get("voice") not in ("off", "Без озвучки"),
            "started": False,
        }

        self._typing_timer = QTimer(self)
        self._typing_timer.setSingleShot(False)

        def _tick():
            state = getattr(self, "_typing_state", None)
            if not state:
                if self._typing_timer:
                    self._typing_timer.stop()
                return

            if not state.get("started"):
                state["started"] = True
                self.set_status("ONLINE")
                self._typing_timer.setInterval(18)
                state["chunk"] = 10

            chat = state["chat_name"]
            full = state["full_text"]
            pos = state["pos"]
            chunk = state["chunk"]

            remaining = full[pos:]
            if remaining.startswith("```") or "\n```" in full[max(0, pos - 20):pos + 1]:
                chunk = max(chunk, 24)

            if state.get("instant"):
                chunk = len(full)
            new_pos = min(len(full), pos + chunk)
            if new_pos < len(full) and not full.startswith("```", max(0, pos - 3)):
                while new_pos < len(full) and full[new_pos] not in " \n\t.,;:!?)}]":
                    new_pos += 1
                    if new_pos - pos > chunk + 12:
                        break

            state["pos"] = new_pos
            partial = full[:new_pos]
            display = partial + ("▌" if new_pos < len(full) else "")

            msgs = self.chats_display_text.get(chat, [])
            if msgs and msgs[-1][0] == "assistant":
                msgs[-1] = ("assistant", display)
            else:
                msgs.append(("assistant", display))

            if chat == self.current_chat:
                self.reload_chat_ui()

            if new_pos >= len(full):
                self._typing_timer.stop()
                self._typing_timer = None
                if msgs and msgs[-1][0] == "assistant":
                    msgs[-1] = ("assistant", full)
                if chat == self.current_chat:
                    self.reload_chat_ui()
                self._typing_state = None
                self._finalize_after_typing(chat, response_text, is_system_cmd, full)

        self._typing_timer.timeout.connect(_tick)
        self._typing_timer.setInterval(think_ms)
        self._typing_timer.start()
        if chat_name == self.current_chat:
            self.reload_chat_ui()

    def _finalize_after_typing(self, chat_name: str, response_text: str, is_system_cmd: bool, formatted_text: str):
        """Сохранение, звук, TTS и разблокировка UI после окончания печати (или мгновенного ответа)."""
        self.is_generating = False
        self.set_status("ONLINE")
        self.send_btn.setEnabled(True)
        self.voice_btn.setEnabled(True)
        self.input_field.setEnabled(True)
        if self.isActiveWindow():
            self.input_field.setFocus()

        if not is_system_cmd:
            self.chats_history.setdefault(chat_name, []).append(
                {"role": "assistant", "content": response_text}
            )

        self._persist_chat_state()
        quiet_computer_use = bool(
            getattr(self, "_quiet_computer_use_run", False)
            or getattr(self, "computer_use_enabled", False)
        )
        if not quiet_computer_use:
            play_sound("success")

        should_speak = (not quiet_computer_use) and (not is_system_cmd) and (
                self.voice_mode_enabled
                or self.settings.get("voice") not in ("off", "Без озвучки")
        )
        if should_speak:
            clean_speech = re.sub(r'<[^>]+>', '', response_text)
            clean_speech = normalize_tts_text(clean_speech)
            if not clean_speech:
                should_speak = False
        if should_speak:
            if self.voice_mode_enabled:
                emotion = detect_response_emotion(clean_speech)
                self.avatar_face.set_emotion(emotion)
                self.subtitle_label.setText(
                    clean_speech[:280] + ("…" if len(clean_speech) > 280 else "")
                )
            if not self.voice_mode_enabled:
                self._resume_wake_after_agent = True
            # Даём окну отрисовать ответ, затем начинаем говорить.
            QTimer.singleShot(250, lambda text=clean_speech: self.tts_worker.say_sentence(text))
        elif self.voice_mode_enabled:
            self._voice_mode_processing = False
            self.avatar_face.set_emotion("neutral")
            self.voice_mode_hint.setText(" Говорите… После паузы Nexus ответит")
            if self.continuous_voice_worker:
                self.continuous_voice_worker.resume()
            self.set_status("LISTENING")
            self.voice_btn.set_recording_state(True)
        self._quiet_computer_use_run = False
        if (
            not should_speak
            and self._resume_wake_after_agent
            and not self.voice_mode_enabled
        ):
            self._resume_wake_after_agent = False
            self._start_wake_word()

    def process_user_input(self, text: str):
        text = (text or "").strip()
        self.input_field.clear()
        target_chat = self.current_chat
        if not target_chat or target_chat not in self.chats_display_text:
            if self.chats_display_text:
                target_chat = next(iter(self.chats_display_text))
                self.current_chat = target_chat
            else:
                # Если чатов вообще нет — создаём новый (или вызови свой метод создания, например self.create_new_chat())
                target_chat = "Новый чат"
                self.current_chat = target_chat
                self.chats_display_text[target_chat] = []
                self.chats_history[target_chat] = []

        is_first_message = self.is_chat_empty(target_chat)
        full_user_text = text
        had_files = bool(self.attached_files)
        if self.attached_files:
            for info in self.attached_files.values():
                full_user_text += f"\n\n[Файл {info['filename']}]:\n{info['content']}"
            self.attached_files = {}

        image_to_send = self.attached_image_path
        img_hint = self.image_type_hint
        self.attached_image_path = None
        self.image_type_hint = None
        self.attachment_preview.clear()

        text_low = text.lower()
        if re.search(r"(найди|поиск|ищи).{0,40}(в чатах|по чатам|в истории чатов)", text_low):
            q = re.sub(r".*?(?:найди|поиск|ищи)\s*", "", text, flags=re.I).strip()
            q = re.sub(r"\s*(в чатах|по чатам|в истории чатов).*$", "", q, flags=re.I).strip() or text
            hits = semantic_chat_search(q, self.chats_display_text, max_results=8)
            search_reply = format_chat_search_results(hits)
            self._record_local_exchange(target_chat, text, search_reply)
            return
        remind_relative_match = re.search(r"напомни(?:ть)? через (\d+) (секунд\w*|сек|минут\w*|мин|час\w*|ч)\b",
                                          text_low)
        remind_daily_match = re.search(r"кажд(?:ый|ое) день в (\d{1,2}):(\d{2})", text_low)
        remind_at_match = re.search(r"напомни(?:ть)? в (\d{1,2}):(\d{2})", text_low)

        if remind_daily_match:
            hh, mm = int(remind_daily_match.group(1)), int(remind_daily_match.group(2))
            time_str = f"{hh:02d}:{mm:02d}"
            msg_to_remind = re.sub(r"кажд(?:ый|ое) день в \d{1,2}:\d{2}", "", text_low).strip()
            if not msg_to_remind:
                msg_to_remind = "Сделать запланированное"
            self.set_reminder(repeat="daily", time_str=time_str, message=msg_to_remind)
            reply = f"Ежедневное напоминание установлено на {time_str}!"
            self._record_local_exchange(target_chat, text, f"*{reply}*", reply)
            return

        if remind_relative_match:
            val = int(remind_relative_match.group(1))
            unit = remind_relative_match.group(2)
            if "мин" in unit:
                seconds = val * 60
            elif "час" in unit or unit == "ч":
                seconds = val * 3600
            else:
                seconds = val
            msg_to_remind = re.sub(
                r"напомни(?:ть)? через \d+ (секунд\w*|сек|минут\w*|мин|час\w*|ч)\b", "", text_low
            ).strip()
            if not msg_to_remind:
                msg_to_remind = "Сделать запланированное"
            self.set_reminder(seconds=seconds, message=msg_to_remind)
            reply = f"Таймер установлен на {val} {unit}!"
            self._record_local_exchange(target_chat, text, f"*{reply}*", reply)
            return

        if remind_at_match:
            hh, mm = int(remind_at_match.group(1)), int(remind_at_match.group(2))
            target_dt = datetime.datetime.now().replace(hour=hh, minute=mm, second=0, microsecond=0)
            if target_dt <= datetime.datetime.now():
                target_dt += datetime.timedelta(days=1)
            seconds = int((target_dt - datetime.datetime.now()).total_seconds())
            msg_to_remind = re.sub(r"напомни(?:ть)? в \d{1,2}:\d{2}", "", text_low).strip()
            if not msg_to_remind:
                msg_to_remind = "Сделать запланированное"
            self.set_reminder(seconds=seconds, message=msg_to_remind)
            reply = f"Напоминание установлено на {hh:02d}:{mm:02d}!"
            self._record_local_exchange(target_chat, text, f"*{reply}*", reply)
            return

        display_text = text if text else ("[Отправлено изображение]" if image_to_send else (
            "[Отправлены файлы]" if had_files else "[Отправлен файл]"))
        self.chats_display_text[target_chat].append(("user", display_text))
        if target_chat == self.current_chat:
            self.reload_chat_ui()

        self.chats_history.setdefault(
            target_chat, [copy.deepcopy(self.system_prompt)]
        ).append({"role": "user", "content": full_user_text})
        self._persist_chat_state()

        if is_first_message and target_chat.startswith("Новый чат"):
            title_text = text if text else "Анализ изображения"
            self.title_worker = TitleGeneratorWorker(target_chat, title_text)
            self.title_worker.title_ready.connect(self.on_title_ready)
            self.title_worker.start()

        # Используем вручную выбранный профиль либо подбираем подходящий для
        # этой задачи, не меняя постоянный активный скилл пользователя.
        augmented_text = full_user_text
        self._request_skill_ids = []
        if (getattr(self, 'skill_manager', None) and self.skill_manager.is_active()
                and getattr(self, '_skill_chat', None) == target_chat):
            self._request_skill_ids = [skill.id for skill in self.skill_manager.active_skills]
            augmented_text = self.skill_manager.build_augmented_prompt(full_user_text)
        elif text:
            self._request_skill_ids = suggest_skills(full_user_text, limit=3)
            selected_skills = [SKILLS.get(skill_id) for skill_id in self._request_skill_ids]
            selected_skills = [skill for skill in selected_skills if skill]
            if selected_skills:
                augmented_text = "\n\n".join(skill.format_task(full_user_text) for skill in selected_skills)
                orchestration = SkillOrchestrator(SKILLS).plan(full_user_text, self._request_skill_ids)
                phase_summary = " → ".join(phase["phase"] for phase in orchestration["phases"][:8])
                if phase_summary:
                    augmented_text += "\n\n[ПЛАН КООРДИНАЦИИ]\n" + phase_summary

        self._start_ai_generation(target_chat, augmented_text, image_to_send, img_hint)

    @Slot(str)
    def _on_agent_edit_requested(self, context: str):
        """Пользователь нажал 'Правки' во время работы агента."""
        try:
            # (inlined) from nexus_agent_core import EditRequestDialog
            dlg = EditRequestDialog(context, self)
            if dlg.exec() == QDialog.Accepted:
                edit_text = dlg.get_edit()
                if edit_text and hasattr(self, 'ai_worker'):
                    self.ai_worker.submit_edit(edit_text)
            else:
                # Отмена = продолжить без правок
                if hasattr(self, 'ai_worker'):
                    self.ai_worker.submit_edit("")
        except ImportError:
            pass

    def _start_ai_generation(self, target_chat: str, full_user_text: str,
                             image_to_send: str = None, img_hint: str = None):
        """Общий запуск воркера (AIWorker/AgentWorker) — используется и для обычной отправки, и для регенерации."""
        self.is_generating = True
        request_skill_ids = list(getattr(self, "_request_skill_ids", []))
        request_skills = [SKILLS.get(skill_id) for skill_id in request_skill_ids]
        request_skills = [skill for skill in request_skills if skill]
        skill_requires_tools = any(skill.capability_ids for skill in request_skills)
        desktop_action_request = any(skill.id == "desktop_automation" for skill in request_skills)
        # Просьба что-то сделать на компьютере включает агента без переключателей.
        pc_request = bool(re.match(
            r"\s*(пожалуйста[, ]+)?(открой|закрой|запусти|установи|удали|переименуй|перемести|"
            r"скачай|нажми|выключи|включи|найди (файл|папку)|создай папку|выполни команду)",
            full_user_text.lower()))
        # «Сделай одно, а потом другое» тоже выполняет агент: обычный чат делает только один шаг.
        text_lower = full_user_text.lower()
        pc_request = pc_request or bool(
            re.search(r"\b(потом|затем|после этого|а после|а также|и ещ[её])\b", text_lower)
            and re.search(r"\b(открой|закрой|запусти|создай|сделай|напиши|найди|скачай|удали|"
                          r"перемести|переименуй|сохрани|установи|отправь)", text_lower))
        agent_when = self.settings.get("agent_when", "auto")
        if agent_when == "never":
            pc_request = skill_requires_tools = False
        elif agent_when == "always":
            pc_request = True
        desktop_action_request = desktop_action_request or pc_request
        use_agent_runtime = bool(
            self.agent_mode_enabled or skill_requires_tools or pc_request) and not image_to_send
        self._quiet_computer_use_run = bool((self.computer_use_enabled or skill_requires_tools) and not image_to_send)
        self._request_skill_ids = []
        self.voice_btn.setEnabled(False)
        self.input_field.setEnabled(False)
        self.send_btn.setEnabled(True)
        self.set_status("EXECUTING" if use_agent_runtime else "THINKING")

        self.anim_step = 1
        self.chats_display_text[target_chat].append(("assistant", "* думает.*"))
        self.anim_timer.start(500)
        if target_chat == self.current_chat:
            self.reload_chat_ui()

        # System prompt не считается частью лимита истории.
        prepared_history = self.prepare_chat_history(
            self.chats_history[target_chat], chat_name=target_chat
        )
        system_msg = prepared_history[0]
        dialogue = prepared_history[1:]
        max_dialogue = max(1, MAX_HISTORY - 1)
        if len(dialogue) > max_dialogue:
            dialogue = dialogue[-max_dialogue:]
        prepared_history = [system_msg] + dialogue

        self.ai_worker = None
        if use_agent_runtime:
            try:
                # (inlined) from nexus_agent_core import NexusAgentWorker
                request_skill_manager = getattr(self, "skill_manager", None)
                if not request_skill_manager or not request_skill_manager.is_active():
                    request_skill_manager = ActiveSkillManager(SKILLS)
                    if request_skill_ids:
                        request_skill_manager.activate_many(request_skill_ids)
                self.ai_worker = NexusAgentWorker(
                    user_input=full_user_text,
                    messages_history=prepared_history,
                    skill_manager=request_skill_manager,
                    preferred_model=self.settings.get("model", "openai/gpt-oss-20b"),
                    temperature=self.settings.get("temperature", 70) / 100.0,
                )
                self.ai_worker.permission_mode = self.settings["permission_mode"]
                self.ai_worker.reasoning_effort = self.settings.get("reasoning_effort", "low")
                # quiet_mode = только файлы без мыши. Если пользователь явно
                # просит desktop/Computer Use — курсор и действия включены.
                self.ai_worker.quiet_mode = bool(
                    not desktop_action_request
                    and not self.agent_mode_enabled
                    and self.computer_use_enabled
                    and skill_requires_tools
                )
                # Курсор всегда подключаем при работе агента — чтобы было видно
                cursor = getattr(self, '_jarvis_cursor', None)
                if cursor is not None:
                    self.ai_worker.cursor_show_cb = cursor.show_label
                    self.ai_worker.cursor_hide_cb = cursor.hide_cursor
                    self.ai_worker.cursor_move_cb = lambda x, y, lbl="": cursor.show_at(x, y, lbl)
                    try:
                        cursor.show_label("AGENT")
                    except Exception:
                        pass
            except ImportError:
                # fallback на оригинальный AgentWorker
                self.ai_worker = AgentWorker(
                    user_input=full_user_text,
                    messages_history=prepared_history,
                    preferred_model=self.settings.get("model", "openai/gpt-oss-20b"),
                    temperature=self.settings.get("temperature", 70) / 100.0,
                )
                self.ai_worker.permission_mode = self.settings["permission_mode"]
                self.ai_worker.reasoning_effort = self.settings.get("reasoning_effort", "low")
                self.ai_worker.quiet_mode = False
                cursor = getattr(self, '_jarvis_cursor', None)
                if cursor is not None:
                    self.ai_worker.cursor_show_cb = cursor.show_label
                    self.ai_worker.cursor_hide_cb = cursor.hide_cursor
                    self.ai_worker.cursor_move_cb = lambda x, y, lbl="": cursor.show_at(x, y, lbl)
            self.ai_worker.plugin_settings = get_plugin_settings(self.settings)
            if hasattr(self.ai_worker, "_executor"):
                self.ai_worker._executor.app_settings = self.settings
            self.ai_worker.step_update.connect(self.on_agent_step)
            self.ai_worker.confirmation_needed.connect(self.on_agent_confirmation_needed)
            if hasattr(self, "agent_stop_btn"):
                self.agent_stop_btn.start_blinking()
        else:
            self.ai_worker = AIWorker(
                user_input=full_user_text,
                messages_history=prepared_history,
                image_path=image_to_send,
                image_type_hint=img_hint,
                preferred_model=self.settings.get("model", "openai/gpt-oss-20b"),
                temperature=self.settings.get("temperature", 70) / 100.0,
                reasoning_effort=self.settings.get("reasoning_effort", "low"),
                web_search_enabled=self.settings.get("web_search_enabled", True),
            )
            self.ai_worker.permission_mode = self.settings["permission_mode"]
            self.ai_worker.confirmation_needed.connect(self.on_agent_confirmation_needed)
        self.ai_worker.chat_name = target_chat
        self.ai_worker.finished_response.connect(self.on_ai_finished)
        self.ai_worker.start()

    def regenerate_response(self):
        if self.is_generating:
            QMessageBox.information(self, "Nexus", "Дождитесь завершения текущей генерации.")
            return
        chat_name = self.current_chat
        history = self.chats_history.get(chat_name, [])
        display = self.chats_display_text.get(chat_name, [])
        if not history or history[-1].get("role") != "assistant":
            return
        if not display or display[-1][0] != "assistant":
            return
        last_user_content = ""
        for msg in reversed(history[:-1]):
            if msg.get("role") == "user":
                last_user_content = msg.get("content", "")
                break
        history.pop()
        display.pop()
        self.reload_chat_ui()
        self._start_ai_generation(chat_name, last_user_content)

    @Slot(str, str)
    def on_title_ready(self, old_name: str, new_title: str):
        if old_name not in self.chats_history or not new_title:
            return
        final_title = new_title
        c = 1
        while final_title in self.chats_history and final_title != old_name:
            c += 1
            final_title = f"{new_title} ({c})"
        self._rename_chat_key(old_name, final_title)
        self.refresh_chat_list(select_chat=self.current_chat)

    @Slot(str, bool)
    def on_ai_finished(self, response_text: str, is_system_cmd: bool):
        chat_name = self._resolve_worker_chat(self.sender())
        if chat_name is None:
            return
        is_visible = chat_name == self.current_chat

        # Скрываем рычаг остановки агента при любом завершении
        if hasattr(self, "agent_stop_btn"):
            self.agent_stop_btn.stop_blinking()

        if is_visible:
            self.anim_timer.stop()

        # UI разблокируем только после печати / мгновенного показа (см. _finalize_after_typing).

        messages = self.chats_display_text.get(chat_name, [])
        if messages and (" думает" in messages[-1][1] or " Шаг" in messages[-1][1]):
            messages.pop()

        if response_text in ("SHUTDOWNCONFIRM::", "RESTARTCONFIRM::"):
            is_restart = response_text.startswith("RESTART")
            action_word = "перезагрузить" if is_restart else "выключить"
            reply = QMessageBox.question(
                self, "Подтверждение",
                f"Nexus хочет {action_word} компьютер через 5 секунд. Продолжить?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                action = "restart" if is_restart else "shutdown"
                if schedule_power_action(action):
                    formatted_text = (
                        f"*Компьютер будет {'перезагружен' if is_restart else 'выключен'}.*"
                    )
                else:
                    formatted_text = "*ОС не разрешила выполнить действие. Проверьте права пользователя.*"
            else:
                formatted_text = "*Действие отменено пользователем.*"
            self.chats_display_text[chat_name].append(("assistant", formatted_text))
            if is_visible:
                self.reload_chat_ui()
            self._finalize_after_typing(chat_name, response_text, True, formatted_text)
            return

        if response_text.startswith("MEMSAVEGLOBAL::"):
            parts = response_text.split("::")
            if len(parts) < 4:
                formatted_text = "Не удалось сохранить запись: команда памяти сформирована неверно."
            elif parts[1] in MEMORY_CATEGORIES:
                category, key, value = parts[1], parts[2], "::".join(parts[3:])
                self.user_memory = memory_set(
                    self.user_memory, key, value, category=category
                )
                self.refresh_system_prompt()
                formatted_text = f"* Записал в общую память [{category}]: {key} — {value}*"
            else:
                key, value = parts[1], "::".join(parts[2:])
                self.user_memory = memory_set(
                    self.user_memory, key, value, category="fact"
                )
                self.refresh_system_prompt()
                formatted_text = f"* Записал в общую память: {key} — {value}*"
        elif response_text.startswith("MEMSAVE::"):
            parts = response_text.split("::")
            # MEMSAVE::key::value  or MEMSAVE::category::key::value
            if len(parts) >= 4 and parts[1] in MEMORY_CATEGORIES:
                _, category, key, value = parts[0], parts[1], parts[2], "::".join(parts[3:])
            else:
                category, key, value = "fact", parts[1], "::".join(parts[2:])
            self.chat_memory[chat_name] = memory_set(
                self.chat_memory.get(chat_name, {}), key, value, category=category
            )
            self.last_memory_key[chat_name] = key
            self.refresh_system_prompt(chat_name)
            formatted_text = f"* Запомнил в этом чате [{category}]: {key} — {value}*"
        elif response_text.startswith("MEMFORGET::"):
            key = response_text.split("::", 1)[1].strip()
            chat_mem, match_key = memory_forget(self.chat_memory.get(chat_name, {}), key)
            self.chat_memory[chat_name] = chat_mem
            if match_key:
                if self.last_memory_key.get(chat_name) == match_key:
                    self.last_memory_key.pop(chat_name, None)
                self.refresh_system_prompt(chat_name)
                formatted_text = f"* Забыл в этом чате: {match_key}*"
            else:
                self.user_memory, match_key = memory_forget(self.user_memory, key)
                if match_key:
                    self.refresh_system_prompt()
                    formatted_text = f"* Забыл: {match_key}*"
                else:
                    formatted_text = f"* Не нашёл в памяти: {key}*"
        elif response_text == "MEMFORGETLAST::":
            last_key = self.last_memory_key.get(chat_name)
            chat_mem = normalize_memory_store(self.chat_memory.get(chat_name, {}))
            if last_key and last_key in chat_mem:
                chat_mem.pop(last_key, None)
                self.chat_memory[chat_name] = chat_mem
                self.last_memory_key.pop(chat_name, None)
                self.refresh_system_prompt(chat_name)
                formatted_text = f"* Забыл последнее сохранённое: {last_key}*"
            else:
                formatted_text = "* Не помню, что забывать — в этом чате ничего не было сохранено недавно.*"
        elif response_text.startswith("VOLUME::"):
            direction = response_text.split("::", 1)[1].strip()
            self.adjust_volume(direction)
            labels = {"up": "Громкость увеличена", "down": "Громкость уменьшена", "mute": "Звук выключен"}
            formatted_text = f"* {labels.get(direction, 'Готово')}*"
        elif response_text.startswith(FILE_ATTACHMENT_PREFIX):
            # Не показываем внутренний путь: reload_chat_ui отрисует карточку файла.
            formatted_text = response_text
            is_system_cmd = True
        elif is_system_cmd:
            formatted_text = f"* {response_text}*"
        else:
            # Некоторые API возвращают переносы строк как буквальные символы \n.
            # Преобразуем их в реальные переносы, чтобы в чате не отображалось «\n2».
            formatted_text = (
                response_text
                .replace("\\r\\n", "\n")
                .replace("\\n", "\n")
                .replace("\\r", "\n")
            )

        # Быстрый интерфейс Nexus: не задерживаем готовый ответ искусственной
        # анимацией печати. Время ответа теперь определяется моделью и сетью,
        # а полученный текст отображается сразу.
        use_typing = False

        if use_typing:
            self._start_typing_effect(chat_name, formatted_text, response_text, is_system_cmd)
        else:
            self.chats_display_text[chat_name].append(("assistant", formatted_text))
            if is_visible:
                self.reload_chat_ui()
            self._finalize_after_typing(chat_name, response_text, is_system_cmd, formatted_text)

    @Slot()
    def handle_image_gen(self, initial_prompt: str = ""):
        """Открывает диалог генерации изображений."""
        dlg = ImageGenDialog(
            settings=self.settings,
            initial_prompt=initial_prompt,
            parent=self,
        )
        dlg.image_ready.connect(self._on_image_generated)
        dlg.exec()

    @Slot(str, str)
    def _on_image_generated(self, path: str, prompt: str):
        """Вставляет сгенерированное изображение в чат."""
        if not path or not os.path.isfile(path):
            return
        # Добавляем запрос пользователя
        user_msg = f"{prompt}" if prompt else "Сгенерировать изображение"
        self.chats_display_text[self.current_chat].append(("user", user_msg))
        self.chats_history[self.current_chat].append({"role": "user", "content": user_msg})
        # Добавляем ответ-изображение
        marker = make_image_gen_marker(path, prompt)
        self.chats_display_text[self.current_chat].append(("assistant", marker))
        self.chats_history[self.current_chat].append({"role": "assistant", "content": f"[Изображение создано: {os.path.basename(path)}]"})
        self.reload_chat_ui()
        self.save_app_data()
        play_sound("success")

    def handle_send(self):
        if self.is_generating:
            if hasattr(self, "ai_worker") and self.ai_worker.isRunning():
                self.ai_worker.stop()
            self.anim_timer.stop()
            if getattr(self, "_typing_timer", None) is not None:
                self._stop_typing_effect(finish_immediately=True)
                return
            self.on_ai_finished("Генерация остановлена.", True)
            return

        text = self.input_field.text().strip()
        # Автоопределение запроса на генерацию изображения
        if text and is_image_gen_request(text):
            self.input_field.clear()
            self.handle_image_gen(initial_prompt=text)
            return
        if text or self.attached_files or self.attached_image_path:
            self.process_user_input(text)

    @Slot()
    def handle_voice(self):
        if self.speech_worker and self.speech_worker.isRunning():
            self.speech_worker.stop_recording()
            self.voice_btn.set_recording_state(False)
            self.set_status("ONLINE")
            self._start_wake_word()
            return

        # При ручном запуске голосового ввода wake listener тоже должен
        # освободить микрофон.
        self._stop_wake_word()

        self.voice_btn.set_recording_state(True)
        self.set_status("LISTENING")
        play_sound("ready")
        self.speech_worker = SpeechWorker()
        self.speech_worker.text_recognized.connect(self.on_voice_recognized)
        self.speech_worker.volume_level.connect(self.voice_btn.update_waves)
        self.speech_worker.start()

    @Slot(str)
    def on_voice_recognized(self, text: str):
        self._ptt_active = False
        self._ptt_worker = None
        self.voice_btn.set_recording_state(False)
        self._start_wake_word()

        if text.strip():
            self.input_field.setText(text)
            self.process_user_input(text)
        else:
            self.set_status("ONLINE")
            play_sound("error")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        ok_any = False
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if self._attach_path(file_path):
                ok_any = True
        if ok_any:
            play_sound("success")



if _QT:
    try:
        from PySide6.QtWidgets import (
            QDialog, QVBoxLayout, QHBoxLayout, QLabel,
            QPushButton, QTextEdit,
        )
        from PySide6.QtCore import Qt

        class EditRequestDialog(NexusDialog):
            """Всплывает когда пользователь нажал «Правки» во время работы агента."""

            def __init__(self, context: str = "", parent=None):
                super().__init__(parent)
                self.setWindowTitle("Правки для Nexus Agent")
                self.setWindowFlags(
                    Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint
                )
                self.resize(480, 200)
                self.setStyleSheet("""
                    QDialog { background: #060d18; color: #b8d8ea; border: 1px solid #00aacc; }
                    QLabel { color: #00d4ff; font-size: 13px; letter-spacing: 1px; }
                    QTextEdit {
                        background: #091525; color: #e8f4fd; border: 1px solid #0d4060;
                        border-radius: 4px; padding: 8px; font-size: 14px;
                    }
                    QTextEdit:focus { border-color: #00d4ff; }
                    QPushButton {
                        background: #0a1828; color: #7ab8d4; border: 1px solid #0d4060;
                        border-radius: 4px; padding: 7px 14px; font-size: 13px;
                    }
                    QPushButton:hover { border-color: #00d4ff; color: #00d4ff; }
                    QPushButton#send {
                        background: rgba(0,80,140,160); color: #00d4ff;
                        border: 1px solid #00d4ff; font-weight: 700;
                    }
                """)
                layout = QVBoxLayout(self)
                layout.setSpacing(10)
                layout.addWidget(QLabel("ПРАВКИ ДЛЯ АГЕНТА"))
                if context:
                    ctx_lbl = QLabel(context[:100])
                    ctx_lbl.setStyleSheet("color: #3a6a80; font-size: 12px;")
                    layout.addWidget(ctx_lbl)
                self._edit = QTextEdit()
                self._edit.setPlaceholderText("Опиши что изменить…")
                self._edit.setFixedHeight(70)
                layout.addWidget(self._edit)
                btn_row = QHBoxLayout()
                btn_row.addStretch()
                cancel = QPushButton("Отмена")
                cancel.clicked.connect(self.reject)
                btn_row.addWidget(cancel)
                send = QPushButton("⚡  Отправить правку")
                send.setObjectName("send")
                send.clicked.connect(self.accept)
                btn_row.addWidget(send)
                layout.addLayout(btn_row)

            def get_edit(self) -> str:
                return self._edit.toPlainText().strip()

    except ImportError:
        pass



# Explicit module dependencies for static analysis and direct imports.
from . import ai as _ai_module
from .messengers import MessengerPanel, start_bridges
from .keypool import PoolClient, load_pool
from .animations import crossfade, install_animations
from .ai import (
    AIWorker,
    AI_PROVIDERS,
    ImageGenWorker,
    OpenAICompatClient,
    TitleGeneratorWorker,
    _close_ai_client,
    check_ai_connection,
    clean_api_key,
    detect_provider_by_key,
    detect_response_emotion,
    fetch_ai_models,
    is_image_gen_request,
    make_image_gen_marker,
    mask_secrets,
    parse_image_gen_marker,
    render_chat_markdown,
    resolve_ai_config,
)
from .computer_use import (
    open_local_path,
    play_sound,
    schedule_power_action,
)
from .core import (
    AgentWorker,
    AutoDebugWorker,
    NexusAgentWorker,
    PythonDebugWorker,
    normalize_permission_mode,
)
from .memory import (
    MEMORY_CATEGORIES,
    format_chat_search_results,
    memory_as_prompt_lines,
    memory_flat_view,
    memory_forget,
    memory_set,
    normalize_memory_store,
    semantic_chat_search,
)
from .skills import (
    ActiveSkillManager,
    SKILLS,
    Skill,
    SkillOrchestrator,
    SkillRegistry,
    get_plugin_settings,
    read_file_content_full,
    suggest_skills,
)
from .storage import (
    EXTERNAL_PLUGINS_DIR,
    list_plugin_catalog,
    load_app_data,
    persist_custom_skill_registry,
    save_app_data,
)
from .voice import (
    ContinuousVoiceWorker,
    ScreenWatchWorker,
    SpeechWorker,
    TTSWorker,
    VoskWakeWorker,
    find_piper_executable,
    find_piper_model,
    find_vosk_model,
    normalize_tts_text,
)
from .ui_mods import install
install(globals())
