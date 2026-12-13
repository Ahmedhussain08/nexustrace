"""The five pages: Overview, Processes, Timeline, Alerts, Reports."""
from __future__ import annotations
import os
import time
from collections import deque

from PySide6.QtCore import QDateTime, QUrl, Qt, Signal
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDateTimeEdit, QFileDialog, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from ..core import report
from ..core.event import EventType
from . import theme as T
from ..monitors.network_monitor import list_connections
from .dialogs import InvestigationDialog, ProcessDialog
from .widgets import BarDelegate, KpiCard, LineChart, StackedBars, TopBars, card


def fmt_ts(ts):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))


def make_table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setAlternatingRowColors(True)
    t.verticalHeader().hide()
    t.setShowGrid(False)
    t.horizontalHeader().setStretchLastSection(True)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return t


def cell(value, color=None, numeric=False, bold=False):
    it = QTableWidgetItem()
    it.setData(Qt.DisplayRole, value if numeric else str(value))
    if color:
        it.setForeground(QColor(color))
    if bold:
        f = it.font(); f.setBold(True); it.setFont(f)
    return it


# --------------------------------------------------------------------------- Overview
class OverviewPage(QWidget):
    def __init__(self, runtime):
        super().__init__()
        self.rt, self.db, self.fm, self.stamps = runtime, runtime.db, runtime.files, deque()
        g = QGridLayout(self); g.setSpacing(14); g.setContentsMargins(18, 16, 18, 16)
        self.k_cpu, self.k_ram = KpiCard("CPU", T.CYAN), KpiCard("MEMORY", T.VIOLET)
        self.k_proc, self.k_rate = KpiCard("PROCESSES", T.GREEN), KpiCard("EVENTS / MIN", T.AMBER)
        self.k_net, self.k_threat = KpiCard("NETWORK", T.BLUE), KpiCard("THREAT LEVEL", T.GREEN)
        for i, k in enumerate((self.k_cpu, self.k_ram, self.k_proc, self.k_net, self.k_rate, self.k_threat)):
            g.addWidget(k, 0, i)
        self.chart = LineChart([("CPU", T.CYAN), ("RAM", T.VIOLET)])
        self.top = TopBars()
        self.bars = StackedBars([("proc", "Processes", T.GREEN), ("file", "File changes", T.CYAN), ("del", "Deletions", T.RED)])
        self.feed = QListWidget(); self.feed.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        g.addWidget(card("Live CPU and memory", self.chart), 1, 0, 1, 4)
        g.addWidget(card("Top processes by CPU", self.top), 1, 4, 1, 2)
        g.addWidget(card("Activity, last 30 minutes", self.bars), 2, 0, 1, 4)
        g.addWidget(card("Live feed", self.feed), 2, 4, 1, 2)

        for c in range(6):
            g.setColumnStretch(c, 1)
        g.setRowStretch(1, 3); g.setRowStretch(2, 3)

    def on_event(self, e):
        if e.type == EventType.RESOURCE_SAMPLE:
            d = e.details
            self.chart.push([d["cpu_percent"], d["mem_percent"]])
            self.k_cpu.set(f"{d['cpu_percent']:.0f}%", f"load {d.get('load1', 0)}")
            self.k_ram.set(f"{d['mem_percent']:.0f}%", f"{d['mem_used_mb']} / {d['mem_total_mb']} MB")
            self.k_net.set(f"↓{d.get('net_recv_kbps', 0):.0f}  ↑{d.get('net_sent_kbps', 0):.0f}", "KB/s")
            return
        self.stamps.append(time.time())
        self.add_feed(f"{time.strftime('%H:%M:%S')}  {T.TYPE_ICONS.get(e.type, '·')}  {T.TYPE_LABELS.get(e.type, e.type)}  {e.summary()}",
                      T.TYPE_COLORS.get(e.type, T.TEXT))

    def on_alert(self, a):
        self.add_feed(f"{time.strftime('%H:%M:%S')}  ⚠  ALERT {a.rule}: {a.message}", T.SEV_COLORS.get(a.severity, T.RED), bold=True)

    def add_feed(self, text, color, bold=False):
        it = QListWidgetItem(text); it.setForeground(QColor(color))
        if bold:
            f = it.font(); f.setBold(True); it.setFont(f)
        self.feed.insertItem(0, it)
        while self.feed.count() > 150:
            self.feed.takeItem(self.feed.count() - 1)

    def tick(self, rows, threat):
        now = time.time()
        while self.stamps and now - self.stamps[0] > 60:
            self.stamps.popleft()
        self.k_proc.set(len(rows), "running now")
        self.k_rate.set(len(self.stamps), "process, file, network")
        score, level = threat
        self.k_threat.set(level, f"score {score}", T.LEVEL_COLORS[level])
        user = [r for r in rows if r["ppid"] != 2 and r["pid"] != 2]
        top = sorted(user, key=lambda r: r["cpu"], reverse=True)
        self.top.set_rows([(r["name"], r["cpu"], r["mem"]) for r in top])
        counts = self.db.event_counts_by_minute(30)
        out = []
        for ago in range(29, -1, -1):
            c = counts.get(ago, {})
            out.append({"proc": c.get("process_start", 0) + c.get("process_exit", 0),
                        "file": c.get("file_created", 0) + c.get("file_modified", 0) + c.get("file_moved", 0),
                        "del": c.get("file_deleted", 0)})
        self.bars.set_rows(out)


