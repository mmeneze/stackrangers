---
name: product-discovery
description: >
  Turns a product/app IDEA, or a large feature that has no spec yet, into a lean PRD and a
  queue of executable specs. Use whenever an idea arrives without a spec, even without an
  explicit request. The PRD is reviewed by ranger-architect-reviewer before it becomes work.
---

# Product discovery (idea → PRD → spec queue)

A 5-step method. **Required output: save the PRD to `specs/PRD-<slug>.md`** at the product
root (create `specs/` if missing).

## 1. Problem and persona
- Who has the problem? How **often**? What does that person **use today** to solve it?
- If there is relevant ambiguity, write **validation questions for the HUMAN to answer
  (5 at most)** and **stop** until they are answered. Do not make up market answers.

## 2. Value proposition
Why does this solution beat the alternatives, **including the "do nothing" alternative**?
One honest sentence; if there is no convincing answer, the PRD must say so.

## 3. MVP cut
Required table:

| Feature | Essential to validate? | Why |
|---|---|---|
| … | yes/no | … |

**Rule: the MVP is the smallest product that tests the value hypothesis.** Cut aggressively:
everything that is not essential becomes an explicit backlog at the end of the PRD, not scope.

## 4. Metrics
- **1 north-star metric** (the one that defines success) + **2–3 supporting metrics**.
- Each with a **target value** for the hypothesis to count as validated (e.g. "≥ 30% of users
  use it 2×/week after 30 days").

## 5. Spec queue
Break the MVP down into **executable specs** with the `spec-writing` skill (template v2,
checkable acceptance criteria), **numbered by dependency**: the first spec in the queue must be
executable today, without waiting for the others.

## Wrap-up
When the PRD is done, point to the reviews:
- **`ranger-architect-reviewer`** on the PRD: technical feasibility, stack, risks.
- Any extra PRD reviewer the project defines (e.g. a business reviewer).

The `/ranger-idea` command chains all of this automatically.
