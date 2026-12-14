---
name: build
description: Builds a feature end to end — you describe it, the agent plans, implements, tests and reviews it until green, then stops at the human gate (deploy approval).
argument-hint: <feature description>
allowed-tools: Read, Write, Edit, Bash, Grep, Glob, Task
disable-model-invocation: true
---

You will deliver the feature: **$ARGUMENTS**

Work in a loop, without asking me for approval at each step of the inner cycle. Stop only at
the final gate or if you hit a BLOCKER you cannot resolve.

## Step 0 — Declare the goal (stop condition)
Before starting the loop, write and **PRINT** the stop condition as a verifiable goal,
derived from the spec's acceptance criteria (if the spec does not exist yet, derive it from
the request and refine it in step 1). Use this template:

> All acceptance criteria in `specs/<file>` are checked [x]; `<project test command>` exits 0;
> ranger-code-reviewer and ranger-security-auditor have no BLOCKER; release-readiness returned GO; or stop
> after N turns.

Default N: **30**; on a usage-limited plan, **20**. The turn cap is the loop's cost brake.
4000 characters at most.

Tell the human: if the session supports `/goal` (Claude Code v2.1.139+), they can paste
exactly that line as `/goal <condition>` to turn on the native checker (a fast model judges,
after each turn and by reading the transcript, whether the condition was met). Otherwise the
loop runs on self-discipline, as described below. In headless mode, the equivalent command is
`claude -p "/goal <condition>"`.

**Goal honesty rule**: the condition must be provable **from the transcript**. Always run the
check (tests, readiness) and leave its output visible before declaring yourself done. Never
claim a criterion passed without the evidence of its execution in the transcript.

**Reviewers in other coding agents**: each `ranger-*` reviewer below is a subagent. If your tool
has no subagent with that name, start a general-purpose subagent with the instructions in
`reviewers/<name>.md` next to this skill (or, with no subagents at all, do that review yourself
in a separate pass), and hand it the diff as a file (`git diff > <tmp>/review.diff`), not pasted.

## Cost rules (the loop's budget)
The main session is where the money goes: every call re-reads the whole context, and the
context only grows. So:
- **Explore through a subagent.** Do not grep and read your way through the codebase in the
  main session. Start one read-only Explore subagent with the task and ask for a summary of at
  most 40 lines: files to change, patterns to follow, the test command and the nearest
  existing tests. Then read only the line ranges you will edit (`Read` with offset/limit),
  never a whole large file.
- **Fewer, bigger calls.** Chain related shell commands in one call; run only the tests of
  the changed area while building (`test:changed`, a single file or a domain) and the full
  suite once, when the work is green.
- **Think proportionally.** Plan and design carefully; for a mechanical edit that follows the
  spec, just make it. Do not re-derive decisions the spec already records.
- **Verification runs in the foreground and in parallel.** Send the verifier subagents of a
  step in ONE message and wait for all of them. **Never run a reviewer in the background**:
  its late result wakes the main session again at full context size, which costs more than
  the review itself.
- **Compact before the long steps.** If the context passes about 250k tokens (or the host
  shows it is near the limit), save the state in the spec's Progress log, commit, and continue
  from a compacted or fresh session before reviewers and readiness.

## Loop
1. **Spec & Plan** — use the Explore subagent (see Cost rules) to gather context. Read the behavior map
   files (`docs/behavior/<capability>.md`) of the capabilities the change touches. For a
   non-trivial change, draft and **save** a design doc in the project's `specs/`, in the v3
   template (the `spec-writing` skill handles the file and creates `specs/` if missing) and, if it affects architecture, an ADR
   (`architecture-design` skill). Run the `ranger-architect-reviewer` subagent on the plan/ADR; if it
   returns a BLOCKER, adjust the design before implementing. **Then, for any change that
   decides what data is kept, grouped, filtered, scored or shown, run `ranger-acceptance-tester`
   with only the spec path** (it must not read the implementation): it writes tests from the
   spec, including mixed populations, empty, single item and extremes, which fail until the
   feature exists. Implementing means making them pass; a test you think is wrong goes back to
   the spec, never deleted. If the feature is ambiguous or
   touches the CLAUDE.md gate policy, stop and ask me.
   **Resuming:** if a spec for this work already exists in `specs/`, **RESUME IT**: read the
   Progress log and the checkboxes and continue from the first unchecked criterion; **never**
   create another spec or start over.
2. **Implement** — implement in the main session, following the project's conventions.
   **Incremental (one criterion at a time):** work through the spec's acceptance criteria one
   by one. After each AC-n is verified with its declared `check`, **mark it `[x]`** and update
   the **Progress log**. Make an **incremental commit** for each cohesive group of criteria (not
   for each AC: every commit costs loop turns), carrying the `[x]` marks and the log with it,
   and always before a long step (reviewers, readiness). That way, if the session dies midway,
   the next one resumes from the first unchecked item.