# --------------------------------------------------------------------------- Processes
def kernel_thread_pids(rows):
    """PID 2 (kthreadd) and everything below it."""
    kids = {}
    for r in rows:
        kids.setdefault(r["ppid"], []).append(r["pid"])
    out, stack = set(), [2]
    while stack:
        pid = stack.pop()
        if pid in out:
            continue
        out.add(pid); stack.extend(kids.get(pid, []))
    return out


class ProcessesPage(QWidget):
    COLS = ["PID", "Name", "State", "User", "CPU %", "Memory %"]

    def __init__(self):
        super().__init__()
        self.first_seen, self.baseline, self.collapsed, self.last_rows = {}, None, set(), []
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 16, 18, 16)
        top = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Filter by name, user or PID...")
        self.tree_cb = QCheckBox("Tree view"); self.hide_kernel = QCheckBox("Hide kernel threads"); self.hide_kernel.setChecked(True)
        self.count = QLabel(); self.count.setStyleSheet(f"color:{T.MUTED};")
        top.addWidget(self.search, 1); top.addWidget(self.tree_cb); top.addWidget(self.hide_kernel); top.addWidget(self.count)

        self.table = make_table(self.COLS)
        self.table.setItemDelegateForColumn(4, BarDelegate(self.table, 100)); self.table.setItemDelegateForColumn(5, BarDelegate(self.table, 30))
        self.table.cellDoubleClicked.connect(self._inspect)
        for col, wd in ((0, 80), (1, 260), (2, 110), (3, 130), (4, 190)):
            self.table.setColumnWidth(col, wd)
        self.table.sortByColumn(4, Qt.DescendingOrder)

        self.tree = QTreeWidget(); self.tree.setColumnCount(5)
        self.tree.setHeaderLabels(["Process", "PID", "State", "CPU %", "Memory %"])
        self.tree.setAlternatingRowColors(True); self.tree.setUniformRowHeights(True)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.setItemDelegateForColumn(3, BarDelegate(self.tree, 100)); self.tree.setItemDelegateForColumn(4, BarDelegate(self.tree, 30))
        for col, wd in ((0, 340), (1, 80), (2, 110), (3, 190)):
            self.tree.setColumnWidth(col, wd)
        self.tree.itemDoubleClicked.connect(lambda it, _c: self._open_pid(it.data(1, Qt.DisplayRole)))
        self.tree.itemCollapsed.connect(lambda it: self.collapsed.add(it.data(1, Qt.DisplayRole)))
        self.tree.itemExpanded.connect(lambda it: self.collapsed.discard(it.data(1, Qt.DisplayRole)))

        self.stack = QStackedWidget(); self.stack.addWidget(self.table); self.stack.addWidget(self.tree)
        hint = QLabel("Double click a process to inspect it. Green rows started in the last 15 seconds. Tree view shows which process started which.")
        hint.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        lay.addLayout(top); lay.addWidget(self.stack, 1); lay.addWidget(hint)
        self.search.textChanged.connect(lambda: self.refresh(self.last_rows))
        self.hide_kernel.toggled.connect(lambda: self.refresh(self.last_rows))
        self.tree_cb.toggled.connect(lambda on: (self.stack.setCurrentIndex(1 if on else 0), self.refresh(self.last_rows)))

    def _fresh(self, pid, now):
        return pid in self.first_seen and now - self.first_seen[pid] < 15

    def refresh(self, rows):
        self.last_rows = rows
        now = time.time()
        pids = {r["pid"] for r in rows}
        if self.baseline is None:
            self.baseline = set(pids)
        for pid in pids:
            if pid not in self.baseline:
                self.first_seen.setdefault(pid, now)
        if self.hide_kernel.isChecked():
            kt = kernel_thread_pids(rows)
            rows = [r for r in rows if r["pid"] not in kt]
        if self.tree_cb.isChecked():
            self._refresh_tree(rows, now)
        else:
            self._refresh_table(rows, now)

    def _match(self, r, q):
        return q in f"{r['pid']} {r['name']} {r['user']}".lower()

    def _refresh_table(self, rows, now):
        q = self.search.text().lower()
        rows = [r for r in rows if not q or self._match(r, q)]
        self.count.setText(f"{len(rows)} processes")
        self.table.setSortingEnabled(False); self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            fresh = self._fresh(r["pid"], now)
            items = [cell(r["pid"], numeric=True), cell(r["name"], T.GREEN if fresh else None, bold=fresh), cell(r["status"]),
                     cell(r["user"]), cell(round(r["cpu"], 1), numeric=True), cell(round(r["mem"], 1), numeric=True)]
            for j, it in enumerate(items):
                if fresh:
                    it.setBackground(QColor(T.FRESH))
                self.table.setItem(i, j, it)
        self.table.setSortingEnabled(True)

    def _refresh_tree(self, rows, now):
        q = self.search.text().lower()
        by_pid = {r["pid"]: r for r in rows}
        keep = None
        if q:                                   # keep matches and all their ancestors
            keep = set()
            for r in rows:
                if self._match(r, q):
                    pid = r["pid"]
                    while pid in by_pid and pid not in keep:
                        keep.add(pid); pid = by_pid[pid]["ppid"]
        kids, roots = {}, []
        for r in sorted(rows, key=lambda r: r["pid"]):
            if keep is not None and r["pid"] not in keep:
                continue
            if r["ppid"] in by_pid and r["ppid"] != r["pid"]:
                kids.setdefault(r["ppid"], []).append(r)
            else:
                roots.append(r)
        self.count.setText(f"{sum(1 for r in rows if keep is None or r['pid'] in keep)} processes")
        self.tree.blockSignals(True); self.tree.setUpdatesEnabled(False); self.tree.clear()

        def add(parent, r):
            it = QTreeWidgetItem(parent)
            fresh = self._fresh(r["pid"], now)
            it.setText(0, r["name"])
            it.setData(1, Qt.DisplayRole, r["pid"]); it.setText(2, r["status"])
            it.setData(3, Qt.DisplayRole, round(r["cpu"], 1)); it.setData(4, Qt.DisplayRole, round(r["mem"], 1))
            if fresh:
                f = it.font(0); f.setBold(True); it.setFont(0, f); it.setForeground(0, QColor(T.GREEN))
                for c in range(5):
                    it.setBackground(c, QColor(T.FRESH))
            for child in kids.get(r["pid"], []):
                add(it, child)
            it.setExpanded(r["pid"] not in self.collapsed)

        for r in roots:
            add(self.tree, r)
        self.tree.setUpdatesEnabled(True); self.tree.blockSignals(False)

    def _inspect(self, row, _c):
        self._open_pid(int(self.table.item(row, 0).data(Qt.DisplayRole)))

    def _open_pid(self, pid):
        ProcessDialog(int(pid), self).exec()


