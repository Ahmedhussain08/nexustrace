import json

from nexus_trace.core.settings import DEFAULTS, Settings


def test_defaults_and_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    s = Settings(p)
    assert s.get("theme") == "dark" and s.rule("high_cpu")["enabled"] is True
    s.set("theme", "light"); s.set_rule("high_cpu", threshold=77)
    s2 = Settings(p)
    assert s2.get("theme") == "light" and s2.rule("high_cpu")["threshold"] == 77
    assert s2.rule("mass_file_deletion")["count"] == DEFAULTS["rules"]["mass_file_deletion"]["count"]   # untouched defaults survive


def test_corrupt_file_falls_back_to_defaults(tmp_path):
    p = tmp_path / "s.json"; p.write_text("{ not json")
    assert Settings(p).get("theme") == "dark"


def test_unknown_keys_from_newer_version_are_kept(tmp_path):
    p = tmp_path / "s.json"; p.write_text(json.dumps({"future_key": 1}))
    assert Settings(p).get("future_key") == 1


def test_paths_portable_mode(tmp_path, monkeypatch):
    from nexus_trace import paths
    monkeypatch.setenv("NEXUS_TRACE_HOME", str(tmp_path))
    assert paths.db_path().parent == tmp_path / "data"
    assert paths.settings_path().parent == tmp_path / "config"
    assert paths.log_path().parent == tmp_path / "logs"
