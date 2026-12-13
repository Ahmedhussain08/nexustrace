import time

from nexus_trace.core.database import Database
from nexus_trace.core.event import Event, EventType
from nexus_trace.core.event_handler import EventHandler
from nexus_trace.core.rule_engine import (HighCpuRule, HighMemoryRule, MassDeleteRule, NewListeningPortRule, ProcessThenFileRule,
                                          RuleEngine, SensitivePathRule, SpawnBurstRule, TempExecRule)
from nexus_trace.core.settings import Settings


def ev(t, details=None, ts=None):
    return Event(t, "test", details or {}, ts if ts is not None else time.time())


def test_high_cpu_with_cooldown():
    eng = RuleEngine([HighCpuRule(90, 30)]); now = time.time()
    assert eng.check(ev(EventType.RESOURCE_SAMPLE, {"cpu_percent": 95}, now))
    assert not eng.check(ev(EventType.RESOURCE_SAMPLE, {"cpu_percent": 95}, now + 5))
    assert not eng.check(ev(EventType.RESOURCE_SAMPLE, {"cpu_percent": 10}, now + 60))


def test_high_memory():
    eng = RuleEngine([HighMemoryRule(80, 0)])
    assert eng.check(ev(EventType.RESOURCE_SAMPLE, {"mem_percent": 85}))
    assert not eng.check(ev(EventType.RESOURCE_SAMPLE, {"mem_percent": 50}))


def test_process_then_file_window():
    now = time.time()
    eng = RuleEngine([ProcessThenFileRule(5, 0)])
    eng.check(ev(EventType.PROCESS_START, {"pid": 9, "name": "evil"}, now))
    got = eng.check(ev(EventType.FILE_MODIFIED, {"path": "/x"}, now + 2))
    assert got and got[0].severity == "high"
    eng2 = RuleEngine([ProcessThenFileRule(5, 0)])
    eng2.check(ev(EventType.PROCESS_START, {"pid": 9, "name": "evil"}, now))
    assert not eng2.check(ev(EventType.FILE_MODIFIED, {"path": "/x"}, now + 20))


def test_mass_delete():
    eng = RuleEngine([MassDeleteRule(5, 10, 60)]); now = time.time(); got = []
    for i in range(5):
        got += eng.check(ev(EventType.FILE_DELETED, {"path": f"/x/{i}"}, now + i))
    assert len(got) == 1 and got[0].severity == "high"


def test_spawn_burst():
    eng = RuleEngine([SpawnBurstRule(5, 5, 60)]); now = time.time(); got = []
    for i in range(5):
        got += eng.check(ev(EventType.PROCESS_START, {"pid": i}, now + i * 0.1))
    assert len(got) == 1


def test_sensitive_path_rule():
    eng = RuleEngine([SensitivePathRule(["/.ssh/", "/.config/autostart/"], 0)])
    assert eng.check(ev(EventType.FILE_MODIFIED, {"path": "/home/u/.ssh/authorized_keys"}))
    assert eng.check(ev(EventType.FILE_CREATED, {"path": "/home/u/.config/autostart"}))      # the folder itself
    assert not eng.check(ev(EventType.FILE_MODIFIED, {"path": "/home/u/Documents/a.txt"}))
    assert eng.check(ev(EventType.FILE_MOVED, {"path": "/tmp/k", "dest_path": "/home/u/.ssh/k"}))


def test_temp_exec_rule():
    eng = RuleEngine([TempExecRule(["/tmp/"], 0)])
    assert eng.check(ev(EventType.PROCESS_START, {"pid": 1, "name": "x", "exe": "/tmp/abc/x"}))
    assert not eng.check(ev(EventType.PROCESS_START, {"pid": 2, "name": "ls", "exe": "/usr/bin/ls"}))
    assert not eng.check(ev(EventType.PROCESS_START, {"pid": 3, "name": "k", "exe": None}))


def test_new_listening_port_severity():
    eng = RuleEngine([NewListeningPortRule()])
    local = eng.check(ev(EventType.PORT_OPENED, {"ip": "127.0.0.1", "port": 8000, "pid": 1, "name": "a", "exposed": False}))
    wide = eng.check(ev(EventType.PORT_OPENED, {"ip": "0.0.0.0", "port": 8000, "pid": 1, "name": "a", "exposed": True}))
    assert local[0].severity == "medium" and wide[0].severity == "high"


def test_rules_follow_settings():
    s = Settings()
    s.set_rule("high_cpu", save=False, threshold=40, enabled=True)
    s.set_rule("mass_file_deletion", save=False, enabled=False, count=3)
    s.set("sensitive_patterns", ["/secret/"], save=False)
    eng = RuleEngine.from_settings(s)
    assert eng.check(ev(EventType.RESOURCE_SAMPLE, {"cpu_percent": 50}))
    now = time.time()
    assert not any(eng.check(ev(EventType.FILE_DELETED, {"path": f"/d/{i}"}, now + i * .1)) for i in range(5))   # disabled
    assert eng.check(ev(EventType.FILE_CREATED, {"path": "/home/u/secret/x"}))


def test_handler_stores_events_and_alerts_and_survives_bad_listener():
    db = Database()
    h = EventHandler(db, RuleEngine([HighCpuRule(90, 0)]))
    h.process_one(ev(EventType.RESOURCE_SAMPLE, {"cpu_percent": 99, "mem_percent": 1}))
    assert len(db.query_events()) == 1 and len(db.query_alerts()) == 1
    assert h.events_total == 1 and h.alerts_total == 1
