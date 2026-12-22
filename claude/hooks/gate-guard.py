#!/usr/bin/env python3
"""
gate-guard.py — PreToolUse hook of StackRangers (matchers: Bash|PowerShell, every MCP tool, and
in the plugin also Edit|Write|MultiEdit|NotebookEdit and Read of .env files).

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
project without touching code. Optional presets of your own can live in
policies/<name>.json and are turned on with "presets": ["<name>"] in gate-policy.json.

Idea: "approval is always human; execution can be the agent's". Routine work runs
without prompts through the settings.json allowlist; sensitive work becomes a
one-tap approval; only the catastrophic stays blocked.

Fails CLOSED: if the hook input is unreadable, the policy cannot be loaded or the hook itself
breaks, the call is denied with the reason, instead of running unchecked. The input may start
with a UTF-8 byte order mark (Windows PowerShell 5.1 adds one when it pipes text).

File edits: the plugin cannot ship permission rules, so the hook also denies Edit/Write on the
guardrails themselves (the hooks folder, settings files, the installed plugins and this
plugin's own folder), and Read of .env files (.env.example and similar pass). Every other
edit or read passes.

MCP tools: a call is checked by its action name (mcp_ask: delete_*, deploy_*, merge_* ...), by
the SQL it is given (the deny list plus sql_ask), by the shell command it carries (every shell
rule) and, when it can write files, by its paths. The strictest result wins.

Other coding agents: `--agent copilot` (GitHub Copilot in VS Code and the Copilot CLI),
`--agent codex`, `--agent cursor` and `--agent kiro` read the same policy. Their tool names differ, so a call is classified by its
name when known and otherwise by the shape of its input (a "command" string is a shell call;
a path or a patch is a file edit). Copilot gets the decision as JSON on stdout (it supports
"ask"). Codex, Cursor and Kiro cannot be trusted with "ask" from a hook, so there "ask"
becomes a block whose reason tells the agent to hand the command to you. Codex gets the
minimal hookSpecificOutput, Cursor its permission/user_message/agent_message, and Kiro a
non-zero exit with the reason on stderr.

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
# cover the project's folders and the user's home folders alike (.claude, .github, .copilot,
# .kiro, .codex, .cursor).
PROTECTED_PATH = re.compile(
    r"(?:^|/)(?:\.claude/(?:hooks(?:/|$)|plugins(?:/|$)|settings(?:\.local)?\.json$)"
    r"|\.github/hooks(?:/|$)|\.github/copilot/settings(?:\.local)?\.json$"
    r"|\.copilot/(?:hooks(?:/|$)|settings\.json$)"
    r"|\.kiro/hooks(?:/|$)"
    r"|\.(?:codex|cursor)/hooks(?:/|$|\.json$)|\.codex/config\.toml$)")

AGENTS = ("claude", "copilot", "kiro", "codex", "cursor")
# Agents where a hook cannot ask for approval reliably: "ask" becomes a block whose reason
# tells the agent to hand the command to the user. Codex marks an "ask" as a failed hook and
# runs the call; Cursor ignores "ask" in some modes; Kiro has no "ask".
NO_ASK = {"kiro", "codex", "cursor"}
HAND_OVER = (" This agent cannot ask for approval from a hook, so the call is blocked: show the "
             "user the exact command and let them run it.")
# Tool names of other agents, lower-case. Unknown names fall back to the shape of the input.
OTHER_SHELL_TOOLS = {"bash", "powershell", "shell", "run_in_terminal", "runinterminal",
                     "execute_bash", "executebash", "execute_command", "run_command",
                     "runcommand", "terminal", "execute", "exec_command", "shell_command",
                     "local_shell", "launch-process", "run_terminal_cmd"}
OTHER_READ_ONLY_TOOLS = {"read", "view", "grep", "glob", "rg", "ls", "readfile", "read_file",
                         "fsread", "fs_read", "listdirectory", "list_dir", "search",
                         "web_fetch", "web_search", "webfetch", "websearch"}
PATH_KEYS = ("file_path", "filePath", "notebook_path", "path", "target_file", "targetFile",
             "file", "filename", "uri")
PATCH_FILE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+?)\s*$|^\*\*\* Move to: (.+?)\s*$",
                        re.M)

LISTS = ("deny", "deny_whole", "ask", "ask_whole", "mcp_ask", "sql_ask")

# .env files hold secrets; the committed samples do not.
ENV_FILE = re.compile(r"(?:^|/)\.env(?:\.(?!(?:example|sample|template|dist)$)[^/]+)?$")
# Other agents name MCP tools mcp__server__tool, mcp_server_tool or @server/tool.
MCP_NAME = re.compile(r"^(?:mcp_|mcp-|@[^/]+/)", re.I)
MCP_DATABASE = re.compile(r"sql|postgres|supabase|database|(?:^|_)db(?:_|$)|mongo|bigquery|snowflake"
                          r"|clickhouse|redshift|duckdb|neon|planetscale|turso|maria", re.I)
MCP_READS = re.compile(r"^(?:read|get|list|search|find|show|view|describe|stat|fetch)(?:_|$)")
SQL_COMMENT = re.compile(r"/\*.*?\*/|--[^\n]*", re.S)


class PolicyError(Exception):
    pass


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as exc:
        raise PolicyError(f"cannot read {os.path.basename(path)}: {exc}")


class _Rule:
    """A compiled pattern plus an optional `unless` pattern: when `unless` matches the same
    text, the rule does not fire. Used to carve a narrow, read-only exception out of a broad
    deny without weakening it elsewhere."""

    def __init__(self, pattern, flags, unless=None):
        self._regex = re.compile(pattern, flags)
        self._unless = unless

    def search(self, text):
        found = self._regex.search(text)
        if found and self._unless is not None and self._unless.search(text):
            return None
        return found


def _compile(entries, macros, flags, source):
    out = []
    if not isinstance(entries, list):
        raise PolicyError(f"{source}: expected a list of patterns")
    for entry in entries:
        try:
            group, pattern = entry["group"], entry["pattern"]
            for name, value in macros.items():
                pattern = pattern.replace("{" + name + "}", value)
            unless = entry.get("unless")
            if unless is not None:
                for name, value in macros.items():
                    unless = unless.replace("{" + name + "}", value)
                unless = re.compile(unless, flags)
            out.append((str(group), _Rule(pattern, flags, unless), pattern, source))
        except (KeyError, TypeError, re.error) as exc:
            raise PolicyError(f"{source}: bad entry {entry!r}: {exc}")
    return out


def _plugin_macros(macros):
    """Protect custom installs and unexpanded shell paths before the shell runs."""
    if "PROTECTED" not in macros:
        return macros
    roots = [r"\$\{CLAUDE_PLUGIN_ROOT\}", r"\$(?:env:)?CLAUDE_PLUGIN_ROOT",
             r"%CLAUDE_PLUGIN_ROOT%"]
    root = os.environ.get("CLAUDE_PLUGIN_ROOT", "").rstrip("/\\")
    if root:
        roots.append(re.escape(root.replace("\\", "/")).replace("/", r"[/\\]"))
    plugin = "(?:" + "|".join(roots) + r")(?=[/\\\s'\";|&)]|$)"
    result = dict(macros)
    result["PROTECTED"] = f"(?:{macros['PROTECTED']}|{plugin})"
    # Only the existing read-only exception may consume a plugin path. Never
    # exempt the whole command: other paths and policy gates still apply.
    if "PLUGIN_CACHE" in macros:
        safe = plugin + r"""(?![^\n'"]*\.\.)"""
        result["PLUGIN_CACHE"] = f"(?:{macros['PLUGIN_CACHE']}|{safe})"
    return result


def load_policy(path):
    """Returns {list name: [(group, rule, pattern, source), ...]} for every name in LISTS."""
    data = _read_json(path)
    if not isinstance(data, dict) or data.get("version") != 1:
        raise PolicyError(f"{os.path.basename(path)}: expected an object with \"version\": 1")
    macros = data.get("macros") or {}
    if not isinstance(macros, dict):
        raise PolicyError("macros must be an object")
    macros = _plugin_macros(macros)
    sources = [(os.path.basename(path), data)]
    for name in data.get("presets") or []:
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise PolicyError(f"invalid preset name {name!r}")
        preset_path = os.path.join(os.path.dirname(path), "policies", name + ".json")
        sources.append((f"policies/{name}.json", _read_json(preset_path)))
    policy = {key: [] for key in LISTS}
    for source, block in sources:
        for key in LISTS:
            flags = re.IGNORECASE | (re.DOTALL if key in ("deny_whole", "ask_whole", "sql_ask") else 0)
            policy[key] += _compile(block.get(key, []), macros, flags, f"{source} {key}")
    if not policy["deny"]:
        raise PolicyError("the policy has no deny patterns")
    return policy


GIT_PUSH = re.compile(r"""\bgit(?:\.exe)?\b["']?(?:\s+-\S+(?:\s+[^-\s]\S*)?)*\s+push\b""", re.IGNORECASE)


def _segments(command):
    """Split on ; & | newline and on grouping parens/braces, also inside
    `$(...)` (a substitution is a command list too), but never inside
    `${...}`, quotes or backticks (#33 review)."""
    segments, buf = [], []
    stack = []  # open contexts: '$(', '${', '(', '"', "'", '`'
    i = 0
    while i < len(command):
        ch = command[i]
        nxt = command[i + 1] if i + 1 < len(command) else ""
        if stack and stack[-1] == "'":
            if ch == "'":
                stack.pop()
            buf.append(ch)
        elif stack and stack[-1] in ('"', "`"):
            if ch == "\\" and nxt:
                buf.append(ch + nxt); i += 2; continue
            if ch == stack[-1]:
                stack.pop()
            buf.append(ch)
        elif ch == "\\" and nxt:
            buf.append(ch + nxt); i += 2; continue
        elif ch == "`":
            stack.append("`"); buf.append(ch)
        elif ch in "'\"":
            stack.append(ch); buf.append(ch)
        elif ch == "$" and nxt == "(":
            stack.append("$("); buf.append(ch + nxt); i += 2; continue
        elif ch == "$" and nxt == "{":
            stack.append("${"); buf.append(ch + nxt); i += 2; continue
        elif ch == "(":
            stack.append("(")
            if len(stack) == 1:
                segments.append("".join(buf)); buf = []
            else:
                buf.append(ch)
        elif ch == ")" and stack and stack[-1] in ("(", "$("):
            closed = stack.pop()
            if closed == "$(":
                # End of a substitution: not a group boundary, but the
                # command list inside it was already split above.
                buf.append(ch)
            elif not stack:
                segments.append("".join(buf)); buf = []
            else:
                buf.append(ch)
        elif ch == "}" and stack and stack[-1] == "${":
            stack.pop(); buf.append(ch)
        elif ch in ";|&\n" and not any(ctx in ("${", '"', "'", "`") for ctx in stack):
            # Command lists keep separate commands: plain ( ... ) groups and
            # $(...) substitutions both run ; && || | as separate commands,
            # so only ${...}, quotes and backticks suppress the split.
            segments.append("".join(buf)); buf = []
        else:
            buf.append(ch)
        i += 1
    segments.append("".join(buf))
    return [s for s in segments if s.strip()]


# --- Shell-expansion tricks (#34 follow-up) -----------------------------------------------
# The policy patterns read the command as text, but the shell expands it before it runs:
# `git${IFS}push` runs `git push`, as do `g\it push`, `g''it push`, `$'\x67it' push`,
# `{git,push}`, `git \<newline>push`, cmd's `g^it push` and PowerShell's `pu`sh`. The gate
# therefore also reads two rewritten copies of the command and keeps the STRICTEST result:
#   normalized: the expansions whose result is known are done (IFS -> space, line
#               continuations, $'...' escapes, quotes, backslash/caret/backtick escapes,
#               brace lists, empty positional parameters glued to a word);
#   stripped:   the normalized text with every other expansion ($X, ${X}, $(...), `...`,
#               %X%) removed, as if it expanded to nothing.
# The rewrites can only ADD a match, never remove one, because the raw text is always read
# too. A git push that only shows up after a rewrite, or a git call whose command word or
# subcommand is itself an expansion, is "deploy-push-hidden": the gate cannot tell where it
# pushes, so it asks.

_LINE_CONT = re.compile(r"\\\r?\n")
_ANSI_C = re.compile(r"\$'((?:[^'\\]|\\.)*)'", re.S)
_LOCALE_Q = re.compile(r'\$"')
_IFS = re.compile(r"\$(?:IFS\b|\{IFS[^}]*\})")
# $1..$9, $@, $* glued to a following letter: `$IFS$9push`. A standalone `/$1` is left alone.
_POSITIONAL = re.compile(r"\$(?:[0-9@*]|\{[0-9@*]\})(?=[A-Za-z_])")
_ESCAPE = re.compile(r"[\\^](.)", re.S)  # bash/zsh backslash, cmd.exe caret
_PS_TICK = re.compile(r"`(?=[A-Za-z])")  # PowerShell escape: pu`sh
_BRACES = re.compile(r"(?<![$\w])\{([^{}\s,]*(?:,[^{}\s,]*)+)\}")
_EXPANSIONS = (re.compile(r"\$\{[^{}]*\}"), re.compile(r"\$\([^()]*\)"), re.compile(r"`[^`]*`"),
               re.compile(r"\$env:\w+", re.I), re.compile(r"\$\w+"), re.compile(r"%[^%\s]*%"))
_OPAQUE = re.compile(r"[$`%(){}+]")  # a word the shell builds at run time
_WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "time", "builtin", "&", ".", "call",
             "start", "xargs", "nice", "doas"}
_GIT_OPT_WITH_VALUE = {"-c", "-C", "--git-dir", "--work-tree", "--namespace", "--config-env",
                       "--super-prefix"}
_PUSH_WORD = re.compile(r"(?<![\w-])push\b", re.I)


def _ansi_c(match):
    try:
        return match.group(1).encode("latin-1", "backslashreplace").decode("unicode_escape")
    except (UnicodeError, ValueError):
        return match.group(1)


def _shell_forms(command):
    """Returns (base, normalized, stripped): see the block comment above. `base` keeps
    backticks, $X and $(...) so the opaque-word checks can still see them."""
    text = _LINE_CONT.sub("", command)
    text = _ANSI_C.sub(_ansi_c, text)
    text = _LOCALE_Q.sub('"', text)
    text = _IFS.sub(" ", text)
    text = _POSITIONAL.sub("", text)
    text = text.replace("'", "").replace('"', "")
    text = _ESCAPE.sub(lambda m: "" if m.group(1) == "\n" else m.group(1), text)
    base = _BRACES.sub(lambda m: " ".join(m.group(1).split(",")), text)
    normalized = _PS_TICK.sub("", base)
    stripped = base
    for _ in range(8):  # nested $( $( ) ) unwind from the inside out
        before = stripped
        for regex in _EXPANSIONS:
            stripped = regex.sub("", stripped)
        if stripped == before:
            break
    return base, normalized, stripped


def _flat(text):
    return [s for s in re.split(r"[;&|\n]+", text) if s.strip()]


def _plain_first(segment):
    # A quoted binary (`'git' push`, `"git" push`) is the same command (#33).
    return re.sub(r"^([\"'])(\w+)\1(?=\s|$)", r"\2", segment.strip())


def _pushes(text):
    return sum(1 for s in _flat(text) if GIT_PUSH.search(_plain_first(s)))


def _hidden_git(segment):
    """True when a git call in this segment hides what it runs: its command word or its
    subcommand is built at run time, it defines or uses an alias, or xargs feeds it."""
    words = re.sub(r"(?<![$\w])\(", " ( ", segment).split()
    i = 0
    while i < len(words) and (re.match(r"^\w+=", words[i]) or words[i].lower() in _WRAPPERS
                              or words[i] == "("):
        i += 1
    if i < len(words) and _OPAQUE.search(words[i]) and _PUSH_WORD.search(segment):
        return True  # `$G push`, `g$(echo i)t push`, `& (gi+t) push`
    for k, word in enumerate(words):
        if re.sub(r"(?i)\.exe$", "", word.replace("\\", "/").rsplit("/", 1)[-1]).lower() != "git":
            continue
        j = k + 1
        while j < len(words) and words[j].startswith("-"):
            option = words[j]
            if option == "--config-env" or option.startswith("--config-env="):
                return True
            if option in _GIT_OPT_WITH_VALUE:
                if option == "-c" and j + 1 < len(words) and words[j + 1].lower().startswith("alias."):
                    return True  # git -c alias.p=push p
                j += 2
            else:
                if option.lower().startswith("-calias."):
                    return True
                j += 1
        if j >= len(words):
            if any(w.lower() == "xargs" for w in words[:k]):
                return True  # echo push | xargs git
            continue
        sub = words[j]
        if _OPAQUE.search(sub):
            return True  # git $X, git pu${x}sh, git $('pu'+'sh')
        if sub.lower() == "config" and re.search(r"(?i)\balias\.", segment) \
                and _PUSH_WORD.search(segment):
            return True  # git config alias.p push
    return False


def _git_push_gate(command):
    """Returns "deploy-push" when a `git push` names no explicit branch (bare `git push`,
    `git push origin`, `git push origin HEAD`, a $(...) refspec): it would push whatever
    is checked out, which may be main. Returns "deploy-push-main" when it names main or
    master. Returns None for a push of a named, non-main branch, which stays routine.

    The result is the strictest of the scanner split and the old flat split, so the
    scanner can only add `ask` results and can never be looser than `main`, whatever
    the nesting (#33 review)."""

    def scan(segments):
        for segment in segments:
            # A quoted binary (`'git' push`, `"git" push`) is the same command:
            # drop the surrounding quote pair of the first token (#33).
            plain = re.sub(r"^([\"'])(\w+)\1(?=\s|$)", r"\2", segment.strip())
            if not GIT_PUSH.search(plain):
                continue
            try:
                words = shlex.split(plain)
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

    rank = {None: 0, "deploy-push-main": 1, "deploy-push": 2, "deploy-push-hidden": 3}
    base, normalized, stripped = _shell_forms(command)
    results = [scan(_segments(command)), scan(re.split(r"[;&|\n]+", command)),
               scan(_flat(normalized)), scan(_flat(stripped))]
    raw_pushes = _pushes(command)
    if (_pushes(normalized) > raw_pushes or _pushes(stripped) > raw_pushes
            or any(_hidden_git(s) for form in (base, normalized) for s in _flat(form))):
        results.append("deploy-push-hidden")
    return max(results, key=rank.__getitem__)


_FETCH = re.compile(r"\b(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)(?:\.exe)?\s", re.I)
_SAVED_AS = re.compile(r"(?:\s-\w*o\s*|\s--output[=\s]\s*|\s--output-document[=\s]\s*|\s-outfile\s+|>\s*)"
                       r"([^\s;&|<>]+)", re.I)
_URL_FILE = re.compile(r"\bhttps?://[^\s?#]*/([\w.-]+)")
_INTERPRETER = re.compile(r"^(?:(?:ba|z|da|k|fi)?sh|source|\.|python[\d.]*|py|node|perl|ruby|php|pwsh"
                          r"|powershell)(?:\.exe)?$", re.I)


def _runs_download(text):
    """True when a command downloads a file and a later one runs it (`curl -o i.sh URL &&
    bash i.sh`). `text` is the normalized command: no quotes, escapes already resolved."""
    saved = set()
    for segment in _flat(text):
        words = [w for w in segment.replace("(", " ").split() if w not in _WRAPPERS]
        if saved and words:
            target = words[0]
            if _INTERPRETER.search(target.rsplit("/", 1)[-1]):
                target = next((w for w in words[1:] if not w.startswith("-") or w == "-"), "")
            if target.replace("\\", "/").rsplit("/", 1)[-1] in saved:
                return True
        if _FETCH.search(segment + " "):
            names = _SAVED_AS.findall(segment) + _URL_FILE.findall(segment)
            saved.update(n.replace("\\", "/").rsplit("/", 1)[-1] for n in names)
    return False


def decide(command, policy):
    """Returns (decision, reason) or (None, None) when the command is routine.

    The rule walk lives in explain(), so the hook and --explain can never drift apart.
    """
    decision, group, _pattern, _source = explain(command, policy)
    if decision == "allow":
        return None, None
    return decision, group


def explain(command, policy):
    """Returns (decision, group, pattern, source); decision is "allow" when nothing matched.

    The single rule walk behind decide() (the hook) and --explain (#14). It keeps the
    matched pattern text and its policy source (file or preset) so a human can see which
    rule fired. The git-push gate is built-in logic, not a policy pattern.
    """
    # Split on ; & && | || and newlines, but not on the `>|` clobber redirect.
    segments = [s for s in re.split(r"(?:;|&|(?<!>)\||\n)+", command) if s.strip()] or [command]
    # Also read the command as the shell will run it (`npm${IFS}publish`, `r\m -rf /`): the
    # normalized copy only adds segments, so a rule can only fire more often, never less.
    normalized = _shell_forms(command)[1]
    if normalized != command:
        segments += [s for s in re.split(r"(?:;|&|(?<!>)\||\n)+", normalized) if s.strip()]

    def seg_match(regex):
        return any(regex.search(s) for s in segments)

    # DENY takes precedence: the catastrophic is never just "ask".
    for group, regex, pattern, source in policy["deny"]:
        if seg_match(regex):
            return "deny", group, pattern, source
    for group, regex, pattern, source in policy["deny_whole"]:
        if regex.search(command):
            return "deny", group, pattern, source
    push = _git_push_gate(command)
    if push:
        return "ask", push, "(built-in git-push gate, no policy pattern)", "-"
    for group, regex, pattern, source in policy["ask"]:
        if seg_match(regex):
            return "ask", group, pattern, source
    # Rules about how commands combine (a download piped into a shell, SQL piped into a client).
    for group, regex, pattern, source in policy["ask_whole"]:
        if regex.search(command) or regex.search(normalized):
            return "ask", group, pattern, source
    if _runs_download(normalized):
        return "ask", "remote-code", "(built-in: runs a file it just downloaded)", "-"
    return "allow", None, None, None


def _strings(value, keys, found, depth=0, under=False):
    """Collects the strings stored under one of `keys`, at any depth up to 6."""
    if depth > 6:
        return
    if isinstance(value, dict):
        for key, item in value.items():
            _strings(item, keys, found, depth + 1, under or str(key).lower() in keys)
    elif isinstance(value, list):
        if under and value and all(isinstance(v, str) for v in value):
            found.append(" ".join(value))  # ["bash", "-c", "..."] or a list of statements
        else:
            for item in value:
                _strings(item, keys, found, depth + 1, under)
    elif isinstance(value, str) and under:
        found.append(value)


def mcp_decision(tool, tool_input, cwd, policy):
    """Returns (decision, group or reason, is_reason) for an MCP tool call. The strictest of the
    checks wins; an action that only reads and carries no SQL or command passes."""
    snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", tool).replace("-", "_").lower()
    action = snake.rsplit("__", 1)[-1].rsplit("/", 1)[-1]
    asks = []

    commands = []
    _strings(tool_input, {"command", "cmd", "script", "shell_command"}, commands)
    for command in commands:
        decision, group = decide(command, policy)
        if decision == "deny":
            return "deny", group, False
        if decision:
            asks.append(group)

    statements = []
    keys = {"sql", "statement", "statements"}
    if MCP_DATABASE.search(snake):
        keys |= {"query", "queries"}
    _strings(tool_input, keys, statements)
    for sql in statements:
        # A comment can hide a keyword (DROP/**/TABLE) or hold a harmless one: read both ways.
        for text in (sql, SQL_COMMENT.sub(" ", sql)):
            for group, regex, _pattern, _source in policy["deny"]:
                if group == "deletion" and regex.search(text):
                    return "deny", group, False
            asks += [group for group, regex, _p, _s in policy["sql_ask"] if regex.search(text)]

    if not MCP_READS.search(action):
        paths = []
        _paths_in(tool_input, paths)
        decision, reason = file_decision({}, cwd, paths)
        if decision:
            return decision, reason, True

    # mcp_server_tool gives no clean split between server and action, so the whole name is read.
    names = {action, re.sub(r"^mcp_+", "", snake)} if "__" not in snake else {action}
    asks += [group for group, regex, _p, _s in policy["mcp_ask"]
             if any(regex.search(name) for name in names)]
    return ("ask", asks[0], False) if asks else (None, None, False)


def _normalize(path, cwd):
    path = os.path.join(cwd, path) if cwd and not os.path.isabs(path) else path
    return os.path.normpath(path).replace("\\", "/").lower()


def file_decision(tool_input, cwd, paths=None):
    """Returns ("deny", reason) when an edit targets a guardrail, else (None, None)."""
    if paths is None:
        raw = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        paths = [raw] if isinstance(raw, str) and raw else []
    roots = [os.environ.get("CLAUDE_PLUGIN_ROOT", "")]
    hit = False
    for raw in paths:
        path = _normalize(raw, cwd)
        if PROTECTED_PATH.search(path) or any(
                r and (path + "/").startswith(_normalize(r, cwd).rstrip("/") + "/") for r in roots):
            hit = True
            break
    if hit:
        return "deny", ("GATE [self-protect]: this file is part of the guardrails (gate hook, "
                        "settings or installed plugins). The agent does not change it; edit it "
                        "yourself, by hand, if you mean to.")
    return None, None


def _paths_in(value, found, depth=0):
    """Collects file paths from another agent's tool input: path keys and patch headers."""
    if depth > 4:
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if key in PATH_KEYS and isinstance(item, str) and item:
                found.append(item[7:] if item.startswith("file://") else item)
            else:
                _paths_in(item, found, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _paths_in(item, found, depth + 1)
    elif isinstance(value, str) and "*** " in value:
        for match in PATCH_FILE.finditer(value):
            found.append(match.group(1) or match.group(2))


def classify(data, agent):
    """Returns (kind, command, paths, cwd): kind is "shell", "file", "read", "mcp" or None (not
    guarded). For "mcp", command is the tool name and paths its input."""
    cwd = data.get("cwd") or ""
    if agent == "claude":
        tool = data.get("tool_name")
        tool_input = data.get("tool_input") or {}
        if tool in FILE_TOOLS:
            return "file", "", None, cwd
        if tool in SHELL_TOOLS:
            return "shell", tool_input.get("command", "") or "", None, cwd
        if tool == "Read":
            return "read", "", [str(tool_input.get("file_path") or "")], cwd
        if isinstance(tool, str) and tool.startswith("mcp__"):
            return "mcp", tool, tool_input, cwd
        return None, "", None, cwd
    # Copilot sends toolName/toolArgs (toolArgs may be a JSON string); the PascalCase
    # alias and Kiro send tool_name/tool_input.
    tool = data.get("tool_name") or data.get("toolName") or ""
    if not tool and isinstance(data.get("command"), str):
        # Cursor's beforeShellExecution: the command at the top level, no tool name.
        return "shell", data["command"], None, cwd
    tool_input = data.get("tool_input", data.get("toolArgs"))
    if isinstance(tool_input, str):
        try:
            tool_input = json.loads(tool_input)
        except ValueError:
            tool_input = {"command": tool_input} if tool.lower() in OTHER_SHELL_TOOLS else {}
    if not isinstance(tool_input, dict):
        tool_input = {}
    name = tool.lower()
    if MCP_NAME.search(name) or data.get("hook_event_name") == "beforeMCPExecution":
        return "mcp", tool, tool_input, cwd
    if name in {t.lower() for t in SHELL_TOOLS} or name in OTHER_SHELL_TOOLS:
        command = tool_input.get("command") or tool_input.get("cmd") or ""
        if isinstance(command, list):  # e.g. ["bash", "-lc", "..."]
            command = " ".join(str(part) for part in command)
        return "shell", command if isinstance(command, str) else "", None, cwd
    if name in OTHER_READ_ONLY_TOOLS or name in {"read", "grep", "glob"}:
        return None, "", None, cwd
    paths = []
    _paths_in(tool_input, paths)
    if paths:
        return "file", "", paths, cwd
    command = tool_input.get("command")
    if isinstance(command, str) and command:
        return "shell", command, None, cwd
    return None, "", None, cwd


AGENT = "claude"


def _emit(decision, reason):
    if AGENT in NO_ASK and decision == "ask":
        decision = "deny"
        reason = reason.replace(" Approve to run it, or deny.", "") + HAND_OVER
    if AGENT == "cursor":
        print(json.dumps({"permission": decision, "user_message": reason, "agent_message": reason}))
        return
    if AGENT == "kiro":
        # Kiro: a non-zero exit blocks the call and stderr reaches the agent.
        # Plain ASCII: the Windows console code page garbles anything else.
        sys.stderr.write(reason.replace("\u2014", "-") + "\n")
        raise SystemExit(2)
    payload = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }
    if AGENT == "copilot":
        payload["permissionDecision"] = decision
        payload["permissionDecisionReason"] = reason
    print(json.dumps(payload))


WHY = {
    "infra": "changes live infrastructure",
    "data": "changes or deletes stored data",
    "secrets": "exposes a file that holds credentials",
    "remote-code": "runs code downloaded from the network without a review",
    "review-bypass": "skips a review or a project check",
    "mcp-change": "an MCP tool that changes or deletes something outside this project",
}


def _reason(decision, group):
    if group == "deploy-push-main":
        return ("GATE [deploy]: git push to main or master — human approval required. "
                "Approve to run it, or deny.")
    if group == "deploy-push-hidden":
        return ("GATE [deploy]: git push written through shell expansion, escapes or an alias "
                "(e.g. git${IFS}push), so the gate cannot tell which branch it pushes — human "
                "approval required. Approve to run it, or deny.")
    if group == "deploy-push":
        return ("GATE [deploy]: git push without an explicit branch pushes the current "
                "branch, which may be main — human approval required. Approve to run "
                "it, or deny.")
    if decision == "deny":
        return (f"GATE [{group}]: catastrophic/irreversible action under the gate "
                f"policy in CLAUDE.md. The loop does not run this. Review it and run "
                f"it yourself, by hand, in your terminal.")
    if group in WHY:
        return (f"GATE [{group}]: {WHY[group]} — human approval required. "
                f"Approve to run it, or deny.")
    return (f"GATE [{group}]: irreversible action — human approval required. "
            f"Approve to run it, or deny.")


def main(argv):
    global AGENT
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    policy_path = DEFAULT_POLICY
    args = list(argv)
    explain_command = None
    while args:
        flag = args.pop(0)
        if flag == "--policy" and args:
            policy_path = args.pop(0)
        elif flag == "--agent" and args and args[0] in AGENTS:
            AGENT = args.pop(0)
        elif flag == "--explain" and args:
            # Manual mode (#14): explain one command without reading hook input.
            # The command is one argument, so --policy may come before or after it.
            explain_command = args.pop(0)
        else:
            _emit("deny", f"GATE [policy]: unknown gate option {flag!r}. Nothing runs until "
                          f"the hook command is fixed by hand.")
            return 0

    if explain_command is not None:
        try:
            policy = load_policy(policy_path)
            decision, group, pattern, source = explain(explain_command, policy)
        except Exception as exc:  # fail closed, in plain text for humans
            print(f"deny (policy error): the gate could not check this command ({exc}).")
            return 0
        if decision == "allow":
            print("allow: no rule matched this command.")
        else:
            print(f"{decision}: group: {group}")
            print(f"pattern: {pattern}")
            print(f"source: {source}")
        return 0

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

    try:
        kind, command, paths, cwd = classify(data, AGENT)
    except Exception as exc:  # fail closed
        _emit("deny", f"GATE [input]: the gate could not read this tool call ({exc}).")
        return 0
    if kind == "file":
        try:
            decision, reason = file_decision(data.get("tool_input") or {}, cwd, paths)
        except Exception as exc:  # fail closed
            decision, reason = "deny", f"GATE [policy]: the gate could not check this edit ({exc})."
        if decision:
            _emit(decision, reason)
        return 0
    if kind == "read":
        if any(ENV_FILE.search(p.replace("\\", "/").lower()) for p in paths):
            _emit("deny", "GATE [secrets]: .env files hold credentials, so the agent does not read "
                          "them. Use .env.example for the variable names, or ask the user.")
        return 0
    if kind not in ("shell", "mcp"):
        return 0

    try:
        policy = load_policy(policy_path)
        if kind == "mcp":
            decision, group, is_reason = mcp_decision(command, paths, cwd, policy)
            if is_reason:
                _emit(decision, group)
                return 0
        else:
            decision, group = decide(command, policy)
    except Exception as exc:  # fail closed: a broken gate must not let commands through
        _emit("deny", f"GATE [policy]: the gate could not check this command ({exc}). "
                      f"Nothing runs until gate-policy.json (next to the gate hook) is fixed by hand.")
        return 0
    if decision:
        _emit(decision, _reason(decision, group))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