# --------------------------------------------------------------------------- Files
class FilesPage(QWidget):
    """File activity monitor: watched folders, live counters and the recent file events."""
    WINDOW = 600   # seconds covered by the counters

    def __init__(self, runtime):
        super().__init__()
        self.rt, self.db, self.fm, self.rows = runtime, runtime.db, runtime.files, []
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 16, 18, 16)
        kp = QHBoxLayout()
        self.k = {t: KpiCard(label, col) for t, label, col in (
            (EventType.FILE_CREATED, "CREATED", T.CYAN), (EventType.FILE_MODIFIED, "MODIFIED", T.AMBER),
            (EventType.FILE_DELETED, "DELETED", T.RED), (EventType.FILE_MOVED, "RENAMED", T.VIOLET))}
        for c in self.k.values():
            kp.addWidget(c)
        body = QHBoxLayout()

        left = QWidget(); l = QVBoxLayout(left); l.setContentsMargins(0, 0, 0, 0)
        self.folders = QListWidget(); self.folders.setMinimumHeight(90)
        add, rem = QPushButton("Add folder..."), QPushButton("Remove selected")
        add.clicked.connect(self.add_folder); rem.clicked.connect(self.remove_folder)
        r = QHBoxLayout(); r.addWidget(add); r.addWidget(rem)
        self.system = QLabel(); self.system.setWordWrap(True); self.system.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        self.active = QLabel(); self.active.setWordWrap(True); self.active.setTextFormat(Qt.RichText)
        l.addWidget(QLabel("Chosen folders (watched recursively)")); l.addWidget(self.folders); l.addLayout(r)
        l.addWidget(self.system); l.addSpacing(10)
        l.addWidget(QLabel("Most active folders, last 10 minutes")); l.addWidget(self.active); l.addStretch()
        lc = card("Watched folders", left); lc.setFixedWidth(400)

        right = QWidget(); rl = QVBoxLayout(right); rl.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.type_box = QComboBox(); self.type_box.addItem("All file events", None)
        for t in EventType.FILE_TYPES:
            self.type_box.addItem(T.TYPE_LABELS[t], t)
        self.search = QLineEdit(); self.search.setPlaceholderText("Filter by file or folder name...")
        bar.addWidget(self.type_box); bar.addWidget(self.search, 1)
        self.table = make_table(["Time", "Event", "Path"])
        self.table.cellDoubleClicked.connect(self._open)
        rl.addLayout(bar); rl.addWidget(self.table, 1)
        rc = card("Recent file events", right)

        body.addWidget(lc); body.addWidget(rc, 1)
        hint = QLabel("Double click an event to see what else happened around it. inotify reports what changed, but not which process changed it.")
        hint.setStyleSheet(f"color:{T.MUTED}; font-size:11px;"); hint.setWordWrap(True)
        lay.addLayout(kp); lay.addLayout(body, 1); lay.addWidget(hint)
        self.type_box.currentIndexChanged.connect(self.refresh); self.search.textChanged.connect(self.refresh)
        self.refresh_folders(); self.refresh()

    def refresh_folders(self):
        self.folders.clear(); self.folders.addItems(self.fm.paths)
        sp = self.fm.system_paths
        self.system.setText("Also watched in the background for security: " + (", ".join(sp) if sp else "none found (no .ssh or autostart folder)"))

    def _save(self):
        self.rt.settings.set("watch_dirs", self.fm.paths); self.refresh_folders()

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Choose a folder to watch")
        if d:
            if not self.fm.add_path(d):
                QMessageBox.warning(self, "Cannot watch folder", "Already watched, unreadable, or the inotify watch limit was reached.")
            self._save()

    def remove_folder(self):
        for it in self.folders.selectedItems():
            self.fm.remove_path(it.text())
        self._save()

    def refresh(self):
        now = time.time()
        counts = self.db.count_by_type(now - self.WINDOW)
        for t, c in self.k.items():
            c.set(counts.get(t, 0), "last 10 minutes")
        others = tuple(t for t in EventType.ALL if t not in EventType.FILE_TYPES)
        self.rows = self.db.query_events(self.type_box.currentData(), self.search.text() or None, None, None,
                                         others if not self.type_box.currentData() else (), limit=300)
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            col = T.TYPE_COLORS.get(r["type"], T.TEXT)
            label = f"{T.TYPE_ICONS.get(r['type'], '·')}  {T.TYPE_LABELS.get(r['type'], r['type'])}"
            for j, (v, c) in enumerate(((fmt_ts(r["timestamp"]), T.MUTED), (label, col), (r["summary"], T.TEXT))):
                self.table.setItem(i, j, cell(v, c))
        self.table.resizeColumnsToContents(); self.table.horizontalHeader().setStretchLastSection(True)
        busy = {}
        for r in self.rows:
            if r["timestamp"] >= now - self.WINDOW:
                d = os.path.dirname(r["summary"].split(" -> ")[0]) or "/"
                busy[d] = busy.get(d, 0) + 1
        top = sorted(busy.items(), key=lambda kv: -kv[1])[:4]
        self.active.setText("<br>".join(f"<b style='color:{T.CYAN}'>{n}</b> &nbsp;{d}" for d, n in top) or f"<span style='color:{T.MUTED}'>no activity</span>")

    def _open(self, row, _c):
        r = self.rows[row]
        InvestigationDialog(self.db, r["timestamp"], r["id"], None, self).exec()


