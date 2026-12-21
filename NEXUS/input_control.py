"""Low-latency desktop input helpers with PyAutoGUI fail-safe retained."""
from __future__ import annotations
import re
import threading
_lock = threading.RLock()

def configure(pyautogui_module):
    pyautogui_module.PAUSE = 0
    pyautogui_module.MINIMUM_DURATION = 0
    pyautogui_module.MINIMUM_SLEEP = 0
    pyautogui_module.FAILSAFE = True

def move(pyautogui_module, x, y):
    with _lock:
        pyautogui_module.moveTo(int(x), int(y), duration=0)

def click(pyautogui_module, x, y, button="left", double=False):
    if button not in {"left", "right", "middle"}:
        raise ValueError("Недопустимая кнопка мыши.")
    with _lock:
        pyautogui_module.click(int(x), int(y), clicks=2 if double else 1, interval=0, button=button)

def hotkey(pyautogui_module, keys):
    parts = [x.strip().lower() for x in re.split(r"[+,\\s]+", keys) if x.strip()]
    if not parts or len(parts) > 4 or any(not re.fullmatch(r"[a-z0-9_]+", x) for x in parts):
        raise ValueError("Некорректная комбинация клавиш.")
    with _lock:
        pyautogui_module.hotkey(*parts)

def type_text(pyautogui_module, text):
    import pyperclip
    with _lock:
        old = None
        try: old = pyperclip.paste()
        except Exception: pass
        pyperclip.copy(str(text))
        pyautogui_module.hotkey("ctrl", "v")
        if old is not None:
            pyperclip.copy(old)
