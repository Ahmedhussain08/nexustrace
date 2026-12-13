"""Built-in defaults for intervals and rule limits. User changes are saved in settings.json (see core/settings.py)."""
from pathlib import Path

PROCESS_POLL_SECONDS = 1.0
RESOURCE_SAMPLE_SECONDS = 2.0
NETWORK_POLL_SECONDS = 3.0
PRUNE_EVERY_SECONDS = 600
FILE_MODIFY_DEDUP_SECONDS = 0.5

DEFAULT_WATCH_DIRS = [str(Path.home() / "Documents"), str(Path.home() / "Downloads")]
# Watched silently in the background if they exist (common persistence and credential locations).
SENSITIVE_DIRS = [str(Path.home() / ".ssh"), str(Path.home() / ".config" / "autostart")]

CPU_ALERT_PERCENT = 90.0
CPU_ALERT_COOLDOWN_SECONDS = 30
MEM_ALERT_PERCENT = 90.0
MEM_ALERT_COOLDOWN_SECONDS = 60
PROCESS_THEN_FILE_WINDOW_SECONDS = 5
PROCESS_THEN_FILE_COOLDOWN_SECONDS = 30
MASS_DELETE_COUNT = 10
MASS_DELETE_WINDOW_SECONDS = 10
MASS_DELETE_COOLDOWN_SECONDS = 60
SPAWN_BURST_COUNT = 30
SPAWN_BURST_WINDOW_SECONDS = 5
SPAWN_BURST_COOLDOWN_SECONDS = 60
