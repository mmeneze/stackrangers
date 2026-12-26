#!/usr/bin/env python3
"""StackRangers installer for coding agents other than Claude Code (stdlib, Python 3.8+).

Installs the skills, the reviewers and the gate hook into a project, in the layout each agent
reads. Claude Code uses the plugin instead (`/plugin install ranger --marketplace
mmeneze/stackrangers`).

  python install.py --target copilot [--dest <project>] [--source <payload>] [--ref <tag>] [--dry-run]
  python install.py --target kiro    [--dest <project>] [--source <payload>] [--ref <tag>] [--dry-run]
  python install.py --target codex   [...]
  python install.py --target cursor  [...]
  python install.py --uninstall --target copilot [--dest <project>]

With --dry-run, prints every file that would be created, replaced or merged (and the merged
hook config) and writes nothing.

copilot (GitHub Copilot in VS Code and the Copilot CLI):
  .github/skills/<skill>/            skills (the ranger-* ones are /ranger-* commands)
  .github/agents/<reviewer>.agent.md reviewers as custom agents
  .github/hooks/stackrangers/        gate hook and policy
  .github/hooks/stackrangers.json    PreToolUse hook (bash on macOS/Linux, PowerShell on Windows)
kiro:
  .kiro/skills/<skill>/              skills; reviewers in .kiro/skills/ranger-build/reviewers/
  .kiro/hooks/stackrangers/          gate hook and policy
  .kiro/hooks/stackrangers-gate.json PreToolUse hook
codex (OpenAI Codex CLI and IDE extension):
  .agents/skills/<skill>/            skills (call them as $ranger-build)
  .codex/hooks/stackrangers/         gate hook and policy
  .codex/hooks.json                  PreToolUse hook, merged into an existing file
cursor:
  .agents/skills/<skill>/            skills (/ranger-build)
  .cursor/hooks/stackrangers/        gate hook and policy
  .cursor/hooks.json                 beforeShellExecution + beforeMCPExecution + preToolUse, merged into an existing file
All: AGENTS.md from the template when the project has none (an existing one is never changed).

The payload is the `claude/` folder of a StackRangers checkout. Without --source, the folder
next to this script is used; if there is none, the `dist` branch (or --ref) is cloned with git.
Installing again replaces only StackRangers' own files and keeps a changed gate-policy.json
(the new one is written next to it as gate-policy.json.new).
With --uninstall it removes only those files again (no payload is fetched), strips only
StackRangers' entries from a shared hook config and never removes AGENTS.md. A skill folder
is removed only when it carries the marker install() wrote into it, and the shared
.agents/skills/ folders are kept while the other of Codex/Cursor is still installed.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO_URL = "https://github.com/mmeneze/stackrangers.git"
# The pinned release. Update with scripts/pin_release.py, never by hand.
PINNED_REF = "v3.10.1"
PINNED_COMMIT = "355791bde5a1d8bea7dddc9c635d42e603823272"
TARGETS = ("copilot", "kiro", "codex", "cursor")
# Hook configs shared with other tools: StackRangers' entries are merged into them.
SHARED_CONFIGS = ("codex", "cursor")
HOOK_FILES = ("gate-guard.py", "gate-policy.json", "py.sh", "run-hook.cmd")
# The methodology skills the installer copies next to the ranger-* commands (everything in
# claude/skills/ except ranger-setup). These names are generic, so a name alone is not proof
# StackRangers wrote a folder: --uninstall only removes a candidate skill folder that carries
# SKILL_MARKER (written by install() into every skill it copies). A test keeps this list in
# sync with claude/skills/.
METHODOLOGY_SKILLS = ("architecture-design", "design-excellence", "eval-harness", "observability",
                      "release-readiness", "spec-writing")
# Methodology skills merged into a command in 3.5.0 (product-discovery -> idea, repo-standards
# -> repo-setup/resources/standard.md, retrospective -> retro). An older install left them as
# folders next to the ranger-* commands; install() and --uninstall remove them, but only when
# they carry SKILL_MARKER, so a user's own skill with one of these names survives.
RETIRED_SKILLS = ("product-discovery", "repo-standards", "retrospective")
SKILL_MARKER = ".stackrangers-installed"
# The command skills. In the Claude Code plugin they are namespaced (/ranger:build), so the
# payload keeps the short names; every other host has no namespace, so the installer writes
# them as ranger-<name> (/ranger-build, $ranger-build) to keep generic names like /build free.
COMMAND_SKILLS = ("architecture", "build", "check", "daily-check", "idea", "instrument", "repo-setup", "retro",
                  "setup")
_COMMANDS = "|".join(re.escape(name) for name in COMMAND_SKILLS)


def installed_name(skill):
    """Folder name a payload skill gets in the project: ranger-<name> for the commands.
    A payload older than 3.0.0 already has ranger-* folders and keeps them."""
    return "ranger-" + skill if skill in COMMAND_SKILLS else skill


def _skill_marker_text(skill):
    return f"StackRangers skill '{skill}' installed by install.py\n"


def _is_stackrangers_skill(path, name):
    """True only when install() provably wrote this skill folder: it is a folder carrying
    SKILL_MARKER with exactly the text install() writes for that skill name."""
    if not os.path.isdir(path) or os.path.islink(path):
        return False
    marker = os.path.join(path, SKILL_MARKER)
    if not os.path.isfile(marker) or os.path.islink(marker):
        return False
    try:
        return read(marker) == _skill_marker_text(name)
    except OSError:
        return False

# Claude tool names in agent frontmatter -> Copilot custom-agent tool aliases.
COPILOT_TOOLS = {"read": "read", "grep": "search", "glob": "search", "bash": "execute",
                 "edit": "edit", "write": "edit", "multiedit": "edit",
                 "webfetch": "web", "websearch": "web", "task": "agent"}


def layout(target):
    root = {"copilot": ".github", "kiro": ".kiro", "codex": ".codex", "cursor": ".cursor"}[target]
    return {
        "root": root,
        # Codex and Cursor both read the shared .agents/skills/ folder.
        "skills": ".agents/skills" if target in SHARED_CONFIGS else f"{root}/skills",
        "hooks": f"{root}/hooks/stackrangers",
        "hook_config": {"copilot": ".github/hooks/stackrangers.json",
                        "kiro": ".kiro/hooks/stackrangers-gate.json",
                        "codex": ".codex/hooks.json",
                        "cursor": ".cursor/hooks.json"}[target],
        "agents": ".github/agents" if target == "copilot" else None,
    }


def rewrite(text, target):
    """Points the payload's .claude/ paths at the target's folders."""
    paths = layout(target)
    text = text.replace("$CLAUDE_PROJECT_DIR/", "")
    text = text.replace(".claude/hooks/", paths["hooks"] + "/")
    text = text.replace(".claude/skills/", paths["skills"] + "/")
    agents = paths["agents"] or paths["skills"] + "/ranger-build/reviewers"
    text = text.replace(".claude/agents/", agents + "/")
    # Command skills: frontmatter name and folder paths get the ranger- prefix.
    text = re.sub(r"(?m)^name: (" + _COMMANDS + r")[ \t]*$", r"name: ranger-\1", text)
    text = re.sub(r"\bskills/(" + _COMMANDS + r")/", r"skills/ranger-\1/", text)
    return text.replace("/ranger:", "/ranger-")


def frontmatter(text):
    match = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    return (match.group(1), match.group(2)) if match else ("", text)


def copilot_agent(text):
    """Claude agent file -> Copilot .agent.md: same prompt, tools mapped, no model pin."""
    head, body = frontmatter(text)
    lines, out, skip = head.split("\n"), [], False
    for line in lines:
        if re.match(r"^(model|color):", line):
            skip = False
            continue
        if line.startswith("tools:"):
            names = [t.strip().lower() for t in line[6:].split(",") if t.strip()]
            mapped = []
            for name in names:
                alias = COPILOT_TOOLS.get(name)
                if alias and alias not in mapped:
                    mapped.append(alias)
            out.append("tools: [" + ", ".join(f"'{t}'" for t in mapped) + "]")
            continue
        out.append(line)
    return "---\n" + "\n".join(out) + "\n---\n" + body


def kiro_command(hooks, windows=None):
    """Kiro runs one command string in the system shell, so the form depends on the OS:
    `.\\x\\run-hook.cmd` works in cmd and PowerShell, `./x/run-hook.cmd` in sh, bash and zsh."""
    windows = os.name == "nt" if windows is None else windows
    if windows:
        return f".\\{hooks.replace('/', chr(92))}\\run-hook.cmd {hooks}/gate-guard.py --agent kiro"
    return f"./{hooks}/run-hook.cmd {hooks}/gate-guard.py --agent kiro"


def hook_config(target):
    paths = layout(target)
    hooks = paths["hooks"]
    if target == "copilot":
        win = hooks.replace("/", "\\")
        return {
            "version": 1,
            "hooks": {
                "PreToolUse": [{
                    "type": "command",
                    "bash": f"PY_SH_ON_MISSING=2 bash {hooks}/py.sh {hooks}/gate-guard.py --agent copilot",
                    "powershell": (f"$input | & .\\{win}\\run-hook.cmd {hooks}/gate-guard.py "
                                   f"--agent copilot; exit $LASTEXITCODE"),
                    "timeoutSec": 30,
                }]
            },
        }
    if target == "codex":
        win = hooks.replace("/", "\\")
        top = '"$(git rev-parse --show-toplevel)"'
        return {"hooks": {"PreToolUse": [{
            "matcher": "^(?:Bash|apply_patch|mcp__.*)$",
            "hooks": [{
                "type": "command",
                "command": f"PY_SH_ON_MISSING=2 bash {top}/{hooks}/py.sh {top}/{hooks}/gate-guard.py --agent codex",
                "commandWindows": f".\\{win}\\run-hook.cmd {hooks}/gate-guard.py --agent codex",
                "timeout": 30,
                "statusMessage": "StackRangers gate",
            }],
        }]}}
    if target == "cursor":
        # One string for every system: Cursor runs it with sh on macOS/Linux and with
        # PowerShell on Windows. Both accept ./path/run-hook.cmd, and "exit $LASTEXITCODE"
        # keeps the exit code in both (in sh the variable is empty, so it exits with the
        # last status). The gate always answers with JSON; exit 2 (no Python) blocks.
        # failClosed stays off: with it, Cursor also blocks on an empty answer, which is how
        # the gate lets a routine call through.
        command = f"./{hooks}/run-hook.cmd {hooks}/gate-guard.py --agent cursor; exit $LASTEXITCODE"
        entry = {"command": command, "timeout": 30}
        return {"version": 1, "hooks": {
            "beforeShellExecution": [dict(entry)],
            "beforeMCPExecution": [dict(entry)],
            "preToolUse": [dict(entry, matcher="Write|Edit|Delete|MultiEdit|StrReplace|ApplyPatch|apply_patch")],
        }}
    return {
        "version": "v1",
        "hooks": [{
            "name": "StackRangers gate",
            "description": "Blocks catastrophic commands and changes to the guardrails; "
                           "sensitive commands are handed to you.",
            "trigger": "PreToolUse",
            "matcher": "*",
            "action": {"type": "command", "command": kiro_command(hooks)},
            "timeout": 30,
            "enabled": True,
        }],
    }


def _ours(entry):
    return "stackrangers" in json.dumps(entry)


def merge_config(existing, ours):
    """Puts StackRangers' hook entries into a hook config another tool may share, replacing
    the previous StackRangers entries and keeping everything else."""
    merged = dict(existing)
    hooks = dict(merged.get("hooks") or {})
    for event, entries in ours["hooks"].items():
        kept = [e for e in hooks.get(event) or [] if not _ours(e)]
        hooks[event] = kept + entries
    merged["hooks"] = hooks
    for key, value in ours.items():
        if key != "hooks":
            merged.setdefault(key, value)
    return merged


def unmerge_config(existing):
    """Inverse of merge_config: drops StackRangers' entries from a shared hook config,
    keeping every other entry, event and top-level key. An event left with no entries is
    dropped (unless it was already empty); a group that mixes ours with another tool's
    inner hooks keeps the group without ours."""
    cleaned = dict(existing)
    hooks = {}
    for event, entries in (existing.get("hooks") or {}).items():
        if not isinstance(entries, list):
            hooks[event] = entries
            continue
        kept = []
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get("hooks"), list):
                inner = [h for h in entry["hooks"] if not _ours(h)]
                if not inner:
                    continue
                if len(inner) != len(entry["hooks"]):
                    entry = dict(entry)
                    entry["hooks"] = inner
                kept.append(entry)
            elif not _ours(entry):
                kept.append(entry)
        if kept or not entries:
            hooks[event] = kept
    cleaned["hooks"] = hooks
    return cleaned


def write(path, text, dry_run=False, report=None):
    if dry_run:
        if report is not None:
            report(path)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def copy_tree_rewritten(src, dst, target, dry_run=False, report=None):
    if dry_run:
        for folder, dirs, files in os.walk(src):
            dirs.sort()
            rel = os.path.relpath(folder, src)
            for name in sorted(files):
                if report is not None:
                    report(os.path.normpath(os.path.join(dst, rel, name)))
        return
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    for folder, _dirs, files in os.walk(src):
        rel = os.path.relpath(folder, src)
        for name in files:
            source = os.path.join(folder, name)
            dest = os.path.normpath(os.path.join(dst, rel, name))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if name.endswith(".md"):
                write(dest, rewrite(read(source), target))
            else:
                shutil.copy2(source, dest)


def install(payload, dest, target, log=print, dry_run=False):
    paths = layout(target)
    agent_files = sorted(f for f in os.listdir(os.path.join(payload, "agents")) if f.endswith(".md"))

    def report(path, verb=None):
        try:
            shown = os.path.relpath(path, dest)
        except ValueError:
            shown = path
        shown = shown.replace("\\", "/")
        if verb is None:
            verb = "replace" if os.path.exists(path) else "create"
        log(f"  {verb} {shown}")

    suffix = " would be written" if dry_run else ""

    # Skills
    for skill in sorted(os.listdir(os.path.join(payload, "skills"))):
        src = os.path.join(payload, "skills", skill)
        # setup configures the Claude Code plugin; here the installer does that job.
        if skill not in ("setup", "ranger-setup") and os.path.isfile(os.path.join(src, "SKILL.md")):
            name = installed_name(skill)
            copy_tree_rewritten(src, os.path.join(dest, paths["skills"], name), target,
                                dry_run=dry_run, report=report)
            if paths["skills"] == ".agents/skills" and \
                    "disable-model-invocation: true" in read(os.path.join(src, "SKILL.md")):
                # Codex: a /ranger-* command runs only when you call it ($ranger-build).
                write(os.path.join(dest, paths["skills"], name, "agents", "openai.yaml"),
                      "policy:\n  allow_implicit_invocation: false\n", dry_run=dry_run, report=report)
            # Proof for --uninstall that this folder is StackRangers', not the user's own
            # skill that happens to share a generic name (e.g. spec-writing).
            write(os.path.join(dest, paths["skills"], name, SKILL_MARKER),
                  _skill_marker_text(name), dry_run=dry_run, report=report)
    # Skills merged away in a later version: drop the stale copies an older install wrote.
    for name in RETIRED_SKILLS:
        folder = os.path.join(dest, paths["skills"], name)
        if _is_stackrangers_skill(folder, name):
            if dry_run:
                report(folder, "remove")
            else:
                _remove(folder)
                log(f"removed {paths['skills']}/{name}/: merged into a ranger-* command")
    reviewers = os.path.join(dest, paths["skills"], "ranger-build", "reviewers")
    for name in agent_files:
        _head, body = frontmatter(read(os.path.join(payload, "agents", name)))
        write(os.path.join(reviewers, name), rewrite(body.lstrip("\n"), target),
              dry_run=dry_run, report=report)
    log(f"skills -> {paths['skills']}/ (reviewer instructions in ranger-build/reviewers/){suffix}")

    # Reviewers as custom agents (Copilot)
    if paths["agents"]:
        for name in agent_files:
            text = rewrite(copilot_agent(read(os.path.join(payload, "agents", name))), target)
            write(os.path.join(dest, paths["agents"], name[:-3] + ".agent.md"), text,
                  dry_run=dry_run, report=report)
        log(f"reviewers -> {paths['agents']}/*.agent.md{suffix}")

    # Gate hook
    hooks_dst = os.path.join(dest, paths["hooks"])
    if not dry_run:
        os.makedirs(hooks_dst, exist_ok=True)
    for name in HOOK_FILES:
        source = os.path.join(payload, "hooks", name)
        target_file = os.path.join(hooks_dst, name)
        if name == "gate-policy.json" and os.path.exists(target_file) and read(target_file) != read(source):
            if dry_run:
                report(target_file, "keep")
                report(target_file + ".new")
            else:
                shutil.copy2(source, target_file + ".new")
            log(f"kept your changed {paths['hooks']}/gate-policy.json; the new one "
                f"{'would be' if dry_run else 'is'} gate-policy.json.new")
            continue
        if dry_run:
            report(target_file)
        else:
            shutil.copy2(source, target_file)
    policies_src = os.path.join(payload, "hooks", "policies")
    policies_dst = os.path.join(hooks_dst, "policies")
    if dry_run:
        for folder, dirs, files in os.walk(policies_src):
            dirs.sort()
            rel = os.path.relpath(folder, policies_src)
            for name in sorted(files):
                report(os.path.normpath(os.path.join(policies_dst, rel, name)))
    else:
        if os.path.isdir(policies_dst):
            shutil.rmtree(policies_dst)
        if os.path.isdir(policies_src):
            shutil.copytree(policies_src, policies_dst)
        for name in ("py.sh", "run-hook.cmd"):
            path = os.path.join(hooks_dst, name)
            os.chmod(path, os.stat(path).st_mode | 0o111)
    config_path = os.path.join(dest, paths["hook_config"])
    config = hook_config(target)
    merged = False
    if target in SHARED_CONFIGS and os.path.exists(config_path):
        try:
            existing = json.loads(read(config_path))
            if not isinstance(existing, dict) or not isinstance(existing.get("hooks", {}), dict):
                raise ValueError("unexpected shape")
        except ValueError as exc:
            log(f"ERROR: {paths['hook_config']} is not a hook config I can merge ({exc}). "
                f"Nothing was changed there: add the StackRangers entries by hand.")
            return 2
        config = merge_config(existing, config)
        merged = True
    if dry_run:
        report(config_path, "merge" if merged else None)
        log(json.dumps(config, indent=2))
    else:
        write(config_path, json.dumps(config, indent=2) + "\n")
    log(f"gate -> {paths['hook_config']} + {paths['hooks']}/{suffix}")

    # Instructions file
    agents_md = os.path.join(dest, "AGENTS.md")
    if os.path.exists(agents_md):
        if dry_run:
            report(agents_md, "keep")
        log("AGENTS.md exists: left as is (StackRangers' template: claude/skills/setup/"
            "resources/CLAUDE.template.md in the repository)")
    else:
        setup = "setup" if os.path.isdir(os.path.join(payload, "skills", "setup")) else "ranger-setup"
        template = read(os.path.join(payload, "skills", setup, "resources", "CLAUDE.template.md"))
        write(agents_md, rewrite(template, target).replace("CLAUDE.md", "AGENTS.md"),
              dry_run=dry_run, report=report)
        log(f"AGENTS.md {'would be created' if dry_run else 'created'} from the template: "
            "fill in 'What this project is'")

    # Warnings
    if target == "codex":
        log("NOTE: Codex runs project hooks only in a trusted project, and each new hook must be "
            "trusted once: open Codex in this project and run /hooks. Codex has no approval prompt "
            "from a hook, so sensitive commands are blocked and handed to you.")
    if target == "cursor":
        log("NOTE: in Cursor, sensitive commands are blocked and handed to you (Cursor's 'ask' "
            "from a hook is not reliable in every mode).")
    if target == "kiro":
        log("NOTE: the Kiro hook command is written for this operating system "
            f"({'Windows' if os.name == 'nt' else 'macOS/Linux'}). Kiro runs it in the system shell, so a "
            "team on both systems keeps .kiro/hooks/stackrangers-gate.json out of git and runs the "
            "installer on each machine.")
    claude_settings = os.path.join(dest, ".claude", "settings.json")
    if target == "copilot" and os.path.exists(claude_settings) and "gate-guard" in read(claude_settings):
        log("WARNING: .claude/settings.json has the copied StackRangers gate. Copilot also runs the "
            "hooks in that file, and its command only works in bash with Claude Code's variables: "
            "on Windows it would block every command. Use the Claude Code plugin instead of the "
            "copied team (see /ranger-setup), then remove those hooks from .claude/settings.json.")
    if dry_run:
        log("dry-run: nothing was written.")
    return 0


def _remove(path):
    """Removes a file, symlink or folder tree; returns whether anything was there."""
    if os.path.islink(path) or os.path.isfile(path):
        os.remove(path)
        return True
    if os.path.isdir(path):
        shutil.rmtree(path)
        return True
    return False


def _prune_empty(path, stop):
    """Removes path and its parents while they are empty, stopping before stop (the project
    root itself is never removed). A folder still holding other tools' files stays."""
    while path != stop and path.startswith(stop + os.sep):
        try:
            os.rmdir(path)
        except OSError:
            break
        path = os.path.dirname(path)