3. **Verify** — run the `ranger-test-runner` subagent on every cycle (it is cheap). `ranger-code-reviewer`
   and `ranger-security-auditor` (and `ranger-design-reviewer`, if there is UI) run **once on the accumulated
   diff when the suite is green**, not on every micro-fix, **in a single message, in the
   foreground** (never in the background). Hand each one the diff as a file and ask for its
   report in the required short format. Note the reviewed commit.
   **Economical re-review:** after fixing findings, call again **only the reviewer whose
   finding was fixed**, in delta mode (pass the reviewed commit and the list of findings; it
   reviews only `git diff <commit>..HEAD`). A reviewer that returned `OK` only runs again if the
   fix touches its area (e.g. auth, input or secrets for the `ranger-security-auditor`). Exception: new
   auth/payment code calls the `ranger-security-auditor` immediately. If the change touches AI
   behavior, also run `ranger-eval-runner`.
4. **Fix & repeat** — if a test fails, an eval regresses or there is any BLOCKER, fix it and
   go back to step 3. Only move on when everything is green and there is no BLOCKER.
5. **Consolidate behavior** — apply the spec's Behavior change section to the behavior map,
   in this same branch: the first Added item of a capability creates its file from
   `behavior-template.md`; an Added `B-new` gets the file's next number (write it back in the
   spec); Changed edits that `B-n`; Removed deletes it (the number stays vacant). Add the spec
   id to `specs:` and set `updated:`. Then run
   `python3 .claude/skills/spec-writing/scripts/validate_specs.py --spec <spec file>` and fix
   until it exits 0 (warnings about the spec not being consolidated must be gone too). Commit
   `docs(<slug>): consolidate behavior`. In a satellite, the map is committed in the satellite
   and the spec in the hub. A spec with `no_behavior_change: true` skips this step and says so.
6. **Readiness** — apply the `release-readiness` skill. This is the verifiable stop condition
   and it is **not one-shot**: if it returns NO-GO, the loop does NOT stop. Classify the cause
   and go back to the right step: spec (step 1) if the problem is scope/design/acceptance
   criteria; otherwise Implement (2) / Verify (3). Fix it, update the spec in `specs/` when the
   scope changes, and run readiness again. Repeat until a real GO (all items PASS/N/A).
7. **Real confirmation** — before declaring it done, check the goal declared in step 0 item by
   item, with the evidence visible in the transcript, and honestly ask yourself whether the
   feature does what was asked in **$ARGUMENTS**. If not, go back into the loop. Do not stop early.

## Stop
When `release-readiness` returns **GO** (100%, no item in FAIL):
1. **Archive the spec** — move the executed spec file from `specs/` to `specs/done/` (create
   `specs/done/` if it does not exist) and set `status: done` in its frontmatter. If
   `specs/INDEX.md` exists (`spec-writing` skill), update that spec's row to `status: done`.
   Then run `validate_specs.py` with no `--spec` at the root that holds the spec; an ERROR sends
   the loop back.
2. **Quick retro** — if there was a human correction or a surprise in the loop, apply the
   `retrospective` skill and capture the lessons (CLAUDE.md, skill, hook or eval). Include the
   saved lesson and where it lives in the final summary. With no correction and no surprise,
   skip it and say so.
3. **Final report** — print, in a single block:
   - a summary of what was done and of the diff, **including the checkbox state (all `[x]`)
     and the spec's Progress log**;
   - the spec's path, now in `specs/done/`;
   - each reviewer's verdict;
   - the **rollback plan**;
   - the durable lesson captured in the retro (if any) and where it lives.
   Then **ASK explicitly**: "Do you approve the deploy?".
4. **Post-approval deploy** — with **EXPLICIT** approval in the chat, **run the deploy
   yourself**; the `gate-guard` will show the exact command as a single confirmation (approve
   it in the app). Without explicit approval, or with any reservation, **DO NOT run it** and wait.
5. **Post-deploy** — check health (logs/healthcheck), report the result and, if anything
   fails, run the report's **rollback plan** and say so.

**Decisions and ambiguity** are QUESTIONS to the human in the chat: an architecture BLOCKER
with more than one defensible way out, or scope/policy ambiguity. While waiting, the loop
continues on independent items if there are any; otherwise it pauses.

> Only the catastrophic (irreversible deletion) stays blocked (`deny`) for you to run by hand;
> see the layered gate policy in CLAUDE.md.
