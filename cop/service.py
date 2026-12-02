"""cop start / cop stop: Cop stays on patrol. Your agent points at Cop, so if Cop stopped, your agent would lose its model.
`cop start` runs Cop in the background under a small watchdog that starts it again within seconds if it stops, and has
your session start it at login (no admin rights: a Startup entry on Windows, a LaunchAgent on macOS, a user unit on
Linux). `cop stop` stops it and removes the login start.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from . import relay

RESTART_AFTER = 2.0            # seconds between a stop and the next start
# a first start can take half a minute: a fresh install on Windows loads FastAPI cold, twice (watchdog, then Cop), while the
# antivirus scans the new files (02/12/2026: the watchdog alone took 14 s, so `cop start` gave up at 20 s and said "did not
# answer" while Cop came on patrol just after)
STARTUP_WAIT = 90.0
LABEL = "com.agent-cop.cop"


def pid_file() -> Path:
    return relay.HOME / "cop.pid"


def python_bg() -> str:
    """The interpreter that runs Cop in the background: pythonw on Windows (no console window)."""
    exe = Path(sys.executable)
    if os.name == "nt" and exe.name.lower() == "python.exe" and (exe.parent / "pythonw.exe").exists():
        return str(exe.parent / "pythonw.exe")
    return str(exe)


def login_entry(port: int, home: Path | None = None) -> tuple[Path, str]:
    """(path, content) of the file that starts Cop at login, for this system."""
    home = home or Path.home()
    cmd = [python_bg(), "-m", "cop", "watch", "--port", str(port)]
    if os.name == "nt":
        startup = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        line = " ".join(f'""{c}""' if " " in c or "\\" in c else c for c in cmd)
        return startup / "Cop.vbs", f'CreateObject("WScript.Shell").Run "{line}", 0, False\n'
    if sys.platform == "darwin":
        args = "".join(f"<string>{c}</string>" for c in cmd)
        return home / "Library" / "LaunchAgents" / f"{LABEL}.plist", (
            '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
            '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>'
            f"<key>Label</key><string>{LABEL}</string><key>ProgramArguments</key><array>{args}</array>"
            "<key>RunAtLoad</key><true/><key>KeepAlive</key><true/></dict></plist>\n")
    exec_line = " ".join(f'"{c}"' if " " in c else c for c in cmd)
    return home / ".config" / "systemd" / "user" / "cop.service", (
        "[Unit]\nDescription=Cop, the relay that has Agent Cop check your AI agent's calls\n\n"
        f"[Service]\nExecStart={exec_line}\nRestart=always\nRestartSec=2\n\n[Install]\nWantedBy=default.target\n")


def healthy(port: int, wait: float = 0.0) -> bool:
    end = time.time() + wait
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except OSError:
            pass
        if time.time() >= end:
            return False
        time.sleep(0.3)


def running_pid() -> int | None:
    try:
        pid = int(pid_file().read_text().strip())
    except (OSError, ValueError):
        return None
    return pid if _alive(pid) else None


def _alive(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- the watchdog

def watch(port: int, child_cmd: list[str] | None = None, rounds: int | None = None) -> int:
    """Run Cop and start it again whenever it stops. `rounds` limits the restarts (tests)."""
    relay.HOME.mkdir(parents=True, exist_ok=True)
    pid_file().write_text(str(os.getpid()))
    cmd = child_cmd or [sys.executable, "-m", "cop", "up", "--no-browser", "--port", str(port)]
    log = (relay.HOME / "cop.log").open("a", encoding="utf-8")
    n = 0
    try:
        while rounds is None or n < rounds:
            n += 1
            log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} starting Cop (round {n})\n")
            log.flush()
            child = subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
            code = child.wait()
            log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Cop stopped (code {code}); starting it again\n")
            log.flush()
            time.sleep(RESTART_AFTER)
    finally:
        log.close()
    return 0


# ---------------------------------------------------------------- cop start / cop stop

def start(port: int) -> int:
    if healthy(port):
        print(f"  Cop is already on patrol: http://127.0.0.1:{port}", flush=True)
        _install_login(port)
        return 0
    _install_login(port)                       # on macOS and Linux the system starts it right away
    watchdog = None
    if not running_pid() and not healthy(port, wait=0 if os.name == "nt" else 5):
        cmd = [python_bg(), "-m", "cop", "watch", "--port", str(port)]
        if os.name == "nt":
            flags = 0x00000008 | 0x00000200 | 0x08000000      # detached, new process group, no window
            watchdog = subprocess.Popen(cmd, creationflags=flags, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, close_fds=True)
        else:
            watchdog = subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)
    if not _comes_up(port, watchdog):
        print(f"  Cop did not answer on port {port}: see {relay.HOME / 'cop.log'}", flush=True)
        return 1
    print(f"\n  Cop is on patrol: http://127.0.0.1:{port}\n  Point your agent at http://127.0.0.1:{port}/v1 (OpenAI) or "
          f"http://127.0.0.1:{port} (Anthropic). Its own key stays with it.\n"
          "  Cop runs in the background, starts again within seconds if it stops, and starts with your session.\n"
          f"  To stop it and remove that: {_cop()} stop\n", flush=True)
    return 0


def _comes_up(port: int, watchdog: "subprocess.Popen | None") -> bool:
    """Cop answers within STARTUP_WAIT. False at once if the watchdog this start launched has stopped."""
    if healthy(port, wait=2):
        return True
    print("  Cop is starting (the first start can take half a minute)...", flush=True)
    end = time.time() + STARTUP_WAIT
    while time.time() < end:
        if healthy(port):
            return True
        if watchdog is not None and watchdog.poll() is not None:
            return healthy(port)
        time.sleep(0.5)
    return healthy(port)


def stop() -> int:
    path, _ = login_entry(4141)
    if sys.platform == "darwin" and path.exists():
        subprocess.run(["launchctl", "unload", "-w", str(path)], capture_output=True)
    elif os.name != "nt" and path.exists():
        subprocess.run(["systemctl", "--user", "disable", "--now", "cop.service"], capture_output=True)
    pid = running_pid()
    if pid:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            try:
                os.killpg(pid, 15)
            except OSError:
                pass
    if path.exists():
        path.unlink()
    pid_file().unlink(missing_ok=True)
    print(f"  Cop is stopped and will not start with your session. Point your agent back at its provider, or run {_cop()} start.",
          flush=True)
    return 0


def _cop() -> str:
    """How to type cop here: `cop`, or `python -m cop` when pip left it off the PATH."""
    return "cop" if shutil.which("cop") else f"{Path(sys.executable).stem.replace('pythonw', 'python')} -m cop"


def _install_login(port: int) -> None:
    path, content = login_entry(port)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if sys.platform == "darwin":
        subprocess.run(["launchctl", "load", "-w", str(path)], capture_output=True)
    elif os.name != "nt":
        r = subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
        if r.returncode == 0:
            subprocess.run(["systemctl", "--user", "enable", "--now", "cop.service"], capture_output=True)
