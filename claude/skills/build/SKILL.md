---
name: build
description: Builds a feature end to end — you describe it, the agent plans, implements, tests and reviews it until green, then stops at the human gate (deploy approval).
argument-hint: "[--light|--full] <feature description>"
allowed-tools: Read, Write, Edit, Bash, Grep, Glob, Task
disable-model-invocation: true
---

You will deliver the feature: **$ARGUMENTS**

A leading `--light` or `--full` in the arguments is a mode flag, not part of the feature.

Work in a loop, without asking me for approval at each step of the inner cycle. Stop only at
the final gate or if you hit a BLOCKER you cannot resolve.

## Step 0 — Triage and goal
Print `Size: M — <reason>` with the actual class and a one-line reason before any work.
Use the highest matching risk. Escalate and run missing checks if scope grows.

- **L** — architecture, data model or migration, auth change, payments, new external integration
  or ambiguity. Clarify ambiguous scope or gate policy before dependent work.
- **M** — multiple modules or a new endpoint/MCP tool reusing existing auth.
  Example: `Size: M — a new export endpoint reuses the existing read scope.`
- **S** — one module, no new table, service, integration, exposed surface or auth change.
  Default unmatched work to L.

| Stage | S | M | L |
|---|---|---|---|
| Explore | direct reads | foreground | foreground |
| Spec if missing | ≤15 lines | short | full + ADR for architecture |
| Architect reviewer | skip | skip | yes |
| Acceptance tester | main TDD | capped | capped |
| Test runner | main | optional | yes |
| Code review | combined once | combined once | dedicated |
| Security | combined for network input | combined | dedicated |
| Behavior map + validator | existing capability map only | yes | yes |
| Readiness | short | short | full unless no deploy |

Auth, secrets or payments always require a dedicated security audit. Actual deployment
always requires full readiness and explicit human approval.

Then print `Mode: light` or `Mode: full` with the reason, and follow **Light mode** below
when it is light.

## Light mode
For small and medium work with clear requirements. Same quality bar (tests first, one
review, final test gate), without the ceremony around it.

- **When.** S and M run light by default. A new endpoint or MCP tool is still light when it
  reuses an existing auth check or scope unchanged. L, auth changes, secrets, payments,
  migrations, deploys, a new external integration or a surface that is public or needs new
  access rules never run light, not even with `--light`: print `Mode: full — <reason>` and
  follow the table. `--full` turns light off. `--light` changes nothing here: it only states the
  default. Work that resumes an existing spec or changes an existing capability map runs full.
- **No spec file.** Do not write, archive or index a spec; skip behavior maps and the spec
  validator. Print the acceptance criteria as `AC-1: When …, then … — check: <command>` in
  the goal (supplied criteria verbatim). The transcript is the record.
- **No subagents, except one reviewer for M.** No Explore, acceptance tester or test runner.
  Read only the files you change and their nearest tests.
- **Tests first.** Per AC, write at most two failing tests (plus one boundary case per data
  rule), see them fail for the right reason, then implement. Reuse existing test helpers.
- **One review.** Once green, commit. Then:
  - **S**: read `git diff <base>..HEAD` once in the main session and check it against the
    request and `reviewers/combined.md` (next to this skill). Print its verdict block.
  - **M**: one independent reviewer, as in **Independent review** below. The author does not
    review M work alone.
  - Settle the findings (**Findings against the request**, below). Fix, rerun the area's tests,
    no second review.
- **Final gate (mandatory).** Run the project's full test command once and lint if the project
  has it, in the foreground with the output visible (see **Cost rules**), then print the
  six-line readiness block below. Any failure is NO-GO. Light mode never deploys: deployment
  always goes through the full flow.
- **Escalate** to full (and say so) the moment scope hits a full-mode trigger above. Keep
  the tests already written; then create the spec from the printed ACs.
- **Commit** once green, or per cohesive group of ACs if the work spans several steps.
- **Goal**: `AC-1..n pass with visible checks; <test command> exits 0; the review has no open
  BLOCKER; readiness GO; or stop after 15 turns.`
