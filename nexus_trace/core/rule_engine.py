"""Detection rules. Each rule inspects the newest event (and recent history) and may return an Alert.
Rules are configured from settings.json through RuleEngine.reload(); every rule can be switched off."""
from __future__ import annotations
from collections import deque

from .. import config
from .event import Alert, Event, EventType, Severity


class Rule:
    name = "base"
    title = "Base rule"
    description = ""
    explanation = ""
    PARAMS: tuple = ()          # attribute names that can be set from settings

    def __init__(self):
        self.enabled = True

    def configure(self, cfg: dict):
        self.enabled = bool(cfg.get("enabled", True))
        for key in self.PARAMS:
            if key in cfg:
                setattr(self, key, type(getattr(self, key))(cfg[key]))

    def evaluate(self, event: Event, history: deque) -> Alert | None:
        raise NotImplementedError


class HighCpuRule(Rule):
    name, title = "high_cpu", "High CPU"
    description = "System-wide CPU at or above the limit (percent)."
    explanation = "System-wide CPU stayed above the configured limit. Open the Processes tab and sort by CPU % to find the busy process."
    PARAMS = ("threshold",)

    def __init__(self, threshold=config.CPU_ALERT_PERCENT, cooldown=config.CPU_ALERT_COOLDOWN_SECONDS):
        super().__init__()
        self.threshold, self.cooldown, self._last = float(threshold), cooldown, 0.0

    def evaluate(self, event, history):
        if event.type != EventType.RESOURCE_SAMPLE:
            return None
        cpu = event.details.get("cpu_percent", 0)
        if cpu >= self.threshold and event.timestamp - self._last >= self.cooldown:
            self._last = event.timestamp
            return Alert(self.name, Severity.MEDIUM, f"CPU at {cpu:.1f}% (limit {self.threshold:.0f}%)", event.timestamp, event.id)
        return None


class HighMemoryRule(Rule):
    name, title = "high_memory", "High memory"
    description = "RAM usage at or above the limit (percent)."
    explanation = "Memory use is close to the limit. Sort the Processes tab by Memory % to find the cause. Running out of RAM makes the system slow and can kill processes."
    PARAMS = ("threshold",)

    def __init__(self, threshold=config.MEM_ALERT_PERCENT, cooldown=config.MEM_ALERT_COOLDOWN_SECONDS):
        super().__init__()
        self.threshold, self.cooldown, self._last = float(threshold), cooldown, 0.0

    def evaluate(self, event, history):
        if event.type != EventType.RESOURCE_SAMPLE:
            return None
        mem = event.details.get("mem_percent", 0)
        if mem >= self.threshold and event.timestamp - self._last >= self.cooldown:
            self._last = event.timestamp
            return Alert(self.name, Severity.MEDIUM, f"Memory at {mem:.1f}% (limit {self.threshold:.0f}%)", event.timestamp, event.id)
        return None


class ProcessThenFileRule(Rule):
    """New process followed by file changes within N seconds.
    NOTE: inotify does not report WHICH process touched a file, so this is time correlation only."""
    name, title = "process_then_file_change", "Process then file change"
    description = "A new process starts, then files change in a watched folder (window in seconds)."
    explanation = ("A new process appeared moments before files changed in a watched folder. inotify cannot say which process "
                   "touched the file, so treat this as a lead, not proof.")
    PARAMS = ("window",)

    def __init__(self, window=config.PROCESS_THEN_FILE_WINDOW_SECONDS, cooldown=config.PROCESS_THEN_FILE_COOLDOWN_SECONDS):
        super().__init__()
        self.window, self.cooldown, self._last = float(window), cooldown, 0.0

    def evaluate(self, event, history):
        if event.type not in EventType.FILE_TYPES or event.timestamp - self._last < self.cooldown:
            return None
        for past in reversed(history):
            if event.timestamp - past.timestamp > self.window:
                break
            if past.type == EventType.PROCESS_START:
                self._last = event.timestamp
                return Alert(self.name, Severity.HIGH, f"{past.summary()} started, then {event.type} on {event.summary()}",
                             event.timestamp, event.id)
        return None


class MassDeleteRule(Rule):
    name, title = "mass_file_deletion", "Mass file deletion"
    description = "Many files deleted within a short window (count, window in seconds)."
    explanation = "Many files were deleted within seconds. Normal during a cleanup, suspicious if you did not do it."
    PARAMS = ("count", "window")

    def __init__(self, count=config.MASS_DELETE_COUNT, window=config.MASS_DELETE_WINDOW_SECONDS,
                 cooldown=config.MASS_DELETE_COOLDOWN_SECONDS):
        super().__init__()
        self.count, self.window, self.cooldown = int(count), float(window), cooldown
        self._times: deque = deque()
        self._last = 0.0

    def evaluate(self, event, history):
        if event.type != EventType.FILE_DELETED:
            return None
        self._times.append(event.timestamp)
        while self._times and event.timestamp - self._times[0] > self.window:
            self._times.popleft()
        if len(self._times) >= self.count and event.timestamp - self._last >= self.cooldown:
            self._last = event.timestamp
            return Alert(self.name, Severity.HIGH, f"{len(self._times)} files deleted within {self.window:.0f}s", event.timestamp, event.id)
        return None


