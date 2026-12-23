#!/usr/bin/env python3
"""stop-guard: Claude Code Stop hook that does not let a turn end with untested code.

It reads the session transcript and finds the last code edit and the last test run. If code
was edited and no test ran after it, it blocks the stop ONCE and tells the agent what is missing.
It judges what ran, not what the agent says it ran.

It never loops: when Claude Code is already continuing because of a Stop hook, the turn may end,
and the person sees a warning if the code is still untested.

It stays out of the way (and lets the turn end) when:
  - nothing but docs, config, styles, ignored files, deleted files or files outside a project changed;
  - the project has no tests at all;
  - a test command or a subagent is still running in the background;
  - anything goes wrong here. Unlike gate-guard this is a quality check, so it fails OPEN.

A test run counts even when it fails: the check is that the agent looked, not that it is green.

Settings (environment of Claude Code, e.g. "env" in settings.json):
  RANGER_STOP_GUARD=off    turns it off
  RANGER_TEST_COMMAND=...  extra regex for a project whose test command is not recognized
"""

import glob
import json
import os
import re
import subprocess
import sys
import time

MAX_FILES = 5
MAX_WALK = 20000
RETRY_SECONDS = 0.7

CODE_EXT = set("""py pyi js jsx mjs cjs ts tsx mts cts vue svelte astro go rs java kt kts scala groovy
clj cljs c h cc cpp cxx hpp m mm cs fs vb rb php swift dart ex exs erl hs ml lua pl pm r jl zig nim
sh bash zsh ps1 psm1 sql prisma graphql proto ipynb""".split())
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "target", "vendor", "__pycache__"}

TEST_FILE = re.compile(
    r"(^|/)(tests?|specs?|__tests__|e2e)/.*\.\w+$|(^|/)test_[^/]+\.\w+$|[._-](test|spec)s?\.\w+$"
    r"|(^|/)[^/]*[a-z0-9]Tests?\.(java|kt|cs|swift|php|scala|groovy)$")
# specs/ also holds StackRangers' own Markdown specs, which are not tests.
NOT_TEST_EXT = {"md", "mdx", "txt", "rst", "json", "yml", "yaml", "snap", "png"}

# What may come before the runner: VAR=x, sudo, timeout 60, uv run, npx, docker compose exec app ...
_PREFIX = r"""(?:\w+=\S*\s+
 |(?:sudo|time|nohup|command|exec|env|cross-env|xvfb-run|winpty|&)\s+(?:-\S+\s+)*
 |timeout\s+(?:-\S+\s+)*\d+\w?\s+
 |(?:uv|poetry|pipenv|pdm|hatch|rye|conda)\s+run\s+(?:-\S+\s+)*
 |(?:npx|bunx|pnpm\s+(?:exec|dlx)|yarn(?:\s+(?:exec|dlx))?|npm\s+exec|bundle\s+exec)\s+(?:-\S+\s+)*
 |docker(?:-compose|\s+compose)?\s+(?:-\S+\s+)*(?:exec|run)\s+(?:\S+\s+)+?
 )*"""
_RUNNER = r"""(?:
  (?:\S*/)?(?:pytest|py\.test|tox|nox|nose2|jest|vitest|mocha|ava|jasmine|karma|phpunit|pest|rspec|ctest|bats)(?:\.\w+)?(?=\s|$)
 |(?:\S*/)?(?:python[\d.]*|py)(?:\.exe)?\s+(?:-\S+\s+)*?(?:-m\s*(?:pytest|unittest|nose2|tox|nox|doctest)\b
     |\S*manage\.py\s+test\b|(?:\S*/)?(?:test_\w+|\w+_test|run_?tests?)\.py\b|(?:\S*/)?run_evals\.py\b)
 |(?:npm|pnpm|yarn|bun)\s+(?:-\S+\s+(?:[^\s-]\S*\s+)??)*?(?:run(?:-script)?\s+)?(?:t|tst|test|\S*[:_-](?:tests?|spec|e2e)|(?:tests?|spec|e2e|unit)[:_-]\S+|e2e)(?=\s|$)
 |(?:node|deno|tsx)\s+(?:\S+\s+)*?(?:--test\b|test(?=\s|$)|\S*\.(?:test|spec)\.\w+)
 |(?:playwright|cypress)\s+(?:test|run)\b
 |(?:\S*/)?(?:go|cargo|dotnet|mix|swift|flutter|dart|sbt|bazel|zig|lein|stack|cabal|nx|turbo|rails|rake|composer|just|task|deno)
     \s+(?:\S+\s+)*?(?:test|nextest|spec)(?=[\s:]|$)
 |(?:\S*/)?artisan\s+test\b|php\s+\S*artisan\s+test\b
 |(?:\S*[/\\])?(?:gradlew?|mvnw?)(?:\.\w+)?\s+(?:\S+\s+)*?\S*(?:test|check|verify|build)\w*
 |xcodebuild\s+(?:.*\s)?test\b
 |make\s+(?:\S+\s+)*?(?:\S*test\S*|check)(?=\s|$)
 |(?:(?:ba|z|da)?sh|pwsh|powershell)\s+(?:-\S+\s+)*\S*tests?\S*\.(?:sh|ps1)\b
 |(?:\./|\.\\)\S*tests?\S*\.(?:sh|ps1|cmd|bat)\b
 )"""
