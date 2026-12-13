.PHONY: help setup run test monitor check screenshots launcher clean

help:
	@echo "make setup        create .venv and install dependencies"
	@echo "make run          open the desktop app"
	@echo "make test         run the test suite"
	@echo "make monitor      headless monitoring in the terminal"
	@echo "make check        startup checks"
	@echo "make screenshots  capture screenshots into docs/screenshots"
	@echo "make launcher     add NEXUS TRACE to the application menu"
	@echo "make clean        remove caches"

setup:
	bash scripts/setup_ubuntu.sh

run:
	.venv/bin/python -m nexus_trace

test:
	QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest

monitor:
	.venv/bin/python -m nexus_trace monitor --events

check:
	.venv/bin/python -m nexus_trace check

screenshots:
	.venv/bin/python scripts/make_screenshots.py

launcher:
	bash scripts/install_launcher.sh

clean:
	find . -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache build dist *.egg-info
