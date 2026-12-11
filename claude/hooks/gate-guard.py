#!/usr/bin/env python3
"""
gate-guard.py — PreToolUse hook of StackRangers (matcher: Bash|PowerShell, and in the plugin
also Edit|Write|MultiEdit|NotebookEdit).

DETERMINISTIC backstop for the gate policy (layered approval) in CLAUDE.md.
When a shell command matches a pattern of the policy, the hook picks one of two levels:

  - "ask"  → permissionDecision=ask: the agent PROPOSES the exact command and the
             harness requires EXPLICIT APPROVAL. It becomes a ONE-TAP prompt (you can
             approve it from the phone app): you approve and the AGENT runs it; deny
             and it aborts. Used for deploy, push to main/force push, production
             migrations and permission/IAM changes.
  - "deny" → permissionDecision=deny: the loop does NOT run it; the human runs it by
             hand in a terminal. Reserved for CATASTROPHIC/irreversible actions:
             deleting a root, home or drive, wiping a disk, dropdb, DROP/TRUNCATE,
             project deletion, and changes to the guardrails themselves.

The patterns live in gate-policy.json, next to this file, so they can be tuned per
project without touching code. Optional presets live in policies/<name>.json and are
turned on with "presets": ["<name>"] in gate-policy.json (e.g. "trading" for exchange
execution: testnet asks, mainnet is denied).

Idea: "approval is always human; execution can be the agent's". Routine work runs
without prompts through the settings.json allowlist; sensitive work becomes a
one-tap approval; only the catastrophic stays blocked.

Fails CLOSED: if the hook input is unreadable, the policy cannot be loaded or the hook itself
breaks, the call is denied with the reason, instead of running unchecked. The input may start
with a UTF-8 byte order mark (Windows PowerShell 5.1 adds one when it pipes text).

File edits: the plugin cannot ship permission rules, so the hook also denies Edit/Write on the
guardrails themselves (the hooks folder, settings files, the installed plugins and this
plugin's own folder). Every other edit passes.

This is a conservative starting point, not a complete security scanner.
"""

import json
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_POLICY = os.path.join(HERE, "gate-policy.json")

# Tools whose input is a shell command. Claude Code calls them Bash and PowerShell.
SHELL_TOOLS = {"Bash", "PowerShell"}
# Tools that write a file: their path is checked against the guardrails.
FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

# Guardrail paths, as lower-case, forward-slash paths. Matched anywhere in the path, so they
# cover the project's .claude/ folder and the user's ~/.claude/ folder alike.
PROTECTED_PATH = re.compile(
    r"(?:^|/)\.claude/(?:hooks(?:/|$)|plugins(?:/|$)|settings(?:\.local)?\.json$)")

LISTS = ("deny", "deny_whole", "ask")


class PolicyError(Exception):
    pass


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as exc:
        raise PolicyError(f"cannot read {os.path.basename(path)}: {exc}")


def _compile(entries, macros, flags, source):
    out = []
    if not isinstance(entries, list):
        raise PolicyError(f"{source}: expected a list of patterns")
    for entry in entries:
        try:
            group, pattern = entry["group"], entry["pattern"]
            for name, value in macros.items():
                pattern = pattern.replace("{" + name + "}", value)
            out.append((str(group), re.compile(pattern, flags)))
        except (KeyError, TypeError, re.error) as exc:
            raise PolicyError(f"{source}: bad entry {entry!r}: {exc}")
    return out


def load_policy(path):
    """Returns {"deny": [...], "deny_whole": [...], "ask": [...]} of (group, regex)."""
    data = _read_json(path)
    if not isinstance(data, dict) or data.get("version") != 1:
        raise PolicyError(f"{os.path.basename(path)}: expected an object with \"version\": 1")
    macros = data.get("macros") or {}
    if not isinstance(macros, dict):
        raise PolicyError("macros must be an object")
    sources = [(os.path.basename(path), data)]
    for name in data.get("presets") or []:
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise PolicyError(f"invalid preset name {name!r}")
        preset_path = os.path.join(os.path.dirname(path), "policies", name + ".json")
        sources.append((f"policies/{name}.json", _read_json(preset_path)))
    policy = {key: [] for key in LISTS}
    for source, block in sources:
        for key in LISTS:
            flags = re.IGNORECASE | (re.DOTALL if key == "deny_whole" else 0)
            policy[key] += _compile(block.get(key, []), macros, flags, f"{source} {key}")
    if not policy["deny"]:
        raise PolicyError("the policy has no deny patterns")
    return policy


GIT_PUSH = re.compile(r"\bgit\b(?:\s+-\S+(?:\s+[^-\s]\S*)?)*\s+push\b", re.IGNORECASE)


