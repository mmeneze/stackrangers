---
name: setup
description: Sets StackRangers up in the current project — checks Python for the gate, creates the instructions file from the template, and shows the optional allowlist. Run once per project after installing the plugin.
argument-hint: "[nothing]"
allowed-tools: Read, Write, Grep, Glob, Bash
disable-model-invocation: true
---

You will set StackRangers up in the current project. Do each step, then print a short report
(one line per step: done, skipped or needs the human).

## 1. Python for the gate
The gate hook needs Python 3.8+. Run `python3 --version`, then `python --version`, then
`py -3 --version` (Windows), and stop at the first one that prints a 3.8+ version.
- None works: tell the human that **every shell command will be blocked until Python is
  installed** (the gate fails closed on purpose). macOS: `xcode-select --install` or
  python.org. Windows: python.org, then turn off the Microsoft Store shortcut in *Settings →
  Apps → Advanced app settings → App execution aliases*. Stop here.

## 2. Instructions file
If the project has no `CLAUDE.md` at its root, create it from
[`resources/CLAUDE.template.md`](resources/CLAUDE.template.md) (copy it as is). Never overwrite an
existing `CLAUDE.md`: if one exists, check whether it already mentions `/ranger:build`; if not,
suggest (do not apply) the "How we work: loop engineering" and "Gate policy" sections of the
template. Then ask the human for the 2-3 lines of "What this project is" and fill them in.

## 3. Two copies of the team
If `.claude/hooks/gate-guard.py` exists in the project, StackRangers was also installed by
copying (`install.sh`). Both gates would run on every command. Tell the human to pick one:
keep the plugin and remove the copied team (`.claude/hooks/`, the `ranger-*` agents and skills
and the gate hooks in `.claude/settings.json`), or keep the copy and disable the plugin. Do not
delete anything yourself: the gate blocks it, on purpose.

## 4. Optional allowlist
Plugins cannot set permissions. To let routine work run without prompts, the human can add this
to `permissions.allow` in `.claude/settings.json` (by hand: the gate blocks the agent from
editing settings). Print it; do not write it:

```json
"Bash(git status:*)", "Bash(git diff:*)", "Bash(git log:*)", "Bash(git show:*)",
"Bash(git branch:*)", "Bash(git add:*)", "Bash(git commit:*)", "Bash(git checkout -b:*)",
"Bash(git fetch:*)", "Bash(git pull:*)", "Bash(git push origin:*)", "Bash(ls:*)",
"Bash(mkdir:*)", "Bash(mv:*)"
```

Add the project's own test, lint and build commands (for example `Bash(npm test:*)`).
`git push origin` stays safe in the allowlist: the gate still asks before a push to `main`.

## 5. Report
End with the next step: `/ranger:architecture` when the project has code and no `docs/architecture.md`,
`/ranger:idea <idea>` when there is no spec yet, or `/ranger:build <what you want to build>`.