# --------------------------------------------------------------------------- Network
class NetworkPage(QWidget):
    COLS = ["Proto", "Local address", "Remote address", "State", "Process", "PID"]

    def __init__(self):
        super().__init__()
        self.rows = []
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 16, 18, 16)
        kp = QHBoxLayout()
        self.k_conn, self.k_listen = KpiCard("CONNECTIONS", T.BLUE), KpiCard("LISTENING PORTS", T.ORANGE)
        self.k_down, self.k_up = KpiCard("DOWNLOAD", T.GREEN), KpiCard("UPLOAD", T.VIOLET)
        for k in (self.k_conn, self.k_listen, self.k_down, self.k_up):
            kp.addWidget(k)
        top = QHBoxLayout()
        self.filter = QComboBox()
        for label in ("All sockets", "Listening", "Established"):
            self.filter.addItem(label)
        self.search = QLineEdit(); self.search.setPlaceholderText("Filter by process, address or port...")
        top.addWidget(self.filter); top.addWidget(self.search, 1)
        self.table = make_table(self.COLS)
        self.table.cellDoubleClicked.connect(self._inspect)
        for col, wd in ((0, 70), (1, 220), (2, 220), (3, 120), (4, 200)):
            self.table.setColumnWidth(col, wd)
        hint = QLabel("Orange rows listen on all interfaces (reachable from the network). Sockets of other users show no process when running as a normal user.")
        hint.setStyleSheet(f"color:{T.MUTED}; font-size:11px;"); hint.setWordWrap(True)
        lay.addLayout(kp); lay.addLayout(top); lay.addWidget(self.table, 1); lay.addWidget(hint)
        self.filter.currentIndexChanged.connect(self.refresh); self.search.textChanged.connect(self.refresh)

    def on_event(self, e):
        if e.type == EventType.RESOURCE_SAMPLE:
            self.k_down.set(f"{e.details.get('net_recv_kbps', 0):.0f}", "KB/s")
            self.k_up.set(f"{e.details.get('net_sent_kbps', 0):.0f}", "KB/s")

    def refresh(self, rows=None):
        if rows is None:
            rows = list_connections()
        self.rows = rows
        mode, q = self.filter.currentIndex(), self.search.text().lower()
        shown = [r for r in rows if (mode == 0 or (mode == 1 and r["status"] == "LISTEN") or (mode == 2 and r["status"] == "ESTABLISHED"))
                 and (not q or q in f"{r['name']} {r['local']} {r['remote']} {r['proto']} {r['pid']}".lower())]
        shown.sort(key=lambda r: (r["status"] != "LISTEN", r["local"]))
        self.k_conn.set(sum(1 for r in rows if r["status"] == "ESTABLISHED"), "established")
        self.k_listen.set(sum(1 for r in rows if r["status"] == "LISTEN"), "open ports")
        self.table.setRowCount(len(shown))
        for i, r in enumerate(shown):
            exposed = r["status"] == "LISTEN" and (r["local"].startswith("0.0.0.0:") or r["local"].startswith(":::") or r["local"].startswith("[::]"))
            col = T.ORANGE if exposed else (T.GREEN if r["status"] == "ESTABLISHED" else T.TEXT)
            for j, v in enumerate((r["proto"], r["local"], r["remote"], r["status"], r["name"], r["pid"] or "-")):
                self.table.setItem(i, j, cell(v, col if j in (1, 3) else None, bold=exposed and j == 1))
        self.shown = shown

    def _inspect(self, row, _c):
        if 0 <= row < len(getattr(self, "shown", [])) and self.shown[row]["pid"]:
            ProcessDialog(self.shown[row]["pid"], self).exec()


