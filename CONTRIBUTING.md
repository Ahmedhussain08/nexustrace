# Contributing

## Setup
    make setup
    make test

## Layout
- `nexus_trace/core/` events, database, settings, rule engine, event handler, runtime (no Qt imports)
- `nexus_trace/monitors/` one class per data source. Monitors only call `emit(Event(...))`.
- `nexus_trace/ui/` PySide6 interface
- `nexus_trace/utils/` startup checks, sound, notifications, demo, logging
- `tests/` pytest. GUI tests run headless with QT_QPA_PLATFORM=offscreen.

## Adding a detection rule
1. Subclass `Rule` in `core/rule_engine.py`, set `name`, `title`, `description`, `explanation`.
2. Add it to `RULE_CLASSES` and add its defaults to `core/settings.py`.
3. If it has numeric limits, list them in `PARAMS` and in `ui/settings_dialog.py`.
4. Add a test in `tests/test_rules.py`.

## Adding an event type
Add it to `EventType` in `core/event.py`, give it a summary there, then add its colour, icon and label in `ui/theme.py`.

## Workflow
Feature branch, pull request to `main`, tests must pass (CI runs them).
