"""Low-latency desktop input helpers with PyAutoGUI fail-safe retained."""
from __future__ import annotations
import re
import sys
import threading
_lock = threading.RLock()

def configure(pyautogui_module):
    pyautogui_module.PAUSE = 0
    pyautogui_module.MINIMUM_DURATION = 0
    pyautogui_module.MINIMUM_SLEEP = 0
    pyautogui_module.FAILSAFE = True

_target = None  # окно, по которому ИИ кликнул последним

def _post_click(x, y, button, double):
    global _target
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    point = wintypes.POINT(x, y)
    hwnd = user32.WindowFromPoint(point)
    if not hwnd:
        raise RuntimeError("Под курсором ИИ нет окна.")
    user32.ScreenToClient(wintypes.HWND(hwnd), ctypes.byref(point))
    pos = (point.y << 16) | (point.x & 0xFFFF)
    down, flag = {"left": (0x201, 1), "right": (0x204, 2), "middle": (0x207, 16)}[button]
    messages = [(down, flag), (down + 1, 0)]
    if double:
        messages += [(down + 2, flag), (down + 1, 0)]
    for message, state in messages:
        user32.PostMessageW(hwnd, message, state, pos)
    _target = hwnd

def post_text(text):
    """Печатает в окно ИИ, не трогая фокус пользователя."""
    if sys.platform != "win32" or not _target:
        return False
    import ctypes
    data = str(text).replace("\n", "\r").encode("utf-16-le")
    for i in range(0, len(data), 2):
        ctypes.windll.user32.PostMessageW(ctypes.c_void_p(_target), 0x102, int.from_bytes(data[i:i+2], "little"), 0)
    return True

def move(pyautogui_module, x, y):
    if sys.platform == "win32":
        return
    with _lock:
        pyautogui_module.moveTo(int(x), int(y), duration=0)

def click(pyautogui_module, x, y, button="left", double=False):
    if button not in {"left", "right", "middle"}:
        raise ValueError("Недопустимая кнопка мыши.")
    if sys.platform == "win32":
        return _post_click(int(x), int(y), button, double)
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
