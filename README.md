# StackRangers

![Visits](https://visitor-badge.laobi.icu/badge?page_id=mmeneze.stackrangers&left_text=visits)

**Your agent writes the code. StackRangers keeps it true to your spec and your architecture.**

Direction and checks for Claude Code, GitHub Copilot, Codex, Cursor and Kiro. The model you already
use builds, its own way. StackRangers gives it the criteria and the boundaries before, compares the
result with them after, keeps the documents alive, and stops anything irreversible at a gate that a
deterministic hook enforces, on macOS, Linux and Windows.

```
/ranger-architecture                              understand any codebase, old or new
/ranger-build add CSV export to the reports page  build inside its rules
/ranger-check 42                                  review a pull request from anyone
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

> Built by MnzAI Labs. v3.13.0. Apache-2.0.

---

## Benchmark: where it wins and where it loses

Same request, same commit, same model, December 2026. Round 7 is the first with plain Claude Code (no
plugin) and with three runs per side. An escaped bug is a blocker or medium bug that the workflow's own tests and
reviews missed.

**Round 7**, a new medium task (C), median of 3 runs:

| | Claude Code, no plugin | StackRangers v3.10.1 | Superpowers 7.1.0, full process |
|---|---|---|---|
| Escaped bugs | 0 | 0 | 0 |
| Cost (API-equivalent) | **US$4.74** | US$6.94 | US$10.47 |
| Time | 13.8 min | 19.5 min | 24.9 min |

**Plain Claude Code won.** On a well-specified medium task neither workflow improved the measured quality,
and both cost more: StackRangers 46%, Superpowers 121%. All nine runs passed all 23 hidden tests, so the
task was too easy to tell the sides apart on quality. The gate and the completion check were not measured.

**Rounds 1 to 6**, one run per side, against Superpowers 7.0.2 (rounds 1 to 3) and 7.1.0 (rounds 4 to 6):

| Round | Task | StackRangers | Escaped bugs | Cost (API-equivalent) |
|---|---|---|---|---|
| 1 | A | v1.3.0 | **0** vs 3 | US$19.26 vs **13.16** |
| 2 | A, replayed | v3.0.0 | **1** vs 3 (round 1 result) | US$17.64 vs **13.16** |
| 3 | B, new and small | v3.1.0 | 0 vs 0 | US$12.40 vs **3.27** |
| 4 | B, replayed | v3.8.1 | 0 vs 0 | US$7.88 vs **4.73** |
| 5 | B, replayed | v3.8.1 with `--light` | 0 vs 0 | US$4.75 vs 4.73 (round 4 result) |
| 6 | A, replayed | v3.8.1 | 2 vs **1** | US$11.00 vs **5.42** |

- **Round 1**: one of the three bugs was a blocker that broke the feature's central rule while every
  test passed. No later round has repeated that advantage as clearly.
- **Rounds 3 and 4**: same quality at a higher cost. StackRangers went from 3.8 to 1.7 times the cost
  of Superpowers, and from one human intervention to none.
- **Round 5**: light mode matched Superpowers in quality and cost, but stopped once halfway and had to
  be resumed.
- **Round 6**: StackRangers lost on bugs and on cost. One of its two bugs was already there in round 2.

**What these rounds do not show.** In rounds 3 to 6 Superpowers ran only its TDD skill: no plan, no
reviewer. Its low cost there is not the cost of its full process, which ran in rounds 1 and 7.

On tasks A and B Superpowers 7.1.0 did better than StackRangers' full workflow. Since v3.9.0, medium tasks
that add no new access rules run in light mode by default, and round 7 used it. No round shows yet that a
workflow catches bugs plain Claude Code misses. No round has measured v3.12.0, its living documents or its
architecture rules: that takes a series of features in the same product, which is the next test. Seven rounds on three tasks are a signal, not proof: the [benchmark kit](benchmark/) has every number and lets you repeat it.

---

## Why StackRangers

- **Understand a system nobody dares to touch.** `/ranger-architecture` measures the code with a script,
  reads it, and writes one document: the patterns in use, the architecture errors, gaps and risks with
  file:line, where new code goes and what is safe to change. `--plan` turns a re-architecture into small
  steps that ship alone and can be reverted, with tests that record today's behavior first. For a new
  system it chooses the pattern that fits and writes the rules.
- **Shortcuts are stopped by a script.** The rules in `docs/architecture.md` (who may use whom, what the
  core may not import) are checked in every build. The violations an old system already has become known
  debt that only shrinks; new ones fail. A change that edits the rules to allow itself is reported.
- **A spec that stays alive.** Every change in behavior leaves what was asked, what was decided and why,
  whatever its size, and updates `docs/behavior/`, one file per capability. A script fails the build
  when the code changed and no spec did.
- **It directs the build, it does not replace the model.** `/ranger-build` sets checkable criteria, lets
  the model build, and calls the role that answers for each part: spec, architecture, tests, code
  review, security, regression, readiness. Small and medium work runs in a light mode: one independent
  reviewer for medium work, a self-review for small work. A finding that breaks your request blocks GO.
- **Regression is part of done.** The whole test suite runs after the last edit, and each fixed bug gets a
  test that failed first.
- **Reviewers that only review.** Eight read-only reviewers (architecture, spec, security, code,
  design, tests, AI evals, repo standards) run in isolated contexts and return short verdicts.
  They never edit code, so the main session stays the single builder.
- **Checks work it did not build.** `/ranger-check 42` reviews a pull request from anyone, or the
  branch another agent left you. It treats the change as untrusted: it never checks it out or runs
  its code, and a script scans it for hidden characters, leaked keys, install scripts and CI traps.
- **Gates in code, not in prose.** The `gate-guard` hook inspects every shell command and every
  edit of the guardrails, in each agent. Deploys, production migrations and permission changes
  need your approval; catastrophic commands (`rm -rf /`, `Remove-Item -Recurse C:\`, `DROP TABLE`,
  disk wipes) are always denied. It fails closed if Python is missing or the policy is broken.
- **"Done" needs a test run.** In Claude Code, a Stop hook checks the session record: if code was edited
  and no test ran after the last edit, the agent is stopped once and told what is missing. It works in
  any session, with or without `/ranger:build`, and alongside other workflow plugins.
- **Failures leave a trace.** The `observability` skill and the reviewers make every error path
  emit a structured event; `/ranger-instrument` audits an existing project.
- **Evals for AI features.** A stdlib-only eval runner with baselines: an AI behavior regression
  blocks the merge, like a failing test.
- **Specs are memory.** A session can die midway; the next one resumes from the spec's progress
  log and the first unchecked criterion.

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

Prefer a copy inside the project (pinned to a release, no plugin)? From your project's root:

```bash
curl -fsSL https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.sh | bash
```

The installer uses one pinned release and checks its commit before it writes anything. Prefer to
read it first? Download it, open it, then run `bash install.sh`.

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
| `/ranger-architecture [folder \| --plan <goal>]` | Reads any project and writes `docs/architecture.md`: patterns, errors, gaps, risks, rules and where new code goes. `--plan` prepares a re-architecture in reversible steps. Changes no product code. |
| `/ranger-build <description>` | Directs a change end to end: criteria → build → review by role → living documents → regression → readiness → stop at the gate. |
| `/ranger-check [PR \| base..head]` | Reviews a finished change before merge, whoever wrote it: your branch, a pull request or another agent's work. Read-only, no setup, ends in GO or NO-GO. |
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
| `ranger-architecture-reader` | `/ranger-architecture` | patterns, errors, gaps and risks with file:line |
| `ranger-architect-reviewer` | large work: the plan before, the finished code after | `BLOCKER / WARN / OK` |
| `ranger-spec-keeper` | large work and `/ranger-check`, when there are specs | what the documents and the code disagree on |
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
| `deploy` | ask | `git push` to `main` or with no explicit branch, force push, `npm publish`, platform deploys on any host (`fly deploy`, `vercel --prod`, `railway up`, `kamal deploy`, `az webapp deploy`, `heroku releases:rollback`) |
| `migration-prod` | ask | migrations against production with any tool: `prisma migrate deploy`, `alembic upgrade`, `flyway migrate`, `liquibase update`, `supabase db push`, `php artisan migrate --force`, `RAILS_ENV=production rails db:migrate` |
| `permissions` | ask | `aws iam`, `gcloud … iam`, `az role assignment create`, `chmod -R`, `chown` |
| `deletion` | deny | `rm -rf /` or `~`, `Remove-Item -Recurse C:\`, `rd /s /q C:\`, `format D:`, `diskutil eraseDisk`, `find / -delete`, `dropdb`, `DROP TABLE`, `TRUNCATE`, deleting a whole hosted project, app or database (`heroku apps:destroy`, `fly apps destroy`, `supabase projects delete`, `neonctl projects delete` …), `gh repo delete`, `terraform destroy` |
| `deletion` | ask | `git clean` (except `-n`), `find … -delete` or `-exec rm`, `git reset --hard`, `git checkout -- .`, `git restore .`, `git stash drop`, `git branch -D`, `git worktree remove --force`, `xargs rm`, `docker compose down -v`, `aws s3 rb` and other cloud deletions (`gcloud`, `az`, `doctl`), `kubectl delete` |
| `infra` | ask | `terraform`/`tofu`/`terragrunt apply`, `kubectl apply`/`scale`/`drain`, `helm upgrade`, `pulumi up`, `cdk deploy` (plans and `--dry-run` stay routine) |
| `data` | ask | `prisma migrate reset`, `rails db:drop`, hosted database resets (`heroku pg:reset`, `supabase db reset --linked`, `neonctl branches reset`), `redis-cli flushall`, SQL that writes through `psql`, `mysql` or `sqlite3` |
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

What each guardrail blocks, asks or lets through, its known limits and the test that proves each
claim are in the [guardrail cards](docs/guardrails/README.md).

---

## How it compares

StackRangers sits in the same space as spec-driven and workflow frameworks for coding agents.
Its focus is **fidelity**: code that stays true to the spec and the architecture, checked by scripts
and read-only reviewers, plus a deterministic gate hook and evals for AI behavior. Use it when a missed bug or an unwanted
deploy costs more than the extra tokens; the [benchmark](#benchmark-where-it-wins-and-where-it-loses)
shows both sides of that trade.

---

## Repository layout

```
.claude-plugin/marketplace.json      # the "stackrangers" marketplace, listing the plugin
claude/              # the payload: the "ranger" plugin, or your project's .claude/ when copied
  .claude-plugin/    # plugin.json
  agents/            # 10 subagents (ranger-*): 8 reviewers, the acceptance tester, the architecture reader
  skills/            # 9 commands (/ranger:*) + 6 methodology skills
                     # (setup/resources/CLAUDE.template.md: the operating contract)
  hooks/             # gate-guard.py + gate-policy.json (patterns)
                     # + stop-guard.py (no finishing with untested code)
                     # + py.sh and run-hook.cmd (Python finders; the gate fails closed)
                     # + hooks.json (plugin hooks)
  settings.json      # copy mode: permission allowlist + hooks
  CHANGELOG.md, VERSION
docs/manual.md       # user manual
scripts/install.sh   # copy-mode installer (install.py: Copilot, Codex, Cursor, Kiro)
benchmark/           # side-by-side test kit and its ledger
tests/               # gate and spec validator tests (CI on Linux, macOS and Windows)
.github/workflows/publish-dist.yml   # publishes claude/ to the dist branch
```

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

[Apache License 2.0](LICENSE). Copyright 2026 MnzAI Labs.
