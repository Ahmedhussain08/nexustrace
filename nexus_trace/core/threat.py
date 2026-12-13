"""Threat level: recent unreviewed alerts, weighted by severity, fading with age (10 minute decay)."""
import math
import time

WEIGHTS = {"low": 1, "medium": 3, "high": 6}


def threat_level(db, now=None):
    now = now or time.time()
    alerts = db.query_alerts(limit=500, since=now - 1800, include_reviewed=False)
    score = sum(WEIGHTS.get(a["severity"], 1) * math.exp(-(now - a["timestamp"]) / 600) for a in alerts)
    level = "CALM" if score < 2.5 else "ELEVATED" if score < 7 else "CRITICAL"
    return round(score, 1), level
