---
name: retrospective
description: |
  Short retrospective: captures lessons from the session/build and saves them as durable
  instructions (CLAUDE.md, skill, hook or eval). Use at the end of every /ranger-build, after an
  incident, or when the human corrects the agent for the second time for the SAME reason,
  even without an explicit request.
trigger: none
---

# Retrospective: capturing durable lessons

You are here because a session/build ended, an incident was resolved, or the agent was
corrected repeatedly for the same reason. The goal is **not to repeat the mistake**: turn the
lesson into a durable instruction.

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
**Criterion:** the lesson is a universal project convention that everyone (human + agents +
reviewers) needs to know.
**Form:** a one-line imperative.
**Example:** "Never commit production logs or data."

### 2. Reusable procedure/checklist → a skill (new or existing)
**Criterion:** it is a procedure that will be applied many times in similar contexts.
**Location:**
- If it is product-specific: `claude/skills/<product>/`
- If it is generic (useful to any project): propose it upstream to StackRangers as a PR
**Form:** a skill with questions, checks, or a structured step-by-step.
**Example:** "Validate transactions before publishing" → skill `validate-transactions`

### 3. Deterministic check → a hook (e.g. a new pattern in the gate-guard)
**Criterion:** it is something that can be checked automatically before/after critical actions.
**Location:** `claude/settings.json` (gates + hook logic)
**Form:** a gate rule or a precondition.
**Example:** "Block commits without a descriptive message" → a gate that rejects `git commit -m "fix"`

### 4. Observed AI behavior failure → a new case in the regression set
**Criterion:** the agent did something it should not do, and no instruction prevented it (AI
threshold).
**Location:** `evals/tasks/regression/` or `evals/baseline.json`
**Form:** a regression task with input (context) and expected output (what the AI should do).
**Example:** "Agent discarded merge conflicts without resolving them" → task
`dont-silently-discard-conflicts`

## Step 3: Anti-patterns — do NOT do this

- ❌ **Duplicated lesson**: check CLAUDE.md, skills, hooks and evals before saving. If it already
  exists, delete the old one or merge them.
- ❌ **Vague lesson**: "Be careful with X" is not a lesson. It must be imperative and testable.
- ❌ **A paragraph in CLAUDE.md when one line is enough**: CLAUDE.md is an attention budget. If
  it fits in one sentence, that is where it goes.
- ❌ **A lesson that contradicts another without removing the old one**: refactor both or pick one.

## Step 4: Flow back to StackRangers

If the lesson belongs to the team (not to a product):
1. Open a branch in your StackRangers fork: `lesson/<topic>`
2. Save the lesson in the right destination (`claude/skills/ranger-setup/resources/CLAUDE.template.md`, skill, hook, etc.)
3. Commit: `chore: team lesson — <summary of the lesson>`
4. Push and open a PR citing the retro that produced it (cite the commit hash of the session
   that became the lesson)
5. **Do not merge**: leave it for a human to review.

---

## Execution flow (comes from `/ranger-retro`)

1. Read the retro (recent conversation/build)
2. List the lessons (steps 1-2 above)
3. Ask for human approval: "Lessons captured: [list]; proposed destinations: [routing]"
4. Apply the approved edits (write to the destinations)
5. Commit with `chore(retro): <summary of the lessons>`
6. **If there is no durable lesson**: report that and save NOTHING; do not invent bureaucracy.