def _other_shared_target_installed(dest, target):
    """Codex and Cursor share .agents/skills/. Returns the other shared target when it still
    looks installed in this project -- its hook config still has StackRangers entries, its
    stackrangers hook folder is still there, or its hook config cannot be read (be
    conservative: keeping skills costs nothing, deleting the other agent's skills does) --
    else None."""
    if target not in SHARED_CONFIGS:
        return None
    for other in SHARED_CONFIGS:
        if other == target:
            continue
        other_paths = layout(other)
        config_path = os.path.join(dest, other_paths["hook_config"])
        if os.path.isfile(config_path):
            try:
                existing = json.loads(read(config_path))
            except (OSError, ValueError):
                return other
            if isinstance(existing, dict) and _ours(existing.get("hooks")):
                return other
        if os.path.isdir(os.path.join(dest, other_paths["hooks"])):
            return other
    return None


def uninstall(dest, target, log=print):
    """Removes only what install() wrote for target: the ranger-* and methodology skills
    (only folders carrying the marker install() wrote, so a user's own same-named skill
    survives), the ranger-*.agent.md reviewers, the stackrangers hook folder and
    StackRangers' hook config (only its entries when the config is shared). The shared
    .agents/skills/ folders are kept while the other of Codex/Cursor is still installed.
    AGENTS.md is never touched, and running it again (or on a project that has none of
    this) is a no-op. Returns 2, changing nothing, when a shared hook config cannot be
    read."""
    paths = layout(target)
    config_path = os.path.join(dest, paths["hook_config"])
    existing = None
    if target in SHARED_CONFIGS and os.path.exists(config_path):
        try:
            existing = json.loads(read(config_path))
            if not isinstance(existing, dict) or not isinstance(existing.get("hooks", {}), dict):
                raise ValueError("unexpected shape")
        except ValueError as exc:
            log(f"ERROR: {paths['hook_config']} is not a hook config I can read ({exc}). "
                f"Nothing was changed: fix or remove it, then run --uninstall again.")
            return 2

    removed = False

    skills_dir = os.path.join(dest, paths["skills"])
    if os.path.isdir(skills_dir):
        other = _other_shared_target_installed(dest, target)
        if other:
            log(f"skills kept in {paths['skills']}/: {other} still uses the shared skills "
                f"(its StackRangers hooks are still installed); uninstall {other} to remove them")
        else:
            candidates = [name for name in sorted(os.listdir(skills_dir))
                          if name.startswith("ranger-") or name in METHODOLOGY_SKILLS
                          or name in RETIRED_SKILLS]
            names = [name for name in candidates
                     if _is_stackrangers_skill(os.path.join(skills_dir, name), name)]
            kept = [name for name in candidates if name not in names]
            for name in names:
                _remove(os.path.join(skills_dir, name))
            if names:
                removed = True
                log(f"skills removed from {paths['skills']}/")
            if kept:
                log(f"kept skill folders not written by StackRangers in {paths['skills']}/: "
                    f"{', '.join(kept)}")

    if paths["agents"]:
        agents_dir = os.path.join(dest, paths["agents"])
        if os.path.isdir(agents_dir):
            names = [name for name in sorted(os.listdir(agents_dir))
                     if name.startswith("ranger-") and name.endswith(".agent.md")]
            for name in names:
                _remove(os.path.join(agents_dir, name))
            if names:
                removed = True
                log(f"reviewers removed from {paths['agents']}/")

    if _remove(os.path.join(dest, paths["hooks"])):
        removed = True
        log(f"gate hook removed: {paths['hooks']}/")

    if target in SHARED_CONFIGS:
        if existing is not None:
            cleaned = unmerge_config(existing)
            if cleaned != existing:
                removed = True
                if not any(cleaned["hooks"].values()) and set(cleaned) <= {"hooks", "version"}:
                    _remove(config_path)
                    log(f"gate hook removed: {paths['hook_config']} (no other hooks left in it)")
                else:
                    write(config_path, json.dumps(cleaned, indent=2) + "\n")
                    log(f"removed StackRangers entries from {paths['hook_config']}; "
                        "the other hooks stay")
    elif _remove(config_path):
        removed = True
        log(f"gate hook removed: {paths['hook_config']}")

    for folder in (paths["skills"], paths["agents"] or "", os.path.dirname(paths["hooks"]),
                   os.path.dirname(paths["hook_config"])):
        if folder:
            _prune_empty(os.path.join(dest, folder), dest)

    if os.path.exists(os.path.join(dest, "AGENTS.md")):
        log("AGENTS.md left as is")
    log(f"StackRangers uninstalled ({target})." if removed
        else f"nothing StackRangers found for {target} in this project.")
    return 0


