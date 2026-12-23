# Security Policy

StackRangers runs inside your Claude Code sessions. Its `gate-guard.py` hook inspects every
shell command and MCP call in the projects that install it.

## Sensitive surface

- **`claude/hooks/gate-guard.py`** is the deterministic backstop for the gates, and
  **`claude/hooks/gate-policy.json`** holds its patterns (`ask`/`deny` per group: deploy,
  production migration, permissions, deletion, self-protection). A pattern that should
  block and does not affects every project on that version. The engine must keep failing
  **closed** when the policy is missing or invalid.
- **`claude/hooks/py.sh`** and **`claude/hooks/run-hook.cmd`** (Windows) pick the Python
  interpreter for the hook. They must keep failing **closed** (exit 2 for the gate hook) when
  no working Python 3 is found, pass the hook's exit code through, and never run a program
  from the current folder.
- **`claude/settings.json`** (copy mode) defines the permission allowlist that runs without
  prompts; **`claude/hooks/hooks.json`** wires the same gate into the plugin, where it also
  checks file edits against the guardrails.
- **`claude/hooks/stop-guard.py`** is a quality check, not a security control: it fails **open** on
  purpose. It only reads the session transcript and the project's file list, and must never run a
  command found there.
- **`scripts/install.sh`** and **`scripts/install.py`** write into your project. They install one
  pinned release and stop, before writing anything, when its tag no longer points at the pinned
  commit. The script itself comes from `main`: read it before you run it.
- **`claude/skills/check/`** reads changes written by strangers. The skill and
  its `scripts/scan_diff.py` must treat them as data: never check them out, run their code or print a
  credential they contain, and report nothing as safe when the change could not be collected.

The gate hook is a conservative backstop, not a sandbox: it sees shell commands, MCP calls, edits of
the guardrails and reads of `.env`, and matches patterns. Scripts the agent runs (`bash cleanup.sh`, `python -c …`) are not inspected; see the
[known limit and "Lock the target"](docs/manual.md#gates) in the manual. It fails closed: unreadable hook input, a broken policy or an error in the hook
deny the call instead of letting it through. Keep running untrusted work in an isolated
environment.

## Reporting a vulnerability

Please report privately through GitHub's **"Report a vulnerability"** (Security tab →
Advisories). Do not open a public issue for a gate bypass. We aim to answer within 7 days.
