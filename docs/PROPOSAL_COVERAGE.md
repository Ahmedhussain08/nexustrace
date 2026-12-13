# Proposal coverage

How every item in the project proposal is met, and what was added beyond it.

## Objectives
| Proposal objective | Delivered by |
|---|---|
| Monitor process creation and termination with PID and name | Process monitor, Processes page, Timeline |
| Display live CPU and memory usage | Resource monitor, Overview charts and cards |
| Detect file create, modify, delete, rename in selected folders | File monitor, Files page with folder picker, also in Settings |
| Store timestamped events in SQLite | `core/database.py` |
| Searchable activity timeline and alert summaries | Timeline page (type, text, date filters), Alerts page, Reports page |
| Fixed rules to flag suspicious combinations | Rule engine with 8 rules |

## Modules
| Proposal module | Implementation |
|---|---|
| Process Monitor | `monitors/process_monitor.py` |
| Resource Monitor | `monitors/resource_monitor.py` |
| File Activity Monitor | `monitors/file_monitor.py`, Files page |
| Activity Timeline | `ui/pages.py` TimelinePage |
| Rule-Based Alerts | `core/rule_engine.py` |
| Local Event Database | `core/database.py` |

## Operating Systems concepts
See the table in [ARCHITECTURE.md](ARCHITECTURE.md). The six core functionalities are described in [CORE_FUNCTIONALITIES.md](CORE_FUNCTIONALITIES.md).

## Beyond the proposal
Network monitor and Network page, five extra rules, investigation context and analyst notes, reports and CSV export,
command line mode, settings dialog, themes, notifications, sound, demo scenario, packaging, CI, test suite.
These are additions. The core of the project is the six proposal modules above.

## Limitations (as proposed, and confirmed)
- Polling may miss very short-lived processes.
- A monitoring aid, not an antivirus or a guaranteed malware detector.
- For the user's own system or systems with permission.
- inotify cannot attribute a file change to a process, so process-then-file is time correlation only.
