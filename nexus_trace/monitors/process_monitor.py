"""Polls psutil and diffs the PID set. Short-lived processes between polls can be missed (documented limitation)."""
import os

import psutil

NCPU = psutil.cpu_count() or 1

from .. import config
from ..core.event import Event, EventType
from .base import BaseMonitor

ATTRS = ["pid", "name", "ppid", "username", "status", "exe"]


def list_processes():
    """Current process table for the UI (pid, name, status, user, cpu%, mem%)."""
    rows = []
    for p in psutil.process_iter(["pid", "ppid", "name", "status", "username", "cpu_percent", "memory_percent"]):
        i = p.info
        rows.append({"pid": i["pid"], "ppid": i["ppid"] or 0, "name": i["name"] or "?", "status": i["status"] or "?",
                     "user": i["username"] or "?", "cpu": min((i["cpu_percent"] or 0.0) / NCPU, 100.0),
                     "mem": i["memory_percent"] or 0.0})
    return rows


class ProcessMonitor(BaseMonitor):
    name = "process_monitor"

    def __init__(self, emit, interval=config.PROCESS_POLL_SECONDS):
        super().__init__(emit)
        self.interval = interval
        self._known: dict[int, dict] = {}

    @staticmethod
    def _snapshot():
        """Returns (processes, restricted_count). exe is unreadable for other users' processes
        without privileges, so exe=None marks a restricted process (least-privilege access)."""
        snap, restricted = {}, 0
        for p in psutil.process_iter(ATTRS):
            try:
                info = dict(p.info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            if info.get("exe") is None:
                restricted += 1
            snap[info["pid"]] = info
        return snap, restricted

    def poll_once(self, first=False):
        current, restricted = self._snapshot()
        if first:
            self.emit(Event(EventType.ACCESS_RESTRICTED, self.name,
                            {"count": restricted, "uid": os.geteuid(), "total": len(current)}))
        else:
            for pid, info in current.items():
                if pid not in self._known:
                    self.emit(Event(EventType.PROCESS_START, self.name, dict(info)))
            for pid, info in self._known.items():
                if pid not in current:
                    self.emit(Event(EventType.PROCESS_EXIT, self.name, dict(info)))
        self._known = current

    def _run(self):
        self.poll_once(first=True)  # baseline: no start events for already-running processes
        while not self._stop.wait(self.interval):
            self.poll_once()
