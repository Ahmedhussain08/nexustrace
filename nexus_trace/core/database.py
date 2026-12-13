"""SQLite storage for events, alerts and settings. Thread-safe via a single lock."""
from __future__ import annotations
import sqlite3
import threading
import time
from pathlib import Path

from .event import Alert, Event, EventType

SCHEMA_VERSION = 3   # 1 = base tables, 2 = alerts.reviewed, 3 = alerts.note

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    type TEXT NOT NULL,
    source TEXT NOT NULL,
    summary TEXT,
    details TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(timestamp);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(type);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    rule TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    event_id INTEGER
);
"""


class Database:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = None if str(path) == ":memory:" else Path(path)
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._migrate()

    def _migrate(self):
        """Idempotent column migrations for databases created by older versions, then stamp the schema version."""
        cols = [r["name"] for r in self._conn.execute("PRAGMA table_info(alerts)")]
        if "reviewed" not in cols:
            self._conn.execute("ALTER TABLE alerts ADD COLUMN reviewed INTEGER NOT NULL DEFAULT 0")
        if "note" not in cols:
            self._conn.execute("ALTER TABLE alerts ADD COLUMN note TEXT NOT NULL DEFAULT ''")
        self._conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self._conn.commit()

    def schema_version(self) -> int:
        with self._lock:
            return self._conn.execute("PRAGMA user_version").fetchone()[0]

    # ---- events / alerts ----
    def add_event(self, e: Event) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO events(timestamp,type,source,summary,details) VALUES (?,?,?,?,?)",
                (e.timestamp, e.type, e.source, e.summary(), e.details_json()))
            self._conn.commit()
            e.id = cur.lastrowid
            return e.id

    def add_alert(self, a: Alert) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO alerts(timestamp,rule,severity,message,event_id) VALUES (?,?,?,?,?)",
                (a.timestamp, a.rule, a.severity, a.message, a.event_id))
            self._conn.commit()
            a.id = cur.lastrowid
            return a.id

    def get_event(self, event_id):
        if event_id is None:
            return None
        with self._lock:
            r = self._conn.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
        return dict(r) if r else None

    def query_events(self, event_type=None, text=None, since=None, until=None,
                     exclude_types=(), limit=500):
        sql, params = "SELECT * FROM events WHERE 1=1", []
        if event_type:
            sql += " AND type=?"; params.append(event_type)
        for t in exclude_types:
            sql += " AND type!=?"; params.append(t)
        if text:
            sql += " AND (summary LIKE ? OR details LIKE ?)"; params += [f"%{text}%"] * 2
        if since is not None:
            sql += " AND timestamp>=?"; params.append(since)
        if until is not None:
            sql += " AND timestamp<=?"; params.append(until)
        sql += " ORDER BY timestamp DESC LIMIT ?"; params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def query_alerts(self, limit=200, since=None, include_reviewed=True):
        sql, params = "SELECT * FROM alerts WHERE 1=1", []
        if since is not None:
            sql += " AND timestamp>=?"; params.append(since)
        if not include_reviewed:
            sql += " AND reviewed=0"
        sql += " ORDER BY timestamp DESC LIMIT ?"; params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def get_alert(self, alert_id):
        with self._lock:
            r = self._conn.execute("SELECT * FROM alerts WHERE id=?", (alert_id,)).fetchone()
        return dict(r) if r else None

    def mark_alert_reviewed(self, alert_id, flag=True):
        with self._lock:
            self._conn.execute("UPDATE alerts SET reviewed=? WHERE id=?", (1 if flag else 0, alert_id))
            self._conn.commit()

    def events_between(self, start, end, include_samples=False, limit=500):
        sql = "SELECT * FROM events WHERE timestamp>=? AND timestamp<=?"
        params = [start, end]
        if not include_samples:
            sql += " AND type!=?"; params.append(EventType.RESOURCE_SAMPLE)
        sql += " ORDER BY timestamp ASC, id ASC LIMIT ?"; params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def count_by_type(self, since=None, until=None):
        sql, params = "SELECT type, COUNT(*) AS n FROM events WHERE 1=1", []
        if since is not None:
            sql += " AND timestamp>=?"; params.append(since)
        if until is not None:
            sql += " AND timestamp<=?"; params.append(until)
        sql += " GROUP BY type"
        with self._lock:
            return {r["type"]: r["n"] for r in self._conn.execute(sql, params).fetchall()}

    def event_counts_by_minute(self, minutes=30, now=None):
        """{minutes_ago: {type: count}} for the last N minutes, resource samples excluded."""
        now = now or time.time()
        with self._lock:
            rows = self._conn.execute(
                "SELECT CAST((? - timestamp)/60 AS INTEGER) AS ago, type, COUNT(*) AS n FROM events "
                "WHERE timestamp>=? AND type!=? GROUP BY ago, type",
                (now, now - minutes * 60, EventType.RESOURCE_SAMPLE)).fetchall()
        out = {}
        for r in rows:
            out.setdefault(r["ago"], {})[r["type"]] = r["n"]
        return out

    def alert_summary(self):
        with self._lock:
            rows = self._conn.execute("SELECT rule, COUNT(*) AS n FROM alerts GROUP BY rule").fetchall()
        return {r["rule"]: r["n"] for r in rows}

    def prune_resource_samples(self, older_than_seconds: float) -> int:
        cutoff = time.time() - older_than_seconds
        with self._lock:
            cur = self._conn.execute("DELETE FROM events WHERE type=? AND timestamp<?",
                                     (EventType.RESOURCE_SAMPLE, cutoff))
            self._conn.commit()
            return cur.rowcount

    def mark_all_reviewed(self):
        with self._lock:
            self._conn.execute("UPDATE alerts SET reviewed=1")
            self._conn.commit()

    def set_alert_note(self, alert_id, note: str):
        with self._lock:
            self._conn.execute("UPDATE alerts SET note=? WHERE id=?", (note, alert_id))
            self._conn.commit()

    def stats(self) -> dict:
        with self._lock:
            ev = self._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            al = self._conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
        size = self.path.stat().st_size if self.path and self.path.exists() else 0
        return {"events": ev, "alerts": al, "bytes": size}

    def close(self):
        with self._lock:
            self._conn.close()
