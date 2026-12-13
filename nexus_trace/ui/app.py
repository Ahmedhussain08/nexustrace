"""Owns the main window. Switching theme rebuilds the window (all colours are applied at construction),
carrying over the selected page, geometry and chart history."""
from __future__ import annotations

from PySide6.QtCore import QTimer

from . import theme
from .main_window import MainWindow


class AppController:
    def __init__(self, app, runtime, bridge, sound):
        self.app, self.rt, self.bridge, self.sound = app, runtime, bridge, sound
        self.win = None

    def show(self):
        self.win = self._make()
        self.win.show()

    def _make(self):
        w = MainWindow(self.rt, self.bridge, self.sound)
        w.theme_requested.connect(lambda name: QTimer.singleShot(0, lambda: self.switch_theme(name)))
        return w

    def switch_theme(self, name):
        old = self.win
        geo, page = old.geometry(), old.nav.currentRow()
        self.rt.settings.set("theme", name)
        theme.set_theme(name)
        self.app.setStyleSheet(theme.QSS)
        new = self._make()
        new.setGeometry(geo); new.nav.setCurrentRow(page)
        for dst, src in zip(new.overview.chart.data, old.overview.chart.data):
            dst.extend(src)
        new.show()
        self.win = new
        old.detach(); old.close(); old.deleteLater()
