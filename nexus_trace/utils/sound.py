"""Alert sound. Generates a short two-tone beep WAV (no audio files shipped) and plays it with QSoundEffect.
Falls back to the system beep if Qt multimedia is unavailable."""
import math
import os
import shutil
import struct
import subprocess
import tempfile
import wave


def write_alert_wav(path, rate=22050):
    frames = bytearray()
    for freq, dur in ((880, 0.12), (0, 0.04), (660, 0.20)):
        n = int(rate * dur)
        for i in range(n):
            env = min(1.0, i / (rate * 0.005), (n - i) / (rate * 0.03))
            v = 0 if freq == 0 else int(12000 * env * math.sin(2 * math.pi * freq * i / rate))
            frames += struct.pack("<h", v)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(bytes(frames))
    return path


class AlertSound:
    """Plays the WAV through whichever system player exists (paplay, pw-play, aplay). A separate process is used
    on purpose: audio problems can never crash the app. Falls back to the Qt system beep."""
    PLAYERS = ("paplay", "pw-play", "aplay")

    def __init__(self, enabled=True):
        self.enabled = enabled
        self._player = next((p for p in self.PLAYERS if shutil.which(p)), None)
        self._path = write_alert_wav(os.path.join(tempfile.gettempdir(), "nexus_trace_alert.wav"))

    def play(self, force=False):
        if not (self.enabled or force):
            return
        if self._player:
            try:
                subprocess.Popen([self._player, str(self._path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except OSError:
                pass
        from PySide6.QtWidgets import QApplication
        QApplication.beep()
