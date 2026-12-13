"""Builds and runs the whole monitoring pipeline. Used by both the GUI and the command line."""
from __future__ import annotations
import logging

from .. import config, paths
from ..monitors.file_monitor import FileMonitor
from ..monitors.network_monitor import NetworkMonitor
from ..monitors.process_monitor import ProcessMonitor
from ..monitors.resource_monitor import ResourceMonitor
from .database import Database
from .event_handler import EventHandler
from .rule_engine import RuleEngine
from .settings import Settings

log = logging.getLogger(__name__)


class Runtime:
    def __init__(self, settings: Settings | None = None, db_path=None, extra_watch=()):
        self.settings = settings if settings is not None else Settings(paths.settings_path())
        self.db = Database(db_path if db_path is not None else paths.db_path())
        self.engine = RuleEngine.from_settings(self.settings)
        self.handler = EventHandler(self.db, self.engine, self.settings.get("retention_hours", 24))
        emit = self.handler.submit
        self.process = ProcessMonitor(emit)
        self.resource = ResourceMonitor(emit)
        self.network = NetworkMonitor(emit, track_connections=lambda: self.settings.get("monitor_connections", False))
        watch = list(self.settings.get("watch_dirs", config.DEFAULT_WATCH_DIRS)) + list(extra_watch)
        self.files = FileMonitor(emit, watch, self.settings.get("ignore_patterns", []), config.SENSITIVE_DIRS)
        self.monitors = [self.process, self.resource, self.network, self.files]
        self.started = False

    def start(self):
        self.handler.start()
        for m in self.monitors:
            m.start()
        self.started = True
        log.info("monitoring started (%d monitors, watching %s)", len(self.monitors), self.files.paths)

    def stop(self):
        for m in self.monitors:
            m.stop()
        self.handler.stop()
        self.started = False
        log.info("monitoring stopped")

    def reload(self):
        """Apply changed settings without restarting."""
        self.engine.reload(self.settings)
        self.handler.retention_hours = self.settings.get("retention_hours", 24)
        self.files.ignore_patterns[:] = self.settings.get("ignore_patterns", [])
        wanted = set(self.settings.get("watch_dirs", []))
        for p in list(self.files.paths):
            if p not in wanted:
                self.files.remove_path(p)
        for p in wanted:
            self.files.add_path(p)

    def running_monitors(self) -> int:
        return sum(1 for m in self.monitors if m.running)

    def close(self):
        if self.started:
            self.stop()
        self.db.close()
