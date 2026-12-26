---
name: idea
description: >
  Turns a product or app idea, or a large feature with no spec yet, into a lean PRD, an
  architecture review and a queue of specs ready for /ranger:build. Use when the user runs
  /ranger:idea or brings an idea without a spec, even without an explicit request. It plans
  only; it never implements.
argument-hint: <idea description>
---

You will turn this idea into an executable plan: **$ARGUMENTS** (if empty, the idea the user
just described).

**This skill does NOT implement anything**: it produces the PRD, the reviews and the spec
queue, and stops. Implementation happens later, spec by spec, through `/ranger:build`.

## 1. Discovery: write the PRD

A 5-part method. **Required output: save the PRD to `specs/PRD-<slug>.md`** at the product
root (create `specs/` if missing).

### 1a. Problem and persona
- Who has the problem? How **often**? What does that person **use today** to solve it?
- If there is relevant ambiguity, write **validation questions for the HUMAN (5 at most)**
  and **STOP** until they are answered. Do not make up market answers.

### 1b. Value proposition
Why does this solution beat the alternatives, **including "do nothing"**? One honest
sentence; if there is no convincing answer, the PRD must say so.

### 1c. MVP cut
Required table:

| Feature | Essential to validate? | Why |
|---|---|---|
| … | yes/no | … |

**Rule: the MVP is the smallest product that tests the value hypothesis.** Cut aggressively:
everything that is not essential becomes an explicit backlog at the end of the PRD, not scope.

### 1d. Metrics
- **1 north-star metric** (the one that defines success) + **2–3 supporting metrics**.
- Each with a **target value** for the hypothesis to count as validated (e.g. "≥ 30% of users
  use it 2×/week after 30 days").

### 1e. Spec queue (draft)
List the MVP as executable specs, **numbered by dependency**: the first spec in the queue must
be executable today, without waiting for the others.

## 2. Architecture review
New product: choose the pattern and write `docs/architecture.md` as in `/ranger:architecture` ("Start a
new one"). Existing product: the PRD follows the document it has. Then run the `ranger-architect-reviewer` subagent on the PRD (stack, feasibility, risks).
**BLOCKER ⇒ go back to step 1**, adjust the PRD and review again.

## 3. Extra reviews (optional)
If the project defines other PRD reviewers in `.claude/agents/` (e.g. a business or
compliance reviewer), run them too. **BLOCKER ⇒ go back to step 1.**

## 4. Spec queue
Write the MVP specs with the `spec-writing` skill (template v3, checkable criteria), numbered
by dependency, in `specs/`.

## 5. STOP and print
- the PRD path and a one-screen summary;
- each reviewer's verdict;
- the ordered spec queue;
- the suggested next command: `/ranger:build <first spec in the queue>`.

Do not implement code, do not create a feature branch, do not deploy: this skill ends at the
plan.
