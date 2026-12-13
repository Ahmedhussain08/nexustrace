"""Desktop notifications through notify-send (libnotify). Runs as a separate process so it can never crash the app."""
import shutil
import subprocess


def send(title: str, body: str, urgency: str = "normal") -> bool:
    exe = shutil.which("notify-send")
    if not exe:
        return False
    try:
        subprocess.Popen([exe, "-a", "NEXUS TRACE", "-u", urgency, title, body],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False
