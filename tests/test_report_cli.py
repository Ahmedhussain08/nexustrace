import time

from nexus_trace import cli
from nexus_trace.core import report
from nexus_trace.core.database import Database
from nexus_trace.core.event import Alert, Event, EventType
from nexus_trace.core.threat import threat_level
from nexus_trace.utils.sound import write_alert_wav


def _db():
    db = Database(); now = time.time()
    e = Event(EventType.FILE_DELETED, "t", {"path": "/a<b>.txt"}, now - 5); db.add_event(e)
    a = Alert("mass_file_deletion", "high", "10 files", now - 5, e.id); db.add_alert(a)
    db.set_alert_note(a.id, "checked <ok>")
    return db


def test_report_escapes_html_and_includes_note():
    db = _db()
    html = report.build_report_html(db)
    assert "&lt;b&gt;" in html and "mass_file_deletion" in html and "checked &lt;ok&gt;" in html
    inc = report.build_incident_html(db, db.query_alerts()[0])
    assert "class='hit'" in inc and "Why it matters" in inc and "checked &lt;ok&gt;" in inc


def test_csv_export(tmp_path):
    assert report.export_csv(_db(), tmp_path / "e.csv") == 1
    assert (tmp_path / "e.csv").read_text().count("\n") == 2


def test_threat_level_and_review():
    db = Database()
    assert threat_level(db)[1] == "CALM"
    a = Alert("x", "high", "x"); db.add_alert(a)
    assert threat_level(db)[1] == "ELEVATED"
    db.add_alert(Alert("y", "high", "y"))
    assert threat_level(db)[1] == "CRITICAL"
    db.mark_alert_reviewed(a.id)
    assert threat_level(db)[1] == "ELEVATED"


def test_alert_wav_is_valid(tmp_path):
    import wave
    with wave.open(str(write_alert_wav(tmp_path / "a.wav")), "rb") as w:
        assert w.getnchannels() == 1 and w.getnframes() > 3000


def test_cli_commands(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("NEXUS_TRACE_HOME", str(tmp_path))
    assert cli.main(["monitor", "--duration", "2"]) == 0
    assert cli.main(["alerts"]) == 0
    assert cli.main(["report", "-o", str(tmp_path / "r.html")]) == 0 and (tmp_path / "r.html").exists()
    assert cli.main(["export", "-o", str(tmp_path / "e.csv")]) == 0 and (tmp_path / "e.csv").exists()
    out = capsys.readouterr().out
    assert "monitoring" in out and "Report written" in out


def test_cli_monitor_catches_a_burst_of_deletions(tmp_path, monkeypatch, capsys):
    import threading
    monkeypatch.setenv("NEXUS_TRACE_HOME", str(tmp_path / "home"))
    watch = tmp_path / "w"; watch.mkdir()

    def make_noise():
        time.sleep(1.5)
        for i in range(15):
            (watch / f"f{i}.txt").write_text("x")
        for f in watch.glob("f*.txt"):
            f.unlink()
    t = threading.Thread(target=make_noise); t.start()
    cli.main(["monitor", "--watch", str(watch), "--duration", "5"])
    t.join()
    assert "mass_file_deletion" in capsys.readouterr().out
