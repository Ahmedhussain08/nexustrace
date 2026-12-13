"""Starts the desktop app: settings, runtime, Qt application, single instance lock."""
from __future__ import annotations
import sys
from pathlib import Path

from .. import paths
from ..core.runtime import Runtime
from ..core.settings import Settings
from ..utils.sound import AlertSound


def run_gui() -> int:
    from PySide6.QtCore import QLockFile
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox

    from . import theme
    from .app import AppController
    from .main_window import Bridge

    settings = Settings(paths.settings_path())
    theme.set_theme(settings.get("theme", "dark"))
    app = QApplication(sys.argv)
    app.setApplicationName("NEXUS TRACE"); app.setStyle("Fusion"); app.setStyleSheet(theme.QSS)
    icon = Path(__file__).resolve().parent.parent / "resources" / "nexus_trace.svg"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))

    lock = QLockFile(str(paths.data_dir() / "gui.lock"))
    paths.data_dir().mkdir(parents=True, exist_ok=True)
    if not lock.tryLock(200):
        QMessageBox.warning(None, "NEXUS TRACE", "NEXUS TRACE is already running.")
        return 1

    rt = Runtime(settings)
    bridge = Bridge()
    rt.handler.on_event.append(bridge.event.emit)
    rt.handler.on_alert.append(bridge.alert.emit)
    rt.start()
    ctl = AppController(app, rt, bridge, AlertSound(settings.get("sound", True)))
    ctl.show()
    code = app.exec()
    rt.close()
    lock.unlock()
    return code
