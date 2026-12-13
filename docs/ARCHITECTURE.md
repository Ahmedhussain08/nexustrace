# Architecture

## Data flow
    ProcessMonitor   ─┐
    ResourceMonitor  ─┤  Event(type, timestamp, source, details)
    NetworkMonitor   ─┼──────────────► EventHandler (worker thread)
    FileMonitor      ─┘                    │
                                           ├─► SQLite (events)
                                           ├─► RuleEngine ─► Alert ─► SQLite (alerts)
                                           └─► listeners: GUI bridge (Qt signals) or CLI printer

Monitors never touch the database or the UI. They only call `emit(Event(...))`. This keeps each source independent
and makes rules and storage testable without any monitor running.

## Threading
- Each polling monitor runs in its own daemon thread (`BaseMonitor`). The file monitor uses watchdog's observer thread.
- `EventHandler` owns one worker thread fed by a `queue.Queue`. A failing event is logged and skipped, it never stops monitoring.
- The GUI never reads from monitors directly. `Bridge` re-emits events as Qt signals so slots run on the GUI thread.
- The database uses one connection guarded by a lock, so any thread can read or write safely.

## Event format
| Field | Meaning |
|---|---|
| type | process_start, process_exit, resource_sample, file_created, file_modified, file_deleted, file_moved, access_restricted, port_opened, connection_new |
| timestamp | seconds since epoch (float) |
| source | which monitor produced it |
| details | JSON object, content depends on type (pid, name, exe, path, port ...) |

## Database (SQLite, `PRAGMA user_version` = 3)
- `events(id, timestamp, type, source, summary, details)` with indexes on timestamp and type
- `alerts(id, timestamp, rule, severity, message, event_id, reviewed, note)`
- Migrations are idempotent column checks, so databases from older versions upgrade automatically.
- Resource samples older than the retention setting are pruned. Other events and alerts are kept.

## Rule engine
Each rule is a class with `evaluate(event, history)` returning an `Alert` or `None`. The engine keeps a short history deque
for rules that correlate events (process then file change). Rules carry cooldowns so one incident raises one alert.
`RuleEngine.reload(settings)` applies enable switches and limits live, without restarting.

## Settings
One JSON file, merged over built-in defaults so a missing or corrupt file never breaks startup. Writes are atomic
(write temp file, then rename). The same `Settings` object is shared by the GUI, the CLI and the rule engine.

## Operating system concepts used
| Concept | Where |
|---|---|
| Process management (PID, parent, state, creation, termination) | `monitors/process_monitor.py`, process table and tree |
| Resource management (CPU, memory, disk, load) | `monitors/resource_monitor.py` |
| File system management, inotify | `monitors/file_monitor.py` (watchdog uses the inotify kernel interface) |
| Kernel interfaces | `/proc` through psutil, `/proc/sys/fs/inotify/max_user_watches` in startup checks |
| Networking state | `monitors/network_monitor.py` (reads `/proc/net`) |
| Access control, least privilege | Runs unprivileged, reports how many processes are restricted, process inspector shows "restricted" fields |
| Logging | Timestamped events in SQLite, rotating log file |
| Concurrency | Producer threads, queue, consumer thread, lock-protected database |

## Design decisions
- **Polling for processes.** Linux has no simple unprivileged process-creation event. Polling every second is portable and needs no root. Cost: very short-lived processes can be missed.
- **No process attribution for files.** inotify does not say who changed a file. Getting that needs fanotify or auditd (root). The rule is therefore documented as time correlation only.
- **Separate processes for sound and notifications.** Audio and desktop-notification stacks differ between machines. Calling `paplay` and `notify-send` as child processes means they can fail without affecting monitoring.
- **Rebuild on theme switch.** Colours are applied when widgets are built, so switching theme rebuilds the window and carries over page, size and chart history.
