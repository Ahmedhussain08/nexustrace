#!/usr/bin/env bash
# Adds NEXUS TRACE to the application menu. Add --service to also install a systemd user service
# for headless monitoring (it is installed but not started; the command to start it is printed).
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || { echo "Run scripts/setup_ubuntu.sh first (no .venv found)."; exit 1; }
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
APP_DIR="$HOME/.local/share/applications"
mkdir -p "$ICON_DIR" "$APP_DIR"
cp "$ROOT/nexus_trace/resources/nexus_trace.svg" "$ICON_DIR/nexus-trace.svg"
sed -e "s|@EXEC@|\"$PY\" -m nexus_trace|" -e "s|@ICON@|nexus-trace|" "$ROOT/packaging/nexus-trace.desktop.in" > "$APP_DIR/nexus-trace.desktop"
chmod +x "$APP_DIR/nexus-trace.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$APP_DIR" || true
echo "Installed launcher: search for NEXUS TRACE in the application menu."
if [ "$1" = "--service" ]; then
  SVC_DIR="$HOME/.config/systemd/user"; mkdir -p "$SVC_DIR"
  sed -e "s|@PYTHON@|$PY|" "$ROOT/packaging/nexus-trace-monitor.service.in" > "$SVC_DIR/nexus-trace-monitor.service"
  systemctl --user daemon-reload
  echo "Installed service. Start it with:  systemctl --user enable --now nexus-trace-monitor"
fi