def _git_push_gate(command):
    """Returns "deploy-push" when a `git push` names no explicit branch (bare `git push`,
    `git push origin`, `git push origin HEAD`, a $(...) refspec): it would push whatever
    is checked out, which may be main. Returns "deploy-push-main" when it names main or
    master. Returns None for a push of a named, non-main branch, which stays routine."""
    for segment in re.split(r"[;&|\n]+", command):
        if not GIT_PUSH.search(segment):
            continue
        try:
            words = shlex.split(segment)
        except ValueError:
            return "deploy-push"
        if "push" not in words:
            return "deploy-push"
        args = [w for w in words[words.index("push") + 1:] if not w.startswith("-")]
        refspecs = args[1:]  # args[0] is the remote
        if not refspecs or any(r.split(":")[0] in ("HEAD", "@") for r in refspecs):
            return "deploy-push"
        if any("$" in r or "`" in r for r in refspecs):
            return "deploy-push"  # e.g. $(git branch --show-current): may resolve to main
        for r in refspecs:
            dest = r.lstrip("+").split(":")[-1]
            if dest.startswith("refs/heads/"):
                dest = dest[len("refs/heads/"):]
            if dest in ("main", "master"):
                return "deploy-push-main"
    return None


def decide(command, policy):
    """Returns (decision, reason) or (None, None) when the command is routine."""
    # Split on ; & && | || and newlines, but not on the `>|` clobber redirect.
    segments = [s for s in re.split(r"(?:;|&|(?<!>)\||\n)+", command) if s.strip()] or [command]

    def seg_match(regex):
        return any(regex.search(s) for s in segments)

    # DENY takes precedence: the catastrophic is never just "ask".
    for group, regex in policy["deny"]:
        if seg_match(regex):
            return "deny", group
    for group, regex in policy["deny_whole"]:
        if regex.search(command):
            return "deny", group
    push = _git_push_gate(command)
    if push:
        return "ask", push
    for group, regex in policy["ask"]:
        if seg_match(regex):
            return "ask", group
    return None, None


def _normalize(path, cwd):
    path = os.path.join(cwd, path) if cwd and not os.path.isabs(path) else path
    return os.path.normpath(path).replace("\\", "/").lower()


def file_decision(tool_input, cwd):
    """Returns ("deny", reason) when an Edit/Write targets a guardrail, else (None, None)."""
    raw = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not isinstance(raw, str) or not raw:
        return None, None
    path = _normalize(raw, cwd)
    roots = [os.environ.get("CLAUDE_PLUGIN_ROOT", "")]
    hit = PROTECTED_PATH.search(path) or any(
        r and (path + "/").startswith(_normalize(r, cwd).rstrip("/") + "/") for r in roots)
    if hit:
        return "deny", ("GATE [self-protect]: this file is part of the guardrails (gate hook, "
                        "settings or installed plugins). The agent does not change it; edit it "
                        "yourself, by hand, if you mean to.")
    return None, None


def _emit(decision, reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }))


def _reason(decision, group):
    if group == "deploy-push-main":
        return ("GATE [deploy]: git push to main or master — human approval required. "
                "Approve to run it, or deny.")
    if group == "deploy-push":
        return ("GATE [deploy]: git push without an explicit branch pushes the current "
                "branch, which may be main — human approval required. Approve to run "
                "it, or deny.")
    if decision == "deny":
        return (f"GATE [{group}]: catastrophic/irreversible action under the gate "
                f"policy in CLAUDE.md. The loop does not run this. Review it and run "
                f"it yourself, by hand, in your terminal.")
    return (f"GATE [{group}]: irreversible action — human approval required. "
            f"Approve to run it, or deny.")


def main(argv):
    policy_path = DEFAULT_POLICY
    if len(argv) == 2 and argv[0] == "--policy":
        policy_path = argv[1]

    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
    except Exception as exc:
        # Fail closed: the hook only runs for the tools it guards, so input it cannot read
        # must not let the call through unchecked.
        _emit("deny", f"GATE [input]: the gate could not read the hook input ({exc}). "
                      f"Nothing runs until the hook receives valid JSON.")
        return 0

    tool = data.get("tool_name")
    if tool in FILE_TOOLS:
        try:
            decision, reason = file_decision(data.get("tool_input") or {}, data.get("cwd") or "")
        except Exception as exc:  # fail closed
            decision, reason = "deny", f"GATE [policy]: the gate could not check this edit ({exc})."
        if decision:
            _emit(decision, reason)
        return 0
    if tool not in SHELL_TOOLS:
        return 0
    command = (data.get("tool_input") or {}).get("command", "") or ""

    try:
        policy = load_policy(policy_path)
        decision, group = decide(command, policy)
    except Exception as exc:  # fail closed: a broken gate must not let commands through
        _emit("deny", f"GATE [policy]: the gate could not check this command ({exc}). "
                      f"Nothing runs until .claude/hooks/gate-policy.json is fixed by hand.")
        return 0
    if decision:
        _emit(decision, _reason(decision, group))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
