import os
import time

import psutil

from .. import config
from ..core.event import Event, EventType
from .base import BaseMonitor


class ResourceMonitor(BaseMonitor):
    """CPU, RAM, disk, load average and network throughput, sampled periodically."""
    name = "resource_monitor"

    def __init__(self, emit, interval=config.RESOURCE_SAMPLE_SECONDS):
        super().__init__(emit)
        self.interval = interval
        self._net = None   # (time, bytes_sent, bytes_recv)

    def _net_rates(self):
        c, now = psutil.net_io_counters(), time.time()
        sent = recv = 0.0
        if self._net:
            dt = max(now - self._net[0], 0.001)
            sent, recv = (c.bytes_sent - self._net[1]) / 1024 / dt, (c.bytes_recv - self._net[2]) / 1024 / dt
        self._net = (now, c.bytes_sent, c.bytes_recv)
        return round(max(sent, 0), 1), round(max(recv, 0), 1)

    def sample_once(self):
        vm = psutil.virtual_memory()
        sent, recv = self._net_rates()
        try:
            disk = psutil.disk_usage("/").percent
        except OSError:
            disk = 0.0
        self.emit(Event(EventType.RESOURCE_SAMPLE, self.name, {
            "cpu_percent": psutil.cpu_percent(interval=None),
            "mem_percent": vm.percent,
            "mem_used_mb": round(vm.used / 1048576),
            "mem_total_mb": round(vm.total / 1048576),
            "disk_percent": disk,
            "load1": round(os.getloadavg()[0], 2),
            "net_sent_kbps": sent,
            "net_recv_kbps": recv,
        }))

    def _run(self):
        psutil.cpu_percent(interval=None)  # prime the counters
        self._net_rates()
        while not self._stop.wait(self.interval):
            self.sample_once()
