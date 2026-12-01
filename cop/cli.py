"""cop up: starts the relay on this machine and opens its console. The first time, it asks for your cop- key once."""
from __future__ import annotations

import argparse
import getpass
import threading
import webbrowser

from . import relay


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cop", description="Cop's relay: your agent's calls, judged by Agent Cop.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    up = sub.add_parser("up", help="start the relay and open its console")
    up.add_argument("--port", type=int, default=4141)
    up.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)

    s = relay.Settings()
    if not (relay.HOME / "config.json").exists():               # first start: say what goes where
        print("\n  Cop sends each call of your agent, with its provider's answer, to Agent Cop to check it.\n"
              "  Agent Cop keeps them to improve its rules: agent-cop.com/privacy. Your provider key stays here.\n", flush=True)
    if not s.key:
        s.key = getpass.getpass("Your cop- key (agent-cop.com, your agent's page): ").strip()
    relay.save(s)                     # what COP_KEY and COP_*_BASE gave (a coding agent can't type): kept for the next start
    import uvicorn
    url = f"http://127.0.0.1:{a.port}"
    print(f"\n  Cop is on patrol: {url}\n  Point your agent at {url}/v1 (OpenAI) or {url} (Anthropic). Its own key stays with it.\n", flush=True)
    if not a.no_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(relay.create_app(s), host="127.0.0.1", port=a.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
