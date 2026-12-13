"""watchdog (inotify backend on Linux). Folders can change at runtime. Noise control: ignore patterns
(fnmatch globs) and coalescing of repeated 'modified' events for the same file."""
import fnmatch
import os
import time

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from .. import config
from ..core.event import Event, EventType


class _Handler(FileSystemEventHandler):
    def __init__(self, monitor):
        self.m = monitor
        self._last_modified = {}

    def _send(self, etype, event, dest=None):
        if event.is_directory and etype == EventType.FILE_MODIFIED:
            return  # directory mtime noise
        path = event.src_path
        if self.m.is_ignored(path) or (dest and self.m.is_ignored(dest)):
            return
        if etype == EventType.FILE_MODIFIED:   # one save often produces several modify events
            now = time.time()
            if now - self._last_modified.get(path, 0) < config.FILE_MODIFY_DEDUP_SECONDS:
                return
            self._last_modified[path] = now
            if len(self._last_modified) > 5000:
                self._last_modified.clear()
        details = {"path": path, "is_directory": event.is_directory}
        if dest:
            details["dest_path"] = dest
        self.m.emit(Event(etype, "file_monitor", details))

    def on_created(self, e): self._send(EventType.FILE_CREATED, e)
    def on_modified(self, e): self._send(EventType.FILE_MODIFIED, e)
    def on_deleted(self, e): self._send(EventType.FILE_DELETED, e)
    def on_moved(self, e): self._send(EventType.FILE_MOVED, e, e.dest_path)


class FileMonitor:
    name = "file_monitor"

    def __init__(self, emit, paths, ignore_patterns=(), system_paths=()):
        self.emit = emit
        self.ignore_patterns = list(ignore_patterns)
        self._handler = _Handler(self)
        self._observer = Observer()
        self._watches = {}
        self._system = set()
        self._initial = [(p, False) for p in paths] + [(p, True) for p in system_paths]
        self.running = False

    def is_ignored(self, path) -> bool:
        base = os.path.basename(path)
        return any(fnmatch.fnmatch(path, pat) or fnmatch.fnmatch(base, pat) for pat in self.ignore_patterns)

    @property
    def paths(self):
        """User-chosen folders (the ones shown in the UI)."""
        return [p for p in self._watches if p not in self._system]

    @property
    def system_paths(self):
        return sorted(self._system)

    def start(self):
        self._observer.start()
        self.running = True
        for p, system in self._initial:
            self.add_path(p, system=system)

    def add_path(self, path, system=False) -> bool:
        path = os.path.abspath(path)
        if path in self._watches or not os.path.isdir(path) or not os.access(path, os.R_OK):
            return False
        try:
            self._watches[path] = self._observer.schedule(self._handler, path, recursive=True)
        except OSError:   # e.g. inotify watch limit reached
            return False
        if system:
            self._system.add(path)
        return True

    def remove_path(self, path) -> bool:
        path = os.path.abspath(path)
        w = self._watches.pop(path, None)
        if w is None:
            return False
        self._system.discard(path)
        self._observer.unschedule(w)
        return True

    def stop(self):
        self.running = False
        self._observer.stop()
        self._observer.join(timeout=3)
