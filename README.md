# StackRangers

**Spec tools tell your agent what to build. StackRangers checks what it built.**

StackRangers is an agentic engineering team for Claude Code. Describe a feature with
`/ranger:build`. The agent writes a short spec with checkable acceptance criteria, implements it,
runs your tests and sends the change to read-only reviewers for architecture, security, code,
design, tests, AI evals and repo standards. It fixes what they find and stops only when the
criteria are met or a gate needs you.

```
/ranger:build add CSV export to the reports page
```

Type `/ranger:` to see the other skills: `check`, `idea`, `setup`, `daily-check`, `instrument`,
`repo-setup` and `retro`.

To install it in Claude Code from its own marketplace:

```
/plugin install ranger --marketplace mmeneze/stackrangers
```

## What it runs on your machine

- **A PreToolUse hook** (`hooks/gate-guard.py`, started by `hooks/py.sh` with your local
  Python 3.8+) checks each shell command, each MCP tool call, each edit of the guardrails and
  each read of a `.env` file. Deploys, infrastructure and database changes, permission changes,
  secrets files, downloaded scripts, and merging or skipping checks ask you first. Reading `.env`
  is denied. Catastrophic commands, such
  as deleting a root or home folder, disk wipes or `DROP`/`TRUNCATE`, are always denied. Without
  Python, the gate fails closed and blocks shell commands.
- **A Stop hook** runs `skills/spec-writing/scripts/validate_specs.py` on the project's `specs/`
  and `docs/behavior/` and reports structural errors. It never blocks a session.
- **A SessionStart hook** prints a one-line reminder of how the gates work.

## Data and network

StackRangers makes no network calls and sends nothing off your machine. It reads your project's
files and writes specs and docs inside your repository. It stores nothing else.

`settings.json` in this folder is the template that the copy installer (`scripts/install.sh`)
writes to a project's `.claude/settings.json` for installs without the plugin. The plugin's own
hooks are the three above, in `hooks/hooks.json`.

## More

- Site: https://stackrangers.mnzailabs.com
- Manual, benchmark kit and other hosts (Copilot, Codex, Cursor, Kiro):
  https://github.com/mmeneze/stackrangers
- Issues: https://github.com/mmeneze/stackrangers/issues

Apache-2.0. Built by MnzAI Labs.
