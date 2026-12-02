"""cop start / cop stop: Cop stays on patrol, so the agent pointed at it never loses its model because Cop stopped."""
import os
import sys
from pathlib import Path

from cop import relay, service


def test_the_watchdog_starts_cop_again_when_it_stops(monkeypatch, tmp_path):
    monkeypatch.setattr(relay, "HOME", tmp_path)
    monkeypatch.setattr(service, "RESTART_AFTER", 0)
    marks = tmp_path / "runs.txt"
    child = [sys.executable, "-c", f"open(r'{marks}', 'a').write('x')"]       # a Cop that stops at once
    assert service.watch(4141, child_cmd=child, rounds=3) == 0
    assert marks.read_text() == "xxx"                              # started again each time it stopped
    log = (tmp_path / "cop.log").read_text()
    assert log.count("starting Cop") == 3 and "starting it again" in log
    assert (tmp_path / "cop.pid").read_text() == str(os.getpid())


def test_the_login_start_needs_no_admin_and_runs_the_watchdog(monkeypatch, tmp_path):
    path, content = service.login_entry(4142, home=tmp_path)
    assert "-m" in content and "watch" in content and "4142" in content
    if os.name == "nt":
        assert path.name == "Cop.vbs" and "Startup" in str(path) and ", 0, False" in content     # hidden window
    elif sys.platform == "darwin":
        assert path.parent.name == "LaunchAgents" and "<key>KeepAlive</key><true/>" in content
    else:
        assert str(path).startswith(str(tmp_path / ".config" / "systemd" / "user")) and "Restart=always" in content


def test_stop_removes_the_login_start(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(relay, "HOME", tmp_path)
    entry = tmp_path / "Cop.vbs"
    entry.write_text("x")
    monkeypatch.setattr(service, "login_entry", lambda port, home=None: (entry, "x"))
    monkeypatch.setattr(service.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(service, "_alive", lambda pid: False)
    (tmp_path / "cop.pid").write_text("999999")
    assert service.stop() == 0
    assert not entry.exists() and not (tmp_path / "cop.pid").exists()
    assert "cop start" in capsys.readouterr().out


class _Watchdog:
    def __init__(self, stopped: bool = False):
        self.stopped = stopped

    def poll(self):
        return 1 if self.stopped else None


def _fresh_start(monkeypatch, tmp_path, health, watchdog):
    monkeypatch.setattr(relay, "HOME", tmp_path)
    monkeypatch.setattr(service, "_install_login", lambda port: None)
    monkeypatch.setattr(service, "running_pid", lambda: None)
    monkeypatch.setattr(service, "healthy", lambda port, wait=0.0: next(health))
    monkeypatch.setattr(service.subprocess, "Popen", lambda *a, **k: watchdog)
    monkeypatch.setattr(service.time, "sleep", lambda s: None)


def test_start_waits_for_a_slow_first_start(monkeypatch, tmp_path, capsys):
    # not up for the first 40 checks (a cold first start on Windows), then on patrol: a success, not "did not answer"
    health = iter([False] * 40 + [True] * 5)
    _fresh_start(monkeypatch, tmp_path, health, _Watchdog())
    assert service.start(4141) == 0
    out = capsys.readouterr().out
    assert "is starting" in out and "on patrol" in out and "did not answer" not in out


def test_start_stops_waiting_when_the_watchdog_stops(monkeypatch, tmp_path, capsys):
    health = iter([False] * 10)
    _fresh_start(monkeypatch, tmp_path, health, _Watchdog(stopped=True))
    assert service.start(4141) == 1
    assert "did not answer" in capsys.readouterr().out


def _paths(monkeypatch, tmp_path, on_path: dict, launcher=None):
    exe = tmp_path / "Python312" / "python.exe"
    exe.parent.mkdir()
    exe.write_text("")
    stub = tmp_path / "WindowsApps" / "python.exe"            # the Microsoft Store alias: another file, runs no Python
    stub.parent.mkdir()
    stub.write_text("")
    files = {"exe": str(exe), "stub": str(stub)}
    monkeypatch.setattr(service.sys, "executable", str(exe.with_name("pythonw.exe")))
    monkeypatch.setattr(service.shutil, "which", lambda name: files.get(on_path.get(name, ""), on_path.get(name)))
    monkeypatch.setattr(service, "_py_launcher", lambda exe: launcher)
    return exe


def test_the_hint_is_cop_when_it_is_on_the_path(monkeypatch, tmp_path):
    _paths(monkeypatch, tmp_path, {"cop": "C:/x/cop.exe", "python": "stub"})
    assert service.cop_cmd() == "cop"


def test_the_hint_says_python_only_when_it_is_this_python(monkeypatch, tmp_path):
    _paths(monkeypatch, tmp_path, {"python": "exe"})
    assert service.cop_cmd() == "python -m cop"


def test_the_hint_skips_the_store_alias_for_the_py_launcher(monkeypatch, tmp_path):
    _paths(monkeypatch, tmp_path, {"python": "stub"}, launcher="py -3.12")
    assert service.cop_cmd() == "py -3.12 -m cop"


def test_the_hint_falls_back_to_the_full_path(monkeypatch, tmp_path):
    exe = _paths(monkeypatch, tmp_path, {"python": "stub"})
    hint = service.cop_cmd()
    assert hint.endswith(" -m cop") and str(exe) in hint and "WindowsApps" not in hint


def test_start_does_not_run_a_second_cop(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(relay, "HOME", tmp_path)
    monkeypatch.setattr(service, "healthy", lambda port, wait=0.0: True)
    monkeypatch.setattr(service, "_install_login", lambda port: None)
    started = []
    monkeypatch.setattr(service.subprocess, "Popen", lambda *a, **k: started.append(a))
    assert service.start(4141) == 0 and not started
    assert "already on patrol" in capsys.readouterr().out
