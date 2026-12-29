"""Composition root for NEXUS; legacy startup remains supported."""
from __future__ import annotations
import sys
from . import lifecycle

def create_application():
    from .. import config, ui
    app = config.QApplication(sys.argv)
    ui.apply_jarvis_theme(app)
    window = ui.NexusWindow()
    return app, window

def run() -> int:
    app, window = create_application()
    return lifecycle.run_qt_application(app, window)
