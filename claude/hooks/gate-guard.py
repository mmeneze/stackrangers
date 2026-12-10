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
import shlex
import sys

# Paths the agent must never change through the shell: the hook folder, the
# settings files, or the whole .claude/ folder at once (e.g. `mv .claude x`).
PROTECTED = r"""\.claude(?:/(?:hooks\b|settings(?:\.local)?\.json)|/?(?=[\s'"]|$))"""

# `git push`, also with options before the subcommand (e.g. `git -C dir push`).
GIT_PUSH = r"\bgit\b(?:\s+-\S+(?:\s+[^-\s]\S*)?)*\s+push\b"

# DENY group — always blocked (the agent never runs it; a human runs it by hand).
# Catastrophic/irreversible only.
PATTERNS_DENY = [
    # Permanent data deletion (catastrophic/irreversible cases)
    # rm of root, home or a top-level system folder, with any flag form (`-rf`, `-r -f`,
    # `--recursive --force`, `--`), quotes, a trailing slash or `/*`. Flags are matched as
    # whole whitespace-separated tokens so the pattern cannot backtrack exponentially.
    ("deletion", r"""\brm\s+(?:-\S+\s+)*["']?(?:/|~|\$HOME|\$\{HOME\}|/(?:bin|boot|etc|home|lib|opt|root|usr|var))["']?/?\*?["']?(?:\s|$)"""),
    ("deletion", r"""\bfind\s+["']?(?:/|~/?|\$HOME/?)["']?\s.*(?:-delete\b|-exec\s+rm\b)"""),
    ("deletion", r"\bgh\s+repo\s+delete\b"),
    ("deletion", r"\bterraform\s+destroy\b"),
    ("deletion", r"\bdropdb\b"),
    ("deletion", r"\bDROP\s+(TABLE|DATABASE|SCHEMA)\b"),
    ("deletion", r"\bTRUNCATE\b"),
    ("deletion", r"\bsupabase\b.*\bprojects?\s+delete\b"),

    # Self-protection: do not let the agent move/delete/overwrite its own guardrails
    # through the shell (the hooks, settings.json, settings.local.json, or the whole
    # .claude/ folder). Direct edits are already blocked by the Edit/Write deny-list
    # in settings.json; this closes the common Bash paths. It is a backstop, not a
    # sandbox: a determined script can still find another way.
    # Commands are checked one segment at a time (split on ; & | and newlines), and copies
    # only count when the protected path is the destination, so reading or backing up
    # .claude/ stays routine.
    ("self-protect", r"\b(rm|mv|tee|truncate|ln|dd|perl|shred|chmod|chown)\b.*" + PROTECTED),
    ("self-protect", r"\b(cp|rsync|install)\b.*\s['\"]?(?:\S*/)?" + PROTECTED
                     + r"\S*(?:\s+\d?>>?\s*\S+)*\s*$"),
    ("self-protect", r"\b(cp|install)\b.*(?:\s-t\s*|--target-directory[=\s])['\"]?(?:\S*/)?" + PROTECTED),
    ("self-protect", r"\bgit\b.*\b(checkout|restore|rm|mv)\b.*" + PROTECTED),
    ("self-protect", r"\bsed\s+-i.*" + PROTECTED),
    ("self-protect", r">[>|]?\s*['\"]?\S*" + PROTECTED),

    # Exchange execution with REAL MONEY (mainnet) is in PATTERNS_DENY_WHOLE below.
    # The default executor is testnet (ASK group). DENY takes precedence over ASK: if the
    # command says mainnet, it is blocked even with submit_order/--live/hyperliquid.
]

