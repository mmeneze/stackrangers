# StackRangers manual

This manual explains how to install StackRangers, run your first feature, and adapt the team to
your project. For a one-page overview, see the [README](../README.md).

## Contents
1. [Concepts](#1-concepts)
2. [Install](#2-install)
3. [Your first feature with /ranger-build](#3-your-first-feature-with-ranger-build)
4. [Commands](#4-commands)
5. [Agents](#5-agents)
6. [Skills](#6-skills)
7. [Specs](#7-specs)
8. [Gates](#gates)
9. [Observability](#9-observability)
10. [AI evals](#10-ai-evals)
11. [Cost and usage limits](#11-cost-and-usage-limits)
12. [Customizing](#12-customizing)
13. [Updating](#13-updating)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. Concepts

**Loop engineering.** You do not prompt task by task. You state a goal, and the agent runs a
loop until a **verifiable stop condition** is true: every acceptance criterion checked, tests
exiting 0, no reviewer BLOCKER, and `release-readiness` returning GO. You step in only at the
gates.

**The main session builds; subagents only verify.** There is no "developer agent". The main
Claude Code session writes production code. The blind tester can write tests. Reviewers
inspect the change in isolated contexts and return short verdicts.

**Approval is always human; execution can be the agent's.** Routine work runs without prompts.
Sensitive actions (deploy, production migration, money, permissions) need your one-tap approval,
then the agent runs them. Catastrophic actions are always denied: you run them by hand.

**The spec is the memory.** Each feature gets a short spec with checkable acceptance criteria and
a progress log. Any session, including one from your phone, resumes from the first unchecked
criterion.

## 2. Install

Requirements: Claude Code, `git`, Python 3.8+ (stdlib only). Works on macOS, Linux and Windows;
see [Troubleshooting](#14-troubleshooting) for the Microsoft Store and Xcode Python shortcuts.

### As a plugin (recommended)

From your project's root, run these commands in a terminal:

```sh
claude plugin marketplace add mmeneze/stackrangers
claude plugin install ranger@stackrangers
```

If you already have an interactive Claude Code session, the chat equivalents are
`/plugin marketplace add mmeneze/stackrangers` and `/plugin install ranger@stackrangers`.
Open a new Claude Code session in the target project. Run `/ranger:setup` once.
It checks Python, creates `CLAUDE.md` from the template when there is none and prints
the optional allowlist for `.claude/settings.json` (plugins cannot set permissions).
Then run `/ranger:build <description>` in the Claude Code chat.

In the plugin, the gate also checks the agent's file edits (Edit, Write) and denies changes to
the guardrails: `.claude/hooks/`, the settings files, the installed plugins and the plugin
itself.

### As a copy in the project

From your project's root:

```bash
curl -fsSL https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.sh | bash
```

Or, from a clone of this repository:

```bash
bash /path/to/stackrangers/scripts/install.sh                 # the pinned release
bash /path/to/stackrangers/scripts/install.sh --ref v3.9.0    # another release tag
bash /path/to/stackrangers/scripts/install.sh --ref dist      # the latest merged version, unreleased
```

With no option, the installer downloads one pinned release and compares its commit with the one
written in the script. If the tag was moved, it stops and writes nothing. With `--ref` the version
is your choice and only the commit is printed; add `--commit <full-sha>` to have it checked.

What the installer does:
- copies the payload into `.claude/`, keeping any other files you have there;
- never overwrites a `.claude/settings.json` you wrote yourself: it saves the StackRangers
  version as `.claude/settings.stackrangers.json` and asks you to merge `permissions` and `hooks`;
- creates `CLAUDE.md` from the template if you do not have one;
- removes the files of v1 (`.claude/commands/skr/`, the agents without the `ranger-` prefix);
- warns you if no working Python is found (the gate hook would then block Bash).

Then fill in the **"What this project is"** section of `CLAUDE.md`: two or three lines on what
the project is, its goal and its stack. Commit `CLAUDE.md`. Whether you commit `.claude/` is up
to you: committing it pins the version for everyone; gitignoring it and re-running the installer
keeps the repository clean. Use the plugin or the copy, not both: the gate would run twice.

### In GitHub Copilot, Codex, Cursor or Kiro

`scripts/install.py` installs StackRangers for coding agents other than Claude Code. It needs
only Python 3.8+ and runs the same on macOS, Linux and Windows. From your project's root:

```bash
curl -fsSLo install.py https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.py
python3 install.py --target copilot      # GitHub Copilot (VS Code and the Copilot CLI)
python3 install.py --target codex        # OpenAI Codex (CLI and IDE extension)
python3 install.py --target cursor       # Cursor
python3 install.py --target kiro         # Kiro
python3 install.py --target copilot --ref v3.9.0   # another release tag
python3 install.py --target copilot --dry-run      # preview only: list the files, write nothing
```

On Windows PowerShell, use:

```powershell
curl.exe -fsSLo install.py https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.py
py -3 install.py --target copilot
```

Use `python` if `py` is unavailable. Open that same folder in VS Code and start a new
**GitHub Copilot Chat** session with the Copilot harness. Enter `/ranger-build <description>`
in the chat. To check discovery, run **Chat: Open Customizations** from the Command Palette
and open **Skills**. The installer writes the skill to `.github/skills/ranger-build/SKILL.md`.

| | Copilot | Kiro |
|---|---|---|
| Skills (`/ranger-*` commands) | `.github/skills/` | `.kiro/skills/` |
| Reviewers | `.github/agents/ranger-*.agent.md` | `.kiro/skills/ranger-build/reviewers/` |
| Gate hook | `.github/hooks/stackrangers.json` + `.github/hooks/stackrangers/` | `.kiro/hooks/stackrangers-gate.json` + `.kiro/hooks/stackrangers/` |
| Instructions | `AGENTS.md` (created if missing) | `AGENTS.md` (created if missing) |

How the gate behaves there:
- **Copilot** runs the hook with `bash` on macOS and Linux and with PowerShell on Windows; both
  call the same `gate-guard.py --agent copilot`. Sensitive commands become an approval prompt;
  catastrophic ones and edits to the guardrails (`.github/hooks/`, `.github/copilot/settings*.json`,
  `.kiro/hooks/`, `.claude/`) are denied. Copilot treats a hook that crashes as a deny, but a hook
  that times out (30 s) lets the call through.
- **Kiro** has no approval prompt from a hook: a non-zero exit blocks the call. So sensitive
  commands are blocked too, and the agent is told to show you the exact command for you to run.
  Kiro runs the hook command in the system shell, so the installer writes it for the system it
  runs on (`./...` on macOS/Linux, `.\...` on Windows). On a team with both, keep
  `.kiro/hooks/stackrangers-gate.json` out of git and run the installer on each machine.
- Copilot also runs the hooks in `.claude/settings.json`. If the project has the copied Claude
  team (`install.sh`), its hook only works in bash with Claude Code's variables, and on Windows
  Copilot would block every command. In a project that uses both, install StackRangers in
  Claude Code as the plugin and remove the copied hooks; the installer warns you.

- **Codex** loads project hooks only in a trusted project, and asks you to trust each new hook
  once: open Codex in the project and run `/hooks`. Codex treats an "ask" from a hook as a failed
  hook and runs the call, so StackRangers blocks sensitive commands there and hands them to you.
  Codex runs some shell calls through paths that fire no hook at all (a known Codex gap), so the
  gate there is a strong guard, not a guarantee.
- **Cursor** runs the same command with sh on macOS/Linux and with PowerShell on Windows. Its
  "ask" from a hook is ignored in some modes, so sensitive commands are blocked and handed to
  you. `.cursor/hooks.json` and `.codex/hooks.json` may hold other tools' hooks: the installer
  merges StackRangers' entries into them and leaves the rest.

Codex and Cursor read the same `.agents/skills/` folder, so installing for both installs the
skills once. Commit what the installer wrote, so the whole team gets the same skills and gate. Run it again to
update; it replaces only StackRangers' own files and keeps a changed `gate-policy.json` (the new
one goes next to it as `gate-policy.json.new`).

To remove StackRangers for one agent, run `python3 install.py --uninstall --target copilot`
(or `kiro`, `codex` or `cursor`), with `--dest` if the project is not the current folder. It
removes only the files the installer wrote for that agent: the `ranger-*` and methodology
skills, the `ranger-*.agent.md` reviewers, the `stackrangers` hook folder and the hook config.
A skill folder is removed only when it carries the marker the installer wrote into it, so your
own skill with a generic name (such as `spec-writing`) stays. Codex and Cursor share
`.agents/skills/`, so uninstalling one keeps those skills while the other still has StackRangers
hooks installed; uninstall the second one to remove them.
In the shared `.codex/hooks.json` and `.cursor/hooks.json` it removes only StackRangers' own
entries and keeps the other tools' hooks (the file goes away when nothing else is left in it).
`AGENTS.md` is never removed, your own skills and agents stay, and running it again changes
nothing. No payload is fetched, so a downloaded `install.py` can uninstall on its own.

## 3. Your first feature with /ranger-build

```
/ranger-build add a CSV export button to the reports page
```

New to the project? Run `/ranger-architecture` first ([section 4](#understanding-a-project)): the build then
follows its rules.

### How the build chooses its scope

The build prints `Size: M — <reason>` and `Mode: light` or `Mode: full` before any work. It uses the
highest matching risk. If the scope grows, it says so and moves to the new column.

- **L** — architecture, data model or migrations, auth changes, secrets, payments, deploys, a new external
  integration, a public surface or new access rules, or an ambiguous request. Unmatched work is L.
- **M** — several modules, or a new endpoint or tool that reuses an existing auth check or scope unchanged.
- **S** — one module, nothing new exposed.

S and M run light by default. `--full` sends them through the L column.

| Responsibility | S | M | L |
|---|---|---|---|
| Spec: criteria, decisions, living docs | short spec | short spec | full spec, `ranger-spec-keeper` |
| Architecture | rules script | rules script, reviewer | `ranger-architect-reviewer`, plan and finished code |
| Tests that fail first | main session | main session | `ranger-acceptance-tester`, blind |
| Code review | own diff, with the checklist | one independent reviewer | `ranger-code-reviewer` |
| Security | same review | same reviewer | `ranger-security-auditor` |
| UI / AI behavior | same review | same reviewer | `ranger-design-reviewer` / `ranger-eval-runner` |
| Regression | full suite | full suite | full suite, `ranger-test-runner` |
| Readiness | six lines | six lines | `release-readiness` before a deploy |

The build does not tell the model how to write code. It says who answers for each part and what must be
proven:

- **The spec stays alive.** Your criteria are kept word for word. Each choice the request left open is
  recorded with its reason. The behavior docs change in the same branch as the code.
- **The architecture holds.** `architecture.py check` compares the imports with the rules. A change that
  does not fit needs an ADR you approve, not a shortcut.
- **Nothing regresses.** The whole test suite runs once after the last edit, and each fixed bug has a test
  that failed first. If that is not possible, the build says why and waits for your decision.
- **Findings are judged against your request.** If one breaks a prohibition or criterion, it is a BLOCKER
  whatever severity the reviewer gave it. The report has a **Not fixed** list with everything left open.

The independent reviewer gets the diff, your request word for word, the spec and the architecture, not
the author's view of the work. The final report ends with **How the team reasoned**, at most 12 lines about
the work actually performed.

Tips:
- Give the goal, not the steps. Add constraints that matter ("no new dependencies", "keep the
  public API").
- If the loop asks you a question, it is a real decision (ambiguous scope or architecture).
- If your usage window runs out mid-loop, just stop. Next time, run `/ranger-build` with the same
  description: it resumes the existing spec.

## 4. Commands

| Command | Use it for |
|---|---|
| `/ranger-architecture [folder \| --plan <goal>]` | Understanding and documenting any codebase, starting a new one, or planning a re-architecture (below). Writes documents only. |
| `/ranger-build [--light\|--full] <description>` | Building a feature or fix end to end (above). |
| `/ranger-check [PR number \| base..head]` | Reviewing a finished change before merge, whoever wrote it (below). Changes nothing. |
| `/ranger-idea <description>` | An idea with no spec yet: lean PRD (`specs/PRD-<slug>.md`), validation questions for you, architecture review, and an ordered queue of specs. Then run `/ranger-build` on the first spec. |
| `/ranger-instrument [area]` | Auditing error handling and logging; writes `docs/observability-audit.md` with findings and a log-point plan. Changes nothing. |
| `/ranger-retro [scope]` | After a correction or surprise: routes the lesson to a CLAUDE.md line, a skill, a hook or an eval. |
| `/ranger-daily-check` | Diagnosis-only maintenance: open issues/PRs, new TODOs, flaky tests, outdated or vulnerable dependencies, eval regressions. Schedule with `/loop 24h /ranger-daily-check`, or run by hand once a day on a capped plan. |
| `/ranger-repo-setup new <name>` / `audit [repo…]` | Creating a repository to the standard (`skills/repo-setup/resources/standard.md` in the plugin, `skills/ranger-repo-setup/resources/standard.md` in a copy or another agent; P0/P1/P2 items) or auditing existing ones. GitHub settings always go through a gate. |

### Understanding a project

`/ranger-architecture` works on a legacy system, a healthy one or an empty folder. It never runs the
project and never changes product code.

| You type | It does |
|---|---|
| `/ranger-architecture` | reads the whole project and writes `docs/architecture.md` |
| `/ranger-architecture src/billing` | reads one area |
| `/ranger-architecture --plan "take the price rules out of the screens"` | writes an ADR and a queue of small specs, then stops |

1. A script measures the code: modules and who uses whom, circles, SQL, the files that change most, outside
   packages, modules no test imports.
2. `ranger-architecture-reader` reads the code and finds the patterns, errors, gaps and risks. The main
   session opens the code behind each error before it writes it down, and marks each claim verified or
   inferred. What only a person can answer becomes an open question.
3. The document gets **rules** in a block a script can check:

```json
{"layers": {"domain": {"paths": ["src/domain/**"], "may_use": [], "forbid": ["sqlalchemy"]},
            "web":    {"paths": ["src/web/**"], "may_use": ["domain"]}},
 "no_cycles": true, "unmapped": "error"}
```

4. The violations that exist today go to `docs/architecture-baseline.json` as known debt. From then on only
   new ones fail, and the list only shrinks. Its size is the progress of a re-architecture.

**Changing a system nobody dares to touch.** `--plan` compares leaving it, containing it and changing it.
Each step of the change is a spec that ships alone and can be reverted: tests that record what the code does
today, the new code beside the old, a switch that can go back, a comparison, and only then the removal. You
approve the target and each step; `/ranger-build` does one at a time.

Run the check yourself, or in CI (exit 0 follows the rules, 1 does not, 2 could not check, 3 no rules):

```bash
bash .claude/hooks/py.sh .claude/skills/ranger-architecture/scripts/architecture.py check
```

It reads imports in Python, JavaScript/TypeScript, Java, Kotlin, C#, Go, PHP, Ruby, C/C++ and COBOL and says
which languages it only counted. It does not see reflection, injection by name, autoloading or calls over
the network, and a business rule in the wrong place is the reviewers' job.

### Checking a change you did not build

`/ranger-check` works in any git repository, with no spec, `CLAUDE.md` or setup.

| You type | It checks |
|---|---|
| `/ranger-check` | this branch since the default branch, plus uncommitted and untracked files |
| `/ranger-check 42` | GitHub pull request 42, fetched and never checked out |
| `/ranger-check main..topic` | what `topic` adds to `main` |

1. A script (`skills/check/scripts/scan_diff.py`, standard library only) collects the diff and scans
   it for hidden characters, credentials, code that runs at install or in CI, agent configuration,
   dependencies, obfuscated code and skipped tests. It never prints a credential.
2. `ranger-code-reviewer` reads the diff. `ranger-security-auditor` joins when the scan finds
   something or the change is sensitive, and `ranger-design-reviewer` joins for UI. When the project has
   them, the change is also compared with the architecture rules, the specs and the behavior docs.
3. Your own local change gets a test run. For someone else's change it reads the CI result, because
   running their tests would run their code.
4. It ends in **GO** or **NO-GO**, with what it did not check.

The scan matches patterns, line by line: it finds common tricks, not every malicious change. In a
copy install the script is part of the project, so to judge a stranger's work pass its number or
range from your own branch instead of checking the branch out. It never comments on
the pull request, approves or merges. Fetching by number needs the GitHub remote to be `origin`.

## 5. Agents

Reviewers are read-only. The acceptance tester writes tests only. Each agent reports
its verdict, evidence, up to three findings and file/command counts in at most six lines.
A BLOCKER stops progress. Dedicated re-reviews inspect only the delta.

| Agent | Model | Checks |
|---|---|---|
| `ranger-acceptance-tester` | sonnet | blind: reads only the spec, writes tests for mixed populations, empty, single item and extremes |
| `ranger-architecture-reader` | inherit | an existing codebase: patterns in use, errors, gaps, risks, what is safe to change |
| `ranger-spec-keeper` | sonnet | request, code, specs, decisions and behavior docs against each other |
| `ranger-architect-reviewer` | inherit | the plan/ADR, then the finished diff: shortcuts, pattern, complexity, trade-offs, scale, cost, failure modes, reversibility, plus the design lenses in `architecture-design/resources/review-lenses.md` that match the change type |
| `ranger-security-auditor` | inherit | STRIDE + AppSec: authz/IDOR, secrets, injection, XSS, path traversal, vulnerable deps, prompt injection |
| `ranger-code-reviewer` | sonnet | correctness, error handling and events, clarity, conventions, thresholds vs. real data, coverage, scope |
| `ranger-design-reviewer` | sonnet | UI against `design-excellence`: hierarchy, spacing, type, WCAG AA, component states |
| `ranger-test-runner` | sonnet | runs the relevant tests; reports failures only |
| `ranger-eval-runner` | sonnet | runs the eval harness, judges queued cases, reports regressions only |
| `ranger-repo-auditor` | sonnet | a repository against the standard in `repo-setup/resources/standard.md` (`ranger-repo-setup/` outside the plugin) |

`inherit` uses your session's model. If you have budget, pin `model: opus` on
`ranger-architect-reviewer` and `ranger-security-auditor`.

## 6. Skills

| Skill | Purpose |
|---|---|
| `spec-writing` | Short spec or one-page spec (v3) with decisions, behavior change, checkable criteria, observability and progress log; behavior map and spec validator. |
| `architecture-design` | Which pattern for which situation (`resources/pattern-guide.md`), ADR and system-design checklist. |
| `release-readiness` | GO/NO-GO checklist that loops until GO; ends at the human gate. |
| `eval-harness` | Versioned AI evals, baseline and budgets; `run_evals.py`. |
| `observability` | Error events, log points, error classes, what never goes in a log. |
| `design-excellence` | UI/UX fundamentals and design tokens. |

`/ranger-idea`, `/ranger-repo-setup` and `/ranger-retro` hold their own method (the PRD steps,
the repository standard and the lesson routing), so they also start on their own when an idea
arrives without a spec, a repository is created or audited, or the same correction repeats. A
command and a skill never cover the same ground: `/ranger-instrument` is the one-off audit of an
existing project, and the `observability` skill is the convention followed while writing code.

## 7. Specs

- Location: `specs/` at the project root; finished specs move to `specs/done/`.
- Name: `<id>-<repo>-<short-description>[-phaseN].md`, where `id` is computed when saving
  (count of existing specs + 1). One phase per file for multi-phase work.
- Frontmatter: `status: draft | approved | done`, plus `tema` (theme), `fase` (phase) and
  `depende_de` (depends on) to link phases. These three keys keep their original names for
  compatibility.
- `specs/INDEX.md` lists every spec (`id | repo | theme | phase | description | status | note`).
- Template (v3): `.claude/skills/spec-writing/resources/spec-template.md`. Acceptance criteria
  read "When <action>, then <result> — check: `<command>`". v2 specs stay valid.

### Behavior map

Specs tell the history; the behavior map says what the product does **now**. It lives in
`docs/behavior/<capability>.md`, one file per durable capability (`auth`, `checkout`), with
numbered behaviors (`### B-1: <name>`, each a MUST / MUST NOT / MAY rule). Model:
`.claude/skills/spec-writing/resources/behavior-template.md`.

Every v3 spec has a **Behavior change** section:

```
### Added
- checkout B-new: an expired coupon shows why it was refused
### Changed
- checkout B-2: free shipping from $50 → free shipping from $80
### Removed
- checkout B-4: gift wrap is discontinued
```

A refactor or tooling change sets `no_behavior_change: true` instead. `/ranger-build` reads the
map before writing the spec and consolidates the section into the map before readiness, in the
same PR as the code. A capability of another repository is written `billing:invoices B-3: …`.

### Spec validator

```bash
bash .claude/hooks/py.sh .claude/skills/spec-writing/scripts/validate_specs.py            # whole project
bash .claude/hooks/py.sh .claude/skills/spec-writing/scripts/validate_specs.py --spec specs/012-app-x.md
```

`py.sh` runs the first Python 3.8+ that actually works (python3, python, then `py -3`), so the
Microsoft Store `python3` shortcut on Windows is skipped. In PowerShell without bash, use
`./.claude/hooks/run-hook.cmd` with the same arguments. In plugin mode the build calls the copies
under `${CLAUDE_PLUGIN_ROOT}`.

Add `--changed <base commit>` to check a change: it fails when code changed and no spec did, or when the
spec has no Decisions.

It checks file names, frontmatter, the `— check:` on every criterion, the Behavior change
format, the spec ↔ map links and the `specs/INDEX.md` rows. Exit 1 on any error. Older spec
names (`YYYY-MM-DD-*.md`) are reported as legacy and ignored. It runs in `release-readiness`, in
`/ranger-daily-check` and in the Stop hook, where it only shows errors and never blocks. It checks
structure, not truth: the reviewers and tests still own that.

In a **hub + satellites** setup (one product split across repositories), satellites save their
specs in the hub's `specs/`, so everything is tracked in one place.

## Gates

### Layers
1. **Routine, no prompts.** `settings.json` sets `defaultMode: acceptEdits` and an allowlist for
   working git, tests, lint, build and reads.
2. **Decisions in the chat.** Ambiguous architecture, scope or policy become questions to you.
3. **One-tap gates.** The hook returns `ask` for sensitive commands: you approve each execution.
   Catastrophic commands get `deny`.

### Groups
| Group | Level | Matches |
|---|---|---|
| `deploy` | ask | platform deploys on any host (`fly deploy`, `vercel --prod`, `netlify deploy --prod`, `wrangler deploy`, `firebase deploy`, `render deploy`, `railway up`, `kamal deploy`, `doctl apps create-deployment`, `eb deploy`, `azd up`, `az webapp deploy`, `heroku releases:rollback`), `npm publish`, force push, push to `main`/`master`, push with no explicit branch, remote branch deletion, `--mirror`/`--all`/`--tags` |
| `migration-prod` | ask | migrations against production with any tool: `prisma migrate deploy`, `alembic upgrade`, `flyway migrate`, `liquibase update`, `atlas migrate apply`, `sqitch deploy`, golang-migrate `-database … up`, `supabase db push`, `pscale deploy-request deploy`, `php artisan migrate --force`, and `rails db:migrate`, `manage.py migrate` or `knex migrate` with `RAILS_ENV`, `NODE_ENV`, `APP_ENV` or `DJANGO_SETTINGS_MODULE` set to production on the same command |
| `permissions` | ask | `aws iam`, `gcloud … iam`, `az role assignment create/delete`, `heroku access:add/remove`, `gh … collaborator/permission`, `chmod -R`, `chown` |
| `deletion` | deny | `rm -rf /`, `~`, `$HOME` (any flag form); `find / -delete`; Windows: `Remove-Item -Recurse`, `rd /s`, `del /s` of a drive root, `Windows`, `Users`, `Program Files` or the profile, `format D:`, `Format-Volume`, `Clear-Disk`, `vssadmin delete shadows`; macOS and Linux: `diskutil eraseDisk/eraseVolume`, `mkfs`, `dd of=/dev/<disk>`; `dropdb`; `DROP TABLE/DATABASE/SCHEMA`; `TRUNCATE`; deleting a whole hosted project, app, site or database on any platform CLI (`supabase projects delete`, `heroku apps:destroy`, `heroku addons:destroy`, `fly apps destroy`, `neonctl projects delete`, `pscale database delete`, `turso db destroy`, `doctl databases delete`, `netlify sites:delete`, `vercel project rm`); `gh repo delete`; `terraform destroy` (and `kubectl delete` as ask) |
| `deletion` | ask | `git clean` (except `-n`/`--dry-run`), `find … -delete` or `-exec`/`-execdir`/`-ok rm`/`unlink`/`shred` in any folder, `git reset --hard` (also with `git -C <dir>`), `git checkout -- .`, `git restore .`, `git stash drop`, `git branch -D`, `git worktree remove --force`, `xargs rm`, `docker compose down -v`, `aws s3 rb` and other cloud deletions (`gcloud`, `az`, `doctl`), `kubectl delete` |
| `infra` | ask | `terraform`/`tofu`/`terragrunt apply`, `kubectl apply`/`scale`/`drain`, `helm upgrade`, `pulumi up`, `cdk deploy` (plans and `--dry-run` stay routine) |
| `data` | ask | `prisma migrate reset`, `rails db:drop`, hosted database resets and overwrites (`supabase db reset --linked`, `heroku pg:reset`, `heroku pg:backups:restore`, `heroku pg:copy`, `neonctl branches reset`, `fly volumes destroy`), `redis-cli flushall`, SQL that writes through `psql`, `mysql` or `sqlite3` |
| `secrets` | ask | printing, searching, sending or committing `.env`, private keys or cloud credentials (`.env.example` is fine) |
| `secrets` | deny | opening `.env` with the Read tool (Claude Code) |
| `remote-code` | ask | `curl … \| bash`, `bash <(curl …)`, `iex (irm …)`, downloading a script and running it |
| `review-bypass` | ask | `gh pr merge`, `gh pr review --approve`, `--no-verify`, `core.hooksPath=/dev/null` |
| `mcp-change` | ask | MCP tools that delete, deploy, migrate, merge or change secrets and permissions |
| `self-protect` | deny | `rm`/`mv`/`cp`/`sed -i`/`git checkout`/`python -c`/redirects and the PowerShell equivalents (`Remove-Item`, `Move-Item`, `Set-Content`, `Copy-Item -Destination`, `pwsh -c` …) targeting `.claude/hooks`, `.claude/settings*.json` or the whole `.claude/` folder, with `/` or `\` |

`deny` wins over `ask`. Edits to the hook and settings through Claude's Edit/Write tools are
also denied in `settings.json`, so the agent cannot switch its own gates off.

### Tuning
Edit `.claude/hooks/gate-policy.json` (you, by hand: the agent is blocked from it). It has these
lists: `deny` and `ask` are matched against each segment of the command (split on `;`, `&`, `|`
and newlines), `deny_whole` and `ask_whole` against the whole command. `mcp_ask` is matched against the action name of an MCP tool (`mcp__github__merge_pull_request` → `merge_pull_request`) and `sql_ask` against the SQL it is given. Each entry is
`{"group": …, "pattern": …}`, a Python regex matched case-insensitively, and `{PROTECTED}` or
`{GIT_PUSH}` or `{GIT}` (git plus its global options, such as `-C <dir>`) expand to the shared macros. Extra patterns of your own can go in `policies/<name>.json` next to it, turned on with `"presets": ["<name>"]`. If the
file is missing or broken, the hook denies every shell command and says why (it fails closed).
Re-running the installer keeps a policy you changed and writes the new version next to it as `gate-policy.json.new`; merge the new rules by hand. An unchanged policy is simply replaced. A product can also tighten a gate in its `CLAUDE.md` (e.g. keep a release step
manual).

**MCP tools.** The gate checks every MCP call by its action name, by the SQL it carries (`DROP` and
`TRUNCATE` are denied, other writes ask), by the shell command it carries and, unless the action
only reads, by the paths it writes. An action with a harmless name that deletes something, or SQL that
hides a delete inside a function, still passes: give MCP servers read-only credentials when you can.
The hook is wired to MCP calls in Claude Code, Codex, Copilot, Cursor and Kiro; this is tested with
each host's payload format, not yet against live MCP servers.

To see why a command would be gated, run `gate-guard.py --explain "<command>"`: it prints the decision, the matched group, the exact pattern and where it came from (policy file or preset), without reading hook input (#14).

The hook is a conservative backstop, not a sandbox. It sees shell commands, MCP calls, edits of
the guardrails and reads of `.env`; it matches patterns, and fails closed: if the hook input is unreadable, the policy is broken or the hook
itself errors, the call is denied with the reason. Run untrusted work in an isolated
environment, and keep the installers on their pinned release (the default).
Known limit: it reads command text, so indirection is not caught: `cd .claude && rm -rf hooks`,
a script the agent writes and then runs (`bash cleanup.sh` that deletes a folder), a glob
(`cat .en*`), or inline code such as `python -c "import shutil; shutil.rmtree('dir')"`. For the guardrails themselves, the
Edit/Write deny-list and review cover those; for everything else, see below.

**Lock the target.** For deploy and production migrations, do not rely on the command pattern
alone: keep production credentials out of the agent's environment. A deploy credential lives only
in CI or with the human, never in a `.env` the agent can read, so a command that slips past the
gate still fails. Run untrusted work in an isolated environment.

`git push` of a named, non-main branch is routine. A push with no explicit branch (`git push`,
`git push origin`, `git push origin HEAD`) asks, because it pushes whatever is checked out.

The gate also reads the command the way the shell will run it, so spelling tricks do not slip
past: `git${IFS}push`, `g\it push`, `g''it push`, `$'\x67it' push`, `{git,push}`, a line
continuation between `git` and `push`, cmd's `g^it` and PowerShell's ``pu`sh`` are all seen as
`git push`, and the same goes for every policy pattern (`npm${IFS}publish` asks,
`rm${IFS}-rf${IFS}/` is denied). When a git call hides what it runs (the command word or the
subcommand is a variable or a substitution, as in `$G push` or `git $X`, an alias is set or used
with `-c alias.`, or `xargs` feeds it) the gate cannot tell where it pushes, so it asks. Git
aliases already in your git config are not visible to the hook; branch protection on GitHub stays
the last line for those.

### Completion check
In Claude Code, `stop-guard.py` runs when a turn ends. If the agent edited code and no test ran after
the last edit, it stops the turn from ending once, naming the files. The agent then runs the tests or
tells you the work is untested and why. If the turn ends untested anyway, you see a warning.

It reads what was executed from the session transcript, not what the agent says. Subagents,
worktrees and common shell edits (`sed -i`, `> file.py`) count. A failing run also counts: the check is
that the tests ran, not that they pass. It stays quiet for conversation, docs, config, styles, ignored
files, projects with no tests, and while a test or a subagent still runs in the background.

| Setting (`env` in `settings.json`) | Effect |
|---|---|
| `RANGER_STOP_GUARD=off` | turns the check off |
| `RANGER_TEST_COMMAND=<regex>` | also counts a command it does not recognize, such as `^\./verify` |

Unlike the gate, it fails open: with no Python or an unexpected error, the turn ends normally. It does
not see edits made by a script the agent runs. If another Stop hook has already sent the agent
back in the same turn, it only warns.

## 9. Observability

The `observability` skill sets one rule: **every error path either recovers with a structured
event or re-throws with context**. Events have `event` (`<area>.<action>.<outcome>`), `level`,
`error_class` (expected/unexpected), `error_code`, `message`, `correlation_id`, `context` and
`ts`. Secrets and personal data never go into events.

Where it shows up:
- **Specs** have an Observability section listing the events a change emits.
- **`ranger-code-reviewer`** flags empty catches, swallowed errors and data in logs.
- **`release-readiness`** requires at least one test proving a failure path emits its event.
- **`/ranger-instrument`** audits an existing codebase and writes a log-point plan.

You choose the sink (stdout JSON lines, a table, Sentry, OpenTelemetry). The skill's
`resources/event-examples.md` has small helpers for JavaScript and Python.

## 10. AI evals

For features that touch prompts, models, RAG or agent loops:

```
evals/tasks/*.json        # cases: input, expected, grader, kind (capability | regression), budget
evals/baseline.json       # the accepted results
evals/results/<ts>.json   # each run
```

Run: `bash .claude/hooks/py.sh .claude/skills/eval-harness/scripts/run_evals.py`. Graders:
`exact`, `contains`, `regex`, `command` (exit 0 passes) and `llm_judge` (queued in
`pending-judgement.json`, judged by `ranger-eval-runner`). A regression in a `regression` task exits 1
and blocks the merge. Updating the baseline (`--update-baseline`) is always a human decision.
See `.claude/skills/eval-harness/resources/tasks-schema.md`.

## 11. Cost and usage limits

- Subagents explore in their own context and return only verdicts, so the main session stays small.
- Reviewers run once on the accumulated diff with green tests; re-reviews cover only the delta.
- `release-readiness` reuses evidence already gathered on the current commit.
- Every goal has a turn ceiling (15 in light mode, 30 in full, 20 on a capped plan).
- On a capped plan: one `/ranger-build` per usage window, no parallel worktrees, `/ranger-daily-check`
  by hand.

## 12. Customizing

- **CLAUDE.md** is yours: project description, conventions, stricter gates.
- **Allowlist**: add your test/lint/build commands to `permissions.allow` in `settings.json`;
  `/fewer-permission-prompts` suggests entries from real use.
- **Extra PRD reviewers**: any agent you add to `.claude/agents/` that reviews PRDs (business,
  compliance…) is run by `/ranger-idea`.
- **Your own skills and commands** can live next to the team's in `.claude/`; the installer
  leaves them alone. Avoid the `ranger-` prefix for your own names.

## 13. Updating

Plugin: `claude plugin marketplace update stackrangers`, then
`claude plugin update ranger@stackrangers` and restart Claude Code (in the chat: `/plugin`). Copy: run the installer again; it replaces the team's files and keeps
yours. Check the CHANGELOG for what changed and any upgrade notes.

## 14. Troubleshooting

**Every Bash command is blocked with "no working Python 3.8+ found".** The gate hook could not
find Python and fails closed on purpose. Install Python 3.8+ and make sure `python3`, `python`
or `py -3` runs. On Windows, `python3` is often the Microsoft Store shortcut: install Python
from python.org and turn the shortcut off in *Settings → Apps → Advanced app settings → App
execution aliases*. On macOS, `/usr/bin/python3` may only offer to install the Xcode Command
Line Tools: install them (`xcode-select --install`) or Python from python.org. Where a hook
runs through PowerShell or cmd instead of bash, `.claude/hooks/run-hook.cmd` finds Python the
same way.

**Every Bash command is blocked with "GATE [policy]".** `.claude/hooks/gate-policy.json` (or a
preset it names) is missing or invalid. Fix it by hand, or run the installer again.

**A routine command keeps asking for approval.** Add it to `permissions.allow` in
`.claude/settings.json`, or check whether it matches a gate pattern (the prompt shows
`GATE [<group>]`).

**The loop stopped before finishing.** It hit the turn ceiling or a question. Run the same
`/ranger-build` again; it resumes from the spec's first unchecked criterion.

**StackRangers skills do not show up in Claude Code.** Run `claude plugin list` in the
terminal and look for `ranger@stackrangers` with status enabled and `Scope: user`. A plugin
installed with `Scope: project` loads only in the folder where it was installed, and an old
version stays old until you update it (see [Updating](#13-updating)): run
`claude plugin install ranger@stackrangers` again from any folder to install it for your user. Reopen Claude Code at the
project root and type `/ranger:` to see the plugin's skills.
For a project-local copy, check that `.claude/skills/ranger-build/SKILL.md` exists and
use `/ranger-build` from the project root.

**The agent is sent back to run tests, and your test command did run.** The completion check did not
recognize the command. Set `RANGER_TEST_COMMAND` (see [Completion check](#completion-check)).

**Two prompts for the same command.** The plugin and a copied team are both installed, so the
gate runs twice. `/ranger-setup` explains which files to remove.

### In GitHub Copilot, Codex, Cursor and Kiro

Install for these agents is in [Install](#2-install). In each one a blocked command carries a
`GATE [<group>]: ...` reason (for example `GATE [deploy]: git push to main or master ...`). What
differs is how to check that the hook is loaded and what happens next:

**GitHub Copilot** (`.github/hooks/stackrangers.json`, hook files in `.github/hooks/stackrangers/`).
Open the Copilot hooks view for the workspace and check that the StackRangers `PreToolUse` hook is
listed and enabled. A sensitive command becomes an approval prompt showing the `GATE [...]` reason
(approve to run it through the agent); a catastrophic command is denied outright. If every command
is blocked, see the shared note below.

**Codex** (`.codex/hooks.json`, hook files in `.codex/hooks/stackrangers/`). Run `/hooks` in the
project: the project must be trusted, and each new or changed hook must be trusted once before it
runs (look for the "StackRangers gate" `PreToolUse` hook). Codex cannot ask for approval from a
hook, so a gated command is blocked and the reason tells the agent to hand you the exact command
to run yourself. If every command is blocked, see the shared note below.

**Cursor** (`.cursor/hooks.json`, hook files in `.cursor/hooks/stackrangers/`). Check Cursor's
hooks settings for the project: the `beforeShellExecution` and `preToolUse` entries in
`.cursor/hooks.json`. Cursor's `ask` from a hook is not reliable in every mode, so a gated command
is blocked with a `GATE [...]` message and handed to you to run. If every command is blocked, see
the shared note below.

**Kiro** (`.kiro/hooks/stackrangers-gate.json`, hook files in `.kiro/hooks/stackrangers/`). Open
the Agent Hooks section of the Kiro panel and check that the "StackRangers gate" hook is enabled.
Kiro has no approval prompt from a hook: a gated command is blocked (the hook exits non-zero and
the `GATE [...]` reason reaches the agent) and handed to you to run. If every command is blocked,
see the shared note below.

**Every command blocked in any of them (even `git status`).** Read the reason first. With
`StackRangers: no working Python 3.8+ found ...` the Python finder next to the gate hook (`py.sh`
or `run-hook.cmd`) found no usable interpreter and the gate fails closed on purpose: install
Python 3.8+ and make sure `python3`, `python` or `py -3` runs a real interpreter (on Windows,
from python.org with the Microsoft Store shortcut off; on macOS, the Xcode Command Line Tools or
Python from python.org), as in the first entry above. With `GATE [policy]`, the
`gate-policy.json` next to that agent's gate hook is missing or invalid: fix it by hand or re-run
the installer for that agent ([Install](#2-install)). In Copilot, also check for a copied Claude
gate in `.claude/settings.json`: Copilot runs those hooks too, and on Windows they block every
command (see [Install](#2-install)).
