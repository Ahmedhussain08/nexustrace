# Test plan

Automated tests: `make test` (pytest, GUI tests run headless). Manual tests are for the demo machine.

## Automated
| ID | Area | What is checked | Test |
|---|---|---|---|
| A1 | Database | Insert, query, filter by type, text, date | tests/test_database.py |
| A2 | Database | Pruning removes only old resource samples | test_prune_only_removes_old_resource_samples |
| A3 | Database | Notes, reviewed flag, stats | test_alert_review_note_and_stats |
| A4 | Database | Old database upgrades automatically | test_old_database_is_migrated |
| A5 | Rules | Each of the 8 rules fires and does not fire when it should not | tests/test_rules.py |
| A6 | Rules | Cooldowns suppress duplicates | test_high_cpu_with_cooldown |
| A7 | Rules | Rules follow settings, disabled rules stay silent | test_rules_follow_settings |
| A8 | Handler | Stores events and alerts | test_handler_stores_events_and_alerts... |
| A9 | Settings | Defaults, round trip, corrupt file, portable paths | tests/test_settings.py |
| A10 | Process monitor | Start and exit detected with executable and state | test_process_diff_detects_start_and_exit_with_exe |
| A11 | Network monitor | New listening port detected with owner PID | test_new_listening_port_is_detected |
| A12 | File monitor | Create detected, ignore patterns, duplicate coalescing | test_file_monitor_create_ignore_and_dedup |
| A13 | Resource monitor | Sample contains CPU, RAM, disk, load, network | test_resource_sample_shape |
| A14 | Reports | HTML is escaped, notes included, CSV correct | tests/test_report_cli.py |
| A15 | CLI | monitor, alerts, report, export commands work end to end | test_cli_commands |
| A16 | CLI | Headless monitor catches a real burst of deletions | test_cli_monitor_catches_a_burst_of_deletions |
| A17 | GUI | Every page renders, status bar shows 4 monitors | tests/test_ui.py |
| A18 | GUI | Theme switch keeps page and settings | test_theme_switch_keeps_working |
| A19 | GUI | Settings dialog changes rules live | test_settings_dialog_applies_rule_changes |
| A20 | GUI | Files page shows folders, counters and real file events | test_files_page_shows_file_activity |

## Manual (expected vs actual)
| ID | Steps | Expected | Actual | Pass |
|---|---|---|---|---|
| M1 | Start the app as a normal user | Window opens, startup checks show OK, 4 monitors running in status bar | | |
| M2 | Open a program such as gedit | Process start event in feed and timeline, new row green in Processes | | |
| M3 | Create, edit, rename, delete a file in a watched folder | Four matching events in the timeline | | |
| M4 | Click Run demo scenario | Six alerts, toast, red threat level, sound | | |
| M5 | Double click an alert | Investigation window with surrounding events and a rule explanation | | |
| M6 | Write a note, mark reviewed, export incident report | Note saved, threat level drops, HTML report opens with the note | | |
| M7 | Settings: disable high_cpu, raise mass deletion to 50, run demo | No CPU alert, no mass deletion alert | | |
| M8 | Press Ctrl+T | Theme switches, page and charts kept | | |
| M9 | `python3 -m http.server 8123` in a terminal | New listening port alert naming python3 | | |
| M10 | Run as root with sudo | Startup check shows least privilege warning | | |
| M11 | Run `nexus-trace monitor --events` and create files | Events and alerts printed in the terminal | | |
