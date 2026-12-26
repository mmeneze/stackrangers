#!/usr/bin/env python3
"""
validate_specs.py — checks the structure of specs and of the behavior map (stdlib-only).

It checks STRUCTURE and the spec <-> map links, not whether the map tells the truth about the
code: that is the job of the reviewers and of the tests behind each acceptance criterion.

Reads, under --root (default "."):
  specs/*.md, specs/done/*.md     specs (INDEX.md and README.md are skipped)
  specs/INDEX.md                  the spec index table
  docs/behavior/*.md              the behavior map, one file per capability

Only files named <id>-<repo>-<description>[-phaseN].md are validated. Older names
(YYYY-MM-DD-*.md, PRD-*.md, .txt, ...) count as legacy and are ignored.

Usage:
  validate_specs.py [--root DIR] [--spec FILE] [--repo SLUG] [--changed BASE] [--hook]

  --spec FILE  validate one spec (and the map files it points to); used by readiness.
  --repo SLUG  the repository whose map lives under --root. Default: the `repo` of the map
               files, or else the most common `repo` among the specs.
  --changed BASE  also check that the change since that commit, with uncommitted and new files,
               left its record: code changed means a spec changed, with its Decisions.
  --hook       Stop-hook mode: ALWAYS exits 0, prints only errors (at most 10) as a JSON
               systemMessage, prints nothing when everything is valid, and fails open on any
               internal error.

Exit codes (without --hook): 1 if there is any ERROR, 0 otherwise.

Rules:
  S1  ERROR  frontmatter missing, or without id, repo, theme (or tema), title, status, created,
             spec_version
  S2  ERROR  frontmatter id/repo differ from the file name
  S3  ERROR  status not draft/approved/done; done outside specs/done/; a file in specs/done/
             without status: done
  S4  ERROR  the same id used by more than one spec
  S5  ERROR  acceptance criterion without "— check: <command>"
  S6  ERROR  (v3) no "## Behavior change" section and no "no_behavior_change: true"; the flag
             is on but the section has items; or the section has no items and no flag
  S7  ERROR  (v3) a Behavior change item outside the template format
  S8  ERROR/WARN (v3, capability of this repo) map file missing, a B-n in Changed missing from
             the map, a B-n in Removed still in the map, an Added B-n missing, B-new left in a
             finished spec, or the spec id missing from the map's `specs:`. ERROR for a done
             spec, WARN for draft/approved (not consolidated yet).
  S9  WARN   capability of another repository: NOT VERIFIED from here
  S10 WARN   (v3) acceptance criterion without "When" and "then"
  S11 WARN   no specs/INDEX.md row for the id, or a row whose status differs
  M1  ERROR  map file without capability/repo/updated/specs, or capability != file name
  M2  ERROR  the same B-n twice in a map file; WARN a behavior without MUST/MUST NOT/MAY
  C1  ERROR  (--changed) code changed and no spec did
  C2  ERROR  (--changed) a v3 spec of this change has an empty or missing "## Decisions"
  C3  ERROR  (--changed) the base commit cannot be read
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

SPEC_NAME = re.compile(r"^(\d{3})-([a-z0-9]+)-[a-z0-9-]+\.md$")
REQUIRED_SPEC_KEYS = ("id", "repo", "theme", "title", "status", "created", "spec_version")
REQUIRED_MAP_KEYS = ("capability", "repo", "updated", "specs")
STATUSES = ("draft", "approved", "done")
AC_LINE = re.compile(r"^\s*-\s+\[[ xX]\]\s+AC-(\d+)\s*:(.*)$")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
CHECK = re.compile(r"(?:—|–|--?)\s*check:\s*\S")
SUBSECTIONS = {"added": "Added", "changed": "Changed", "removed": "Removed"}
ITEM = re.compile(
    r"^-\s+(?:(?P<repo>[a-z0-9][a-z0-9-]*):)?(?P<cap>[a-z0-9][a-z0-9-]*)\s+"
    r"(?P<ref>B-\d+|B-new)\s*:\s*(?P<text>\S.*)$"
)
BEHAVIOR_HEAD = re.compile(r"^###\s+(B-\d+)\s*:")
MAX_HOOK_LINES = 10
CODE = re.compile(r"\.(?:py|jsx?|mjs|cjs|tsx?|vue|svelte|java|kt|scala|groovy|cs|vb|go|rs|php|rb|c|cc|cpp|h|hpp|swift|dart|"
                  r"ex|exs|clj|lua|pl|pm|sql|sh|ps1|cbl|cob|cpy|pas|bas|cls|frm|jsp|aspx?|cshtml|erb|html|css|scss)$", re.I)
TEST = re.compile(r"(?:^|/)(?:tests?|__tests__|e2e|specs?)/|(?:^|/)test_[^/]*$|[._-](?:test|spec)\.\w+$|_test\.\w+$", re.I)


class Report:
    def __init__(self):
        self.lines = []  # (level, path, line, code, message)

    def add(self, level, path, line, code, message):
        self.lines.append((level, path, line, code, message))

    def errors(self):
        return [entry for entry in self.lines if entry[0] == "ERROR"]

    @staticmethod
    def format(entry):
        level, path, line, code, message = entry
        where = f"{path}:{line}" if line else path
        return f"{level:<5} {where} — {code} — {message}"


# ---------------------------------------------------------------- parsing helpers

def read_text(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def strip_fences(lines):
    """Blank out fenced code blocks so examples in them are not validated (keeps line numbers)."""
    out, fence = [], ""
    for line in lines:
        marker = re.match(r"^`{3,}", line.lstrip())
        if fence:
            if marker and len(marker.group()) >= len(fence) and not line.strip().strip("`"):
                fence = ""
            out.append("")
        elif marker:
            fence = marker.group()
            out.append("")
        else:
            out.append(line)
    return out


def parse_value(raw):
    value = raw.strip()
    if value.startswith("[") and value.endswith("]"):
        items = [item.strip().strip("'\"") for item in value[1:-1].split(",")]
        return [item for item in items if item]
    return value.strip("'\"")


def parse_frontmatter(lines):
    """Minimal YAML subset: `key: value  # comment` and `key: [a, b]`. Returns (dict, end_line)."""
    if not lines or lines[0].strip() != "---":
        return None, 0
    data = {}
    for index in range(1, len(lines)):
        line = lines[index]
        if line.strip() == "---":
            return data, index + 1
        if not line.strip() or line.lstrip().startswith("#") or line[:1] in (" ", "\t"):
            continue
        key, sep, rest = line.partition(":")
        if not sep:
            continue
        rest = re.sub(r"\s+#.*$", "", rest)
        data[key.strip()] = parse_value(rest)
    return None, 0


def as_list(value):
    if isinstance(value, list):
        return value
    if value in (None, ""):
        return []
    return [value]


def is_true(value):
    return isinstance(value, str) and value.lower() in ("true", "yes", "1")


def section(lines, title):
    """Return (start_line_number, [(line_number, text), ...]) of a `## title` section, or None."""
    wanted = title.lower()
    for index, line in enumerate(lines):
        if line.startswith("## ") and line[3:].strip().lower() == wanted:
            body = []
            for offset in range(index + 1, len(lines)):
                if lines[offset].startswith("## "):
                    break
                body.append((offset + 1, lines[offset]))
            return index + 1, body
    return None


# ---------------------------------------------------------------- the map

class MapFile:
    def __init__(self, path, rel):
        self.path, self.rel = path, rel
        self.capability = os.path.splitext(os.path.basename(path))[0]
        self.meta, self.behaviors, self.duplicates, self.weak = {}, {}, [], []
        self.ok = False

    def load(self, report):
        lines = strip_fences(read_text(self.path).splitlines())
        meta, start = parse_frontmatter(lines)
        if meta is None:
            report.add("ERROR", self.rel, 1, "M1", "no frontmatter — copy behavior-template.md")
            return self
        self.meta = meta
        missing = [key for key in REQUIRED_MAP_KEYS if key not in meta]
        if missing:
            report.add("ERROR", self.rel, 1, "M1", f"frontmatter without {', '.join(missing)}")
        elif meta["capability"] != self.capability:
            report.add("ERROR", self.rel, 1, "M1",
                       f"capability '{meta['capability']}' differs from the file name '{self.capability}'")
        current = None
        for number in range(start, len(lines)):
            line = lines[number]
            head = BEHAVIOR_HEAD.match(line)
            if head:
                ref = head.group(1)
                if ref in self.behaviors:
                    report.add("ERROR", self.rel, number + 1, "M2",
                               f"{ref} appears twice — a B-n is never reused; give the new one the next number")
                current = ref
                self.behaviors.setdefault(ref, [number + 1, ""])
                continue
            if line.startswith("#"):
                current = None
                continue
            if current:
                self.behaviors[current][1] += " " + line
        for ref, (number, text) in self.behaviors.items():
            if not re.search(r"\b(MUST|MAY)\b", text):
                report.add("WARN", self.rel, number, "M2",
                           f"{ref} has no MUST / MUST NOT / MAY — state the behavior as a rule")
        self.ok = True
        return self

    def specs(self):
        return [str(item) for item in as_list(self.meta.get("specs"))]


# ---------------------------------------------------------------- specs

class Spec:
    def __init__(self, path, rel, in_done):
        self.path, self.rel, self.in_done = path, rel, in_done
        match = SPEC_NAME.match(os.path.basename(path))
        self.file_id, self.file_repo = match.group(1), match.group(2)
        self.meta, self.lines, self.version = {}, [], None

    def load(self, report):
        self.lines = strip_fences(read_text(self.path).splitlines())
        meta, _ = parse_frontmatter(self.lines)
        if meta is None:
            report.add("ERROR", self.rel, 1, "S1", "no frontmatter — start from spec-template.md")
            return False
        if "theme" not in meta and "tema" in meta:
            meta["theme"] = meta["tema"]
        self.meta = meta
        missing = [key for key in REQUIRED_SPEC_KEYS if key not in meta]
        if missing:
            report.add("ERROR", self.rel, 1, "S1", f"frontmatter without {', '.join(missing)}")
        try:
            self.version = int(str(meta.get("spec_version", "")).strip())
        except ValueError:
            if "spec_version" in meta:
                report.add("ERROR", self.rel, 1, "S1", "spec_version is not a number")
        return True

    @property
    def status(self):
        return str(self.meta.get("status", ""))

    @property
    def id(self):
        return str(self.meta.get("id", self.file_id))

    @property
    def repo(self):
        return str(self.meta.get("repo", self.file_repo))


def check_identity(spec, report):
    meta_id, meta_repo = str(spec.meta.get("id", "")), str(spec.meta.get("repo", ""))
    if meta_id and meta_id != spec.file_id:
        report.add("ERROR", spec.rel, 1, "S2", f"id '{meta_id}' differs from the file name ({spec.file_id})")
    if meta_repo and meta_repo != spec.file_repo:
        report.add("ERROR", spec.rel, 1, "S2", f"repo '{meta_repo}' differs from the file name ({spec.file_repo})")
    status = spec.status
    if "status" in spec.meta and status not in STATUSES:
        report.add("ERROR", spec.rel, 1, "S3", f"status '{status}' is not draft | approved | done")
    elif status == "done" and not spec.in_done:
        report.add("ERROR", spec.rel, 1, "S3", "status: done outside specs/done/ — move the file to specs/done/")
    elif spec.in_done and status and status != "done":
        report.add("ERROR", spec.rel, 1, "S3", "file in specs/done/ without status: done")


def criterion_text(lines, index, first):
    """Text of a criterion plus its wrapped lines and nested items, joined with spaces.

    It ends at a blank line, a heading, or a list item that is not nested under it.
    """
    indent = len(lines[index]) - len(lines[index].lstrip())
    parts = [first.strip()]
    for line in lines[index + 1:]:
        if not line.strip() or line.startswith("#"):
            break
        if LIST_ITEM.match(line) and len(line) - len(line.lstrip()) <= indent:
            break
        parts.append(line.strip())
    return " ".join(parts)


def check_criteria(spec, report):
    for number, line in enumerate(spec.lines, start=1):
        match = AC_LINE.match(line)
        if not match:
            continue
        ac, rest = match.group(1), criterion_text(spec.lines, number - 1, match.group(2))
        if not CHECK.search(rest):
            report.add("ERROR", spec.rel, number, "S5",
                       f"AC-{ac} has no check — declare the command that proves the criterion")
        if spec.version and spec.version >= 3:
            if not (re.search(r"\bwhen\b", rest, re.I) and re.search(r"\bthen\b", rest, re.I)):
                report.add("WARN", spec.rel, number, "S10",
                           f"AC-{ac} is not written as \"When <action>, then <result>\"")


def behavior_items(spec, report):
    """S6/S7. Returns [(line, kind, repo, capability, ref, text)] or [] when not applicable."""
    flag = is_true(spec.meta.get("no_behavior_change", ""))
    found = section(spec.lines, "Behavior change")
    if found is None:
        if not flag:
            report.add("ERROR", spec.rel, 1, "S6",
                       "no \"## Behavior change\" section — add it, or set no_behavior_change: true")
        return []
    start, body = found
    items, kind = [], None
    for number, line in body:
        if line.startswith("### "):
            kind = SUBSECTIONS.get(line[4:].strip().lower())
            if kind is None:
                report.add("ERROR", spec.rel, number, "S7",
                           f"unknown subsection '{line[4:].strip()}' — use Added, Changed or Removed")
            continue
        if not line.startswith("- "):
            continue
        match = ITEM.match(line.strip())
        if kind is None:
            report.add("ERROR", spec.rel, number, "S7", "item outside Added / Changed / Removed")
            continue
        if not match:
            report.add("ERROR", spec.rel, number, "S7",
                       "item format is `- [<repo>:]<capability> <B-n | B-new>: <sentence>`")
            continue
        ref, text = match.group("ref"), match.group("text")
        if kind != "Added" and ref == "B-new":
            report.add("ERROR", spec.rel, number, "S7", f"B-new only goes under Added; {kind} needs the B-n it touches")
            continue
        if kind == "Changed" and not re.search(r"→|->", text):
            report.add("ERROR", spec.rel, number, "S7", "a Changed item reads `before → after`")
            continue
        items.append((number, kind, match.group("repo"), match.group("cap"), ref, text))
    if flag and items:
        report.add("ERROR", spec.rel, start, "S6",
                   "no_behavior_change: true but the Behavior change section has items — drop one of them")
    if not flag and not items and not any(e[3] in ("S7",) and e[1] == spec.rel for e in report.lines):
        report.add("ERROR", spec.rel, start, "S6",
                   "Behavior change has no items — list them, or set no_behavior_change: true")
    return items


def check_links(spec, items, maps, root_repo, report):
    """S8/S9: the spec's items against the map files."""
    level = "ERROR" if spec.status == "done" else "WARN"
    hint = "" if level == "ERROR" else " (not consolidated yet)"
    unlisted = set()

    def not_there(ref, cap):
        return (f"{ref} is not in docs/behavior/{cap}.md{hint}. A behavior is a level-3 heading with a colon, "
                f"`### {ref}: <short name>`, and its rule (MUST / MUST NOT / MAY) goes below it")

    for number, kind, repo, cap, ref, _ in items:
        owner = repo or spec.repo
        if root_repo and owner != root_repo:
            report.add("WARN", spec.rel, number, "S9",
                       f"{owner}:{cap} lives in another repository — NOT VERIFIED from here")
            continue
        mapped = maps.get(cap)
        if mapped is None:
            report.add(level, spec.rel, number, "S8",
                       f"docs/behavior/{cap}.md does not exist — consolidate the change into the map{hint}")
            continue
        if not mapped.ok:
            continue
        if kind == "Changed" and ref not in mapped.behaviors:
            report.add(level, spec.rel, number, "S8", not_there(ref, cap))
        elif kind == "Removed" and ref in mapped.behaviors:
            report.add(level, spec.rel, number, "S8", f"{ref} is still in docs/behavior/{cap}.md{hint}")
        elif kind == "Added" and ref == "B-new" and spec.status == "done":
            report.add("ERROR", spec.rel, number, "S8",
                       f"B-new left in a finished spec — write the number it got in docs/behavior/{cap}.md")
        elif kind == "Added" and ref != "B-new" and ref not in mapped.behaviors:
            report.add(level, spec.rel, number, "S8", not_there(ref, cap))
        if spec.id not in mapped.specs() and cap not in unlisted:
            unlisted.add(cap)
            report.add(level, spec.rel, number, "S8",
                       f"spec {spec.id} is not in the `specs:` list of docs/behavior/{cap}.md{hint}")


