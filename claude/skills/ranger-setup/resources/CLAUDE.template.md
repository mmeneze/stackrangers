# CLAUDE.md — How the team operates

> Template from **StackRangers**. `/ranger-setup` (or the installer) copies it to your repo's
> root as `CLAUDE.md` when there is none yet; fill in "What this project is". The team comes
> from the `ranger` plugin (update it with `/plugin update`) or from a copy in `.claude/`
> (update it by running the installer again; its version is in `.claude/VERSION`).

## What this project is
<describe the project in 2-3 lines: what it is, its goal, its main stack>

## How we work: loop engineering
We do not prompt task by task. We define the **goal** and the **loop**, and let the agent run
until a **verifiable stop condition**. The human is not on the leash of the inner cycle; they
step in only at the gates (see below).

**The inner loop (until green):**
1. **Spec & Plan** — for a non-trivial change, draft a short design doc (skill `spec-writing`);
   if it affects structure or technology choices, record an ADR (skill `architecture-design`).
   The `ranger-architect-reviewer` subagent validates the plan/ADR BEFORE implementing. Trivial changes
   skip this.
2. **Implement** — write the change in the main session.
3. **Verify** — run `ranger-test-runner`; in parallel, `ranger-code-reviewer` + `ranger-security-auditor`.
   If the change touches AI behavior, also run `ranger-eval-runner`; if it touches **UI**, also run
   `ranger-design-reviewer`. New error paths follow the `observability` skill (structured events,
   nothing swallowed); `ranger-code-reviewer` checks it.
4. **Fix & repeat** — on a failure, an eval regression or a BLOCKER, fix it and go back to step 3.
   A re-review covers only the delta, and only by the reviewer whose finding was fixed.
5. **Consolidate behavior** — apply the spec's Behavior change section to the behavior map
   (`docs/behavior/`) in the same branch, and run the spec validator until it is clean.
6. **Readiness** — run the `release-readiness` skill: it **iterates** (fixes the spec/code and
   re-verifies) until 100%; it is the verifiable stop condition, not a one-pass report.
7. **STOP at the gate** — the loop stops and prints the next command for the human to paste.

Use `/ranger-build <description>` to start this loop. For an **idea that has no spec yet**, start
with `/ranger-idea <description>`: it produces the PRD (skill `product-discovery`), the reviews and the
spec queue, then stops; each spec in the queue later becomes a `/ranger-build`. Use `/ranger-repo-setup`
to standardize a new repository or audit existing ones against the ecosystem standard.

## AI cost
AI cost (tokens, inference) is a first-class variable cost. An AI feature with no cost ceiling
(budget per call or per eval case) is a BLOCKER.

### Native loops (/goal, /loop, worktrees)
- **Native verifier**: in step 0, `/ranger-build` prints the stop condition as a verifiable goal.
  Paste that exact line as `/goal <condition>` so a fast model judges, every turn, whether the
  condition was met. Headless: `claude -p "/goal <condition>"`.
- **Routines with `/loop`**: recurring tasks run on a time interval, e.g.
  `/loop 24h /ranger-daily-check`. On a usage-capped plan, run the routine by hand once a day.
- **Parallelism**: independent features can run in separate **git worktrees**, one `/ranger-build`
  per worktree; **never** two sessions in the same directory.
- **Continuous improvement**: every repeated correction becomes a durable instruction through
  `/ranger-retro`: lesson → CLAUDE.md (one imperative line), skill, hook or eval. CLAUDE.md stays lean
  (long lessons become skills); team-wide lessons go upstream to StackRangers as a PR citing the retro.

### Cadence and budget (usage-capped plan)
On a capped plan (e.g. Pro) the cost is not money per token, it is **quota** (5h windows plus
a weekly limit). Rules to stay within it without losing the method:
- **One `/ranger-build` per usage window**; no parallel worktrees while the plan is capped.
- **Every goal has a turn ceiling** ("or stop after 20 turns").
- **Reviewers** (`ranger-code-reviewer`, `ranger-security-auditor`, `ranger-design-reviewer`) run **once** over the
  accumulated diff when tests are green, not after every micro-fix. Exception: new auth/payment
  code calls `ranger-security-auditor` right away.
- **`ranger-test-runner` and `ranger-eval-runner` are cheap** (they run commands): use them freely.
- **Ran out of window mid-loop? Stop without worry**: the spec keeps the state (Log +
  checkboxes); the next session resumes from the first unchecked criterion.
- **`/ranger-daily-check`**: by hand, once a day. Scheduled `/loop` and parallelism: once there is revenue.
- **When moving to a bigger plan**: re-pin `model: opus` on the critical reviewers
  (`ranger-architect-reviewer`, `ranger-security-auditor`) and turn on `/loop`. These are
  one-line changes.

