# NEXUS TRACE

Real-time Linux system activity monitoring and security event investigation tool.
Operating Systems course project. Ubuntu 24.04 LTS, Python 3, PySide6, psutil, watchdog (inotify), SQLite.

![Overview](docs/screenshots/01_overview.png)

NEXUS TRACE watches processes, resources, network ports and file changes, puts everything on one chronological
timeline stored in a local database, and applies configurable rules that flag unusual combinations of activity.
You can then investigate an alert, see what happened around it, add notes, and export a report.

## Install
    bash scripts/setup_ubuntu.sh          # one time: venv, dependencies, desktop packages
    source .venv/bin/activate
    nexus-trace                           # opens the desktop app
    bash scripts/install_launcher.sh      # optional: add it to the application menu

No install needed to try it: `python main.py` works from the project folder.

## Six core functionalities
| # | Functionality | What it does |
|---|---|---|
| 1 | Process monitoring | Start and exit events with PID, parent, state and executable. Live table, process tree, inspector |
| 2 | Resource monitoring | CPU, memory, disk, load and network speed. Live charts, top processes |
| 3 | File activity monitoring | Create, modify, delete, rename in chosen folders. Counters, most active folders, ignore patterns |
| 4 | Event timeline and local database | Every event timestamped in SQLite. Searchable by type, text and date |
| 5 | Rule based alerts | Eight configurable rules, threat level, toast, sound, desktop notification |
| 6 | Investigation and reporting | Context around any alert, analyst notes, reviewed status, HTML reports, CSV export |

Each one has its own page or section in the app, a 30 second demo and tests: see [docs/CORE_FUNCTIONALITIES.md](docs/CORE_FUNCTIONALITIES.md).

Supporting features: network page, command line mode, settings dialog, dark and light theme, notifications, a demo button that safely triggers six alerts.

## Detection rules
| Rule | Triggers when | Severity |
|---|---|---|
| high_cpu | System CPU at or above the limit | medium |
| high_memory | RAM usage at or above the limit | medium |
| process_then_file_change | A new process starts, then watched files change within the window | high |
| mass_file_deletion | Many files deleted within a short window | high |
| process_spawn_burst | Many processes start within a short window | medium |
| sensitive_path_change | Files change in ~/.ssh or ~/.config/autostart | high |
| process_from_temp | A program starts from /tmp, /dev/shm or /var/tmp | high |
| new_listening_port | A program starts listening on a network port | medium, high if reachable from the network |

Every rule can be switched off and tuned in Settings (Ctrl+,).

## Command line
    nexus-trace monitor --events          # headless, prints alerts (Ctrl+C to stop)
    nexus-trace alerts --limit 10
    nexus-trace report --hours 24 -o report.html
    nexus-trace export -o events.csv
    nexus-trace check                     # startup checks
    nexus-trace --home /media/usb/nt      # portable mode: all files under one folder

## Architecture
    monitors -> EventHandler.submit() -> SQLite + RuleEngine -> alerts -> Qt UI (signals) / CLI output

    nexus_trace/core/       events, database, settings, rule engine, event handler, runtime (no Qt)
    nexus_trace/monitors/   process, resource, network, file monitors
    nexus_trace/ui/         theme, widgets, pages, dialogs, main window
    nexus_trace/utils/      startup checks, demo, sound, notifications, logging
    tests/                  pytest suite (headless GUI tests included)
    docs/                   architecture, user guide, test plan, proposal coverage, screenshots

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for details.

## Where files go
    ~/.config/nexus-trace/settings.json
    ~/.local/share/nexus-trace/nexus_trace.db
    ~/.local/state/nexus-trace/nexus_trace.log

## Development
    make setup && make test               # 37 tests, GUI tests run headless
    make screenshots                      # regenerate docs/screenshots

## Known limitations
- Polling can miss processes that start and exit between two polls (1 second interval).
- inotify does not report which process changed a file, so the process-then-file rule is time correlation only.
- Run as a normal user on purpose: other users' processes and sockets are only partly visible.
- A monitoring aid, not an antivirus. Use only on your own system or with permission.
