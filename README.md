# Cop

**Cop secures your AI agent.** It sits between your agent and its model as a proxy, and Agent Cop checks every call against **138 rules**, mapped to MITRE ATLAS and the OWASP Top 10 for agentic applications:

- prompt injection in what your agent reads (19 rules)
- risky actions: shell, payments, deletions (24)
- data leaving where it shouldn't (13)
- secrets and identity (10)
- poisoned tools and their answers (10)
- **behaviour analysis**: Cop learns your agent's habits and flags what is off its beat (12)
- and more: memory, cost, agent-to-agent, drift (50)

Pick a mode per agent on agent-cop.com:

| Mode | What Cop does |
|---|---|
| **Audit** | Every call goes through. You get the logs, and an alert when a rule fires. |
| **Blocking** | A risky action is stopped before it runs (44 rules can stop one). Your agent gets a note instead. |

Your model key never leaves your machine.

![How Cop checks a call: your agent calls the Cop relay on your machine; the relay sends the call to your model provider with your key, and the request and answer to Agent Cop with your cop- key only; Agent Cop sends back its verdict.](docs/architecture.svg)

## Quick setup

```bash
pipx install git+https://github.com/agent-cop/cop.git
cop up
```

No pipx? `pip install git+https://github.com/agent-cop/cop.git` works too.

Paste your `cop-` key (agent-cop.com, your agent's page), then point your agent at `http://127.0.0.1:4141/v1`. Done. The console is at `http://127.0.0.1:4141`.

Anthropic SDKs: use `http://127.0.0.1:4141` as the base URL.

## What goes where

| | |
|---|---|
| **Your provider** | Your agent's call, with your key, straight from your machine. |
| **Agent Cop** | The request and your provider's answer, with your `cop-` key only. Agent Cop runs its rules, keeps what it receives to improve them, and says what to do. |
| **Your machine** | Your provider key, and a log of every call (`~/.cop/log.jsonl`). |

If Agent Cop can't be reached, calls go through unchecked and the console says so.

## Settings

Environment variables, all optional: `COP_KEY`, `COP_URL`, `COP_OPENAI_BASE` (OpenRouter, a gateway…), `COP_ANTHROPIC_BASE`, `COP_HOME`.

## License

Apache-2.0. The detection rules run on Agent Cop's side and are not part of this repository.
