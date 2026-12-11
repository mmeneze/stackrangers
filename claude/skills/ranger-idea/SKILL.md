---
name: ranger-idea
description: From idea to an executable plan — PRD, architecture review and a queue of specs ready for /ranger-build.
argument-hint: <idea description>
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, Task
disable-model-invocation: true
---

You will turn this idea into an executable plan: **$ARGUMENTS**

**This command does NOT implement anything**: it produces the PRD, the reviews and the spec
queue, and stops. Implementation happens later, spec by spec, through `/ranger-build`.

## Steps

1. **Discovery** — apply the `product-discovery` skill to **$ARGUMENTS**: problem/persona,
   value proposition, MVP cut, metrics and spec queue. Save the PRD to `specs/PRD-<slug>.md`.
   **If there are validation questions, STOP and ask the human** before moving on; do not make
   up the answers.
2. **Architecture review** — run the `ranger-architect-reviewer` subagent on the PRD (stack,
   feasibility, risks). **BLOCKER ⇒ go back to step 1**, adjust the PRD and review again.
3. **Extra reviews (optional)** — if the project defines other PRD reviewers in
   `.claude/agents/` (e.g. a business or compliance reviewer), run them too. **BLOCKER ⇒ go
   back to step 1**, adjust the PRD and review again.
4. **Spec queue** — generate the MVP specs with the `spec-writing` skill (template v2,
   checkable criteria), numbered by dependency, in `specs/`.
5. **STOP** and print:
   - the PRD path and a one-screen summary;
   - each reviewer's verdict;
   - the ordered spec queue;
   - the suggested next command: `/ranger-build <first spec in the queue>`.

Do not implement code, do not create a feature branch, do not deploy: this command ends at
the plan.
