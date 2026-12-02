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


def test_start_does_not_run_a_second_cop(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(relay, "HOME", tmp_path)
    monkeypatch.setattr(service, "healthy", lambda port, wait=0.0: True)
    monkeypatch.setattr(service, "_install_login", lambda port: None)
    started = []
    monkeypatch.setattr(service.subprocess, "Popen", lambda *a, **k: started.append(a))
    assert service.start(4141) == 0 and not started
    assert "already on patrol" in capsys.readouterr().out
