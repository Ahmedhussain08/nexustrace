import sqlite3
import time

from nexus_trace.core.database import SCHEMA_VERSION, Database
from nexus_trace.core.event import Alert, Event, EventType


def test_roundtrip_and_filters():
    db = Database()
    db.add_event(Event(EventType.PROCESS_START, "t", {"pid": 1, "name": "bash"}))
    db.add_event(Event(EventType.FILE_CREATED, "t", {"path": "/tmp/a.txt"}))
    assert len(db.query_events()) == 2
    assert len(db.query_events(event_type=EventType.FILE_CREATED)) == 1
    assert len(db.query_events(text="bash")) == 1


def test_date_filter_and_exclude():
    db = Database(); now = time.time()
    db.add_event(Event(EventType.FILE_CREATED, "t", {"path": "/old"}, now - 1000))
    db.add_event(Event(EventType.RESOURCE_SAMPLE, "t", {"cpu_percent": 1, "mem_percent": 1}, now))
    assert len(db.query_events(since=now - 10)) == 1
    assert len(db.query_events(exclude_types=(EventType.RESOURCE_SAMPLE,))) == 1


def test_prune_only_removes_old_resource_samples():
    db = Database()
    old = time.time() - 7200
    db.add_event(Event(EventType.RESOURCE_SAMPLE, "t", {"cpu_percent": 1, "mem_percent": 1}, old))
    db.add_event(Event(EventType.FILE_CREATED, "t", {"path": "/x"}, old))
    assert db.prune_resource_samples(3600) == 1
    assert len(db.query_events()) == 1


def test_alert_review_note_and_stats():
    db = Database()
    a = Alert("high_cpu", "medium", "x"); db.add_alert(a)
    db.set_alert_note(a.id, "was me compiling")
    db.mark_alert_reviewed(a.id)
    got = db.get_alert(a.id)
    assert got["reviewed"] == 1 and got["note"] == "was me compiling"
    db.mark_all_reviewed()
    assert db.stats()["alerts"] == 1


def test_minute_counts_and_events_between():
    db = Database(); now = time.time()
    e = Event(EventType.FILE_DELETED, "t", {"path": "/a"}, now - 5); db.add_event(e)
    assert db.event_counts_by_minute(30)[0][EventType.FILE_DELETED] == 1
    assert len(db.events_between(now - 10, now)) == 1


def test_old_database_is_migrated(tmp_path):
    path = tmp_path / "old.db"
    c = sqlite3.connect(path)
    c.executescript("CREATE TABLE alerts(id INTEGER PRIMARY KEY AUTOINCREMENT,timestamp REAL,rule TEXT,severity TEXT,message TEXT,event_id INTEGER);")
    c.commit(); c.close()
    db = Database(path)
    db.add_alert(Alert("r", "low", "m"))
    row = db.query_alerts()[0]
    assert row["reviewed"] == 0 and row["note"] == "" and db.schema_version() == SCHEMA_VERSION
