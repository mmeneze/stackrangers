# Security Policy

StackRangers runs inside your Claude Code sessions. Its `gate-guard.py` hook inspects every
Bash command in the projects that install it.

## Sensitive surface

- **`claude/hooks/gate-guard.py`** is the deterministic backstop for the gates (`ask`/`deny`
  per group: deploy, production migration, exchange execution, permissions, deletion,
  self-protection). A pattern that should block and does not affects every project on that version.
- **`claude/hooks/py.sh`** picks the Python interpreter for the hook. It must keep failing
  **closed** (exit 2 for the gate hook) when no working Python 3 is found.
- **`claude/settings.json`** defines the permission allowlist that runs without prompts.
- **`scripts/install.sh`** writes into your project's `.claude/`. Read it before piping it to bash.

The gate hook is a conservative backstop, not a sandbox: it only sees Bash commands and matches
patterns, and lets a command through on unreadable hook input so a broken harness cannot
lock the session. Keep running untrusted work in an isolated environment.

## Reporting a vulnerability

Please report privately through GitHub's **"Report a vulnerability"** (Security tab →
Advisories). Do not open a public issue for a gate bypass. We aim to answer within 7 days.