# --------------------------------------------------------------------------- Timeline
class TimelinePage(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db, self.rows = db, []
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 16, 18, 16)
        bar = QHBoxLayout()
        self.type_box = QComboBox(); self.type_box.addItem("All types", None)
        for t in EventType.ALL:
            self.type_box.addItem(T.TYPE_LABELS[t], t)
        self.search = QLineEdit(); self.search.setPlaceholderText("Search events (file name, process name, PID)...")
        self.hide_samples = QCheckBox("Hide resource samples"); self.hide_samples.setChecked(True)
        self.live = QCheckBox("Live"); self.live.setChecked(True)
        bar.addWidget(self.type_box); bar.addWidget(self.search, 1); bar.addWidget(self.hide_samples); bar.addWidget(self.live)
        dates = QHBoxLayout()
        now = QDateTime.currentDateTime()
        self.use_from, self.use_to = QCheckBox("From"), QCheckBox("To")
        self.dt_from, self.dt_to = QDateTimeEdit(now.addDays(-1)), QDateTimeEdit(now)
        for w in (self.dt_from, self.dt_to):
            w.setCalendarPopup(True); w.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.count = QLabel(); self.count.setStyleSheet(f"color:{T.MUTED};")
        for w in (self.use_from, self.dt_from, self.use_to, self.dt_to):
            dates.addWidget(w)
        dates.addStretch(); dates.addWidget(self.count)
        self.table = make_table(["Time", "Event", "Source", "Details"])
        self.table.cellDoubleClicked.connect(self._open)
        hint = QLabel("Double click an event to see everything that happened 15 seconds around it.")
        hint.setStyleSheet(f"color:{T.MUTED}; font-size:11px;")
        lay.addLayout(bar); lay.addLayout(dates); lay.addWidget(self.table); lay.addWidget(hint)
        self.type_box.currentIndexChanged.connect(self.refresh)
        for w in (self.hide_samples, self.use_from, self.use_to):
            w.toggled.connect(self.refresh)
        for w in (self.dt_from, self.dt_to):
            w.dateTimeChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)
        self.refresh()

    def tick(self):
        if self.live.isChecked():
            self.refresh()

    def refresh(self):
        since = self.dt_from.dateTime().toSecsSinceEpoch() if self.use_from.isChecked() else None
        until = self.dt_to.dateTime().toSecsSinceEpoch() if self.use_to.isChecked() else None
        exclude = (EventType.RESOURCE_SAMPLE,) if self.hide_samples.isChecked() and not self.type_box.currentData() else ()
        self.rows = self.db.query_events(self.type_box.currentData(), self.search.text() or None, since, until, exclude, limit=400)
        self.count.setText(f"{len(self.rows)} events shown")
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            col = T.TYPE_COLORS.get(r["type"], T.TEXT)
            label = f"{T.TYPE_ICONS.get(r['type'], '·')}  {T.TYPE_LABELS.get(r['type'], r['type'])}"
            for j, (v, c) in enumerate(((fmt_ts(r["timestamp"]), T.MUTED), (label, col), (r["source"], T.MUTED), (r["summary"], T.TEXT))):
                self.table.setItem(i, j, cell(v, c))
        self.table.resizeColumnsToContents(); self.table.horizontalHeader().setStretchLastSection(True)

    def _open(self, row, _c):
        r = self.rows[row]
        InvestigationDialog(self.db, r["timestamp"], r["id"], None, self).exec()


