import os
import socket
import subprocess
import tempfile
import time

from nexus_trace.core.event import EventType
from nexus_trace.monitors.file_monitor import FileMonitor
from nexus_trace.monitors.network_monitor import NetworkMonitor, list_connections
from nexus_trace.monitors.process_monitor import ProcessMonitor, list_processes
from nexus_trace.monitors.resource_monitor import ResourceMonitor


def test_resource_sample_shape():
    out = []
    m = ResourceMonitor(out.append); m.sample_once(); m.sample_once()
    d = out[-1].details
    assert out[0].type == EventType.RESOURCE_SAMPLE
    assert {"cpu_percent", "mem_percent", "disk_percent", "load1", "net_sent_kbps", "net_recv_kbps"} <= set(d)


def test_process_diff_detects_start_and_exit_with_exe():
    out = []
    m = ProcessMonitor(out.append); m.poll_once(first=True)
    p = subprocess.Popen(["sleep", "5"]); m.poll_once()
    starts = [e for e in out if e.type == EventType.PROCESS_START and e.details["pid"] == p.pid]
    assert starts and "exe" in starts[0].details and "status" in starts[0].details
    p.kill(); p.wait(); m.poll_once()
    assert any(e.type == EventType.PROCESS_EXIT and e.details["pid"] == p.pid for e in out)


def test_restricted_event_and_process_table():
    out = []
    ProcessMonitor(out.append).poll_once(first=True)
    r = [e for e in out if e.type == EventType.ACCESS_RESTRICTED]
    assert len(r) == 1 and isinstance(r[0].details["count"], int)
    assert all({"status", "ppid"} <= set(p) for p in list_processes())


def test_new_listening_port_is_detected():
    out = []
    m = NetworkMonitor(out.append); m.poll_once(first=True)
    srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
    port = srv.getsockname()[1]
    m.poll_once()
    srv.close()
    ev = [e for e in out if e.type == EventType.PORT_OPENED and e.details["port"] == port]
    assert ev and ev[0].details["exposed"] is False and ev[0].details["pid"] == os.getpid()
    assert isinstance(list_connections(), list)   # the Network page helper must not raise


def test_file_monitor_create_ignore_and_dedup():
    out = []
    with tempfile.TemporaryDirectory() as d:
        fm = FileMonitor(out.append, [d], ignore_patterns=["*.swp"]); fm.start(); time.sleep(0.5)
        open(os.path.join(d, "a.txt"), "w").write("hi")
        open(os.path.join(d, ".a.txt.swp"), "w").write("x")
        for _ in range(5):
            open(os.path.join(d, "a.txt"), "a").write("more")
        time.sleep(1.2); fm.stop()
    paths = [e.details["path"] for e in out]
    assert any(e.type == EventType.FILE_CREATED for e in out)
    assert not any(p.endswith(".swp") for p in paths)
    assert sum(1 for e in out if e.type == EventType.FILE_MODIFIED and e.details["path"].endswith("a.txt")) <= 2


def test_file_monitor_add_remove_and_system_paths():
    out = []
    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2, tempfile.TemporaryDirectory() as d3:
        fm = FileMonitor(out.append, [d1], system_paths=[d3]); fm.start()
        assert fm.paths == [os.path.abspath(d1)] and fm.system_paths == [os.path.abspath(d3)]
        assert fm.add_path(d2) and not fm.add_path(d2) and len(fm.paths) == 2
        assert fm.remove_path(d1) and fm.paths == [os.path.abspath(d2)]
        fm.stop()
