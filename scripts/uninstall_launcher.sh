#!/usr/bin/env bash
rm -f "$HOME/.local/share/applications/nexus-trace.desktop" "$HOME/.local/share/icons/hicolor/scalable/apps/nexus-trace.svg"
systemctl --user disable --now nexus-trace-monitor 2>/dev/null || true
rm -f "$HOME/.config/systemd/user/nexus-trace-monitor.service"
echo "Launcher and service removed. Your data in ~/.local/share/nexus-trace and settings in ~/.config/nexus-trace are kept."