class SpawnBurstRule(Rule):
    name, title = "process_spawn_burst", "Process spawn burst"
    description = "Many new processes in a short window (count, window in seconds)."
    explanation = "A large number of processes started almost at once. This is normal for builds and installs, but also how fork bombs and some malware behave."
    PARAMS = ("count", "window")

    def __init__(self, count=config.SPAWN_BURST_COUNT, window=config.SPAWN_BURST_WINDOW_SECONDS,
                 cooldown=config.SPAWN_BURST_COOLDOWN_SECONDS):
        super().__init__()
        self.count, self.window, self.cooldown = int(count), float(window), cooldown
        self._times: deque = deque()
        self._last = 0.0

    def evaluate(self, event, history):
        if event.type != EventType.PROCESS_START:
            return None
        self._times.append(event.timestamp)
        while self._times and event.timestamp - self._times[0] > self.window:
            self._times.popleft()
        if len(self._times) >= self.count and event.timestamp - self._last >= self.cooldown:
            self._last = event.timestamp
            return Alert(self.name, Severity.MEDIUM, f"{len(self._times)} processes started within {self.window:.0f}s", event.timestamp, event.id)
        return None


class SensitivePathRule(Rule):
    name, title = "sensitive_path_change", "Sensitive location changed"
    description = "Files change in credential or autostart locations (SSH keys, autostart entries)."
    explanation = ("Files changed in a location attackers like to use: ~/.ssh holds login keys and ~/.config/autostart decides what runs at login. "
                   "If you did not make this change, investigate.")

    def __init__(self, patterns=("/.ssh/", "/.config/autostart/"), cooldown=30):
        super().__init__()
        self.patterns, self.cooldown, self._last = list(patterns), cooldown, {}

    def evaluate(self, event, history):
        if event.type not in EventType.FILE_TYPES:
            return None
        paths = [str(event.details.get("path", "")), str(event.details.get("dest_path", ""))]
        for path in paths:
            probe = path.rstrip("/") + "/"
            hit = next((p for p in self.patterns if p and p in probe), None)
            if hit:
                if event.timestamp - self._last.get(hit, 0) < self.cooldown:
                    return None
                self._last[hit] = event.timestamp
                return Alert(self.name, Severity.HIGH, f"{event.type} in sensitive location: {path}", event.timestamp, event.id)
        return None


class TempExecRule(Rule):
    name, title = "process_from_temp", "Program running from a temp folder"
    description = "A process starts from /tmp, /dev/shm or /var/tmp."
    explanation = ("Legitimate software is almost never started from a temporary folder. Droppers and exploit kits often are. "
                   "Check the executable path in the process details.")

    def __init__(self, dirs=("/tmp/", "/dev/shm/", "/var/tmp/"), cooldown=60):
        super().__init__()
        self.dirs, self.cooldown, self._seen = list(dirs), cooldown, {}

    def evaluate(self, event, history):
        if event.type != EventType.PROCESS_START:
            return None
        exe = event.details.get("exe") or ""
        if exe and any(exe.startswith(d) for d in self.dirs):
            if event.timestamp - self._seen.get(exe, 0) < self.cooldown:
                return None
            self._seen[exe] = event.timestamp
            return Alert(self.name, Severity.HIGH, f"{event.details.get('name', '?')} (PID {event.details.get('pid', '?')}) started from {exe}",
                         event.timestamp, event.id)
        return None


class NewListeningPortRule(Rule):
    name, title = "new_listening_port", "New listening port"
    description = "A program starts accepting network connections."
    explanation = ("A program opened a network port and is waiting for connections. On 127.0.0.1 only your own machine can reach it. "
                   "On 0.0.0.0 or :: the whole network can, which is a bigger exposure.")

    def evaluate(self, event, history):
        if event.type != EventType.PORT_OPENED:
            return None
        d = event.details
        exposed = d.get("exposed", False)
        return Alert(self.name, Severity.HIGH if exposed else Severity.MEDIUM,
                     f"{event.summary()}" + ("  [reachable from the network]" if exposed else "  [local only]"), event.timestamp, event.id)


RULE_CLASSES = [HighCpuRule, HighMemoryRule, ProcessThenFileRule, MassDeleteRule, SpawnBurstRule,
                SensitivePathRule, TempExecRule, NewListeningPortRule]
RULE_EXPLANATIONS = {c.name: c.explanation for c in RULE_CLASSES}


def default_rules() -> list[Rule]:
    return [c() for c in RULE_CLASSES]


class RuleEngine:
    def __init__(self, rules: list[Rule] | None = None, history_size=500):
        self.rules = rules if rules is not None else default_rules()
        self.history: deque = deque(maxlen=history_size)

    @classmethod
    def from_settings(cls, settings):
        eng = cls()
        eng.reload(settings)
        return eng

    def reload(self, settings):
        for r in self.rules:
            r.configure(settings.rule(r.name))
            if isinstance(r, SensitivePathRule):
                r.patterns = list(settings.get("sensitive_patterns", r.patterns))
            elif isinstance(r, TempExecRule):
                r.dirs = list(settings.get("temp_exec_dirs", r.dirs))

    def check(self, event: Event) -> list[Alert]:
        alerts = [a for r in self.rules if r.enabled and (a := r.evaluate(event, self.history))]
        self.history.append(event)
        return alerts