- **Report**: changes, AC state with evidence, review verdict, **Not fixed**, readiness,
  rollback, and **How the team reasoned** (main session, the M reviewer, skills actually used).

## Goal
Before starting the loop, write and **PRINT** the stop condition as a verifiable goal,
derived from the spec's acceptance criteria (if the spec does not exist yet, derive it from
the request and refine it in step 1). Use this template:

> All acceptance criteria in `specs/<file>` are checked [x]; `<project test command>` exits 0;
> required reviewers have no BLOCKER; release-readiness returned GO; or stop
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

## Independent review
One foreground general-purpose agent (review-combined) for S and M in full mode and M in light
mode. Outside the repository, save `git diff <base>..HEAD` as `review.diff` and the user's
request, word for word, as `request.md`. Give the agent only those two paths and the path of
`reviewers/combined.md`: not your summary, your doubts or the result you expect. Do not print
the diff in the main session. If the host has no agents, do it as a separate pass that starts
by rereading the request.

## Findings against the request
A reviewer's label is not the last word. Before readiness, in every mode and size:
1. Compare each finding, whatever its severity, with every prohibition and criterion of the
   request. If the finding means one of them is broken, even in one case or through code that
   already existed, it is a **BLOCKER**: fix it.
2. A fix must not break another rule of the request or change behavior nobody asked to change.
3. Never declare GO with a known violation of the request. If you cannot fix it, it is NO-GO
   and you say why.
4. The report has a **Not fixed** list: every finding left open, one line each with the reason,
   or `none`. Mentioning a violation there does not make it acceptable.

## Cost rules
- No background agents, including Explore. Follow only the selected column. For M/L,
  wait for one read-only Explore summary (paths, conventions, commands, nearest tests)
  before reading only the missing ranges. Never duplicate exploration.
- Default to Edit. For CRLF reread the exact lines and retry Edit. No Python or shell
  heredoc edits except mechanical changes across more than five files.
- Never read the plugin's SKILL.md files, templates or validator source during a build
  (exception: `behavior-template.md`, when step 5 creates a map).
  Invoke skills by name and pass resources by path. Never write ~/.claude/.../memory.
  Durable lessons require approval through `/ranger:retro`.
- Run tests, lint and other checks in the foreground, with the longest timeout the tool
  allows for slow suites. Never end a turn to wait for a background command: a headless run
  stops there, unfinished. If a check outlasts the timeout, run it in the background and poll
  its output in the same turn until it exits.
- Batch related calls. Test the criterion file at each step, the domain suite once at
  the end and the full suite only across domains. Recheck failures after fixes.
  Before compaction save progress and commit cohesive work.

## Loop
1. **Plan.** Record the base commit before changes. Resume an existing spec from its first unchecked AC and Progress log. Otherwise, for
**any size**, numbered rules with "Done when" or acceptance criteria are the spec.
Save the request verbatim in `specs/<id>.md` (use the project's full file id, e.g.
`004-app-csv-export`). Add minimal frontmatter (id, repo, theme, title, status, created,
spec_version: 3), extract a separate checklist with checks, and keep the original text
unchanged inside a backtick fence longer than any in the request (minimum three).
Keep extracted ACs outside it as `- [ ] AC-1: When …, then … — check: <command>`.
No rewritten request, rationale or alternatives. Include required Behavior
change metadata where applicable. This takes precedence over the full template.
   For new specs without supplied criteria use the table and spec-writing. Read affected
   maps only when selected. L: run ranger-architect-reviewer before implementation,
   using architecture-design for an ADR if needed. Resolve blockers first.
   M/L: dispatch ranger-acceptance-tester with the spec path and test conventions only.
   Require failing tests for the right reasons. Return disputed tests to the spec,
   never delete or weaken them. S: write those tests in the main session.
2. **Implement** — implement in the main session, following the project's conventions.
   **Incremental (one criterion at a time):** work through the spec's acceptance criteria one
   by one. After each AC-n is verified with its declared `check`, **mark it `[x]`** and update
   the **Progress log**. Make an **incremental commit** for each cohesive group of criteria (not
   for each AC: every commit costs loop turns), carrying the `[x]` marks and the log with it,
   and always before a long step (reviewers, readiness). That way, if the session dies midway,
   the next one resumes from the first unchecked item.