def load_index(root):
    """Return {id: status} from specs/INDEX.md, or None when the file does not exist."""
    path = os.path.join(root, "specs", "INDEX.md")
    if not os.path.isfile(path):
        return None
    rows, status_col = {}, None
    for line in read_text(path).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip().strip("`*") for cell in line.strip().strip("|").split("|")]
        lowered = [cell.lower() for cell in cells]
        if status_col is None and "status" in lowered:
            status_col = lowered.index("status")
            continue
        if cells and re.fullmatch(r"\d{3}", cells[0]):
            status = cells[status_col].lower() if status_col is not None and status_col < len(cells) else ""
            rows[cells[0]] = status
    return rows


def check_index(spec, index, report):
    if index is None:
        return
    if spec.id not in index:
        report.add("WARN", spec.rel, None, "S11", f"no row in specs/INDEX.md — add the row for {spec.id}")
    elif spec.status and index[spec.id] and spec.status not in index[spec.id]:
        report.add("WARN", spec.rel, None, "S11",
                   f"specs/INDEX.md says '{index[spec.id]}', the frontmatter says '{spec.status}'")


# ---------------------------------------------------------------- this change

def changed_files(root, base):
    """Files of this change under root, or None when git cannot tell."""
    names = set()
    for command in (["diff", "--name-only", "--relative", "--no-renames", "-z", base],
                    ["ls-files", "--others", "--exclude-standard", "-z"]):
        try:
            run = subprocess.run(["git", "-C", root] + command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError:
            return None
        if run.returncode:
            return None
        names.update(run.stdout.decode("utf-8", "replace").split("\0"))
    return names - {""}


def check_change(root, base, specs, report):
    changed = changed_files(root, base) if not base.startswith("-") else None
    if changed is None:
        report.add("ERROR", base, None, "C3", "git cannot compare with this commit")
        return
    code = sorted(name for name in changed if CODE.search(name) and not TEST.search(name))
    mine = [spec for spec in specs if spec.rel in changed]
    if code and not mine:
        report.add("ERROR", code[0], None, "C1",
                   f"{len(code)} code file(s) changed and no spec did: record the request, the decisions and the "
                   "behavior change in specs/ (or in the hub repository, if this project keeps its specs there)")
    for spec in mine:
        found = section(spec.lines, "Decisions")
        text = [line for _, line in found[1] if line.strip() and not line.startswith(">")] if found else []
        if spec.version and spec.version >= 3 and not any(re.match(r"\s*(?:-\s+)?(?:D-\d+\s*:|none\b)", line, re.I) for line in text):
            report.add("ERROR", spec.rel, found[0] if found else 1, "C2",
                       "no decision recorded: write `- D-1: <what>, because <why>; rejected: <other>`, or "
                       "`none: the request settled everything`")


# ---------------------------------------------------------------- discovery

def discover(root):
    specs, legacy = [], 0
    for folder, in_done in (("specs", False), (os.path.join("specs", "done"), True)):
        directory = os.path.join(root, folder)
        if not os.path.isdir(directory):
            continue
        for name in sorted(os.listdir(directory)):
            path = os.path.join(directory, name)
            if not os.path.isfile(path) or name in ("INDEX.md", "README.md") or name.startswith("_"):
                continue
            if SPEC_NAME.match(name):
                specs.append(Spec(path, os.path.join(folder, name).replace(os.sep, "/"), in_done))
            else:
                legacy += 1
    maps = {}
    directory = os.path.join(root, "docs", "behavior")
    if os.path.isdir(directory):
        for name in sorted(os.listdir(directory)):
            if name.endswith(".md") and name.lower() != "readme.md":
                path = os.path.join(directory, name)
                mapped = MapFile(path, f"docs/behavior/{name}")
                maps[mapped.capability] = mapped
    return specs, maps, legacy


def guess_root_repo(specs, maps):
    repos = {str(m.meta.get("repo")) for m in maps.values() if m.meta.get("repo")}
    if len(repos) == 1:
        return repos.pop()
    counts = Counter(spec.repo for spec in specs if spec.repo)
    return counts.most_common(1)[0][0] if counts else None


def validate(root, only_spec=None, repo=None, base=None):
    report = Report()
    specs, maps, legacy = discover(root)
    for mapped in maps.values():
        mapped.load(report)
    loaded = [spec for spec in specs if spec.load(report)]
    root_repo = repo or guess_root_repo(loaded, maps)

    targets = loaded
    if only_spec:
        wanted = os.path.realpath(only_spec)
        targets = [spec for spec in loaded if os.path.realpath(spec.path) == wanted]
        if not targets:
            name = os.path.basename(only_spec)
            reason = ("is not named <id>-<repo>-<description>[-phaseN].md" if not SPEC_NAME.match(name)
                      else "is not in specs/ or specs/done/ under --root")
            report.add("ERROR", only_spec, None, "S1", f"{reason}")

    ids = Counter(spec.id for spec in loaded)
    index = load_index(root)
    counts = Counter()
    touched = set()
    for spec in targets:
        check_identity(spec, report)
        if ids[spec.id] > 1:
            report.add("ERROR", spec.rel, 1, "S4", f"id {spec.id} is used by {ids[spec.id]} specs")
        check_criteria(spec, report)
        if spec.version and spec.version >= 3:
            counts["v3"] += 1
            items = behavior_items(spec, report)
            check_links(spec, items, maps, root_repo, report)
            touched.update(item[3] for item in items)
        else:
            counts["v2"] += 1
        check_index(spec, index, report)

    if base:
        check_change(root, base, loaded, report)
    if only_spec:
        # map findings only for the capabilities this spec touches
        keep = {f"docs/behavior/{cap}.md" for cap in touched}
        report.lines = [e for e in report.lines if not e[3].startswith("M") or e[1] in keep]
    capabilities = len(touched) if only_spec else len(maps)
    return report, counts, legacy, capabilities


def summary(report, counts, legacy, capabilities):
    errors = len(report.errors())
    warnings = len(report.lines) - errors
    total = counts["v3"] + counts["v2"]
    if not report.lines:
        return f"OK — {total} specs and {capabilities} capabilities valid ({legacy} legacy files ignored)"
    return (f"SUMMARY: {errors} error{'s' if errors != 1 else ''}, "
            f"{warnings} warning{'s' if warnings != 1 else ''} | {counts['v3']} v3 specs, "
            f"{counts['v2']} v2, {legacy} legacy ignored | {capabilities} capabilities")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate specs and the behavior map.")
    parser.add_argument("--root")
    parser.add_argument("--spec")
    parser.add_argument("--repo")
    parser.add_argument("--changed", metavar="BASE")
    parser.add_argument("--hook", action="store_true")
    args = parser.parse_args(argv)
    if args.root is None:
        # The plugin's Stop hook passes no --root: it uses the project dir Claude Code exports.
        args.root = (os.environ.get("CLAUDE_PROJECT_DIR") if args.hook else None) or "."
    # Windows consoles and pipes often use a legacy code page (cp1252) that has no arrow or
    # other symbols the messages use: replace what cannot be shown instead of crashing.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    if args.hook:
        try:
            report, *_ = validate(args.root, args.spec, args.repo)
            errors = report.errors()
            if errors:
                lines = [Report.format(e) for e in errors[:MAX_HOOK_LINES]]
                if len(errors) > MAX_HOOK_LINES:
                    lines.append(f"... and {len(errors) - MAX_HOOK_LINES} more (run validate_specs.py)")
                message = "Spec validator found errors:\n" + "\n".join(lines)
                print(json.dumps({"systemMessage": message}))
        except Exception:  # fail open: a validator bug must never block a session
            pass
        return 0

    report, counts, legacy, capabilities = validate(args.root, args.spec, args.repo, args.changed)
    order = {"ERROR": 0, "WARN": 1}
    for entry in sorted(report.lines, key=lambda e: (order[e[0]], e[1], e[2] or 0)):
        print(Report.format(entry))
    print(summary(report, counts, legacy, capabilities))
    return 1 if report.errors() else 0


if __name__ == "__main__":
    sys.exit(main())
