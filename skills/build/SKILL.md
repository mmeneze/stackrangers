---
name: build
description: Directs a feature or fix end to end — criteria first, the main session builds it, each role checks its part, and it stops at the human gate (deploy approval).
argument-hint: "[--light|--full] <feature description>"
allowed-tools: Read, Write, Edit, Bash, Grep, Glob, Task
disable-model-invocation: true
---

You will deliver: **$ARGUMENTS**

A leading `--light` or `--full` is a mode flag, not part of the request.

You build it your own way. This skill does not teach you to code: it says **who answers for what**
and **what must be proven** before you call it done. Work without asking for approval at each step.
Stop only at the final gate, or at a BLOCKER you cannot resolve.

## 1. Size and mode
Before any work print `Size: M — <reason>` and `Mode: light` or `Mode: full`. Use the highest risk that
matches; if the scope grows, say so, move to the new column and keep the work.

- **L**: architecture, data model or migrations, auth changes, secrets, payments, deploys, a new external
  integration, a surface that is public or needs new access rules, or a request you find ambiguous (ask
  first). Unmatched work is L.
- **M**: several modules, or a new endpoint or tool that reuses an existing auth check or scope unchanged.
- **S**: one module, nothing new exposed. Text, comments or formatting alone need no spec and no review.

S and M run light by default. `--full` sends them through the L column. `--light` never applies to L.

## 2. Who answers for what
| Responsibility | S | M | L |
|---|---|---|---|
| **Spec**: criteria, decisions, living docs | you, short spec | you, short spec | you, full spec; `ranger-spec-keeper` checks |
| **Architecture**: pattern, boundaries | rules script | rules script and the reviewer | `ranger-architect-reviewer`, on the plan and on the finished diff |
| **Tests that fail first** | you | you | `ranger-acceptance-tester`, blind |
| **Code review** | you, with `reviewers/combined.md` | one independent reviewer | `ranger-code-reviewer` |
| **Security** | same review | same reviewer | `ranger-security-auditor` |
| **UI / AI behavior** | same review | same reviewer | `ranger-design-reviewer` / `ranger-eval-runner` |
| **Regression** | full suite | full suite | full suite, `ranger-test-runner` |
| **Readiness** | six lines | six lines | `release-readiness`; six lines when nothing is deployed |

Agents run in the foreground, once, and never edit code. Send the ones of a step together. Without
agents, do each one's instructions as a separate pass that starts by rereading the request.

## 3. Goal
Print the stop condition, provable **from the transcript**:

> Every criterion in `specs/<file>` is [x]; `<full test command>` exits 0; the architecture check passes;
> no reviewer has an open BLOCKER; readiness is GO; or stop after N turns.

N is 15 in light mode, 30 in full (20 on a usage-limited plan). Tell the user they can paste it as
`/goal <condition>`. Never claim a result whose run is not visible.

## 4. The loop
1. **Specify.** Record the base commit. Resume an existing spec from its first unchecked criterion.
   Otherwise read `docs/architecture.md` and the behavior files the change touches, then write the spec
   with `spec-writing` (short form for S and M). Criteria the user supplied stay word for word. L: the
   architect reviews the plan, with an ADR when the structure changes, before any code.
2. **Prove it is missing.** Each criterion gets a test that fails for the right reason. **Each bug gets a
   test that fails because of the bug, before the fix.** A disputed test goes back to the spec; never
   weaken or delete it.
3. **Build** in the main session, inside the boundaries of `docs/architecture.md`. If the change does
   not fit them, stop bending it: change the rule through an ADR a person approves. Mark a criterion [x]
   when its check passes. Commit each cohesive group, always before a review.
4. **Review.** Save `git diff <base>..HEAD` as `review.diff` and the request, word for word, as
   `request.md`, outside the repository. Then run the roles of your column (**Independent review**).
5. **Settle** the findings (section 5). Fix, test again and recheck only what changed; no second review
   unless the risk went up.
6. **Consolidate.** Bring the living documents up to date in this same branch: the behavior files, the
   spec's Decisions, and `docs/architecture.md` when a module, boundary, integration or finding changed.
   Set the spec to `done`, move it to `specs/done/` and update `specs/INDEX.md` if it exists. Then run
   both scripts with the launcher; an error returns you to the step that owns it:
   - `validate_specs.py --root . --changed <base>`
   - `architecture.py check --base <base>` (exit 3 means there are no rules yet: suggest
     `/ranger:architecture` in the report and go on). LOOSENED needs the user's approval.
7. **Regression.** Run the **whole** test suite once, after the last edit, plus lint if the project has it.
   Too slow or impossible here? Say why and what ran instead, and let the user decide: it is NO-GO
   until they do.
8. **Readiness.** For S, M or no deploy, print exactly these six lines with real results. Before any
   deploy use the full `release-readiness`. Missing evidence is NO-GO.

```
Tests: <full suite command and counts; for each bug fixed, the test that failed first>
Lint: <result or justified N/A>
Reviews: <verdicts; no open BLOCKER; findings not fixed: n>
Rollback: revert <commits and any recovery steps>
Migrations: <none or plan>
Secrets: <none or handling verified> | GO or NO-GO
```

**Launcher.** Plugin: `bash "${CLAUDE_PLUGIN_ROOT}/hooks/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/spec-writing/scripts/validate_specs.py"`
and the same with `skills/architecture/scripts/architecture.py`. Copy: `bash .claude/hooks/py.sh .claude/skills/spec-writing/scripts/validate_specs.py`
(PowerShell without bash: `./.claude/hooks/run-hook.cmd`). Never call Python directly, and never retry a
failed check through another path.

**Independent review.** One foreground agent for M (a general-purpose one, or the roles of the L column).
It gets only the paths of `review.diff`, `request.md`, the spec, `docs/architecture.md` and its
instructions (`reviewers/combined.md` for M): not your summary, your doubts or the result you expect.

**Run checks in the foreground** with the longest timeout allowed. A turn that ends while a check runs in
the background stops a headless session; if you must, poll it in the same turn.

## 5. Findings against the request
In every mode and size, whatever severity the reviewer gave:
1. A finding that breaks a prohibition or criterion of the request, a rule of `docs/architecture.md` or a
   behavior the spec did not change is a **BLOCKER**: fix it.
2. A fix must not break another rule or change behavior nobody asked to change.
3. Never declare GO with a known violation of the request. If you cannot fix it, it is NO-GO and you
   say why.
4. The report has a **Not fixed** list: every finding left open, one line each with the reason, or `none`.

## 6. Stop
Report the changes, criteria with evidence, documents updated, verdicts, **Not fixed**, readiness and
rollback. Propose `/ranger:retro` if something surprised you.

Deploy only when it is in scope: ask "Do you approve the deploy?", wait for an explicit yes, run it
through the gate, check health and roll back on failure.

End with **How the team reasoned**: at most 12 lines of 120 characters, one per role that really ran,
`- <role> <action verb>: <observable reason or finding> — <verdict>.`
