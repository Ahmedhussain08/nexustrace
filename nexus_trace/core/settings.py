"""User settings stored as JSON (atomic writes). One object is shared by the GUI, the CLI and the rule engine."""
from __future__ import annotations
import json
import os
from copy import deepcopy
from pathlib import Path

from .. import config

DEFAULTS = {
    "theme": "dark",
    "sound": True,
    "notifications": True,
    "retention_hours": 24,
    "monitor_connections": False,
    "watch_dirs": list(config.DEFAULT_WATCH_DIRS),
    "ignore_patterns": ["*.swp", "*.tmp", "*~", ".goutputstream*", "*.part", "*.crdownload", "*/.cache/*", "*/__pycache__/*"],
    "sensitive_patterns": ["/.ssh/", "/.config/autostart/"],
    "temp_exec_dirs": ["/tmp/", "/dev/shm/", "/var/tmp/"],
    "rules": {
        "high_cpu": {"enabled": True, "threshold": config.CPU_ALERT_PERCENT},
        "high_memory": {"enabled": True, "threshold": config.MEM_ALERT_PERCENT},
        "process_then_file_change": {"enabled": True, "window": config.PROCESS_THEN_FILE_WINDOW_SECONDS},
        "mass_file_deletion": {"enabled": True, "count": config.MASS_DELETE_COUNT, "window": config.MASS_DELETE_WINDOW_SECONDS},
        "process_spawn_burst": {"enabled": True, "count": config.SPAWN_BURST_COUNT, "window": config.SPAWN_BURST_WINDOW_SECONDS},
        "sensitive_path_change": {"enabled": True},
        "process_from_temp": {"enabled": True},
        "new_listening_port": {"enabled": True},
    },
}


def _merge(base: dict, extra: dict) -> dict:
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


class Settings:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.data = deepcopy(DEFAULTS)
        self.load()

    def load(self):
        if self.path and self.path.exists():
            try:
                _merge(self.data, json.loads(self.path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass   # corrupt file: keep defaults, it will be rewritten on the next save

    def save(self):
        if not self.path:
            return
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value, save=True):
        self.data[key] = value
        if save:
            self.save()

    def rule(self, name: str) -> dict:
        return self.data["rules"].setdefault(name, {"enabled": True})

    def set_rule(self, name: str, save=True, **kw):
        self.rule(name).update(kw)
        if save:
            self.save()
