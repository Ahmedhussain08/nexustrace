"""Settings: General, Detection rules, Monitoring. Saved to settings.json and applied live."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
                               QListWidget, QPlainTextEdit, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget, QScrollArea)

from ..core.rule_engine import RULE_CLASSES
from ..core.settings import DEFAULTS
from . import theme as T

# rule name -> [(key, label, min, max, suffix)]
PARAMS = {
    "high_cpu": [("threshold", "limit", 30, 100, " %")],
    "high_memory": [("threshold", "limit", 30, 100, " %")],
    "process_then_file_change": [("window", "window", 1, 60, " s")],
    "mass_file_deletion": [("count", "files", 3, 500, ""), ("window", "within", 1, 120, " s")],
    "process_spawn_burst": [("count", "processes", 5, 500, ""), ("window", "within", 1, 60, " s")],
}


def _lines(widget: QPlainTextEdit):
    return [ln.strip() for ln in widget.toPlainText().splitlines() if ln.strip()]


class SettingsDialog(QDialog):
    def __init__(self, runtime, parent=None, start_tab=0):
        super().__init__(parent)
        self.rt, self.s = runtime, runtime.settings
        self.setWindowTitle("Settings"); self.resize(780, 620)
        self.theme_changed = False
        lay = QVBoxLayout(self)
        tabs = QTabWidget(); lay.addWidget(tabs, 1)
        tabs.addTab(self._general(), "General"); tabs.addTab(self._rules(), "Detection rules"); tabs.addTab(self._monitoring(), "Monitoring")
        tabs.setCurrentIndex(start_tab)
        row = QHBoxLayout()
        reset = QPushButton("Reset rules to defaults"); reset.clicked.connect(self._reset_rules)
        cancel, save = QPushButton("Cancel"), QPushButton("Save"); save.setObjectName("primary")
        cancel.clicked.connect(self.reject); save.clicked.connect(self.accept)
        row.addWidget(reset); row.addStretch(); row.addWidget(cancel); row.addWidget(save)
        lay.addLayout(row)

    # ---- tabs
    def _general(self):
        w = QWidget(); f = QFormLayout(w); f.setContentsMargins(20, 20, 20, 20); f.setVerticalSpacing(14)
        self.theme = QComboBox(); self.theme.addItem("Dark", "dark"); self.theme.addItem("Light", "light")
        self.theme.setCurrentIndex(0 if self.s.get("theme") == "dark" else 1)
        self.sound = QCheckBox("Play a sound on high severity alerts"); self.sound.setChecked(self.s.get("sound", True))
        self.notify = QCheckBox("Desktop notification when an alert fires and the window is in the background"); self.notify.setChecked(self.s.get("notifications", True))
        self.conns = QCheckBox("Record every new outbound network connection as an event (can be noisy)"); self.conns.setChecked(self.s.get("monitor_connections", False))
        self.retention = QSpinBox(); self.retention.setRange(1, 720); self.retention.setSuffix(" hours"); self.retention.setValue(int(self.s.get("retention_hours", 24)))
        f.addRow("Theme", self.theme); f.addRow("", self.sound); f.addRow("", self.notify); f.addRow("", self.conns)
        f.addRow("Keep resource samples for", self.retention)
        note = QLabel("Other events and all alerts are kept until you delete the database. Resource samples are pruned to keep it small.")
        note.setWordWrap(True); note.setStyleSheet(f"color:{T.MUTED};"); f.addRow("", note)
        return w

    def _rules(self):
        inner = QWidget(); g = QGridLayout(inner); g.setContentsMargins(16, 16, 16, 16); g.setVerticalSpacing(12)
        self.rule_widgets = {}
        for i, cls in enumerate(RULE_CLASSES):
            cfg = self.s.rule(cls.name)
            chk = QCheckBox(); chk.setChecked(cfg.get("enabled", True))
            lbl = QLabel(f"<b>{cls.title}</b><br><span style='color:{T.MUTED}'>{cls.description}</span>"); lbl.setWordWrap(True)
            g.addWidget(chk, i, 0, Qt.AlignTop); g.addWidget(lbl, i, 1)
            spins = {}
            box = QHBoxLayout()
            for key, label, lo, hi, suf in PARAMS.get(cls.name, []):
                sp = QSpinBox(); sp.setRange(lo, hi); sp.setSuffix(suf); sp.setValue(int(cfg.get(key, DEFAULTS["rules"][cls.name].get(key, lo))))
                box.addWidget(QLabel(label)); box.addWidget(sp); spins[key] = sp
            box.addStretch()
            holder = QWidget(); holder.setLayout(box); g.addWidget(holder, i, 2)
            self.rule_widgets[cls.name] = (chk, spins)
        g.setColumnStretch(1, 1)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(inner); sc.setFrameShape(QScrollArea.NoFrame); sc.viewport().setAutoFillBackground(False)
        return sc

    def _monitoring(self):
        w = QWidget(); l = QVBoxLayout(w); l.setContentsMargins(20, 16, 20, 16)
        l.addWidget(QLabel("<b>Watched folders</b> (recursive)"))
        self.folders = QListWidget(); self.folders.addItems(self.s.get("watch_dirs", [])); self.folders.setMaximumHeight(110)
        r = QHBoxLayout(); add, rem = QPushButton("Add folder..."), QPushButton("Remove selected")
        add.clicked.connect(self._add_folder); rem.clicked.connect(lambda: [self.folders.takeItem(self.folders.row(i)) for i in self.folders.selectedItems()])
        r.addWidget(add); r.addWidget(rem); r.addStretch()
        l.addWidget(self.folders); l.addLayout(r)
        self.ignore = self._lines_box(l, "Ignore patterns (one per line, wildcards allowed). Matching files produce no events.", self.s.get("ignore_patterns", []))
        self.sens = self._lines_box(l, "Sensitive location patterns (one per line). A change in a matching path raises a high severity alert.", self.s.get("sensitive_patterns", []))
        self.temp = self._lines_box(l, "Temporary folders. A program started from one of these raises a high severity alert.", self.s.get("temp_exec_dirs", []))
        return w

    def _lines_box(self, layout, title, items):
        lab = QLabel(f"<b>{title.split('.')[0]}.</b> <span style='color:{T.MUTED}'>{'.'.join(title.split('.')[1:]).strip()}</span>"); lab.setWordWrap(True)
        box = QPlainTextEdit("\n".join(items)); box.setMaximumHeight(84)
        layout.addWidget(lab); layout.addWidget(box)
        return box

    def _add_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Choose a folder to watch")
        if d and d not in [self.folders.item(i).text() for i in range(self.folders.count())]:
            self.folders.addItem(d)

    def _reset_rules(self):
        for name, (chk, spins) in self.rule_widgets.items():
            d = DEFAULTS["rules"][name]
            chk.setChecked(d.get("enabled", True))
            for k, sp in spins.items():
                sp.setValue(int(d[k]))

    # ---- apply
    def accept(self):
        s = self.s
        new_theme = self.theme.currentData()
        self.theme_changed = new_theme != s.get("theme", "dark")
        s.set("theme", new_theme, save=False)
        s.set("sound", self.sound.isChecked(), save=False); s.set("notifications", self.notify.isChecked(), save=False)
        s.set("monitor_connections", self.conns.isChecked(), save=False); s.set("retention_hours", self.retention.value(), save=False)
        s.set("watch_dirs", [self.folders.item(i).text() for i in range(self.folders.count())], save=False)
        s.set("ignore_patterns", _lines(self.ignore), save=False); s.set("sensitive_patterns", _lines(self.sens), save=False)
        s.set("temp_exec_dirs", _lines(self.temp), save=False)
        for name, (chk, spins) in self.rule_widgets.items():
            s.set_rule(name, save=False, enabled=chk.isChecked(), **{k: sp.value() for k, sp in spins.items()})
        s.save()
        self.rt.reload()
        super().accept()
