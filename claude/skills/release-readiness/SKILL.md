---
name: release-readiness
description: >
  Launch readiness review checklist that serves as the loop's VERIFIABLE STOP CONDITION before
  any deploy. Use whenever the user talks about "ship", "deploy", "release", "go live",
  "launch", or at the end of any /ranger:build, even if no review is explicitly requested. It
  ALWAYS ends by requiring human approval; it never deploys.
---

# Release readiness review

## Build checkpoint
For S/M or an explicit no-deploy request (including L), use exactly six lines.
Record actual results, never assume "none". Missing evidence or failures mean NO-GO.
Full readiness is mandatory before any deploy and for L unless deployment is excluded.

```
Tests: <full suite command and counts; for each bug fixed, the test that failed first>
Lint: <result or justified N/A>
Reviews: <verdicts; no open BLOCKER; findings not fixed: n>
Rollback: revert <commits and any recovery steps>
Migrations: <none or plan>
Secrets: <none or handling verified> | GO or NO-GO
```

The suite ran **whole**, after the last edit. If it could not, or a fixed bug has no test that failed
first, the line says why and the user decides: it is NO-GO until then.

Never GO with a known violation of the request, whatever severity the reviewer gave it.
Short GO covers the build only. For standalone releases and deployment use the full checklist below.

## Full review

This skill is the loop's **oracle** and runs **in a cycle, not in a single pass**. The agent
may only declare a change "ready to ship" when **all** items below are satisfied. While any
item is in FAIL, the loop goes back, fixes and re-verifies: there is no deploy while any item
is red. This holds both inside `/ranger:build` (Option A) and when the skill is invoked on its own
(Option B): in both, on a FAIL the skill **drives the loop back** until GO, instead of just
reporting NO-GO and stopping.

## Checklist (all required)
- [ ] **Green tests** — the whole suite passes after the last edit (run it through
      `ranger-test-runner`); no skipped tests without justification; each fixed bug has a test that
      failed before the fix.
- [ ] **Green evals** (when the change touches AI) — `run_evals.py` with no regression in the
      regression set; **baseline intact** (not updated without human approval). Run it through
      `ranger-eval-runner`.
- [ ] **No BLOCKER** — `ranger-code-reviewer` and `ranger-security-auditor` returned with no open BLOCKER,
      and no open finding breaks a prohibition or criterion of the request.
- [ ] **Specs and behavior map valid** — `validate_specs.py --spec <active spec>` exits 0 with
      no S8 warning left, and the Behavior change section is consolidated into
      `docs/behavior/` (or the spec sets `no_behavior_change: true`). N/A when the change has
      no spec (trivial).
- [ ] **Architecture holds** — `architecture.py check --base <base>` exits 0, or a person approved each
      LOOSENED line, and `ranger-architect-reviewer` has no BLOCKER on the finished diff. N/A when the
      project has no `docs/architecture.md`.
- [ ] **Rollback tested** — a way back exists and was checked (reversible migration,
      tag/commit to return to, or a feature flag to turn it off).
- [ ] **Observability** — the spec's Observability section is implemented: each new error path
      emits its event (`observability` skill), at least one test proves it, and a failure in
      production can be found by its event name or correlation id.
- [ ] **Feature flag** when applicable — a risky change ships turned off by default.
- [ ] **Secrets and config** — the required environment variables are documented and present
      at the destination; nothing sensitive in the diff.
- [ ] **Blast radius assessed** — what breaks in the worst case and who is affected is clear.
- [ ] **Kill switch** (when applicable, e.g. a job that acts on an external system) — confirmed
      active and enforced outside the process it stops.

## Reuse the evidence (token savings)
If an item was already verified **on the current HEAD** within this loop (e.g. `ranger-test-runner`
green and reviewers without a BLOCKER after the last commit), mark it PASS citing that
evidence from the transcript, without running it again. Only re-verify what changed since the
last verification. The honesty rule still holds: PASS requires visible evidence, from now or
from before, on the same HEAD.

## Loop until 100% (required)
While **any** item is in FAIL:
1. **Classify the cause** of each FAIL:
   - wrong/incomplete scope, design or acceptance criterion → go back to the **spec** in
     `specs/`, adjust it (keep `status: draft`/`approved`) and record what changed;
   - implementation or test bug → fix the **code**;
   - eval regression → adjust and re-measure with `ranger-eval-runner`.
2. **Re-run only what the fix affects**: implement, run `ranger-test-runner` and, in delta mode, only
   the reviewer (`ranger-code-reviewer`, `ranger-security-auditor`, `ranger-eval-runner`) whose area the fix touched.
3. **Run this checklist again.**

Repeat the cycle until all items are PASS/N/A. Do not move on to the gate with an item in
FAIL, however confident you are. If an item stays stuck after a few iterations without
converging, stop and ask the human for help, describing the item and what you already tried.

## Output (on every pass)
Produce a short report with each item's state (PASS / FAIL / N/A) and the decision:

```
READINESS: GO | NO-GO
Items in FAIL: <list or "none">
Next action: <if NO-GO, what will be adjusted and which step the loop goes back to; if GO, human gate>
```

If `NO-GO`, run the **Loop until 100%** above and run it again. Only emit `GO` when it is
really 100% (no item in FAIL).

## Human gate (non-negotiable)
If `READINESS: GO`, **STOP**. Do not run the deploy. Print exactly the command the human should
paste to deploy by hand, and wait. The deploy, the production migration and any irreversible
action are always a human decision; this skill never runs them.
