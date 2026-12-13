"""Colours, labels and the global Qt stylesheet. Two palettes: dark (default) and light.
Call set_theme(name) before building any window; every module reads colours as theme.X at use time."""

PALETTES = {
    "dark": dict(BG="#0a0e1a", PANEL="#111a2e", PANEL2="#16223d", BORDER="#223052", ALT="#0f1830",
                 TEXT="#dbe6ff", MUTED="#7f8db3", CYAN="#00e5ff", VIOLET="#8b5cf6", GREEN="#2ee59d",
                 AMBER="#ffb020", RED="#ff4d6d", PINK="#ff6bd6", ORANGE="#ff8a3d", BLUE="#4da3ff", FRESH="#10302a", DIM="#1a6b4d", ON_ACCENT="#04101c"),
    "light": dict(BG="#f1f5fc", PANEL="#ffffff", PANEL2="#e9f0fb", BORDER="#cfdaee", ALT="#f6f9ff",
                  TEXT="#14203a", MUTED="#5d6b8a", CYAN="#0b8fb0", VIOLET="#6d3fd6", GREEN="#08915f",
                  AMBER="#c66a00", RED="#d6203f", PINK="#b61fb0", ORANGE="#d9480f", BLUE="#1d6fd8", FRESH="#d6f4e6", DIM="#9ad8bf", ON_ACCENT="#ffffff"),
}

TYPE_ICONS = {
    "process_start": "▶", "process_exit": "■", "file_created": "＋", "file_modified": "✎",
    "file_deleted": "✖", "file_moved": "➜", "access_restricted": "◆", "resource_sample": "·", "port_opened": "◈", "connection_new": "⇄",
}
TYPE_LABELS = {
    "process_start": "Process started", "process_exit": "Process exited", "file_created": "File created",
    "file_modified": "File modified", "file_deleted": "File deleted", "file_moved": "File renamed",
    "access_restricted": "Access check", "resource_sample": "Resource sample", "port_opened": "Port opened", "connection_new": "New connection",
}


def _qss(p):
    return f"""
QMainWindow, QDialog {{ background: {p['BG']}; }}
QWidget {{ color: {p['TEXT']}; font-family: 'Ubuntu','Inter','Segoe UI',sans-serif; font-size: 13px; }}
QLabel {{ background: transparent; }}
QFrame#card {{ background: {p['PANEL']}; border: 1px solid {p['BORDER']}; border-radius: 14px; }}
QFrame#header {{ background: {p['PANEL']}; border-bottom: 1px solid {p['BORDER']}; }}
QLabel#cardTitle {{ color: {p['MUTED']}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
QListWidget#nav {{ background: {p['PANEL']}; border: none; border-right: 1px solid {p['BORDER']}; outline: 0; padding-top: 10px; }}
QListWidget#nav::item {{ padding: 13px 22px; margin: 3px 10px; border-radius: 10px; color: {p['MUTED']}; font-size: 14px; }}
QListWidget#nav::item:hover {{ background: {p['PANEL2']}; color: {p['TEXT']}; }}
QListWidget#nav::item:selected {{ background: {p['PANEL2']}; color: {p['CYAN']}; border-left: 3px solid {p['CYAN']}; }}
QTableWidget, QTreeWidget {{ background: {p['PANEL']}; alternate-background-color: {p['ALT']}; border: 1px solid {p['BORDER']}; border-radius: 10px;
               gridline-color: transparent; selection-background-color: {p['PANEL2']}; selection-color: {p['CYAN']}; outline: 0; }}
QTableWidget::item, QTreeWidget::item {{ padding: 4px 6px; border: none; }}
QHeaderView::section {{ background: {p['PANEL2']}; color: {p['MUTED']}; border: none; padding: 8px; font-weight: 700; font-size: 11px; }}
QListWidget {{ background: transparent; border: none; outline: 0; }}
QListWidget::item {{ padding: 4px 2px; }}
QPushButton {{ background: {p['PANEL2']}; border: 1px solid {p['BORDER']}; border-radius: 9px; padding: 8px 16px; }}
QPushButton:hover {{ border-color: {p['CYAN']}; color: {p['CYAN']}; }}
QPushButton#primary {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {p['CYAN']}, stop:1 {p['VIOLET']});
                       color: {p['ON_ACCENT']}; font-weight: 700; border: none; }}
QPushButton#primary:hover {{ color: {p['ON_ACCENT']}; }}
QPushButton#ghost {{ background: transparent; padding: 6px 12px; }}
QLineEdit, QComboBox, QDateTimeEdit, QSpinBox {{ background: {p['PANEL2']}; border: 1px solid {p['BORDER']}; border-radius: 8px; padding: 6px 10px; }}
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus, QSpinBox:focus {{ border-color: {p['CYAN']}; }}
QComboBox QAbstractItemView {{ background: {p['PANEL2']}; selection-background-color: {p['BORDER']}; border: 1px solid {p['BORDER']}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {p['BORDER']}; background: {p['PANEL2']}; }}
QCheckBox::indicator:checked {{ background: {p['CYAN']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {p['BORDER']}; border-radius: 5px; min-height: 30px; }}
QScrollBar:horizontal {{ height: 0; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QMenuBar {{ background: {p['PANEL']}; color: {p['TEXT']}; border-bottom: 1px solid {p['BORDER']}; padding: 2px 8px; }}
QMenuBar::item {{ padding: 6px 12px; border-radius: 6px; background: transparent; }}
QMenuBar::item:selected {{ background: {p['PANEL2']}; color: {p['CYAN']}; }}
QMenu {{ background: {p['PANEL']}; border: 1px solid {p['BORDER']}; padding: 6px; }}
QMenu::item {{ padding: 7px 30px 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p['PANEL2']}; color: {p['CYAN']}; }}
QMenu::separator {{ height: 1px; background: {p['BORDER']}; margin: 6px 10px; }}
QTabWidget::pane {{ border: 1px solid {p['BORDER']}; border-radius: 10px; top: -1px; }}
QTabBar::tab {{ background: transparent; padding: 10px 22px; color: {p['MUTED']}; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {p['CYAN']}; border-bottom: 2px solid {p['CYAN']}; }}
QPlainTextEdit {{ background: {p['PANEL2']}; border: 1px solid {p['BORDER']}; border-radius: 8px; padding: 6px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QToolTip {{ background: {p['PANEL2']}; color: {p['TEXT']}; border: 1px solid {p['CYAN']}; }}
QMessageBox {{ background: {p['BG']}; }}
"""


def set_theme(name: str) -> None:
    pal = PALETTES.get(name, PALETTES["dark"])
    g = globals()
    g.update(pal)
    g["NAME"] = name if name in PALETTES else "dark"
    g["TYPE_COLORS"] = {"process_start": pal["GREEN"], "process_exit": pal["MUTED"], "file_created": pal["CYAN"],
                        "file_modified": pal["AMBER"], "file_deleted": pal["RED"], "file_moved": pal["VIOLET"],
                        "access_restricted": pal["PINK"], "resource_sample": pal["MUTED"], "port_opened": pal["ORANGE"], "connection_new": pal["BLUE"]}
    g["SEV_COLORS"] = {"low": pal["CYAN"], "medium": pal["AMBER"], "high": pal["RED"]}
    g["LEVEL_COLORS"] = {"CALM": pal["GREEN"], "ELEVATED": pal["AMBER"], "CRITICAL": pal["RED"]}
    g["QSS"] = _qss(pal)


set_theme("dark")
