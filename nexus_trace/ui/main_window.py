"""Main window: header with live status and threat level, menu bar, sidebar, six pages, status bar, toast alerts."""
from __future__ import annotations
import platform
import time

from PySide6.QtCore import QObject, QUrl, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QListWidget, QMainWindow, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import __version__, paths
from ..core.threat import threat_level
from ..monitors.process_monitor import list_processes
from ..utils import notify
from ..utils.demo import run_demo
from . import theme as T
from .dialogs import AboutDialog, ShortcutsDialog
from .pages import AlertsPage, FilesPage, NetworkPage, OverviewPage, ProcessesPage, ReportsPage, TimelinePage
from .settings_dialog import SettingsDialog
from .widgets import Toast

PAGES = [("Overview", "◉"), ("Processes", "⚙"), ("Files", "▦"), ("Network", "⇄"), ("Timeline", "≣"), ("Alerts", "⚠"), ("Reports", "▤")]
FILES_INDEX, NETWORK_INDEX, ALERTS_INDEX, REPORTS_INDEX = 2, 3, 5, 6


class Bridge(QObject):
    """Moves events from worker threads to the GUI thread safely."""
    event = Signal(object)
    alert = Signal(object)
    demo_done = Signal()


class MainWindow(QMainWindow):
    theme_requested = Signal(str)

    def __init__(self, runtime, bridge: Bridge, sound):
        super().__init__()
        self.setWindowTitle("NEXUS TRACE")
        self.resize(1360, 840); self.setMinimumSize(1120, 720)
        self.rt, self.db, self.fm, self.settings = runtime, runtime.db, runtime.files, runtime.settings
        self.bridge, self.sound, self.started = bridge, sound, time.time()

        self.overview = OverviewPage(runtime)
        self.procs, self.files, self.network, self.timeline = ProcessesPage(), FilesPage(runtime), NetworkPage(), TimelinePage(self.db)
        self.alerts, self.reports = AlertsPage(runtime), ReportsPage(self.db)
        self.pages = [self.overview, self.procs, self.files, self.network, self.timeline, self.alerts, self.reports]
        self.names = [n for n, _ in PAGES]

        root = QWidget(); v = QVBoxLayout(root); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        v.addWidget(self._header())
        body = QHBoxLayout(); body.setSpacing(0)
        self.nav = QListWidget(); self.nav.setObjectName("nav"); self.nav.setFixedWidth(200)
        self.stack = QStackedWidget()
        for (name, icon), page in zip(PAGES, self.pages):
            self.nav.addItem(f"{icon}   {name}"); self.stack.addWidget(page)
        self.nav.currentRowChanged.connect(self._page)
        self.nav.setCurrentRow(0)
        body.addWidget(self.nav); body.addWidget(self.stack, 1)
        v.addLayout(body, 1)
        self.setCentralWidget(root)
        self._menus()

        self.status_label = QLabel(); self.status_label.setStyleSheet(f"color:{T.MUTED}; padding:0 10px;")
        self.statusBar().addWidget(self.status_label, 1)
        self.statusBar().setStyleSheet(f"QStatusBar {{ background:{T.PANEL}; border-top:1px solid {T.BORDER}; }}")

        self.toast = Toast(root)
        bridge.event.connect(self.overview.on_event); bridge.event.connect(self.network.on_event)
        bridge.alert.connect(self._on_alert); bridge.demo_done.connect(self._demo_finished)
        self.alerts.changed.connect(self._refresh_status)
        self.alerts.configure_requested.connect(lambda: self.open_settings(1))

        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(2000)
        self.pulse = QTimer(self); self.pulse.timeout.connect(self._pulse); self.pulse.start(800); self._on = True
        self._tick()

    # ------------------------------------------------------------------ header and menus
    def _header(self):
        h = QFrame(); h.setObjectName("header"); h.setFixedHeight(66)
        lay = QHBoxLayout(h); lay.setContentsMargins(22, 0, 22, 0)
        logo = QLabel(f"<span style='color:{T.CYAN};font-size:22px;font-weight:800'>◉ NEXUS</span>"
                      f"<span style='font-size:22px;font-weight:300'> TRACE</span><br>"
                      f"<span style='color:{T.MUTED};font-size:11px'>Linux activity and security event investigation</span>")
        self.live = QLabel("● LIVE"); self.live.setStyleSheet(f"color:{T.GREEN}; font-weight:700;")
        self.host = QLabel(); self.host.setStyleSheet(f"color:{T.MUTED};")
        self.badge = QLabel("CALM"); self.badge.setAlignment(Qt.AlignCenter); self.badge.setFixedSize(130, 34)
        self.demo_btn = QPushButton("▶  Run demo scenario"); self.demo_btn.setObjectName("primary")
        self.demo_btn.setToolTip("Safely triggers five rules: CPU spike, new process then file change, mass deletion, sensitive folder, temp-folder program, new port.")
        self.demo_btn.clicked.connect(self._run_demo)
        self.sound_btn = QPushButton(); self.sound_btn.setObjectName("ghost"); self.sound_btn.setCheckable(True)
        self.sound_btn.setChecked(self.sound.enabled); self.sound_btn.toggled.connect(self._toggle_sound); self._sound_label()
        self.theme_btn = QPushButton("Light theme" if T.NAME == "dark" else "Dark theme"); self.theme_btn.setObjectName("ghost")
        self.theme_btn.clicked.connect(self.toggle_theme)
        lay.addWidget(logo); lay.addSpacing(24); lay.addWidget(self.live); lay.addSpacing(16); lay.addWidget(self.host)
        lay.addStretch(); lay.addWidget(self.sound_btn); lay.addWidget(self.theme_btn); lay.addSpacing(10)
        lay.addWidget(self.badge); lay.addSpacing(14); lay.addWidget(self.demo_btn)
        return h

    def _action(self, menu, text, slot, shortcut=None):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.triggered.connect(slot)
        menu.addAction(a)
        return a

    def _menus(self):
        mb = self.menuBar()
        f = mb.addMenu("&File")
        self._action(f, "Export report (HTML)...", lambda: self.reports.export_html(), "Ctrl+E")
        self._action(f, "Export events (CSV)...", lambda: self.reports.export_csv())
        f.addSeparator()
        self._action(f, "Open log file", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.log_path()))))
        f.addSeparator()
        self._action(f, "Quit", QApplication.instance().quit, "Ctrl+Q")
        v = mb.addMenu("&View")
        for i, (name, _icon) in enumerate(PAGES):
            self._action(v, name, lambda _=False, i=i: self.nav.setCurrentRow(i), f"Ctrl+{i + 1}")
        v.addSeparator()
        self._action(v, "Toggle dark / light theme", self.toggle_theme, "Ctrl+T")
        self._action(v, "Refresh now", self._tick, "F5")
        t = mb.addMenu("&Tools")
        self._action(t, "Run demo scenario", self._run_demo, "Ctrl+D")
        self._action(t, "Mark all alerts reviewed", self._review_all)
        t.addSeparator()
        self._action(t, "Settings...", lambda: self.open_settings(0), "Ctrl+,")
        h = mb.addMenu("&Help")
        self._action(h, "Keyboard shortcuts", lambda: ShortcutsDialog(self).exec(), "F1")
        self._action(h, "About NEXUS TRACE", lambda: AboutDialog(self).exec())

    # ------------------------------------------------------------------ actions
    def toggle_theme(self):
        self.theme_requested.emit("light" if T.NAME == "dark" else "dark")

    def open_settings(self, tab=0):
        dlg = SettingsDialog(self.rt, self, tab)
        if dlg.exec():
            self.sound.enabled = self.settings.get("sound", True)
            self.sound_btn.blockSignals(True); self.sound_btn.setChecked(self.sound.enabled); self.sound_btn.blockSignals(False); self._sound_label()
            self.files.refresh_folders(); self.alerts.refresh_rules()
            self.toast.pop("Settings saved and applied.", T.GREEN)
            if dlg.theme_changed:
                self.theme_requested.emit(self.settings.get("theme", "dark"))

    def _review_all(self):
        self.db.mark_all_reviewed(); self.alerts.refresh(); self._refresh_status()

    def _sound_label(self):
        self.sound_btn.setText("Sound: on" if self.sound_btn.isChecked() else "Sound: off")

    def _toggle_sound(self, on):
        self.sound.enabled = on; self.settings.set("sound", on); self._sound_label()
        if on:
            self.sound.play(force=True)

    def detach(self):
        """Disconnect from shared signals before this window is replaced (theme switch)."""
        for sig, slot in ((self.bridge.event, self.overview.on_event), (self.bridge.event, self.network.on_event),
                          (self.bridge.alert, self._on_alert), (self.bridge.demo_done, self._demo_finished)):
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self.timer.stop(); self.pulse.stop()

    def _page(self, i):
        self.stack.setCurrentIndex(i)
        if i == NETWORK_INDEX:
            self.network.refresh()
        elif i == REPORTS_INDEX:
            self.reports.refresh()
        elif i == FILES_INDEX:
            self.files.refresh()

    def _pulse(self):
        self._on = not self._on
        self.live.setStyleSheet(f"color:{T.GREEN if self._on else T.DIM}; font-weight:700;")

    # ------------------------------------------------------------------ demo
    def _run_demo(self):
        self.demo_btn.setEnabled(False); self.demo_btn.setText("Running demo...")
        self.toast.pop("Demo started. Watch the Overview feed and the Alerts page for the next 15 seconds.", T.CYAN)
        if not run_demo(self.fm, on_done=self.bridge.demo_done.emit):
            self.demo_btn.setEnabled(True); self.demo_btn.setText("▶  Run demo scenario")

    def _demo_finished(self):
        self.demo_btn.setEnabled(True); self.demo_btn.setText("▶  Run demo scenario")
        self.files.refresh_folders(); self._refresh_status()
        self.toast.pop("Demo finished. Open the Alerts page and investigate what was caught.", T.GREEN)

    # ------------------------------------------------------------------ alerts and status
    def _on_alert(self, a):
        self.overview.on_alert(a)
        if a.severity == "high":
            self.sound.play()
        if self.settings.get("notifications", True) and not self.isActiveWindow():
            notify.send(f"NEXUS TRACE: {a.severity.upper()} {a.rule}", a.message, "critical" if a.severity == "high" else "normal")
        self.toast.pop(f"<b>{a.severity.upper()}  {a.rule}</b><br>{a.message}", T.SEV_COLORS.get(a.severity, T.RED))
        self.alerts.refresh(); self._refresh_status()

    def _refresh_status(self):
        score, level = threat_level(self.db)
        col = T.LEVEL_COLORS[level]
        self.badge.setText(f"● {level}")
        self.badge.setStyleSheet(f"color:{col}; border:1px solid {col}; border-radius:12px; padding:6px; font-weight:700;")
        unrev = sum(1 for a in self.db.query_alerts(limit=500) if not a["reviewed"])
        self.nav.item(ALERTS_INDEX).setText("⚠   Alerts" + (f"  ({unrev})" if unrev else ""))
        return score, level

    def _tick(self):
        rows = list_processes()
        threat = self._refresh_status()
        self.overview.tick(rows, threat)
        self.procs.refresh(rows)
        self.timeline.tick()
        if self.stack.currentIndex() == NETWORK_INDEX:
            self.network.refresh()
        elif self.stack.currentIndex() == FILES_INDEX:
            self.files.refresh()
        up = int((time.time() - self.started) / 60)
        self.host.setText(f"{platform.node()}   |   uptime {up}m")
        st = self.db.stats()
        size = st["bytes"] / 1048576
        self.status_label.setText(
            f"Monitors {self.rt.running_monitors()}/{len(self.rt.monitors)} running     |     "
            f"{self.rt.handler.events_total} events, {self.rt.handler.alerts_total} alerts this session     |     "
            f"database {st['events']} events, {size:.1f} MB     |     v{__version__}")
