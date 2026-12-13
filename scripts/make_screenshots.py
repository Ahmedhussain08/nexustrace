"""Captures screenshots of every page into docs/screenshots using a throwaway profile (your real data is untouched).
Runs the demo scenario first so the pages have something to show. On a desktop it uses your real display, so the
images are real Ubuntu screenshots. Headless: QT_QPA_PLATFORM=offscreen python scripts/make_screenshots.py"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "screenshots"


def main():
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from nexus_trace.core.runtime import Runtime
    from nexus_trace.core.settings import Settings
    from nexus_trace.ui import theme
    from nexus_trace.ui.app import AppController
    from nexus_trace.ui.dialogs import InvestigationDialog
    from nexus_trace.ui.main_window import Bridge
    from nexus_trace.ui.settings_dialog import SettingsDialog
    from nexus_trace.utils.sound import AlertSound

    OUT.mkdir(parents=True, exist_ok=True)
    home = tempfile.mkdtemp(prefix="nexus_shots_")
    settings = Settings(f"{home}/settings.json"); settings.set("watch_dirs", [], save=False)
    theme.set_theme("dark")
    app = QApplication(sys.argv); app.setStyle("Fusion"); app.setStyleSheet(theme.QSS)
    rt = Runtime(settings, f"{home}/t.db")
    bridge = Bridge(); rt.handler.on_event.append(bridge.event.emit); rt.handler.on_alert.append(bridge.alert.emit)
    rt.start()
    ctl = AppController(app, rt, bridge, AlertSound(False)); ctl.show()

    def save(widget, name):
        app.processEvents(); widget.grab().save(str(OUT / f"{name}.png")); print("saved", name)

    def capture():
        w = ctl.win
        for i, n in enumerate(w.names):
            w.nav.setCurrentRow(i)
            if n == "Processes":
                w.procs.tree_cb.setChecked(True)
            w._tick(); save(w, f"{i + 1:02d}_{n.lower()}")
        alert = rt.db.query_alerts()[0]
        d = InvestigationDialog(rt.db, alert["timestamp"], alert["event_id"], alert, w); d.show(); save(d, "08_investigation"); d.close()
        s = SettingsDialog(rt, w, 1); s.show(); save(s, "09_settings_rules"); s.close()
        w.nav.setCurrentRow(0); w.toggle_theme()
        QTimer.singleShot(800, lambda: (save(ctl.win, "10_overview_light"), app.quit()))

    QTimer.singleShot(1500, ctl.win._run_demo)
    QTimer.singleShot(19000, capture)
    app.exec()
    rt.close()
    theme.set_theme("dark")


if __name__ == "__main__":
    main()
