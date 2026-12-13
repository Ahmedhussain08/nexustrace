"""Watches sockets: new listening ports (always) and new outbound connections (optional, can be noisy).
Uses psutil, which reads /proc/net. Sockets of other users show without a PID when running unprivileged."""
from __future__ import annotations
import socket

import psutil

from .. import config
from ..core.event import Event, EventType
from .base import BaseMonitor

EXPOSED = ("0.0.0.0", "::", "")


def _proc_name(pid):
    if not pid:
        return "unknown (other user)"
    try:
        return psutil.Process(pid).name()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return "?"


def list_connections():
    """Rows for the Network page: proto, local, remote, status, pid, name."""
    try:
        conns = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, OSError):
        return []
    rows = []
    for c in conns:
        proto = "tcp" if c.type == socket.SOCK_STREAM else "udp"
        if c.family == socket.AF_INET6:
            proto += "6"
        local = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "-"
        remote = f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else "-"
        rows.append({"proto": proto, "local": local, "remote": remote, "status": c.status or "NONE",
                     "pid": c.pid or 0, "name": _proc_name(c.pid)})
    return rows


class NetworkMonitor(BaseMonitor):
    name = "network_monitor"

    def __init__(self, emit, interval=config.NETWORK_POLL_SECONDS, track_connections=lambda: False):
        super().__init__(emit)
        self.interval, self.track_connections = interval, track_connections
        self._listening: set = set()
        self._connections: set = set()

    def poll_once(self, first=False):
        try:
            conns = psutil.net_connections(kind="inet")
        except (psutil.AccessDenied, OSError):
            return
        listening, established = set(), {}
        for c in conns:
            if c.status == psutil.CONN_LISTEN and c.laddr and c.type == socket.SOCK_STREAM:
                listening.add((c.laddr.ip, c.laddr.port, c.pid or 0))
            elif c.status == psutil.CONN_ESTABLISHED and c.raddr:
                established[(c.pid or 0, c.raddr.ip, c.raddr.port)] = c.laddr.port if c.laddr else 0
        if not first:
            for ip, port, pid in listening - self._listening:
                self.emit(Event(EventType.PORT_OPENED, self.name, {
                    "ip": ip, "port": port, "proto": "tcp", "pid": pid, "name": _proc_name(pid), "exposed": ip in EXPOSED}))
            if self.track_connections():
                for key in set(established) - self._connections:
                    pid, rip, rport = key
                    self.emit(Event(EventType.CONNECTION_NEW, self.name, {
                        "pid": pid, "name": _proc_name(pid), "remote_ip": rip, "remote_port": rport, "local_port": established[key]}))
        self._listening, self._connections = listening, set(established)

    def _run(self):
        self.poll_once(first=True)
        while not self._stop.wait(self.interval):
            self.poll_once()
