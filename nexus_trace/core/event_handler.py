"""Receives events from monitors (any thread), stores them, runs rules, notifies listeners."""
from __future__ import annotations
import logging
import queue
import threading
import time
from typing import Callable

from .. import config
from .database import Database
from .event import Alert, Event
from .rule_engine import RuleEngine


log = logging.getLogger(__name__)


class EventHandler:
    def __init__(self, db: Database, engine: RuleEngine | None = None, retention_hours: float = 24):
        self.db = db
        self.engine = engine or RuleEngine()
        self.retention_hours = retention_hours
        self.events_total = 0
        self.alerts_total = 0
        self._q: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="event-handler", daemon=True)
        self.on_event: list[Callable[[Event], None]] = []
        self.on_alert: list[Callable[[Alert], None]] = []

    def submit(self, event: Event) -> None:
        """Monitors call this. Non-blocking."""
        self._q.put(event)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=2)

    def process_one(self, event: Event) -> None:
        self.db.add_event(event)
        self.events_total += 1
        for cb in self.on_event:
            cb(event)
        for alert in self.engine.check(event):
            self.db.add_alert(alert)
            self.alerts_total += 1
            log.warning("ALERT [%s] %s: %s", alert.severity, alert.rule, alert.message)
            for cb in self.on_alert:
                cb(alert)

    def _run(self):
        last_prune = 0.0
        while not self._stop.is_set():
            if time.time() - last_prune > config.PRUNE_EVERY_SECONDS:
                self.db.prune_resource_samples(self.retention_hours * 3600)
                last_prune = time.time()
            try:
                ev = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.process_one(ev)
            except Exception:   # one bad event must never stop monitoring
                log.exception("failed to process event %s", ev.type)
