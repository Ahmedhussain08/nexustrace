"""Base class for threaded polling monitors."""
from __future__ import annotations
import threading
from typing import Callable

from ..core.event import Event


class BaseMonitor:
    name = "base"

    def __init__(self, emit: Callable[[Event], None]):
        self.emit = emit
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=self.name, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)

    def _run(self):
        raise NotImplementedError