# DENY patterns matched against the whole command (not per segment), for inline code
# whose quotes may contain ; or |, e.g. python3 -c "import os; os.remove('.claude/hooks/x')".
PATTERNS_DENY_WHOLE = [
    ("self-protect", r"""\b(python3?|node)\s+(?:-\S+\s+)*-[ce]\s+(["']).*?""" + PROTECTED + r".*?\2"),
    # python/node reading code from stdin or a heredoc that touches a protected path
    ("self-protect", r"\b(python3?|node)\b[^\n]*?(?:\s-(?:\s|$)|<<).*" + PROTECTED),
    # Exchange execution with REAL MONEY (mainnet), matched across && and ; on purpose
    # (e.g. `export NET=mainnet && node bot.js --live`).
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
    # git push: see _git_push_gate() below, which also asks when no branch is named.
    ("deploy", GIT_PUSH + r".*(--force|\s-f\b)"),               # force push
    ("deploy", GIT_PUSH + r".*\s(?:\S+:)?(?:refs/heads/)?(main|master)(?:\s|$)"),  # push to main
    ("deploy", GIT_PUSH + r"[^|]*\s\+\S+"),                     # force via +refspec
    ("deploy", GIT_PUSH + r"[^|]*\s:\S"),                        # deletes a remote branch (:branch)
    ("deploy", GIT_PUSH + r"[^|]*(--delete|--mirror|--all|--tags)\b"),  # deletes/mirrors/bulk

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

    # Destructive infrastructure commands
    ("deletion", r"\bkubectl\b.*\bdelete\b"),
]


def _git_push_gate(command: str) -> bool:
    """True when a `git push` names no explicit branch (bare `git push`,
    `git push origin`, `git push origin HEAD`): it would push whatever is checked
    out, which may be main. Pushing a named, non-main branch stays routine."""
    for segment in re.split(r"[;&|\n]+", command):
        if not re.search(GIT_PUSH, segment, re.IGNORECASE):
            continue
        try:
            words = shlex.split(segment)
        except ValueError:
            return True
        if "push" not in words:
            return True
        args = [w for w in words[words.index("push") + 1:] if not w.startswith("-")]
        refspecs = args[1:]  # args[0] is the remote
        if not refspecs or any(r.split(":")[0] in ("HEAD", "@") for r in refspecs):
            return True
        if any("$" in r or "`" in r for r in refspecs):
            return True  # e.g. $(git branch --show-current): may resolve to main
        for r in refspecs:
            dest = r.lstrip("+").split(":")[-1]
            if dest.startswith("refs/heads/"):
                dest = dest[len("refs/heads/"):]
            if dest in ("main", "master"):
                return True
    return False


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
        # Claude Code always sends valid JSON; this only guards against a broken harness.
        return 0

    if data.get("tool_name") != "Bash":
        return 0

    command = (data.get("tool_input") or {}).get("command", "") or ""

    # Split on ; & && | || and newlines, but not on the `>|` clobber redirect.
    segments = [seg for seg in re.split(r"(?:;|&|(?<!>)\||\n)+", command) if seg.strip()] or [command]

    def matches(pattern: str) -> bool:
        return any(re.search(pattern, seg, re.IGNORECASE) for seg in segments)

    # DENY takes precedence: the catastrophic is never just "ask".
    deny = [(lbl, pat, matches) for lbl, pat in PATTERNS_DENY] + [
        (lbl, pat, lambda p: re.search(p, command, re.IGNORECASE | re.DOTALL) is not None)
        for lbl, pat in PATTERNS_DENY_WHOLE
    ]
    for label, pattern, match in deny:
        if match(pattern):
            reason = (
                f"GATE [{label}]: catastrophic/irreversible action under the gate "
                f"policy in CLAUDE.md. The loop does not run this. Review it and run "
                f"it yourself, by hand, in your terminal."
            )
            _emit("deny", reason)
            return 0

    if _git_push_gate(command):
        _emit("ask", "GATE [deploy]: git push without an explicit branch pushes the current "
                     "branch, which may be main — human approval required. Approve to run "
                     "it, or deny.")
        return 0

    for label, pattern in PATTERNS_ASK:
        if matches(pattern):
            reason = (
                f"GATE [{label}]: irreversible action — human approval required. "
                f"Approve to run it, or deny."
            )
            _emit("ask", reason)
            return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
