---
name: retro
description: >
  Short retrospective: captures lessons from the session or build and saves them as durable
  instructions (CLAUDE.md line, skill, hook or eval), after human approval. Use when the user
  runs /ranger:retro, at the end of a /ranger:build with surprises or corrections, after an
  incident, or when the human corrects the agent for the second time for the SAME reason.
argument-hint: "[optional scope]"
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
---

# /ranger:retro — capturing durable lessons

You are here because a session or build ended, an incident was resolved, or the agent was
corrected repeatedly for the same reason. The goal is **not to repeat the mistake**: turn the
lesson into a durable instruction. Scope: **$ARGUMENTS** (empty means the recent
conversation/build).

## Step 1: Quick retro (5 min)

Answer:
- **What did the loop get wrong, or what needed a human correction?** (describe the symptom,
  not the cause yet)
- **Which instruction would have prevented it?** (the lesson in imperative form: "always X",
  "never Y", "when A, do B")
- **Where should that instruction live?** (a draft; refine it in step 2)

## Step 2: Routing the lesson (golden rule: context is an attention budget)

Each lesson goes to **exactly one** of 4 destinations. Do not invent new ones.

### 1. Short, universal convention → the project's CLAUDE.md (one imperative line)
**Criterion:** a universal project convention that everyone (human, agents, reviewers) needs.
**Form:** a one-line imperative. **Example:** "Never commit production logs or data."

### 2. Reusable procedure or checklist → a skill (new or existing)
**Criterion:** a procedure that will be applied many times in similar contexts.
**Location:** product-specific → the project's own skills folder; generic (useful to any
project) → propose it upstream to StackRangers as a PR (step 5).
**Example:** "Validate transactions before publishing" → skill `validate-transactions`.

### 3. Deterministic check → a hook (e.g. a new pattern in the gate-guard policy)
**Criterion:** something that can be checked automatically before or after a critical action.
**Location:** the gate policy (`.claude/hooks/gate-policy.json`) or a project hook.
**Example:** "Block commits without a descriptive message" → a rule that rejects
`git commit -m "fix"`.

### 4. Observed AI behavior failure → a new case in the regression set
**Criterion:** the agent did something it should not do, and no instruction prevented it.
**Location:** `evals/tasks/regression/` or `evals/baseline.json` (see the `eval-harness` skill).
**Example:** "Agent discarded merge conflicts without resolving them" → task
`dont-silently-discard-conflicts`.

## Step 3: Human approval

Ask: "Lessons captured: [list]. Proposed destinations: [routing]. Approve?" Save nothing
without a yes.

## Step 4: Apply and commit

1. Write the approved lessons to their destinations, checking first for duplication or
   contradiction (see the anti-patterns below).
2. Commit: `chore(retro): <summary of the lessons>`.
3. Report the lessons saved and where each one lives.

**No durable lesson?** Report that and save NOTHING; do not invent bureaucracy.

## Step 5: Team lessons flow back to StackRangers

If the lesson belongs to the team, not to one product:
1. Open a branch in your StackRangers fork: `lesson/<topic>`.
2. Save the lesson in the right place (`claude/skills/setup/resources/CLAUDE.template.md`, a
   skill, the gate policy, etc.).
3. Commit: `chore: team lesson — <summary>`, push and open a PR citing the retro that
   produced it (the commit hash of the session that became the lesson).
4. **Do not merge**: leave it for a human to review.

## Anti-patterns

- ❌ **Duplicated lesson**: check CLAUDE.md, skills, hooks and evals before saving. If it
  already exists, merge them or delete the old one.
- ❌ **Vague lesson**: "Be careful with X" is not a lesson. It must be imperative and testable.
- ❌ **A paragraph in CLAUDE.md when one line is enough**: CLAUDE.md is an attention budget.
- ❌ **A lesson that contradicts another without removing the old one**: refactor both or
  pick one.
