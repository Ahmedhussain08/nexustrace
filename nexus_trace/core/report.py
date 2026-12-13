"""Printable HTML incident reports and CSV export. Black and white, self-contained, no external files."""
from __future__ import annotations
import csv
import html
import platform
import time

from .event import EventType
from .rule_engine import RULE_EXPLANATIONS

CSS = """body{font-family:Arial,Helvetica,sans-serif;color:#000;margin:32px;max-width:980px}
h1{font-size:22px;border-bottom:3px solid #000;padding-bottom:6px}h2{font-size:15px;margin-top:26px;border-bottom:1px solid #000}
table{border-collapse:collapse;width:100%;font-size:12px;margin-top:8px}th,td{border:1px solid #000;padding:5px 7px;text-align:left;vertical-align:top}
th{background:#e6e6e6}.meta{font-size:12px}.hit{font-weight:bold;background:#f0f0f0}small{color:#444}"""


def _ts(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


def _e(x):
    return html.escape(str(x))


def _page(title, body):
    return f"<!doctype html><html><head><meta charset='utf-8'><title>{_e(title)}</title><style>{CSS}</style></head><body>{body}</body></html>"


def _events_table(rows, highlight_id=None):
    out = ["<table><tr><th>Time</th><th>Type</th><th>Source</th><th>Details</th></tr>"]
    for r in rows:
        cls = " class='hit'" if highlight_id is not None and r["id"] == highlight_id else ""
        out.append(f"<tr{cls}><td>{_ts(r['timestamp'])}</td><td>{_e(r['type'])}</td><td>{_e(r['source'])}</td><td>{_e(r['summary'])}</td></tr>")
    out.append("</table>")
    return "".join(out)


def build_report_html(db, since=None, until=None, title="NEXUS TRACE Activity Report"):
    now = time.time()
    counts = db.count_by_type(since, until)
    events = [e for e in reversed(db.query_events(since=since, until=until, exclude_types=(EventType.RESOURCE_SAMPLE,), limit=500))]
    alerts = [a for a in db.query_alerts(limit=500) if (since is None or a["timestamp"] >= since) and (until is None or a["timestamp"] <= until)]
    rng = f"{_ts(since) if since else 'beginning'} to {_ts(until) if until else _ts(now)}"
    body = [f"<h1>{_e(title)}</h1><p class='meta'>Host: {_e(platform.node())} | Generated: {_ts(now)} | Range: {_e(rng)}</p>"]
    body.append("<h2>Summary</h2><table><tr><th>Event type</th><th>Count</th></tr>")
    for t in EventType.ALL:
        body.append(f"<tr><td>{t}</td><td>{counts.get(t, 0)}</td></tr>")
    body.append(f"<tr><th>Alerts raised</th><th>{len(alerts)}</th></tr></table>")
    body.append("<h2>Alerts</h2>")
    if alerts:
        body.append("<table><tr><th>Time</th><th>Severity</th><th>Rule</th><th>Message</th><th>Reviewed</th><th>Analyst note</th></tr>")
        for a in alerts:
            body.append(f"<tr><td>{_ts(a['timestamp'])}</td><td>{_e(a['severity'])}</td><td>{_e(a['rule'])}</td><td>{_e(a['message'])}</td><td>{'yes' if a['reviewed'] else 'no'}</td><td>{_e(a.get('note', ''))}</td></tr>")
        body.append("</table>")
    else:
        body.append("<p>No alerts in this range.</p>")
    body.append("<h2>Alerts by rule</h2><table><tr><th>Rule</th><th>Count</th></tr>")
    by_rule = {}
    for a in alerts:
        by_rule[a["rule"]] = by_rule.get(a["rule"], 0) + 1
    for k, v in sorted(by_rule.items(), key=lambda kv: -kv[1]):
        body.append(f"<tr><td>{_e(k)}</td><td>{v}</td></tr>")
    body.append("</table>")
    body.append(f"<h2>Event timeline (latest {len(events)}, resource samples excluded)</h2>")
    body.append(_events_table(events))
    body.append("<p><small>NEXUS TRACE is a monitoring aid, not an antivirus. Findings are leads for investigation, not proof.</small></p>")
    return _page(title, "".join(body))


def build_incident_html(db, alert, window=15):
    ts = alert["timestamp"]
    events = db.events_between(ts - window, ts + window)
    trig = alert.get("event_id")
    body = [f"<h1>Incident: {_e(alert['rule'])}</h1>",
            f"<p class='meta'>Host: {_e(platform.node())} | Severity: <b>{_e(alert['severity']).upper()}</b> | Time: {_ts(ts)} | Reviewed: {'yes' if alert.get('reviewed') else 'no'}</p>",
            f"<h2>What was detected</h2><p>{_e(alert['message'])}</p>",
            f"<h2>Why it matters</h2><p>{_e(RULE_EXPLANATIONS.get(alert['rule'], ''))}</p>",
            f"<h2>Analyst note</h2><p>{_e(alert.get('note') or 'No note written.')}</p>",
            f"<h2>Events within {window} seconds of the alert</h2>", _events_table(events, trig),
            "<p><small>The highlighted row is the event that triggered the rule.</small></p>"]
    return _page("Incident report", "".join(body))


def export_csv(db, path, since=None, until=None):
    rows = db.query_events(since=since, until=until, limit=1_000_000)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time", "type", "source", "summary", "details_json"])
        for r in reversed(rows):
            w.writerow([_ts(r["timestamp"]), r["type"], r["source"], r["summary"], r["details"]])
    return len(rows)
