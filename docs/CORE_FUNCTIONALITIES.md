# The six core functionalities

NEXUS TRACE is built around six functionalities. They match the six modules in the project proposal. Everything else in the
project (network page, command line, themes, notifications, demo button) supports these six and is listed at the end.

| # | Functionality | What it does | OS concept | Page in the app |
|---|---|---|---|---|
| 1 | Process monitoring | Records every process start and exit with PID, parent, name, state and executable. Live process table and process tree. Inspector for any process | Process management, /proc | Processes |
| 2 | Resource monitoring | Samples CPU, memory, disk, load average and network speed. Live charts and top processes | Resource management, /proc | Overview |
| 3 | File activity monitoring | Watches chosen folders for create, modify, delete and rename. Counters, most active folders, recent events. Ignore patterns remove noise | File systems, inotify | Files |
| 4 | Event timeline and local database | Every event is timestamped and stored in SQLite. Searchable timeline with type, text and date filters | Logging, persistence | Timeline |
| 5 | Rule based alerts | Eight configurable rules turn events into alerts. Threat level, toast, sound and desktop notification | Detection, concurrency | Alerts |
| 6 | Investigation and reporting | Shows everything within 15 seconds of an alert, analyst notes, reviewed status, printable HTML reports and CSV export | Auditing | Alerts, Reports |

## 1. Process monitoring
- **How it works:** every second, psutil reads /proc and the monitor compares the set of PIDs with the previous poll. New PIDs become `process_start`, missing PIDs become `process_exit`.
- **Code:** `monitors/process_monitor.py`, `ui/pages.py` (ProcessesPage), `ui/dialogs.py` (ProcessDialog)
- **30 second demo:** open a program such as gedit. A green row appears in Processes and a start event in the feed. Tick Tree view to see its parent. Double click it for details.
- **Tests:** `test_process_diff_detects_start_and_exit_with_exe`, `test_restricted_event_and_process_table`

## 2. Resource monitoring
- **How it works:** every 2 seconds CPU, RAM, disk, load average and network counters are read. Network speed is the difference between two counter readings divided by the time.
- **Code:** `monitors/resource_monitor.py`, `ui/widgets.py` (LineChart), `ui/pages.py` (OverviewPage)
- **30 second demo:** run `yes > /dev/null` in a terminal. The CPU chart rises and the process shows at the top of Top processes.
- **Tests:** `test_resource_sample_shape`

## 3. File activity monitoring
- **How it works:** watchdog registers inotify watches on the chosen folders. The kernel sends an event for every change. Repeated modify events for one file are merged and files matching ignore patterns are dropped.
- **Code:** `monitors/file_monitor.py`, `ui/pages.py` (FilesPage)
- **30 second demo:** Files page, Add folder, then create, edit, rename and delete a file in it. Four counters move and the events appear.
- **Tests:** `test_file_monitor_create_ignore_and_dedup`, `test_file_monitor_add_remove_and_system_paths`, `test_files_page_shows_file_activity`

## 4. Event timeline and local database
- **How it works:** all monitors emit the same event format. One worker thread stores each event in SQLite. Queries filter by type, text and time. Old resource samples are pruned, other events are kept.
- **Code:** `core/event.py`, `core/event_handler.py`, `core/database.py`, `ui/pages.py` (TimelinePage)
- **30 second demo:** Timeline page, pick File deleted, search for a file name, tick From and To.
- **Tests:** `tests/test_database.py` (6 tests), `test_handler_stores_events_and_alerts_and_survives_bad_listener`

## 5. Rule based alerts
- **How it works:** each event passes through eight rules. A rule can look at recent history, for example a new process followed by file changes. Cooldowns stop one incident producing many alerts.
- **Rules:** high CPU, high memory, process then file change, mass file deletion, process spawn burst, sensitive location change, program started from a temp folder, new listening port
- **Code:** `core/rule_engine.py`, `core/threat.py`, `ui/settings_dialog.py`
- **30 second demo:** click Run demo scenario. Six alerts fire. Open Settings and switch a rule off.
- **Tests:** `tests/test_rules.py` (11 tests)

## 6. Investigation and reporting
- **How it works:** double clicking an alert loads the events from 15 seconds before to 15 seconds after it, with a plain explanation of why the rule matters. You add a note and mark it reviewed. Reports are generated as self contained black and white HTML.
- **Code:** `ui/dialogs.py` (InvestigationDialog), `core/report.py`
- **30 second demo:** double click an alert, type a note, Export incident report, open the file.
- **Tests:** `test_report_escapes_html_and_includes_note`, `test_csv_export`, `test_alert_review_note_and_stats`

## Supporting features (not counted as core)
Network page and new listening port detection, command line mode, settings dialog, dark and light theme, alert sound, desktop
notifications, demo scenario, launcher and service install, CI workflow, screenshot generator.
