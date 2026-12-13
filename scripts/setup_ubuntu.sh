#!/usr/bin/env bash
# One-time setup for Ubuntu 24.04. Run from the project folder: bash scripts/setup_ubuntu.sh
set -e
cd "$(dirname "$0")/.."
sudo apt update
sudo apt install -y python3 python3-venv python3-pip libxcb-cursor0 libxkbcommon-x11-0 libxcb-xinerama0 libnotify-bin pulseaudio-utils
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e . --no-deps
echo
echo "Done. Start with:  source .venv/bin/activate && nexus-trace"
echo "Optional: bash scripts/install_launcher.sh   (adds NEXUS TRACE to the application menu)"