# --------------------------------------------------------------------------- Alerts
class AlertsPage(QWidget):
    changed = Signal()
    configure_requested = Signal()

    def __init__(self, runtime):
        super().__init__()
        self.rt, self.db, self.rows = runtime, runtime.db, []
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 16, 18, 16)

        rb = QWidget(); rl = QHBoxLayout(rb); rl.setContentsMargins(0, 0, 0, 0)
        self.rules_label = QLabel(); self.rules_label.setWordWrap(True); self.rules_label.setTextFormat(Qt.RichText)
        cfg = QPushButton("Configure rules..."); cfg.clicked.connect(self.configure_requested.emit)
        rl.addWidget(self.rules_label, 1); rl.addWidget(cfg, alignment=Qt.AlignTop)
        rc = card("Detection rules", rb); rc.setMaximumHeight(130); lay.addWidget(rc)

        bar = QHBoxLayout()
        self.show_reviewed = QCheckBox("Show reviewed"); self.show_reviewed.setChecked(True); self.show_reviewed.toggled.connect(self.refresh)
        self.sev = QComboBox()
        for label in ("All severities", "High", "Medium", "Low"):
            self.sev.addItem(label)
        self.sev.currentIndexChanged.connect(self.refresh)
        inv = QPushButton("Investigate selected"); inv.setObjectName("primary"); inv.clicked.connect(lambda: self._open(self.table.currentRow(), 0))
        rev = QPushButton("Mark reviewed"); rev.clicked.connect(self._review)
        self.count = QLabel(); self.count.setStyleSheet(f"color:{T.MUTED};")
        bar.addWidget(self.sev); bar.addWidget(self.show_reviewed); bar.addWidget(self.count); bar.addStretch(); bar.addWidget(rev); bar.addWidget(inv)
        self.table = make_table(["Time", "Severity", "Rule", "Message", "Status"])
        self.table.cellDoubleClicked.connect(self._open)
        lay.addLayout(bar); lay.addWidget(self.table, 1)
        self.refresh(); self.refresh_rules()

    def refresh_rules(self):
        parts = []
        for r in self.rt.engine.rules:
            col = T.GREEN if r.enabled else T.MUTED
            parts.append(f"<span style='color:{col}'>●</span> <span style='color:{T.TEXT if r.enabled else T.MUTED}'>{r.title}</span>")
        self.rules_label.setText("&nbsp;&nbsp;&nbsp;".join(parts))

    def refresh(self):
        rows = self.db.query_alerts()
        if not self.show_reviewed.isChecked():
            rows = [r for r in rows if not r["reviewed"]]
        want = ("", "high", "medium", "low")[self.sev.currentIndex()]
        if want:
            rows = [r for r in rows if r["severity"] == want]
        self.rows = rows
        self.count.setText(f"{sum(1 for r in rows if not r['reviewed'])} unreviewed")
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            col = T.SEV_COLORS.get(r["severity"], T.TEXT)
            vals = ((fmt_ts(r["timestamp"]), T.MUTED, False), (r["severity"].upper(), col, True), (r["rule"], T.TEXT, False),
                    (r["message"], T.TEXT, False), ("reviewed" if r["reviewed"] else "NEW", T.MUTED if r["reviewed"] else T.AMBER, not r["reviewed"]))
            for j, (v, c, b) in enumerate(vals):
                self.table.setItem(i, j, cell(v, c, bold=b))
        self.table.resizeColumnsToContents(); self.table.horizontalHeader().setStretchLastSection(True)

    def _selected(self, row):
        return self.rows[row] if 0 <= row < len(self.rows) else None

    def _open(self, row, _c):
        a = self._selected(row)
        if not a:
            return
        InvestigationDialog(self.db, a["timestamp"], a["event_id"], a, self).exec()
        self.refresh(); self.changed.emit()

    def _review(self):
        a = self._selected(self.table.currentRow())
        if a:
            self.db.mark_alert_reviewed(a["id"]); self.refresh(); self.changed.emit()