def local_payload(script):
    """The payload next to this script, only when it runs from scripts/ of a StackRangers
    checkout. A downloaded install.py returns "" and clones the payload instead, even when a
    parent folder happens to have a claude/ folder of its own."""
    if not script or not os.path.isfile(script):
        return ""
    candidate = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(script)), "..", "claude"))
    manifest = os.path.join(candidate, ".claude-plugin", "plugin.json")
    try:
        with open(manifest, encoding="utf-8") as handle:
            if json.load(handle).get("name") != "ranger":  # noqa: SIM102
                return ""
    except (OSError, ValueError):
        return ""
    return candidate if os.path.isfile(os.path.join(candidate, "VERSION")) else ""


class CommitMismatch(Exception):
    """The ref does not point at the expected commit."""


def fetch_payload(ref, tmp, commit=None, repo=None):
    """Clone ref and return its payload folder. With commit, refuse any other commit: a tag can be
    moved, a commit cannot."""
    clone = os.path.join(tmp, "stackrangers")
    subprocess.run(["git", "-c", "advice.detachedHead=false", "clone", "--quiet", "--depth", "1",
                    "--branch", ref, "--", repo or REPO_URL, clone], check=True)
    got = subprocess.run(["git", "-C", clone, "rev-parse", "HEAD"], check=True,
                         stdout=subprocess.PIPE).stdout.decode().strip()
    if commit and got != commit:
        raise CommitMismatch(f"{ref} points at {got}, but the expected commit is {commit}")
    print(f"Source: {ref}, commit {got}{' (verified)' if commit else ''}")
    # The dist branch is the payload itself; a main checkout has it under claude/.
    return os.path.join(clone, "claude") if os.path.isdir(os.path.join(clone, "claude")) else clone


