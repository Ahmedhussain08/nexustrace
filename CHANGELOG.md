# Changelog

## 1.0.0

### Monitoring
- Process monitor: start and exit events with PID, name, state, executable path; live process table and process tree
- Resource monitor: CPU, memory, disk, load average, network throughput
- File activity monitor: create, modify, delete, rename in chosen folders, with ignore patterns and duplicate event coalescing. Files page with counters, active folders and recent events
- Network monitor: new listening ports, optional new outbound connections, live connection table
- Least privilege demonstration: reports how many processes cannot be fully inspected as a normal user

### Detection
- Eight configurable rules: high CPU, high memory, process then file change, mass file deletion, process spawn burst, sensitive location change, program started from a temp folder, new listening port
- Threat level (calm, elevated, critical) from recent unreviewed alerts

### Investigation
- Context view: everything within 15 seconds of an alert or event
- Analyst notes, reviewed status, incident reports (HTML), activity reports (HTML), CSV export

### Application
- Desktop app with dark and light themes, menu bar, keyboard shortcuts, settings dialog, status bar, toast and desktop notifications, alert sound
- Command line: monitor, alerts, report, export, check
- Settings saved as JSON, XDG folder layout, portable mode with --home
- Versioned SQLite schema with migrations, rotating log file, single instance lock
- Demo scenario that safely triggers six alerts
- Packaging: pyproject.toml, desktop launcher installer, systemd user service template, CI workflow, test suite
