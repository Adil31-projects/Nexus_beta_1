"""Application entry point for the modular Nexus package."""

from __future__ import annotations

import ctypes
import platform
import sys

from . import config, ui


def main() -> None:
    if platform.system() == "Windows":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "nexus.ai.assistant.1.5"
            )
        except Exception:
            pass

    app = config.QApplication(sys.argv)
    ui.apply_jarvis_theme(app)
    window = ui.NexusWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
