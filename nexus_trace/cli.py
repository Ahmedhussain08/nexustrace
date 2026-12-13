"""Command line interface. `nexus-trace` with no command opens the GUI.

    nexus-trace                      open the desktop app
    nexus-trace monitor              headless monitoring, alerts printed to the terminal
    nexus-trace alerts               list recent alerts
    nexus-trace report -o r.html     printable report
    nexus-trace export -o e.csv      events as CSV
    nexus-trace check                startup checks
"""
from __future__ import annotations
import argparse
import json
import os
import signal
import sys
import threading
import time

from . import __version__, paths

COLORS = {"high": "\033[91m", "medium": "\033[93m", "low": "\033[96m", "end": "\033[0m", "dim": "\033[90m"}


def _c(text, key, tty=True):
    return f"{COLORS[key]}{text}{COLORS['end']}" if tty else text


def build_parser():
    p = argparse.ArgumentParser(prog="nexus-trace", description="Real-time Linux activity monitoring and security event investigation.")
    p.add_argument("--version", action="version", version=f"nexus-trace {__version__}")
    p.add_argument("--home", metavar="DIR", help="keep config, data and logs under DIR (portable mode)")
    p.add_argument("-v", "--verbose", action="store_true", help="debug logging to the terminal")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("gui", help="open the desktop app (default)")
    m = sub.add_parser("monitor", help="run headless and print alerts")
    m.add_argument("--watch", action="append", default=[], metavar="DIR", help="extra folder to watch (repeatable)")
    m.add_argument("--duration", type=float, metavar="SECONDS", help="stop after this many seconds")
    m.add_argument("--events", action="store_true", help="also print every process and file event")
    a = sub.add_parser("alerts", help="list recent alerts")
    a.add_argument("--limit", type=int, default=20)
    a.add_argument("--json", action="store_true")
    r = sub.add_parser("report", help="write a printable HTML report")
    r.add_argument("-o", "--output", default="nexus_trace_report.html")
    r.add_argument("--hours", type=float, help="only the last N hours")
    e = sub.add_parser("export", help="write events as CSV")
    e.add_argument("-o", "--output", default="nexus_trace_events.csv")
    e.add_argument("--hours", type=float)
    sub.add_parser("check", help="run startup checks")
    return p


def cmd_check(_args):
    from .core.settings import Settings
    from .utils.startup_checks import run_checks
    bad = 0
    for ok, msg in run_checks(Settings(paths.settings_path()).get("watch_dirs", [])):
        optional = "optional" in msg
        tag = "[ OK ]" if ok else ("[warn]" if optional else "[FAIL]")
        bad += (not ok and not optional)
        print(f"{tag} {msg}")
    return 1 if bad else 0


def cmd_monitor(args):
    from .core.runtime import Runtime
    from .utils.logging_setup import setup_logging
    setup_logging(args.verbose, to_console=False)
    rt = Runtime(extra_watch=args.watch)
    tty = sys.stdout.isatty()
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())

    def on_alert(a):
        print(f"{time.strftime('%H:%M:%S')} " + _c(f"[{a.severity.upper():6}] {a.rule}", a.severity, tty) + f"  {a.message}", flush=True)

    def on_event(e):
        if args.events and e.type != "resource_sample":
            print(_c(f"{time.strftime('%H:%M:%S')}   {e.type:18} {e.summary()}", "dim", tty), flush=True)

    rt.handler.on_alert.append(on_alert); rt.handler.on_event.append(on_event)
    rt.start()
    print(f"NEXUS TRACE {__version__} monitoring. Watching: {', '.join(rt.files.paths + rt.files.system_paths) or 'no folders'}. Ctrl+C to stop.")
    stop.wait(args.duration)
    rt.stop()
    st = rt.db.stats()
    print(f"\nStopped. {rt.handler.events_total} events and {rt.handler.alerts_total} alerts this session ({st['events']} events stored in total).")
    rt.db.close()
    return 0


def cmd_alerts(args):
    from .core.database import Database
    db = Database(paths.db_path())
    rows = db.query_alerts(limit=args.limit)
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    if not rows:
        print("No alerts stored.")
    for a in rows:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(a['timestamp']))}  {a['severity'].upper():6}  {a['rule']:26}  {a['message']}"
              + ("  (reviewed)" if a["reviewed"] else ""))
    return 0


def cmd_report(args):
    from .core import report
    from .core.database import Database
    db = Database(paths.db_path())
    since = time.time() - args.hours * 3600 if args.hours else None
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(report.build_report_html(db, since))
    print(f"Report written to {os.path.abspath(args.output)}")
    return 0


def cmd_export(args):
    from .core import report
    from .core.database import Database
    db = Database(paths.db_path())
    since = time.time() - args.hours * 3600 if args.hours else None
    n = report.export_csv(db, args.output, since)
    print(f"{n} events written to {os.path.abspath(args.output)}")
    return 0


def cmd_gui(args):
    from .utils.logging_setup import setup_logging
    setup_logging(args.verbose, to_console=args.verbose)
    from .ui.launcher import run_gui
    return run_gui()


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.home:
        os.environ["NEXUS_TRACE_HOME"] = os.path.abspath(os.path.expanduser(args.home))
    handlers = {"monitor": cmd_monitor, "alerts": cmd_alerts, "report": cmd_report, "export": cmd_export,
                "check": cmd_check, "gui": cmd_gui, None: cmd_gui}
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
