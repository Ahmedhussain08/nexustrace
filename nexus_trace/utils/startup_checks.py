"""Startup checks. Returns a list of (ok, message)."""
import importlib
import os
import shutil
import sys


def run_checks(watch_dirs=()):
    results = []
    results.append((sys.version_info >= (3, 10), f"Python {sys.version.split()[0]} (need 3.10+)"))
    for mod in ("psutil", "watchdog", "PySide6"):
        try:
            importlib.import_module(mod); results.append((True, f"{mod} installed"))
        except ImportError:
            results.append((False, f"{mod} missing: pip install -r requirements.txt"))
    results.append((os.path.isdir("/proc"), "/proc available"))
    try:
        with open("/proc/sys/fs/inotify/max_user_watches") as f:
            n = int(f.read())
        results.append((n >= 8192, f"inotify max_user_watches = {n}"))
    except OSError:
        results.append((False, "cannot read inotify limits"))
    for d in watch_dirs:
        results.append((os.path.isdir(d) and os.access(d, os.R_OK), f"watch folder readable: {d} (optional, skipped if missing)"))
    results.append((os.geteuid() != 0, "running as normal user (least privilege)"))
    results.append((bool(shutil.which("notify-send")), "notify-send found (desktop notifications; optional)"))
    results.append((any(shutil.which(p) for p in ("paplay", "pw-play", "aplay")), "audio player found (alert sound; optional)"))
    return results
