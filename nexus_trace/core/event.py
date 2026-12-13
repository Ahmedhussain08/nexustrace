"""Common event format. EVERY monitor must emit Event objects (type, timestamp, source, details)."""
from __future__ import annotations
import json
import time
from dataclasses import dataclass, field
from typing import Any


class EventType:
    PROCESS_START = "process_start"
    PROCESS_EXIT = "process_exit"
    RESOURCE_SAMPLE = "resource_sample"
    FILE_CREATED = "file_created"
    FILE_MODIFIED = "file_modified"
    FILE_DELETED = "file_deleted"
    FILE_MOVED = "file_moved"
    ACCESS_RESTRICTED = "access_restricted"
    PORT_OPENED = "port_opened"
    CONNECTION_NEW = "connection_new"

    FILE_TYPES = (FILE_CREATED, FILE_MODIFIED, FILE_DELETED, FILE_MOVED)
    ALL = (PROCESS_START, PROCESS_EXIT, RESOURCE_SAMPLE, ACCESS_RESTRICTED, PORT_OPENED, CONNECTION_NEW) + FILE_TYPES


class Severity:
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class Event:
    type: str
    source: str                      # "process_monitor" | "resource_monitor" | "file_monitor"
    details: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    id: int | None = None

    def details_json(self) -> str:
        return json.dumps(self.details, default=str)

    def summary(self) -> str:
        d = self.details
        if self.type in (EventType.PROCESS_START, EventType.PROCESS_EXIT):
            return f"{d.get('name', '?')} (PID {d.get('pid', '?')}, {d.get('status', '?')})"
        if self.type == EventType.ACCESS_RESTRICTED:
            return f"{d.get('count', 0)} processes restricted (running as uid {d.get('uid', '?')})"
        if self.type == EventType.PORT_OPENED:
            return f"{d.get('name', '?')} (PID {d.get('pid', '?')}) listening on {d.get('ip', '?')}:{d.get('port', '?')}/{d.get('proto', 'tcp')}"
        if self.type == EventType.CONNECTION_NEW:
            return f"{d.get('name', '?')} (PID {d.get('pid', '?')}) connected to {d.get('remote_ip', '?')}:{d.get('remote_port', '?')}"
        if self.type == EventType.RESOURCE_SAMPLE:
            return f"CPU {d.get('cpu_percent', 0):.1f}%  RAM {d.get('mem_percent', 0):.1f}%"
        if self.type == EventType.FILE_MOVED:
            return f"{d.get('path', '?')} -> {d.get('dest_path', '?')}"
        return str(d.get("path", "?"))


@dataclass
class Alert:
    rule: str
    severity: str
    message: str
    timestamp: float = field(default_factory=time.time)
    event_id: int | None = None
    id: int | None = None
