# StackRangers

**An agentic engineering team for Claude Code.** You describe what to build; the main session
plans, implements and tests it in a loop; read-only reviewers check every change; and anything
irreversible stops at a human gate that a deterministic hook enforces.

```
/skr:build add CSV export to the reports page
```

> Built by MnzAI Labs. Status: pre-release (v1.2.0).

---

## Why StackRangers

- **One command builds the whole feature.** `/skr:build` writes a short spec with checkable
  acceptance criteria, implements it, runs the tests and the reviewers, fixes what they find and
  stops only when a verifiable condition is met, or at a gate.
- **Reviewers that only review.** Seven read-only subagents (architecture, security, code,
  design, tests, AI evals, repo standards) run in isolated contexts and return short verdicts.
  They never edit code, so the main session stays the single builder.
- **Gates in code, not in prose.** The `gate-guard` hook inspects every Bash and PowerShell
  command. Deploys, production migrations and permission changes need a one-tap approval;
  catastrophic commands (`rm -rf /`, `Remove-Item -Recurse C:\`, `DROP TABLE`, disk wipes) are
  always denied. It fails closed if Python is missing or the policy is broken.
- **Failures leave a trace.** The `observability` skill and the reviewers make every error path
  emit a structured event; `/skr:instrument` audits an existing project.
- **Evals for AI features.** A stdlib-only eval runner with baselines: an AI behavior regression
  blocks the merge, like a failing test.
- **Specs are memory.** A session can die midway; the next one resumes from the spec's progress
  log and the first unchecked criterion.
- **A living map of what the product does.** `docs/behavior/` holds one file per capability,
  updated in the same PR as the code; each spec says which behaviors it adds, changes or removes,
  and a stdlib validator checks specs and map in readiness, CI and the Stop hook.

---

## Quick start

Requirements: [Claude Code](https://code.claude.com), `git`, `bash` and Python 3.8+ (no pip
packages). Tested on macOS, Linux and Windows (Git Bash).

From your project's root:

```bash
curl -fsSL https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.sh | bash
```

This copies the team into `.claude/` and creates `CLAUDE.md` from the template if you do not
have one. Fill in its "What this project is" section, open Claude Code and run:

```
/skr:build <what you want to build>
```

Read the [manual](docs/manual.md) for the full walkthrough.

---

## Commands

| Command | What it does |
|---|---|
| `/skr:build <description>` | Builds a feature end to end: goal → spec & plan → implement → verify → fix & repeat → readiness → stop at the gate. |
| `/skr:idea <description>` | Turns an idea into a lean PRD, an architecture review and a queue of specs ready for `/skr:build`. Implements nothing. |
| `/skr:instrument [area]` | Audits error handling and logging and proposes a plan of log points. Changes nothing. |
| `/skr:retro [scope]` | Turns a repeated correction or surprise into a durable instruction (CLAUDE.md line, skill, hook or eval). |
| `/skr:daily-check` | Diagnosis-only maintenance: triage, dependency health, evals, with a P0/P1/P2 report. |
| `/skr:repo-setup <new <name> \| audit [repo…]>` | Sets up a new repository to the standard, or audits existing ones. |

## Agents (read-only)

| Agent | Runs when | Returns |
|---|---|---|
| `architect-reviewer` | before a non-trivial change (plan/ADR) | `BLOCKER / WARN / OK` |
| `security-auditor` | diffs touching auth, secrets, input, deps, network | `BLOCKER / WARN / OK` |
| `code-reviewer` | every diff, before commit/readiness | `BLOCKER / WARN / OK` |
| `design-reviewer` | diffs touching UI | `BLOCKER / WARN / OK` |
| `test-runner` | after any code change | failures only + `SUMMARY` |
| `eval-runner` | changes touching AI behavior | regressions only + `SUMMARY` |
| `repo-auditor` | `/skr:repo-setup` | `BLOCKER / WARN / N/A / NOT VERIFIED / OK` |

## Skills

`spec-writing`, `architecture-design`, `release-readiness`, `eval-harness`, `observability`,
`product-discovery`, `design-excellence`, `repo-standards`, `retrospective`. Skills are
methodology the main session applies; they trigger on their own or as `/<skill-name>`.

## Gates

| Group | Level | Examples |
|---|---|---|
| `deploy` | ask | `git push` to `main` or with no explicit branch, force push, `npm publish`, `vercel --prod`, `fly deploy` |
| `migration-prod` | ask | `supabase db push`, `prisma migrate deploy`, `alembic upgrade` |
| `permissions` | ask | `aws iam`, `gcloud … iam`, `chmod -R`, `chown` |
| `deletion` | deny | `rm -rf /` or `~`, `Remove-Item -Recurse C:\`, `rd /s /q C:\`, `format D:`, `diskutil eraseDisk`, `find / -delete`, `dropdb`, `DROP TABLE`, `TRUNCATE`, `gh repo delete`, `terraform destroy` |
| `self-protect` | deny | shell or PowerShell writes to `.claude/hooks`, `.claude/settings*.json` or the whole `.claude/` folder |

Patterns live in [`claude/hooks/gate-policy.json`](claude/hooks/gate-policy.json); tune them per
project. Optional presets add groups: `trading` asks before exchange execution and denies
mainnet (real-money) orders. Details in the [manual](docs/manual.md#gates).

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
claude/              # the payload: becomes your project's .claude/ (published to the dist branch)
  agents/            # 7 read-only subagents
  commands/skr/      # the /skr:* commands
  skills/            # 9 skills
  hooks/             # gate-guard.py + gate-policy.json (patterns) + policies/ (presets)
                     # + py.sh and run-hook.cmd (Python finders, fail closed)
  settings.json      # permission allowlist + hooks
  CLAUDE.template.md # the operating contract your CLAUDE.md starts from
  CHANGELOG.md, VERSION
docs/manual.md       # user manual
scripts/install.sh   # installer
tests/               # gate and spec validator tests (CI on Linux, macOS and Windows)
.github/workflows/publish-dist.yml   # publishes claude/ to the dist branch
```

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

[Apache License 2.0](LICENSE). Copyright 2026 MnzAI Labs.
