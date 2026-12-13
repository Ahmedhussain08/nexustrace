# User guide

## Starting
`nexus-trace` (or `python main.py`). The first start creates settings and the database in your home folder.
Run it as a normal user, not with sudo.

## The window
- **Header:** live status, sound toggle, theme toggle, threat level, demo button.
- **Overview:** CPU, memory, process count, network, event rate, threat level. Live CPU and memory chart, top processes, 30 minute activity chart, live feed.
- **Processes:** sortable table or tree view. Green rows started in the last 15 seconds. Double click for details.
- **Files:** counters for created, modified, deleted and renamed files, your watched folders (add and remove them here), most active folders and the recent file events.
- **Network:** every socket with its process. Orange rows listen on all interfaces.
- **Timeline:** every event. Filter by type, text and date range. Double click for 15 seconds of context.
- **Alerts:** all alerts. Double click to investigate, add a note, mark reviewed, export an incident report.
- **Reports:** activity report (HTML) and CSV export for the last hour, day, week or everything.

## Threat level
Recent unreviewed alerts add points (low 1, medium 3, high 6) that fade over about 10 minutes.
Under 2.5 is calm, under 7 elevated, above that critical. Marking alerts reviewed lowers it.

## Settings (Ctrl+,)
- **General:** theme, sound, desktop notifications, outbound connection events, how long resource samples are kept.
- **Detection rules:** switch each rule on or off and set its limits.
- **Monitoring:** watched folders, ignore patterns, sensitive location patterns, temp folders.

## Investigating an alert
1. Open the Alerts page, double click an alert.
2. Read why the rule matters, then the events from 15 seconds before to 15 seconds after.
3. Check the Processes page and process inspector for the program involved.
4. Write a note: was it you or something unexpected?
5. Mark it reviewed, or export an incident report.

## Demo scenario
The demo button runs a harmless script that triggers six alerts: it opens a local port, runs a copy of `sleep` from /tmp,
loads the CPU for 8 seconds, writes a dummy file into a fake .ssh folder, creates 15 dummy files, then deletes them.
Everything happens inside `~/NexusTrace_Demo` and a temporary folder, and is cleaned up afterwards.

## Troubleshooting
| Problem | Fix |
|---|---|
| Qt platform plugin xcb error | `sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libxcb-xinerama0` |
| No file events | Add a folder on the Files page. Check `cat /proc/sys/fs/inotify/max_user_watches` |
| No sound or notifications | Install `pulseaudio-utils` and `libnotify-bin`. The app works without them |
| "already running" message | Another window is open. Close it, or delete `~/.local/share/nexus-trace/gui.lock` if the app crashed |
| Want to start fresh | Delete `~/.local/share/nexus-trace` and `~/.config/nexus-trace` |
| Log file | File menu, Open log file |
