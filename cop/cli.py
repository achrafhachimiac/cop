"""cop start: Cop on patrol in the background, started again if it stops and with your session. cop stop: all of it off.
cop up: the same relay in this terminal. With no cop- key, Cop gets one without an account."""
from __future__ import annotations

import argparse
import getpass
from pathlib import Path
import shutil
import sys
import threading
import webbrowser

from . import relay


def prepare(again: str) -> relay.Settings:
    """Settings for this start: what goes where the first time, a key without an account when there is none, all saved."""
    s = relay.Settings()
    if not (relay.HOME / "config.json").exists():               # first start: say what goes where
        print("\n  Cop sends each call of your agent, with its provider's answer, to Agent Cop to check it.\n"
              "  Agent Cop keeps them to improve its rules: agent-cop.com/privacy. Your provider key stays here.\n", flush=True)
    if not s.key:                     # no account needed: Cop gets its own key, judged in Audit mode
        print("  No account needed: Cop is getting its own key (a second or two)...", flush=True)
        s.key, why = relay.anonymous_key(s)
        if s.key:
            print("  Done. Calls are judged in Audit mode. Alerts and the online dashboard come with an account "
                  "(agent-cop.com): set COP_KEY to its cop- key.", flush=True)
        elif sys.stdin.isatty():
            print(f"  {why}.", flush=True)
            s.key = getpass.getpass("Your cop- key (agent-cop.com, your agent's page), or Enter to go on unchecked: ").strip()
        else:
            print(f"  {why}. Calls go through unchecked; run {again} again later.", flush=True)
    relay.save(s)                     # what COP_KEY and COP_*_BASE gave (a coding agent can't type): kept for the next start
    if not shutil.which("cop"):       # pip on Windows puts cop.exe in a folder that is often not on PATH
        print(f"  The cop command is not on your PATH: use  {Path(sys.executable).stem} -m cop {again.split()[-1]}", flush=True)
    return s


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cop", description="Cop's relay: your agent's calls, judged by Agent Cop.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    start = sub.add_parser("start", help="run Cop in the background, start it again if it stops, and with your session")
    start.add_argument("--port", type=int, default=4141)
    sub.add_parser("stop", help="stop Cop and remove its start with your session")
    up = sub.add_parser("up", help="run Cop in this terminal and open its console")
    up.add_argument("--port", type=int, default=4141)
    up.add_argument("--no-browser", action="store_true")
    watch = sub.add_parser("watch", help=argparse.SUPPRESS)   # what cop start runs: Cop, started again whenever it stops
    watch.add_argument("--port", type=int, default=4141)
    a = ap.parse_args(argv)

    from . import service
    if a.cmd == "stop":
        return service.stop()
    if a.cmd == "watch":
        return service.watch(a.port)
    if a.cmd == "start":
        prepare("cop start")
        return service.start(a.port)
    s = prepare("cop up")
    import uvicorn
    url = f"http://127.0.0.1:{a.port}"
    print(f"\n  Cop is on patrol: {url}\n  Point your agent at {url}/v1 (OpenAI) or {url} (Anthropic). Its own key stays with it.\n", flush=True)
    if not a.no_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(relay.create_app(s), host="127.0.0.1", port=a.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
