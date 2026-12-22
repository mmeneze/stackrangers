# StackRangers

![Visits](https://visitor-badge.laobi.icu/badge?page_id=mmeneze.stackrangers&left_text=visits)

**Spec tools tell your agent what to build. StackRangers checks what it built.**

An agentic engineering team for Claude Code, GitHub Copilot, Codex, Cursor and Kiro. You describe
what to build; the agent plans, implements and tests it in a loop; read-only reviewers check every
change; and anything irreversible stops at a gate that a deterministic hook enforces, on macOS,
Linux and Windows.

```
/ranger-build add CSV export to the reports page
```

<p align="center">
  <a href="docs/media/stackrangers-the-colony-mission.mp4">
    <img src="docs/media/stackrangers-demo.gif" width="640" alt="Pixel-art ants: four read-only reviewer soldiers find a bug, the worker fixes it, then the gate-guard sentinel waits for the Queen (you) to approve the deploy.">
  </a>
  <br>
  <sub>The reviewers and the gate, at 2x speed. Watch the full
  <a href="docs/media/stackrangers-the-colony-mission.mp4">2-minute Colony Mission</a>
  or the <a href="docs/media/stackrangers-the-colony-mission-short.mp4">60-second vertical cut</a>.</sub>
</p>

> Built by MnzAI Labs. v2.4.0. Apache-2.0.

---

## What the reviewers catch

In a side-by-side test (December 2026), the same feature request went to StackRangers v1.3.0 and to
Superpowers 7.0.2, from the same commit of a real product, with the same model. Both finished with every test green. A blind review then found
**0 escaped bugs in the StackRangers change and 3 in the other one**, including a blocker that broke
the feature's central rule while every test passed. StackRangers cost more to get there: about 46%
more in API-equivalent tokens. One round is a signal, not proof; the [benchmark kit](benchmark/)
lets anyone repeat it, and new rounds go in its ledger.

---

## Why StackRangers

- **One command builds the whole feature.** `/ranger-build` writes a short spec with checkable
  acceptance criteria, implements it, runs the tests and the reviewers, fixes what they find and
  stops only when a verifiable condition is met, or at a gate.
- **Reviewers that only review.** Seven read-only reviewers (architecture, security, code,
  design, tests, AI evals, repo standards) run in isolated contexts and return short verdicts.
  They never edit code, so the main session stays the single builder.
- **Gates in code, not in prose.** The `gate-guard` hook inspects every shell command and every
  edit of the guardrails, in each agent. Deploys, production migrations and permission changes
  need your approval; catastrophic commands (`rm -rf /`, `Remove-Item -Recurse C:\`, `DROP TABLE`,
  disk wipes) are always denied. It fails closed if Python is missing or the policy is broken.
- **Failures leave a trace.** The `observability` skill and the reviewers make every error path
  emit a structured event; `/ranger-instrument` audits an existing project.
- **Evals for AI features.** A stdlib-only eval runner with baselines: an AI behavior regression
  blocks the merge, like a failing test.
- **Specs are memory.** A session can die midway; the next one resumes from the spec's progress
  log and the first unchecked criterion.
- **A living map of what the product does.** `docs/behavior/` holds one file per capability,
  updated in the same PR as the code; each spec says which behaviors it adds, changes or removes,
  and a stdlib validator checks specs and map in readiness, CI and the Stop hook.

---

## Quick start

Requirements: [Claude Code](https://code.claude.com), `git` and Python 3.8+ (no pip
packages). Tested on macOS, Linux and Windows.

In your terminal, from your project's root, add the marketplace and install the plugin:

```sh
claude plugin marketplace add mmeneze/stackrangers
claude plugin install ranger@stackrangers
claude plugin list    # expect ranger@stackrangers, Scope: user, Status: enabled
```

These are terminal commands, not chat messages. Inside a Claude Code session, use
`/plugin marketplace add mmeneze/stackrangers` and `/plugin install ranger@stackrangers` instead.
The claude.ai chat cannot install plugins: use Claude Code (the CLI or its IDE extensions).

Open a new Claude Code session from that folder. Run these commands in the **Claude Code chat**:

```text
/ranger:setup
/ranger:build add CSV export to the reports page
```

The setup skill checks Python for the gate, creates `CLAUDE.md` from the template and shows
the optional allowlist. Fill in "What this project is". Type `/ranger:` to find the plugin's skills.
The repository uses short forms like `/ranger-build` when describing workflows across hosts.

Prefer a copy inside the project (pinned to a version, no plugin)? From your project's root:

```bash
curl -fsSL https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.sh | bash
```

This copies the team into `.claude/` and creates `CLAUDE.md` if you do not have one. Use one
way or the other, not both: the gate would run twice.

Read the [manual](docs/manual.md) for the full walkthrough.

### GitHub Copilot, Codex, Cursor and Kiro

Open a terminal at the root of the project where you want to use StackRangers.

**Windows PowerShell**

```powershell
curl.exe -fsSLo install.py https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.py
py -3 install.py --target copilot
```

Use `python` if `py` is unavailable. On macOS or Linux, use `curl` and `python3`.
Replace `copilot` with `codex`, `cursor` or `kiro` for those tools.

For VS Code, open the same project folder and start a new **GitHub Copilot Chat**
session with the Copilot harness. Enter `/ranger-build add CSV export` in that chat.
For Codex, use `$ranger-build add CSV export`.

| | Claude Code | GitHub Copilot (VS Code) | Codex | Cursor | Kiro |
|---|---|---|---|---|---|
| Install | plugin | `--target copilot` | `--target codex` | `--target cursor` | `--target kiro` |
| Skills | `/ranger-*` | `.github/skills/` | `.agents/skills/` (`$ranger-*`) | `.agents/skills/` | `.kiro/skills/` |
| Reviewers | subagents | custom agents | separate pass | separate pass | separate pass |
| Catastrophic commands denied | yes | yes | yes | yes | yes |
| Sensitive commands | one-tap approval | one-tap approval | blocked, handed to you | blocked, handed to you | blocked, handed to you |
| macOS / Windows | tested | Windows hook tested | contract-tested | contract-tested | contract-tested |

---

## Commands

| Command | What it does |
|---|---|
| `/ranger-build <description>` | Builds a feature end to end: goal → spec & plan → implement → verify → fix & repeat → readiness → stop at the gate. |
| `/ranger-idea <description>` | Turns an idea into a lean PRD, an architecture review and a queue of specs ready for `/ranger-build`. Implements nothing. |
| `/ranger-instrument [area]` | Audits error handling and logging and proposes a plan of log points. Changes nothing. |
| `/ranger-retro [scope]` | Turns a repeated correction or surprise into a durable instruction (CLAUDE.md line, skill, hook or eval). |
| `/ranger-daily-check` | Diagnosis-only maintenance: triage, dependency health, evals, with a P0/P1/P2 report. |
| `/ranger-repo-setup <new <name> \| audit [repo…]>` | Sets up a new repository to the standard, or audits existing ones. |
| `/ranger-setup` | Sets StackRangers up in a project: Python check, `CLAUDE.md`, optional allowlist. |

## Agents (read-only)

| Agent | Runs when | Returns |
|---|---|---|
| `ranger-acceptance-tester` | before implementing, when the change decides what data is kept or shown | tests written from the spec alone |
| `ranger-architect-reviewer` | before a non-trivial change (plan/ADR) | `BLOCKER / WARN / OK` |
| `ranger-security-auditor` | diffs touching auth, secrets, input, deps, network | `BLOCKER / WARN / OK` |
| `ranger-code-reviewer` | every diff, before commit/readiness | `BLOCKER / WARN / OK` |
| `ranger-design-reviewer` | diffs touching UI | `BLOCKER / WARN / OK` |
| `ranger-test-runner` | after any code change | failures only + `SUMMARY` |
| `ranger-eval-runner` | changes touching AI behavior | regressions only + `SUMMARY` |
| `ranger-repo-auditor` | `/ranger-repo-setup` | `BLOCKER / WARN / N/A / NOT VERIFIED / OK` |

## Skills

`spec-writing`, `architecture-design`, `release-readiness`, `eval-harness`, `observability`,
`design-excellence`. Skills are methodology the main session applies; they trigger on their own
or as `/<skill-name>`. Each capability ships once: the PRD method lives in `/ranger-idea`, the
repository standard in `/ranger-repo-setup` and the lesson routing in `/ranger-retro`, and those
three commands also start on their own when the situation calls for them.

## Gates

| Group | Level | Examples |
|---|---|---|
| `deploy` | ask | `git push` to `main` or with no explicit branch, force push, `npm publish`, `vercel --prod`, `fly deploy` |
| `migration-prod` | ask | `supabase db push`, `prisma migrate deploy`, `alembic upgrade` |
| `permissions` | ask | `aws iam`, `gcloud … iam`, `chmod -R`, `chown` |
| `deletion` | deny | `rm -rf /` or `~`, `Remove-Item -Recurse C:\`, `rd /s /q C:\`, `format D:`, `diskutil eraseDisk`, `find / -delete`, `dropdb`, `DROP TABLE`, `TRUNCATE`, `gh repo delete`, `terraform destroy` |
| `deletion` | ask | `git clean` (except `-n`), `find … -delete` or `-exec rm`, `git reset --hard`, `git checkout -- .`, `git restore .`, `git stash drop`, `xargs rm`, `docker compose down -v`, `aws s3 rb` and other cloud deletions, `kubectl delete` |
| `infra` | ask | `terraform`/`tofu`/`terragrunt apply`, `kubectl apply`/`scale`/`drain`, `helm upgrade`, `pulumi up`, `cdk deploy` (plans and `--dry-run` stay routine) |
| `data` | ask | `prisma migrate reset`, `rails db:drop`, `redis-cli flushall`, SQL that writes through `psql`, `mysql` or `sqlite3` |
| `secrets` | ask | printing, searching, sending or committing `.env`, private keys or cloud credentials (`.env.example` is fine) |
| `secrets` | deny | opening `.env` with the Read tool (Claude Code) |
| `remote-code` | ask | `curl … \| bash`, `bash <(curl …)`, `iex (irm …)`, downloading a script and running it |
| `review-bypass` | ask | `gh pr merge`, `gh pr review --approve`, `--no-verify`, `core.hooksPath=/dev/null` |
| `mcp-change` | ask | MCP tools that delete, deploy, migrate, merge or change secrets and permissions |
| `self-protect` | deny | shell or PowerShell writes to `.claude/hooks`, `.claude/settings*.json` or the whole `.claude/` folder |

> [!WARNING]
> **The gate reads the command text; it is not a sandbox.**
> 1. A script the agent writes and then runs (`bash cleanup.sh`, `python -c "…shutil.rmtree…"`)
>    is not inspected.
> 2. For deploy and production migrations, lock the target, not only the command: keep production
>    credentials out of the agent's environment, so the command fails even if the gate lets it
>    through. Run untrusted work in an isolated environment.

Patterns live in [`claude/hooks/gate-policy.json`](claude/hooks/gate-policy.json); tune them per
project. Details in the [manual](docs/manual.md#gates).

---

## How it compares

StackRangers sits in the same space as spec-driven and workflow frameworks for coding agents.
Its focus is the **verification layer**: specialist read-only reviewers, a deterministic gate
hook and evals for AI behavior. In a side-by-side test on a real feature (December 2026), it
tied a general-purpose workflow plugin on rework and human interventions; in a blind review,
the other run shipped 3 bugs that passed its own tests (one blocking) and StackRangers' run
shipped none, at a higher token cost. v1.0.0 includes the changes made to cut that cost
(delta re-reviews, evidence reuse, capped reports).

---

## Repository layout

```
.claude-plugin/marketplace.json      # the "stackrangers" marketplace, listing the plugin
claude/              # the payload: the "ranger" plugin, or your project's .claude/ when copied
  .claude-plugin/    # plugin.json
  agents/            # 7 read-only subagents (ranger-*)
  skills/            # 7 ranger-* commands + 6 methodology skills
                     # (setup/resources/CLAUDE.template.md: the operating contract)
  hooks/             # gate-guard.py + gate-policy.json (patterns) + policies/ (presets)
                     # + py.sh and run-hook.cmd (Python finders, fail closed)
                     # + hooks.json (plugin hooks)
  settings.json      # copy mode: permission allowlist + hooks
  CHANGELOG.md, VERSION
docs/manual.md       # user manual
scripts/install.sh   # copy-mode installer
tests/               # gate and spec validator tests (CI on Linux, macOS and Windows)
.github/workflows/publish-dist.yml   # publishes claude/ to the dist branch
```

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

[Apache License 2.0](LICENSE). Copyright 2026 MnzAI Labs.