# --------------------------------------------------------------------------- Reports
class ReportsPage(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 16, 18, 16)
        body = QWidget(); b = QVBoxLayout(body)
        info = QLabel("Create a printable report of what was observed. Reports are plain black and white HTML: open in a browser, "
                      "then print or save as PDF for your submission.")
        info.setWordWrap(True); info.setStyleSheet(f"color:{T.MUTED};")
        self.range = QComboBox()
        for label, secs in (("Last hour", 3600), ("Last 24 hours", 86400), ("Last 7 days", 604800), ("Everything", None)):
            self.range.addItem(label, secs)
        self.range.setCurrentIndex(1)
        html_btn = QPushButton("Export report (HTML)"); html_btn.setObjectName("primary"); html_btn.clicked.connect(self.export_html)
        csv_btn = QPushButton("Export events (CSV)"); csv_btn.clicked.connect(self.export_csv)
        row = QHBoxLayout(); row.addWidget(QLabel("Range")); row.addWidget(self.range); row.addSpacing(16)
        row.addWidget(html_btn); row.addWidget(csv_btn); row.addStretch()
        self.preview = QLabel(); self.preview.setStyleSheet(f"color:{T.TEXT}; font-size:14px;")
        b.addWidget(info); b.addLayout(row); b.addSpacing(8); b.addWidget(self.preview); b.addStretch()
        lay.addWidget(card("Reports and export", body), 1)
        self.range.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def _since(self):
        s = self.range.currentData()
        return time.time() - s if s else None

    def refresh(self):
        counts = self.db.count_by_type(self._since())
        alerts = [a for a in self.db.query_alerts(limit=1000) if self._since() is None or a["timestamp"] >= self._since()]
        lines = [f"<b>{sum(v for k, v in counts.items() if k != 'resource_sample')}</b> events, <b>{len(alerts)}</b> alerts in this range<br>"]
        for t in EventType.ALL:
            if t != EventType.RESOURCE_SAMPLE and counts.get(t):
                lines.append(f"<span style='color:{T.TYPE_COLORS[t]}'>{T.TYPE_ICONS[t]} {T.TYPE_LABELS[t]}: {counts[t]}</span><br>")
        self.preview.setText("".join(lines))

    def export_html(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save report", "nexus_trace_report.html", "HTML (*.html)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(report.build_report_html(self.db, self._since()))
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save events", "nexus_trace_events.csv", "CSV (*.csv)")
        if path:
            n = report.export_csv(self.db, path, self._since())
            QMessageBox.information(self, "Exported", f"{n} events saved.")
