"""Process inspector and incident investigation dialogs."""
from __future__ import annotations
import time

import psutil
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from ..core import report
from ..core.rule_engine import RULE_EXPLANATIONS
from . import theme as T


def _safe(fn, default="restricted"):
    try:
        return fn()
    except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError):
        return default


class ProcessDialog(QDialog):
    def __init__(self, pid, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Process {pid}"); self.resize(560, 360)
        lay = QVBoxLayout(self); form = QFormLayout(); lay.addLayout(form)
        try:
            p = psutil.Process(pid)
        except psutil.NoSuchProcess:
            lay.addWidget(QLabel("This process has already exited.")); return
        parent_name = _safe(lambda: psutil.Process(p.ppid()).name(), "?")
        rows = [
            ("Name", _safe(p.name)), ("PID / Parent", f"{pid}  /  {p.ppid()} ({parent_name})"),
            ("State", _safe(p.status)), ("User", _safe(p.username)), ("Executable", _safe(p.exe)),
            ("Command line", " ".join(_safe(p.cmdline, ["restricted"]))[:300]),
            ("Started", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(_safe(p.create_time, 0)))),
            ("Threads", _safe(p.num_threads)),
            ("Memory (RSS)", f"{_safe(lambda: p.memory_info().rss / 1048576, 0):.1f} MB"),
            ("Open files", _safe(lambda: len(p.open_files()))),
            ("Children", _safe(lambda: len(p.children()))),
        ]
        for k, v in rows:
            label = QLabel(str(v)); label.setWordWrap(True); label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            form.addRow(QLabel(f"<span style='color:{T.MUTED}'>{k}</span>"), label)
        note = QLabel("Fields marked 'restricted' need more privileges. NEXUS TRACE runs as a normal user on purpose (least privilege).")
        note.setWordWrap(True); note.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        lay.addWidget(note)


