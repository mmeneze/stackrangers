#!/usr/bin/env python3
"""
gate-guard.py — PreToolUse hook (matcher: Bash) of StackRangers.

DETERMINISTIC backstop for the gate policy (layered approval) in CLAUDE.md.
When a command matches one of the groups below, the hook picks one of two levels:

  - "ask"  → permissionDecision=ask: the agent PROPOSES the exact command and the
             harness requires EXPLICIT APPROVAL. It becomes a ONE-TAP prompt (you can
             approve it from the phone app): you approve and the AGENT runs it; deny
             and it aborts. Used for deploy, push to main/force push, production
             migrations, exchange/money execution and permission/IAM changes.
  - "deny" → permissionDecision=deny: the loop does NOT run it; the human runs it by
             hand in a terminal. Reserved for CATASTROPHIC/irreversible actions:
             rm -rf of root/home, dropdb, DROP/TRUNCATE, project deletion and
             exchange execution with REAL MONEY (mainnet).

Exchange execution: what decides real money is the mainnet ENVIRONMENT (e.g.
HL_ENV=mainnet, --mainnet). Mainnet is a generic "deny" (no product lets the loop
sign/send a real-money order). Testnet (the executor default) stays "ask": one-tap
approval, with visibility. The generic deny lives in the shared payload, so it
survives any product re-bootstrap.

Idea: "approval is always human; execution can be the agent's". Routine work runs
without prompts through the settings.json allowlist; sensitive work becomes a
one-tap approval; only the catastrophic stays blocked.

Edit each group's patterns for your project. This is a conservative starting
point, not a complete security scanner.
"""

import json
import re
import sys

# DENY group — always blocked (the agent never runs it; a human runs it by hand).
# Catastrophic/irreversible only.
PATTERNS_DENY = [
    # Permanent data deletion (catastrophic/irreversible cases)
    ("deletion", r"\brm\s+-[rf]{1,2}\s+(/|~|\$HOME|/\*)(\s|$)"),
    ("deletion", r"\bdropdb\b"),
    ("deletion", r"\bDROP\s+(TABLE|DATABASE|SCHEMA)\b"),
    ("deletion", r"\bTRUNCATE\b"),
    ("deletion", r"\bsupabase\b.*\bprojects?\s+delete\b"),

    # Self-protection: do not let the agent move/delete/overwrite its own guardrails
    # through the shell (gate-guard and settings.json). Direct edits are already
    # blocked by the Edit/Write deny-list in settings.json; this closes the Bash path.
    ("self-protect", r"\b(rm|mv|cp|tee|truncate|install|ln|dd|perl)\b[^|]*\.claude/(hooks|settings\.json)"),
    ("self-protect", r"\bsed\s+-i[^|]*\.claude/(hooks|settings\.json)"),
    ("self-protect", r">>?\s*\S*\.claude/(hooks|settings\.json)"),

    # Exchange execution with REAL MONEY (mainnet) — never by the loop.
    # What decides real money: the mainnet environment. The default executor is
    # testnet (which falls into the ASK group below). DENY takes precedence over ASK:
    # if the command says mainnet, it is blocked even with submit_order/--live/hyperliquid.
    ("mainnet-execution", r"\bHL_ENV\s*=\s*mainnet\b"),
    ("mainnet-execution", r"--mainnet\b"),
    ("mainnet-execution", r"\bmainnet\b[^|]*\b(order|exec|execute|trade|live|hyperliquid|place_order|submit_order)\b"),
    ("mainnet-execution", r"\b(order|exec|execute|trade|live|hyperliquid|place_order|submit_order)\b[^|]*\bmainnet\b"),
]

# ASK group — one-tap human approval; the agent runs it after the ok.
# (gate label, regex). Regexes are evaluated with IGNORECASE.
PATTERNS_ASK = [
    # Deploy to an exposed environment
    ("deploy", r"\brender\s+deploy\b"),
    ("deploy", r"\bfly(ctl)?\s+deploy\b"),
    ("deploy", r"\bvercel\b.*--prod\b"),
    ("deploy", r"\bnpm\s+publish\b"),
    ("deploy", r"\bgit\s+push\b.*(--force|\s-f\b)"),          # force push
    ("deploy", r"\bgit\s+push\b.*\b(main|master)\b"),          # push to main
    ("deploy", r"\bgit\s+push\b[^|]*\s\+\S+:"),                # force via +refspec
    ("deploy", r"\bgit\s+push\b[^|]*\s:\S"),                   # deletes a remote branch (:branch)
    ("deploy", r"\bgit\s+push\b[^|]*(--delete|--mirror)\b"),   # deletes/mirrors the remote

    # Production migration
    ("migration-prod", r"\bsupabase\b.*\bdb\s+push\b"),
    ("migration-prod", r"\bprisma\s+migrate\s+deploy\b"),
    ("migration-prod", r"\balembic\s+upgrade\b"),
    ("migration-prod", r"\bflyway\b.*\bmigrate\b"),

    # Exchange execution / moving money or positions — TESTNET (the executor
    # default). One-tap approval. Mainnet/real money is DENY (group above).
    ("exchange-execution", r"--live\b"),
    ("exchange-execution", r"\bhyperliquid\b.*\b(order|exec|execute|trade|live)\b"),
    ("exchange-execution", r"\b(place|submit)_order\b"),

    # Permission / access-control changes
    ("permissions", r"\baws\s+iam\b"),
    ("permissions", r"\bgcloud\b.*\biam\b"),
    ("permissions", r"\bgh\b.*\b(collaborator|permission)\b"),
    ("permissions", r"\bchmod\s+-R\b"),
    ("permissions", r"\bchown\b"),
]


def _emit(decision: str, reason: str) -> None:
    out = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }
    print(json.dumps(out))


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        # Parse failure: do not block (fail-open) so the whole session does not lock up.
        return 0

    if data.get("tool_name") != "Bash":
        return 0

    command = (data.get("tool_input") or {}).get("command", "") or ""

    # DENY takes precedence: the catastrophic is never just "ask".
    for label, pattern in PATTERNS_DENY:
        if re.search(pattern, command, re.IGNORECASE):
            reason = (
                f"GATE [{label}]: catastrophic/irreversible action under the gate "
                f"policy in CLAUDE.md. The loop does not run this. Review it and run "
                f"it yourself, by hand, in your terminal."
            )
            _emit("deny", reason)
            return 0

    for label, pattern in PATTERNS_ASK:
        if re.search(pattern, command, re.IGNORECASE):
            reason = (
                f"GATE [{label}]: irreversible action — human approval required. "
                f"Approve to run it, or deny."
            )
            _emit("ask", reason)
            return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