3. **Verify.** Follow the test budget above with ranger-test-runner as selected.
   Once green, save `git diff <base>..HEAD > <tmp>/review.diff` and record HEAD.
   S/M: one reviewer, as in **Independent review** above. No parallel code or
   security reviewer except the mandatory sensitive-change audit above.
   L: send the diff and the user's request, word for word, to ranger-code-reviewer and
   ranger-security-auditor together in the foreground, plus ranger-design-reviewer for UI. Audit auth or payment
   changes immediately. For AI behavior run ranger-eval-runner. If a named reviewer
   is unavailable use a general agent with the corresponding review instructions,
   or a separate main-session pass if there are no agents.
4. **Fix.** Settle the findings (**Findings against the request** above). Failures,
   regressions or BLOCKERs stop progression. Fix, retest and
   inspect only the delta since reviewed HEAD. In S/M verify fixes locally without
   another review call unless risk escalates. In L recall only affected reviewers.
5. **Consolidate.** Skip this step and archive validation for S without an existing
   capability map. Otherwise apply the spec's Behavior change section to the behavior map,
   in this same branch: the first Added item of a capability creates its file from
   `behavior-template.md`; an Added `B-new` gets the file's next number (write it back in the
   spec); each behavior is a heading, `### B-1: <short name>`, with its MUST / MUST NOT / MAY
   rule below; Changed edits that `B-n`; Removed deletes it (the number stays vacant). Add the spec
   id to `specs:` and set `updated:`. Run `bash "${CLAUDE_PLUGIN_ROOT}/hooks/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/spec-writing/scripts/validate_specs.py"` first if the plugin root is set and the file exists. Only for copy installs use `bash .claude/hooks/py.sh .claude/skills/spec-writing/scripts/validate_specs.py` instead (in PowerShell without bash: `./.claude/hooks/run-hook.cmd` with the same script). The launcher picks a working Python (python3, python, py -3), so never call `python3` directly: on Windows it is often the Microsoft Store shortcut. Use the first existing path, with `--root . --spec <file>` for one spec. Never retry a failed check via another path.
   Resolve errors and consolidation warnings. For no_behavior_change: true skip map
   edits only. Commit the map in the satellite and the spec in the hub when split.
6. **Readiness.** For S/M or an explicit no-deploy request (including L), use exactly six lines.
Record actual results, never assume "none". Missing evidence or failures mean NO-GO.
Full readiness is mandatory before any deploy and for L unless deployment is excluded.

```
Tests: <command and counts>
Lint: <result or justified N/A>
Reviews: <verdicts; no open BLOCKER; findings not fixed: n>
Rollback: revert <commits and any recovery steps>
Migrations: <none or plan>
Secrets: <none or handling verified> | GO or NO-GO
```

   For full checks invoke release-readiness. On NO-GO return to plan for scope or
   design issues, otherwise fix and verify again. Never declare success without
   visible evidence for every Step 0 condition. Report unresolved blockers at the cap.

## Stop
Light mode stops at its own report above. On GO archive the spec under `specs/done/`, set status to done and update an existing
INDEX. Where validation applies rerun the same validator without --spec. Errors reopen
the loop. For surprises or corrections propose `/ranger:retro`, saving only if approved.

Report changes, AC state and Progress log, spec path, verdicts, **Not fixed**, readiness, rollback and
any approved lesson. Ask "Do you approve the deploy?" before the closing block only
when deployment is in scope. After explicit chat approval and full GO, run the deploy
through gate-guard confirmation, check health and roll back on failure. Never deploy
on a reservation or without approval. Irreversible deletion stays blocked.

End every build report (including blockers) with **How the team reasoned** as the
heading of the last block. At most 12 lines including the heading, ≤120 characters
each. One bullet per actual agent and skill, plus the main session. Combine repeated
calls by role. Use the short verdicts, omit skipped work and add nothing afterwards.
Format: `- <role> <action verb>: <observable reason or finding> — <verdict>.`