## Specs: where they live and their lifecycle
- Specs (design docs) are **saved in `specs/` at this project's root**; the `spec-writing` skill
  creates the folder on first run. One spec per file: `specs/<id>-<repo>-<short-description>.md`
  (see the skill for the full rule, including one file per phase), with frontmatter
  `status: draft | approved | done`. `specs/INDEX.md` lists every spec.
- Lifecycle: `draft` → `approved` (after `ranger-architect-reviewer`) → **`done`**. When a spec's
  execution finishes (readiness GO), `/ranger-build` **moves the file to `specs/done/`** (created if
  missing) and updates its row in `specs/INDEX.md`.
- Architecture ADRs live in `docs/adr/` (skill `architecture-design`).
- **Behavior map:** `docs/behavior/<capability>.md` says what the product does **today**, one
  file per durable capability (specs tell how it got there). It is read before each spec, updated
  in the same PR as the code, and checked by
  `.claude/skills/spec-writing/scripts/validate_specs.py` (readiness, Stop hook, daily check).
- **Template v3 + working memory:** specs follow the v3 template of the `spec-writing` skill
  (a **Behavior change** section, acceptance criteria written as "When …, then …" with their
  declared verification command, and a **progress Log**); v2 specs stay valid. The spec is the memory between sessions: any session, including from a phone or the
  cloud, **resumes from the Log** and the checkboxes, continuing from the first unchecked
  criterion. **One commit per cohesive group of criteria**; a session can die midway without
  losing work.

## Why there is no "Dev agent" or "Architecture agent"
Building is the main session's job: that is where the loop's context lives. Architecture and
planning are METHODOLOGY: they are skills (`spec-writing`, `architecture-design`) that the main
session applies, plus a single verification subagent (`ranger-architect-reviewer`).
Subagents only verify, audit and research; they never build.

## Gate policy (layered approval, non-negotiable)
Approval is **always human**; execution can be the agent's. The decisions and the gates are
still yours; only the **how** changed (approve with one tap instead of running it in a
terminal), not the **whether**. Three layers:

- **Layer 1 — routine, no prompts.** Routine work (working git, tests, lint, build, reading)
  runs uninterrupted through the `settings.json` **allowlist** (`defaultMode: acceptEdits` +
  `permissions.allow`). Auto mode per session is up to the human (safe in a cloud session, where
  the container is the isolation). Run `/fewer-permission-prompts` from time to time so the
  allowlist learns from real use.
- **Layer 2 — decisions: a question in the chat.** Ambiguous architecture (an
  `ranger-architect-reviewer` BLOCKER with more than one defensible way out), scope or policy become a
  **question to the human in the chat**; the loop does not decide them.
- **Layer 3 — gates: one-tap approval, the agent runs it.** Deploy, production migration,
  moving money and permission changes go through: **final report → explicit
  approval in the chat → the agent runs it** with `gate-guard`'s single confirmation
  (`permissionDecision: "ask"`). **The catastrophic stays blocked** (`deny`): `rm -rf` of
  root/home/drive, disk wipes, `DROP`/`TRUNCATE`, `dropdb`, project deletion (and mainnet
  exchange execution with the `trading` preset): you run those by hand.

> **Approval is always human; execution can be the agent's. The how changed, not the whether.**

> **Layer 3 ≠ standing permission:** `ask` approves **one execution at a time** (one tap per
> action); it does not turn on an autonomous mode. Each product still decides, in its own
> `CLAUDE.md`, whether a gate stays `ask` or is downgraded to `deny`: the payload brings the
> default, the product has the final word.
>
> Adjust per product. Example: a trading product keeps its exchange execution layer **outside
> any autonomous loop**, with stop-loss and dead-man's switch living at the exchange level;
> deploying its worker is a deploy gate (`ask`), while signing/executing an order stays `deny`
> (hard manual) in that product's `CLAUDE.md`.

## Engineering principles
- **Spec-driven**; architecture decisions become ADRs.
- **Reversibility**: anything irreversible goes through a gate.
- **Separation of duties**: the main session builds; subagents only verify.
- **Eval-driven for AI**: versioned evals are the behavior's test suite; a regression blocks merge.
- **Failures leave a trace**: every error path either recovers with a structured event or
  re-throws with context (`observability` skill); `/ranger-instrument` audits an existing project.
- **Design is a requirement, not decoration**: interfaces go through `design-excellence` and
  `ranger-design-reviewer` the way code goes through `ranger-code-reviewer`.
- **Standardization is verifiable**: a new repository is born audited, and the standard is
  re-checked with `/ranger-repo-setup audit`, not from memory.

## How the team is loaded
The team lives in `.claude/` (installed from StackRangers). When a session opens in this repo,
including a cloud session from a phone, Claude Code loads the agents, skills, commands and hooks
(`.claude/settings.json`) automatically, and commits go to this repo.
