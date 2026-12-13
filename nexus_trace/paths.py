"""Where NEXUS TRACE keeps its files (XDG layout). Set NEXUS_TRACE_HOME (or --home) for a portable install,
for example on a USB stick: everything then lives under that one folder."""
from __future__ import annotations
import os
from pathlib import Path

APP = "nexus-trace"


def _override():
    v = os.environ.get("NEXUS_TRACE_HOME")
    return Path(v).expanduser() if v else None


def _xdg(env: str, default: str) -> Path:
    return Path(os.environ.get(env) or Path.home() / default)


def config_dir() -> Path:
    o = _override()
    return o / "config" if o else _xdg("XDG_CONFIG_HOME", ".config") / APP


def data_dir() -> Path:
    o = _override()
    return o / "data" if o else _xdg("XDG_DATA_HOME", ".local/share") / APP


def log_dir() -> Path:
    o = _override()
    return o / "logs" if o else _xdg("XDG_STATE_HOME", ".local/state") / APP


def _ensure(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return _ensure(data_dir()) / "nexus_trace.db"


def settings_path() -> Path:
    return _ensure(config_dir()) / "settings.json"


def log_path() -> Path:
    return _ensure(log_dir()) / "nexus_trace.log"