NEXT_STEPS = {
    "copilot": ("Open this folder in VS Code and start a NEW GitHub Copilot Chat session.",
                "Check: Command Palette > 'Chat: Open Customizations' > Skills lists ranger-build.",
                "Type in the chat: /ranger-build <what you want to build>"),
    "codex": ("Open Codex in this folder, trust the project and run /hooks once to trust the gate.",
              "Check: type $ranger and the ranger-* skills appear.",
              "Type in the chat: $ranger-build <what you want to build>"),
    "cursor": ("Open this folder in Cursor and start a new Agent chat.",
               "Check: type /ranger and the ranger-* skills appear.",
               "Type in the chat: /ranger-build <what you want to build>"),
    "kiro": ("Open this folder in Kiro and start a new chat.",
             "Check: type /ranger and the ranger-* skills appear.",
             "Type in the chat: /ranger-build <what you want to build>"),
}


def next_steps(target):
    """What the person does after the files are written, printed at the end of an install."""
    lines = ["", "Next steps:"]
    lines += [f"  {n}. {step}" for n, step in enumerate(NEXT_STEPS[target], 1)]
    lines.append("  Fill in 'What this project is' in AGENTS.md and commit the files above, so the "
                 "whole team gets them.")
    lines.append("  The downloaded install.py is not needed to run StackRangers: keep it for "
                 "--uninstall or delete it.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--uninstall", action="store_true",
                        help="remove StackRangers' files for --target (AGENTS.md is kept)")
    parser.add_argument("--dest", default=".", help="project root (default: current folder)")
    parser.add_argument("--source", help="payload folder (the claude/ folder of a checkout)")
    parser.add_argument("--ref", help="branch or tag to clone (default: "
                                      f"{PINNED_REF}, checked against its commit)")
    parser.add_argument("--commit", help="full commit sha the ref must point at")
    parser.add_argument("--dry-run", action="store_true",
                        help="print every file that would be created, replaced or merged "
                             "(including the merged hook config) and write nothing")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    if args.source and (args.ref or args.commit):
        parser.error("--source installs a local folder: it cannot be combined with --ref or --commit")

    dest = os.path.abspath(args.dest)
    if os.path.abspath(os.path.expanduser("~")) == dest:
        verb = "uninstall from" if args.uninstall else "install into"
        print(f"StackRangers: refusing to {verb} your home folder.", file=sys.stderr)
        return 2
    if not os.path.isdir(dest):
        print(f"StackRangers: {dest} is not a folder.", file=sys.stderr)
        return 2

    if args.uninstall:   # no payload is fetched: everything removed is known from the layout
        print(f"StackRangers: uninstalling ({args.target}) from {dest}")
        return uninstall(dest, args.target)

    here = "" if args.ref or args.commit else local_payload(globals().get("__file__") or "")
    with tempfile.TemporaryDirectory() as tmp:
        if args.source:
            payload = os.path.abspath(args.source)
        elif here:
            payload = os.path.abspath(here)
        else:
            commit = args.commit or (None if args.ref else PINNED_COMMIT)
            try:
                payload = fetch_payload(args.ref or PINNED_REF, tmp, commit)
            except CommitMismatch as error:
                print(f"StackRangers: STOPPED, nothing was installed. {error}.\n"
                      "Report it: https://github.com/mmeneze/stackrangers/security", file=sys.stderr)
                return 1
        if not os.path.isfile(os.path.join(payload, "hooks", "gate-guard.py")):
            print(f"StackRangers: {payload} is not a StackRangers payload.", file=sys.stderr)
            return 2
        version = read(os.path.join(payload, "VERSION")).strip() if os.path.exists(
            os.path.join(payload, "VERSION")) else "?"
        if "--agent" not in read(os.path.join(payload, "hooks", "gate-guard.py")):
            print(f"StackRangers: the payload ({version}) is older than 2.1.0 and its gate does not "
                  f"know {args.target}. Use --ref v2.1.0 or later.", file=sys.stderr)
            return 2
        print(f"StackRangers {version} -> {dest} ({args.target})"
              f"{' (dry-run)' if args.dry_run else ''}")
        code = install(payload, dest, args.target, dry_run=args.dry_run)
        if code == 0 and not args.dry_run:
            print(next_steps(args.target))
        return code


if __name__ == "__main__":
    sys.exit(main())
