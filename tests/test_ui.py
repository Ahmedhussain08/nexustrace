"""GUI smoke tests, run headless (offscreen)."""
import time

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from nexus_trace.core.runtime import Runtime
from nexus_trace.core.settings import Settings
from nexus_trace.ui import theme
from nexus_trace.ui.app import AppController
from nexus_trace.ui.main_window import Bridge
from nexus_trace.ui.settings_dialog import SettingsDialog
from nexus_trace.utils.sound import AlertSound


@pytest.fixture()
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyle("Fusion")
    yield a


@pytest.fixture()
def ctl(app, tmp_path):
    theme.set_theme("dark"); app.setStyleSheet(theme.QSS)
    rt = Runtime(Settings(tmp_path / "s.json"), tmp_path / "t.db")
    rt.settings.set("watch_dirs", [str(tmp_path)], save=False)
    bridge = Bridge()
    rt.handler.on_event.append(bridge.event.emit); rt.handler.on_alert.append(bridge.alert.emit)
    rt.start()
    c = AppController(app, rt, bridge, AlertSound(False)); c.show()
    yield c
    c.win.detach(); rt.close()


def pump(app, secs):
    end = time.time() + secs
    while time.time() < end:
        app.processEvents(); time.sleep(0.02)


def test_all_pages_render_and_status_bar(app, ctl):
    pump(app, 2.5)
    for i in range(len(ctl.win.pages)):
        ctl.win.nav.setCurrentRow(i); pump(app, 0.2)
        assert ctl.win.grab().width() > 0
    assert "Monitors 4/4 running" in ctl.win.status_label.text()


def test_files_page_shows_file_activity(app, ctl, tmp_path):
    import os
    folder = tmp_path / "watched"; folder.mkdir()
    assert ctl.rt.files.add_path(str(folder))
    ctl.win.files.refresh_folders()
    assert str(folder) in [ctl.win.files.folders.item(i).text() for i in range(ctl.win.files.folders.count())]
    time.sleep(0.5)
    (folder / "a.txt").write_text("x"); os.rename(folder / "a.txt", folder / "b.txt"); (folder / "b.txt").unlink()
    pump(app, 2.5)
    ctl.win.files.refresh()
    kinds = {ctl.win.files.table.item(i, 1).text() for i in range(ctl.win.files.table.rowCount())}
    assert any("created" in k for k in kinds) and any("deleted" in k for k in kinds)
    assert ctl.win.files.k["file_deleted"].value.text() != "-"


def test_theme_switch_keeps_working(app, ctl):
    pump(app, 1.5)
    ctl.win.nav.setCurrentRow(2)
    ctl.win.theme_btn.click(); pump(app, 0.5)
    assert theme.NAME == "light" and ctl.win.nav.currentRow() == 2
    assert ctl.rt.settings.get("theme") == "light"
    theme.set_theme("dark")


def test_alert_reaches_ui_and_can_be_reviewed(app, ctl, tmp_path):
    from nexus_trace.core.event import Alert
    a = Alert("high_cpu", "medium", "CPU at 99%"); ctl.rt.db.add_alert(a)
    ctl.win.alerts.refresh(); ctl.win._refresh_status()
    assert ctl.win.alerts.table.rowCount() == 1 and "(1)" in ctl.win.nav.item(5).text()
    ctl.win._review_all()
    assert "(1)" not in ctl.win.nav.item(5).text()


def test_settings_dialog_applies_rule_changes(app, ctl):
    dlg = SettingsDialog(ctl.rt, ctl.win)
    chk, spins = dlg.rule_widgets["high_cpu"]
    chk.setChecked(False); spins["threshold"].setValue(55)
    dlg.ignore.setPlainText("*.log\n*.bak")
    dlg.accept()
    cpu = next(r for r in ctl.rt.engine.rules if r.name == "high_cpu")
    assert cpu.enabled is False and cpu.threshold == 55
    assert ctl.rt.files.ignore_patterns == ["*.log", "*.bak"]
