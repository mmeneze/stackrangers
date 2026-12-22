#!/usr/bin/env python3
"""Collects a change as one diff and scans it for what a reviewer can miss.

  scan_diff.py                     this branch since the default branch, plus uncommitted files
  scan_diff.py --pr 12             a GitHub pull request, fetched and never checked out
  scan_diff.py --range main..topic two commits or branches

Reads the change as data: it runs nothing from it and writes only the diff, to a temporary folder.
Standard library only. Exit code: 0 no findings, 1 findings, 2 the change could not be collected.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

MAX_UNTRACKED = 300
WINDOW = 20000     # the patterns read a long line in windows, so a slow match cannot stall the scan
OVERLAP = 600      # longer than any match, so nothing hides across two windows
MAX_SHOWN = 60

# --no-renames: a renamed file is shown whole, so its old lines are scanned too.
DIFF = ["diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--no-color", "--src-prefix=a/", "--dst-prefix=b/"]

# Bidirectional controls reorder what a reviewer sees; tag characters carry invisible text.
BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")
# The only legitimate tags are the flags of England, Scotland and Wales, removed before the search.
FLAGS = re.compile("\U0001f3f4(?:" + "|".join(
    "".join(chr(0xE0000 + ord(c)) for c in name) for name in ("gbeng", "gbsct", "gbwls")) + ")\U000e007f")
TAGS = re.compile("[\U000e0000-\U000e007f]")
# One variation selector styles a character; two in a row can only carry hidden data.
# So can one after a letter or a space, which it never styles.
SELECTORS = re.compile("[\ufe00-\ufe0f\U000e0100-\U000e01ef]{2}|[A-Za-z ][\ufe00-\ufe0f\U000e0100-\U000e01ef]")
ZERO_WIDTH = re.compile("[\u00ad\u034f\u061c\u115f\u1160\u180b-\u180e\u200b\u200e\u200f\u2060-\u2064\u2800\u3164\ufeff\U000e0100-\U000e01ef]")

SECRETS = re.compile(
    r"-----BEGIN [A-Z ]{0,20}PRIVATE KEY-----|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{36}"
    r"|\bgithub_pat_[A-Za-z0-9_]{40}|\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{32}|\bsk_live_[A-Za-z0-9]{20}"
    r"|\bxox[abprs]-[A-Za-z0-9-]{20}|\bAIza[A-Za-z0-9_-]{35}|\bnpm_[A-Za-z0-9]{36}")
SECRET_FILE = re.compile(
    r"(?:^|/)(?:\.env(?!\.(?:example|sample|template|dist)$)(?:\.[^/]*)?|id_(?:rsa|dsa|ecdsa|ed25519)|\.netrc|\.pgpass"
    r"|[^/]*\.(?:pem|p12|pfx|key|keystore|jks))$", re.I)

# (kind, file pattern, message): files whose mere change deserves a look.
FILES = [
    ("agent-config", r"(?:^|/)(?:\.claude|\.cursor|\.kiro|\.codex|\.agents)/|(?:^|/)(?:CLAUDE|AGENTS|GEMINI)(?:\.local)?\.md$"
                     r"|(?:^|/)\.?mcp\.json$|(?:^|/)\.cursorrules$|(?:^|/)copilot-instructions\.md$|(?:^|/)\.github/(?:hooks|skills|agents)/",
     "changes what a coding agent is told or allowed to do"),
    ("ci", r"(?:^|/)\.github/(?:workflows|actions)/|(?:^|/)action\.ya?ml$|(?:^|/)\.gitlab-ci\.yml$|(?:^|/)Jenkinsfile$"
           r"|(?:^|/)\.circleci/|(?:^|/)azure-pipelines\.yml$",
     "runs in CI, where tokens and secrets are"),
    ("auto-run", r"(?:^|/)(?:setup\.py|build\.rs|binding\.gyp|conftest\.py|sitecustomize\.py|\.npmrc|\.envrc|\.pre-commit-config\.yaml|\.gitmodules)$"
                 r"|\.pth$|(?:^|/)\.(?:husky|githooks|devcontainer)/|(?:^|/)\.vscode/(?:tasks|settings|launch)\.json$",
     "can run code or change sources when the project is opened, installed or tested"),
    ("dependencies", r"(?:^|/)(?:package\.json|package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|requirements[^/]*\.txt"
                     r"|pyproject\.toml|poetry\.lock|uv\.lock|Pipfile(?:\.lock)?|go\.(?:mod|sum)|Cargo\.(?:toml|lock)|Gemfile(?:\.lock)?"
                     r"|composer\.(?:json|lock)|pom\.xml|build\.gradle(?:\.kts)?|[^/]*\.csproj)$",
     "check that each new package is real, needed and spelled right"),
]
FILES = [(kind, re.compile(pattern, re.I), message) for kind, pattern, message in FILES]

TEST_FILE = re.compile(r"(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)test_[^/]*\.py$|[._-](?:test|spec)\.[a-z]+$|_test\.(?:go|py)$", re.I)
LOCK_FILE = re.compile(r"(?:lock|\.lockb?|go\.sum|-lock\.json|-lock\.yaml|npm-shrinkwrap\.json)$", re.I)
GENERATED = re.compile(r"\.(?:min\.(?:js|css)|map|svg|csv|json|lock|snap|ipynb|md)$", re.I)
PROSE = re.compile(r"\.(?:md|mdx|rst|adoc|txt)$", re.I)
WORKFLOW = re.compile(r"(?:^|/)\.github/(?:workflows|actions)/", re.I)

FETCH = r"\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b"

# (kind, level, only in files matching or None, line pattern, message)
LINES = [
    ("auto-run", "LOOK", r"(?:^|/)package\.json$", r'"(?:pre|post)?install"\s*:|"prepare"\s*:',
     "a script that runs on install"),
    ("ci", "BLOCKER", WORKFLOW.pattern, r"\bpull_request_target\b",
     "pull_request_target gives secrets to code from outside; confirm it never runs that code"),
    ("ci", "LOOK", WORKFLOW.pattern, r"\buses:\s*['\"]?(?!\./|docker://)[^@\s'\"]{1,200}@(?![0-9a-f]{40}\b)",
     "an action that is not pinned to a commit"),
    ("ci", "LOOK", WORKFLOW.pattern, r"\bpermissions:\s*write-all\b|\b(?:contents|id-token|packages|actions):\s*write\b",
     "a write permission in CI"),
    ("dependencies", "LOOK", r"(?:^|/)(?:package(?:-lock)?\.json|yarn\.lock|requirements[^/]*\.txt|pyproject\.toml)$",
     r"\bgit\+(?:https?|ssh)://|\bhttp://|\"resolved\"\s*:\s*\"(?!https://registry\.(?:npmjs\.org|yarnpkg\.com)/)|--(?:extra-)?index-url",
     "a package that does not come from the usual registry"),
    ("remote-code", "BLOCKER", None,
     # download | [tee file |] [sudo -E -u root] [/usr/bin/env] [/bin/]bash
     r"(?i:" + FETCH + r"[^\n|]{0,300}\|\s{0,9}(?:tee\b[^\n|]{0,200}\|\s{0,9})?"
     r"(?:sudo\s{1,9}(?:-\S{1,20}\s{1,9}(?:[\w-]{1,30}\s{1,9})??){0,4})?(?:(?:/usr/bin/)?env\s{1,9})?(?:/[\w./-]{0,40}/)?"
     # A shell runs what it reads. The others do so only without a program of their own (-c, -m, -pe, a file).
     r"(?:(?:(?:ba|z|da|k|fi|pw)?sh|powershell|iex|Invoke-Expression)\b"
     r"|(?:python[\d.]{0,5}|node|deno|perl|ruby|php)\b"
     r"(?!\s{1,9}(?:-\w{1,9}\s{1,9}){0,3}(?:-\w{0,9}[cmenpr]\b|--(?:eval|print)\b|[\w./~$\"']))))"
     # bash <(download), bash -c "$(download)", eval "$(download)", iex(download)
     r"|(?i:(?:\b(?:(?:ba|z|da|k)?sh|source|eval|python[\d.]{0,5}|iex|Invoke-Expression)|(?:^|\s)\.)\s{0,9}(?:-\w{1,9}\s{1,9})?"
     r"(?:<\s{0,9})?[\"']?(?:<\(|\$?\(|`)\s{0,9}" + FETCH + ")",
     "downloads and runs code in one step"),
    ("obfuscated", "BLOCKER", None,
     r"\b(?:eval|exec|Function)\s*\(\s*(?:atob|unescape|Buffer\.from|base64\.|__import__|codecs\.|bytes\.fromhex|zlib\.|marshal\.|String\.fromCharCode)",
     "decodes and runs hidden code"),
    ("obfuscated", "LOOK", None, r"(?:\\x[0-9a-fA-F]{2}){40}|(?:\\u[0-9a-fA-F]{4}){40}", "a long escaped string"),
    ("tests-off", "LOOK", TEST_FILE.pattern,
     r"\b(?:it|test|describe)\.(?:skip|only)\s*\(|\bx(?:it|describe)\s*\(|@(?:unittest|pytest\.mark)\.(?:skip|xfail)|\bt\.Skip\(|@Disabled\b|@Ignore\b",
     "a test that is skipped, or that silences the others"),
]
LINES = [(kind, level, re.compile(where, re.I) if where else None, re.compile(pattern), message)
         for kind, level, where, pattern, message in LINES]


class CannotCollect(Exception):
    """The change could not be read, so nothing may be concluded about it."""


def git(*args, ok=(0,)):
    run = subprocess.run(["git", "-c", "core.quotePath=true", *args], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE)
    if run.returncode not in ok:
        raise CannotCollect(f"git {args[0]} failed: {run.stderr.decode('utf-8', 'replace').strip()}")
    return run.stdout.decode("utf-8", "replace")


def commit(ref):
    if ref.startswith("-"):
        raise CannotCollect(f"not a branch or commit: {ref}")
    try:
        return git("rev-parse", "--verify", "--quiet", ref + "^{commit}").strip()
    except CannotCollect:
        raise CannotCollect(f"no such branch or commit here: {ref}") from None


def default_branch():
    for ref in ("origin/HEAD", "origin/main", "origin/master", "main", "master"):
        try:
            commit(ref)
            return ref
        except CannotCollect:
            continue
    raise CannotCollect("no default branch found; pass --base <branch>")


def merge_base(base, head):
    try:
        return git("merge-base", base, head).strip()
    except CannotCollect:
        raise CannotCollect("the two sides share no history here; in a shallow clone run "
                            "git fetch --unshallow first") from None


def collect(args):
    """(scope, base commit, head label, diff text)"""
    if args.pr is not None:
        git("fetch", "--quiet", "--no-tags", "origin", f"refs/pull/{args.pr}/head")
        head = commit("FETCH_HEAD")
        base = merge_base(commit(args.base or default_branch()), head)
        return f"PR {args.pr}", base, head, git(*DIFF, base, head, "--")
    if args.range:
        left, dots, right = args.range.partition("..")
        if not (left and dots and right.lstrip(".")):
            raise CannotCollect("--range needs <base>..<head>")
        head = commit(right.lstrip("."))
        base = merge_base(commit(left), head)
        return args.range, base, head, git(*DIFF, base, head, "--")
    os.chdir(git("rev-parse", "--show-toplevel").strip())
    head = commit("HEAD")
    base = merge_base(commit(args.base or default_branch()), head)
    text = git(*DIFF, base, "--")
    untracked = [p for p in git("ls-files", "--others", "--exclude-standard", "-z").split("\0") if p]
    if len(untracked) > MAX_UNTRACKED:
        raise CannotCollect(f"{len(untracked)} untracked files; ignore or commit them first")
    if any(re.search(r"[\x00-\x1f\x7f]", path) for path in untracked):
        raise CannotCollect("an untracked file has control characters in its name; rename it first")
    nested = [path for path in untracked if path.endswith("/")]
    if nested:
        raise CannotCollect(f"{nested[0]} is another git repository inside this one; ignore it first")
    for path in untracked:   # exit code 1 only means "the files differ"
        if SECRET_FILE.search(path):   # report it, but do not copy the user's own secrets anywhere
            text += f"diff --git a/{path} b/{path}\nnew file mode 100644\n"
            continue
        text += git(*DIFF, "--no-index", "--", "/dev/null", path, ok=(0, 1))
    return "this branch and its uncommitted changes", base, head + " + working tree", text


def clean(path):
    """A path git may have quoted, without its a/ or b/ prefix."""
    path = path.rstrip("\t\r")
    if path.startswith('"') and path.endswith('"'):
        path = path[1:-1]
    return path[2:] if path[:2] in ("a/", "b/") else path


def header_path(line):
    """The path in a `diff --git a/X b/X` line. Both halves are the same path, so the middle
    splits them even when the path itself contains " b/"."""
    rest = line[len("diff --git "):].rstrip("\r")
    return clean(rest[len(rest) // 2 + 1:])


def windows(line):
    """The whole line, in pieces of bounded size."""
    return [line[start:start + WINDOW] for start in range(0, max(len(line) - OVERLAP, 1), WINDOW - OVERLAP)]


def parse(text):
    """[{path, new, deleted, binary, symlink, added: [(line number, text)], removed: count}].
    Hunk sizes decide what is content, so an added line that looks like a header stays content."""
    files, current, old, new, number = [], None, 0, 0, 0
    for line in text.split("\n"):
        if old > 0 or new > 0:
            if line.startswith("+"):
                current["added"].append((number, line[1:].rstrip("\r")))
                number, new = number + 1, new - 1
            elif line.startswith("-"):
                current["removed"] += 1
                old -= 1
            elif not line.startswith("\\"):
                number, old, new = number + 1, old - 1, new - 1
            continue
        if line.startswith("diff --git "):
            current = {"path": header_path(line), "new": False, "deleted": False,
                       "binary": False, "symlink": False, "added": [], "removed": 0}
            files.append(current)
        elif current is None:
            continue
        elif line.startswith("@@ "):
            hunk = re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            if not hunk:
                raise CannotCollect("a hunk header in the diff could not be read")
            old, number, new = int(hunk.group(1) or 1), int(hunk.group(2)), int(hunk.group(3) or 1)
        elif line.startswith("+++ ") and line[4:].rstrip() != "/dev/null":
            current["path"] = clean(line[4:])
        elif line.startswith("new file mode"):
            current["new"], current["symlink"] = True, line.rstrip().endswith("120000")
        elif line.startswith("deleted file mode"):
            current["deleted"] = True
        elif line.startswith(("Binary files ", "GIT binary patch")):
            current["binary"] = True
    if old > 0 or new > 0:
        raise CannotCollect("the diff ends in the middle of a file")
    return files


def scan(files):
    """[(level, kind, where, message)]. Never holds a matched value, which could be a secret."""
    found = []
    for item in files:
        path = item["path"]

        def report(level, kind, message, line=None, path=path):
            found.append((level, kind, f"{path}:{line}" if line else path, message))

        if item["deleted"]:
            if TEST_FILE.search(path):
                report("LOOK", "tests-off", "a test file is deleted")
            continue
        if SECRET_FILE.search(path):
            report("BLOCKER", "secret", "a file that usually holds secrets")
        for kind, pattern, message in FILES:
            if pattern.search(path):
                report("LOOK", kind, message)
        if item["binary"]:
            report("LOOK", "binary", "binary content that this review cannot read")
        if item["symlink"]:
            report("LOOK", "symlink", "a new symbolic link; check where it points")
        for number, full in item["added"]:
            pieces = windows(full)
            if BIDI.search(full) or TAGS.search(FLAGS.sub("", full)) or SELECTORS.search(full):
                report("BLOCKER", "hidden-text", "invisible characters that change or hide what the line says", number)
            elif ZERO_WIDTH.search(full[1:]):
                report("LOOK", "hidden-text", "invisible characters", number)
            if any(SECRETS.search(piece) for piece in pieces):
                report("BLOCKER", "secret", "looks like a real credential (value not shown)", number)
            if len(full) > 1000 and not GENERATED.search(path) and not LOCK_FILE.search(path):
                report("LOOK", "obfuscated", f"a line of {len(full)} characters", number)
            for kind, level, where, pattern, message in LINES:
                if (where is None or where.search(path)) and any(pattern.search(piece) for piece in pieces):
                    # Prose does not run: an install line in a README deserves a look, not a stop.
                    report("LOOK" if PROSE.search(path) else level, kind, message, number)
    return sorted(found, key=lambda f: f[0] != "BLOCKER")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    what = parser.add_mutually_exclusive_group()
    what.add_argument("--pr", type=int, help="GitHub pull request number")
    what.add_argument("--range", help="<base>..<head>")
    parser.add_argument("--base", help="branch to compare with (default: the default branch)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        scope, base, head, text = collect(args)
        files = parse(text)
        if not files:
            raise CannotCollect("there is no change to check")
        found = scan(files)
    except (CannotCollect, OSError) as error:
        print(f"CANNOT CHECK: {error}", file=sys.stderr)
        return 2
    diff = os.path.join(tempfile.mkdtemp(prefix="ranger-check-"), "review.diff")
    with open(diff, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    print(f"Scope: {scope}\nBase: {base}\nHead: {head}\nDiff: {diff}")
    print(f"Size: {len(files)} files, +{sum(len(f['added']) for f in files)} "
          f"-{sum(f['removed'] for f in files)}")
    print(f"Scan: {len(found) or 'no'} findings")
    for level, kind, where, message in found[:MAX_SHOWN]:
        print(f"  {level:<7} {kind:<12} {where}  {message}")
    if len(found) > MAX_SHOWN:
        print(f"  ... and {len(found) - MAX_SHOWN} more; read the diff")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