class InvestigationDialog(QDialog):
    """Shows what happened around an alert (or any event): +/- 15 seconds of activity."""
    def __init__(self, db, ts, event_id=None, alert=None, parent=None, window=15):
        super().__init__(parent)
        self.db, self.alert, self.changed = db, alert, False
        self.setWindowTitle("Investigation"); self.resize(900, 560)
        lay = QVBoxLayout(self)
        if alert:
            col = T.SEV_COLORS.get(alert["severity"], T.CYAN)
            head = QLabel(f"<span style='color:{col};font-weight:700'>{alert['severity'].upper()}</span> &nbsp; "
                          f"<span style='font-size:16px;font-weight:700'>{alert['rule']}</span><br>{alert['message']}")
            why = QLabel(RULE_EXPLANATIONS.get(alert["rule"], ""))
        else:
            head = QLabel(f"<span style='font-size:16px;font-weight:700'>Event context</span><br>{time.strftime('%H:%M:%S', time.localtime(ts))}")
            why = QLabel("Everything that happened within 15 seconds of this event.")
        head.setWordWrap(True); why.setWordWrap(True); why.setStyleSheet(f"color:{T.MUTED};")
        lay.addWidget(head); lay.addWidget(why)

        events = db.events_between(ts - window, ts + window)
        t = QTableWidget(len(events), 4); t.setHorizontalHeaderLabels(["Offset", "Type", "Source", "Details"])
        t.setEditTriggers(QAbstractItemView.NoEditTriggers); t.horizontalHeader().setStretchLastSection(True)
        t.verticalHeader().hide()
        for i, e in enumerate(events):
            vals = (f"{e['timestamp'] - ts:+.1f}s", T.TYPE_LABELS.get(e["type"], e["type"]), e["source"], e["summary"])
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v); it.setForeground(QColor(T.TYPE_COLORS.get(e["type"], T.TEXT)))
                if e["id"] == event_id:
                    it.setBackground(QColor(T.PANEL2))
                t.setItem(i, j, it)
        t.resizeColumnsToContents(); t.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(t, 1)
        self.note = None
        if alert:
            lay.addWidget(QLabel("Analyst note (saved with the alert and included in reports)"))
            self.note = QPlainTextEdit(alert.get("note") or ""); self.note.setMaximumHeight(70)
            self.note.setPlaceholderText("What did you find? Was this you, or something unexpected?")
            lay.addWidget(self.note)

        row = QHBoxLayout(); row.addStretch()
        if alert:
            b = QPushButton("Mark as reviewed"); b.clicked.connect(self._review); row.addWidget(b)
            e = QPushButton("Export incident report"); e.setObjectName("primary"); e.clicked.connect(self._export); row.addWidget(e)
        c = QPushButton("Close"); c.clicked.connect(self.accept); row.addWidget(c)
        lay.addLayout(row)

    def _save_note(self):
        if self.alert and self.note is not None and self.note.toPlainText() != (self.alert.get("note") or ""):
            self.db.set_alert_note(self.alert["id"], self.note.toPlainText().strip())
            self.alert["note"] = self.note.toPlainText().strip(); self.changed = True

    def done(self, r):
        self._save_note()
        super().done(r)

    def _review(self):
        self._save_note(); self.db.mark_alert_reviewed(self.alert["id"]); self.changed = True; self.accept()

    def _export(self):
        self._save_note()
        path, _ = QFileDialog.getSaveFileName(self, "Save incident report", f"incident_{int(self.alert['timestamp'])}.html", "HTML (*.html)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(report.build_incident_html(self.db, self.db.get_alert(self.alert['id'])))
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        from .. import __version__
        self.setWindowTitle("About NEXUS TRACE"); self.resize(520, 380)
        lay = QVBoxLayout(self)
        lbl = QLabel(
            f"<div style='font-size:24px;font-weight:800;color:{T.CYAN}'>◉ NEXUS TRACE <span style='font-size:13px;color:{T.MUTED}'>v{__version__}</span></div>"
            f"<p>Real-time Linux system activity monitoring and security event investigation tool.</p>"
            f"<p>It watches processes, resources, network ports and file changes, stores everything in a local SQLite "
            f"database, and applies configurable rules to flag unusual combinations of activity for you to investigate.</p>"
            f"<p><b>Six core functions:</b> process monitoring, resource monitoring, file activity monitoring, event timeline and database, "
            f"rule based alerts, investigation and reporting.</p>"
            f"<p style='color:{T.MUTED}'>Built for an Operating Systems course. Demonstrates /proc, inotify, process and resource "
            f"management, least-privilege access and event logging.<br>Python, PySide6, psutil, watchdog, SQLite.</p>"
            f"<p style='color:{T.AMBER}'>A monitoring aid, not an antivirus or a guaranteed malware detector. Use it only on systems "
            f"you own or have permission to monitor.</p>")
        lbl.setWordWrap(True); lbl.setTextFormat(Qt.RichText)
        lay.addWidget(lbl); lay.addStretch()
        b = QPushButton("Close"); b.clicked.connect(self.accept); lay.addWidget(b, alignment=Qt.AlignRight)


class ShortcutsDialog(QDialog):
    ROWS = [("Ctrl+1 ... 7", "Switch page"), ("Ctrl+T", "Toggle dark and light theme"), ("Ctrl+D", "Run demo scenario"),
            ("Ctrl+E", "Export report"), ("Ctrl+,", "Settings"), ("F5", "Refresh now"), ("F1", "This help"), ("Ctrl+Q", "Quit")]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Keyboard shortcuts"); self.resize(380, 300)
        lay = QVBoxLayout(self); form = QFormLayout(); lay.addLayout(form)
        for k, v in self.ROWS:
            form.addRow(QLabel(f"<b style='color:{T.CYAN}'>{k}</b>"), QLabel(v))
        b = QPushButton("Close"); b.clicked.connect(self.accept); lay.addWidget(b, alignment=Qt.AlignRight)
