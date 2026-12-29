"""Qt application lifecycle helpers."""
from __future__ import annotations
import sys
from typing import Any

def run_qt_application(app: Any, window: Any) -> int:
    """Show the main window and enter the Qt event loop."""
    window.show()
    return int(app.exec())
