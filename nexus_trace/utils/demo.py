"""Harmless demo scenario that triggers five rules. It only creates and deletes its own dummy files inside
~/NexusTrace_Demo, copies a harmless program (sleep) into a temporary folder, opens one local port for a few
seconds, and runs short CPU loops that stop by themselves."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

DEMO_DIR = Path.home() / "NexusTrace_Demo"
_running = threading.Event()


def run_demo(file_monitor, on_done=None, cpu_seconds=8):
    if _running.is_set():
        return False
    _running.set()

    def work():
        tmp = None
        srv = None
        try:
            was_watched = os.path.abspath(DEMO_DIR) in file_monitor.paths
            DEMO_DIR.mkdir(exist_ok=True)
            file_monitor.add_path(str(DEMO_DIR))
            time.sleep(0.5)

            # 1. open a local port (new_listening_port)
            srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)

            # 2. run a program from a temp folder (process_from_temp)
            sleep_bin = shutil.which("sleep")
            if sleep_bin:
                tmp = tempfile.mkdtemp(prefix="nexus_demo_")
                fake = os.path.join(tmp, "update_helper")
                shutil.copy(sleep_bin, fake)
                subprocess.Popen([fake, "4"])

            # 3. CPU load (high_cpu)
            burn = f"import time\nt=time.time()\nwhile time.time()-t<{cpu_seconds}: pass"
            procs = [subprocess.Popen([sys.executable, "-c", burn]) for _ in range(os.cpu_count() or 2)]
            time.sleep(1.8)                      # let the process monitor see the new processes

            # 4. touch a sensitive location (sensitive_path_change)
            ssh = DEMO_DIR / ".ssh"; ssh.mkdir(exist_ok=True)
            (ssh / "authorized_keys").write_text("demo only, not a real key")

            # 5. files appear right after a process started, then mass deletion
            for i in range(15):
                (DEMO_DIR / f"report_{i}.docx").write_text("demo")
            time.sleep(0.4)
            for f in DEMO_DIR.glob("report_*.docx"):
                f.unlink(); time.sleep(0.05)
            for p in procs:
                p.wait()
            time.sleep(1.5)
            if not was_watched:
                file_monitor.remove_path(str(DEMO_DIR))
        finally:
            if srv:
                srv.close()
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)
            shutil.rmtree(DEMO_DIR, ignore_errors=True)
            _running.clear()
            if on_done:
                on_done()

    threading.Thread(target=work, name="demo", daemon=True).start()
    return True