TEST_COMMAND = re.compile("^" + _PREFIX + _RUNNER, re.X | re.I)
NOT_A_RUN = re.compile(r"\s(--version|--help|--collect-only|--co|--list-?[Tt]ests)\b")
NESTED = re.compile(r"""^""" + _PREFIX + r"""(?:(?:ba|z|da)?sh|pwsh|powershell)\s+(?:-\S+\s+)*?-\w*c\w*\s+(["'])(.*)\1\s*$""",
                    re.X | re.S | re.I)

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2\s*$", re.S | re.M)
_PATH = r"""(?:"([^"]+)"|'([^']+)'|([^\s"';|&<>()]+))"""
WRITES = re.compile(r"(?:(?<![\d&=-])>{1,2}\|?\s*|\btee\s+(?:-a\s+)?"
                    r"|\b(?:Set-Content|Add-Content|Out-File)\s+(?:-(?:Path|FilePath|LiteralPath)\s+)?)" + _PATH, re.I)
IN_PLACE = re.compile(r"^(?:sudo\s+)?(?:sed\s+(?:-\S+\s+)*?(?:-\w*i|--in-place)|perl\s+(?:-\S+\s+)*?-\w*i)", re.I)
CD = re.compile(r"^(?:cd|pushd|Set-Location)\s+(?:-\S+\s+)?" + _PATH, re.I)


def segments(command):
    """Split on ; & | newline and parentheses, keeping quoted text whole."""
    command = HEREDOC.sub(lambda m: "<<" + m.group(3) + "\n", command)
    command = re.sub(r"\\\r?\n", " ", command)
    out, buf, quote, i = [], [], None, 0
    while i < len(command):
        ch = command[i]
        if ch == "\\" and quote != "'" and i + 1 < len(command) and command[i + 1] in "\"'\\;&|() ":
            buf.append(command[i:i + 2])
            i += 2
            continue
        if quote:
            quote = None if ch == quote else quote
            buf.append(ch)
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch == "&" and (command[i + 1:i + 2] == ">" or command[i - 1:i] == ">"):
            buf.append(ch)  # &> and 2>&1 are redirections
        elif ch in ";|&\n()":
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        i += 1
    out.append("".join(buf))
    return [s.strip() for s in out if s.strip()]


def is_test(segment, extra=None):
    if NOT_A_RUN.search(segment):
        return False
    if TEST_COMMAND.search(segment) or (extra and extra.search(segment)):
        return True
    nested = NESTED.match(segment)
    return bool(nested) and any(is_test(s, extra) for s in segments(nested.group(2)))


def is_code(path):
    return os.path.splitext(path)[1].lstrip(".").lower() in CODE_EXT


def _join(cwd, path):
    if os.name == "nt":  # Git Bash writes C:\x as /c/x
        path = re.sub(r"^/([a-zA-Z])/", r"\1:/", path)
    return os.path.join(cwd or "", os.path.expanduser(path))


def shell_events(command, cwd, extra=None):
    """Yields ("edit", path) and ("test", segment) in the order the command does them."""
    for segment in segments(command):
        moved = CD.match(segment)
        if moved:
            cwd = _join(cwd, next(g for g in moved.groups() if g))
            continue
        if is_test(segment, extra):
            yield "test", segment
            continue
        unquoted_paths = [next(g for g in m.groups() if g) for m in WRITES.finditer(segment)]
        if IN_PLACE.match(segment):
            unquoted_paths += [next(g for g in m.groups() if g) for m in re.finditer(_PATH, segment)]
        for path in unquoted_paths:
            if is_code(path):
                yield "edit", _join(cwd, path)


def _ran(result):
    """A non-zero exit is still a run; a denied, interrupted or missing command is not."""
    if result is None:
        return False
    failed, text = result
    if not failed:
        return True
    if re.search(r"-c: line \d+: (?:unexpected EOF|syntax error)", text):
        return False  # the shell rejected the whole command
    code = re.match(r"\s*(?:Error:\s*)?Exit code (\d+)", text)
    return bool(code) and code.group(1) not in ("126", "127")


def _text(content):
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else ""


def read_events(transcript, extra=None):
    """Edits and test runs of the session and its subagents, in time order."""
    side = os.path.join(os.path.splitext(transcript)[0], "subagents", "**", "*.jsonl")
    calls, results = [], {}
    for path in [transcript] + sorted(glob.glob(side, recursive=True)):
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if '"tool_use"' not in line and '"tool_result"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue  # a line still being written
                message = entry.get("message") if isinstance(entry, dict) else None
                content = message.get("content") if isinstance(message, dict) else None
                for block in content if isinstance(content, list) else []:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "tool_result":
                        results[block.get("tool_use_id")] = (bool(block.get("is_error")), _text(block.get("content")))
                    elif block.get("type") == "tool_use":
                        calls.append((entry.get("timestamp") or "", len(calls), block, entry.get("cwd") or ""))
    events = []
    for _stamp, _n, block, cwd in sorted(calls, key=lambda c: c[:2]):
        name, data, result = block.get("name"), block.get("input"), results.get(block.get("id"))
        if not isinstance(data, dict):
            continue
        if name in EDIT_TOOLS:
            path = data.get("file_path") or data.get("notebook_path")
            if isinstance(path, str) and is_code(path) and result and not result[0]:
                events.append(("edit", _join(cwd, path)))
        elif name in SHELL_TOOLS and isinstance(data.get("command"), str) and _ran(result):
            events += shell_events(data["command"], cwd, extra)
    return events


def _root(path, project):
    """The repository of a file (worktrees included), or the project folder. None: a scratch file."""
    folder = os.path.dirname(path)
    while True:
        if os.path.exists(os.path.join(folder, ".git")):
            return folder, True
        parent = os.path.dirname(folder)
        if parent == folder:
            break
        folder = parent
    inside = project and os.path.normcase(path).startswith(os.path.normcase(project).rstrip("/\\") + os.sep)
    return (project, False) if inside else (None, False)


def project_files(root, is_git):
    """Relative paths with /, without ignored files. None when they cannot be listed."""
    if is_git:
        try:
            out = subprocess.run(["git", "-C", root, "ls-files", "-z", "-co", "--exclude-standard"],
                                 capture_output=True, timeout=8, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout.decode("utf-8", "replace").split("\0") if out.returncode == 0 else None
    found = []
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        found += [os.path.relpath(os.path.join(folder, n), root).replace(os.sep, "/") for n in names]
        if len(found) > MAX_WALK:
            break
    return found


def has_tests(root, files):
    if any(TEST_FILE.search(f) and f.rsplit(".", 1)[-1].lower() not in NOT_TEST_EXT for f in files):
        return True
    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8") as handle:
            script = json.load(handle)["scripts"]["test"]
        return "no test specified" not in script
    except (OSError, ValueError, KeyError, TypeError):
        return False


def untested(events, project):
    """Files of the project edited after the last test run, as short paths."""
    last_test = max([i for i, (kind, _v) in enumerate(events) if kind == "test"], default=-1)
    project = os.path.realpath(project) if project else ""
    listed, out = {}, []
    for _kind, raw in events[last_test + 1:]:
        path = os.path.realpath(raw)
        if not os.path.isfile(path):
            continue  # a scratch script the agent already removed
        root, is_git = _root(path, project)
        if not root:
            continue
        if root not in listed:
            files = project_files(root, is_git)
            tested = files is not None and has_tests(root, files)
            listed[root] = {os.path.normcase(f) for f in files} if tested else set()
        name = os.path.relpath(path, root).replace(os.sep, "/")
        if os.path.normcase(name) in listed[root] and name not in out:
            out.append(name)
    return out


def still_working(tasks, extra=None):
    """A running subagent or test wakes the session up again: that is a pause, not the end."""
    for task in tasks if isinstance(tasks, list) else []:
        if not isinstance(task, dict):
            continue
        if task.get("type") in ("subagent", "workflow", "teammate"):
            return True
        if any(is_test(s, extra) for s in segments(str(task.get("command") or ""))):
            return True
    return False


def decide(data, env):
    """Returns the hook output, or None to let the turn end."""
    if env.get("RANGER_STOP_GUARD", "").lower() in ("off", "0", "false"):
        return None
    extra = re.compile(env["RANGER_TEST_COMMAND"]) if env.get("RANGER_TEST_COMMAND") else None
    transcript = os.path.expanduser(data.get("transcript_path") or "")
    if not os.path.isfile(transcript) or still_working(data.get("background_tasks"), extra):
        return None
    project = env.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ""
    files = untested(read_events(transcript, extra), project)
    if files:
        # The transcript is written asynchronously: the last test may not be there yet.
        time.sleep(RETRY_SECONDS)
        files = untested(read_events(transcript, extra), project)
    if not files:
        return None
    names = ", ".join(files[:MAX_FILES]) + (f" and {len(files) - MAX_FILES} more" if len(files) > MAX_FILES else "")
    if data.get("stop_hook_active"):
        return {"systemMessage": f"StackRangers: this turn ended with code no test ran on after its last edit: {names}."}
    return {"decision": "block", "reason": (
        f"StackRangers completion check: no test ran after the last edit of {names}. "
        "Run the tests that cover the change now, in the foreground, and report the real result. "
        "If they cannot run, or none applies, do not say the work is verified: tell the user it is untested "
        "and why. This check stops you only once.")}


def main():
    try:
        # Claude Code sends UTF-8; a Windows console code page would garble paths with accents.
        output = decide(json.loads(sys.stdin.buffer.read().decode("utf-8")), os.environ)
        if output:
            print(json.dumps(output))
    except Exception:  # fail open: a bug here must never trap a session
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
