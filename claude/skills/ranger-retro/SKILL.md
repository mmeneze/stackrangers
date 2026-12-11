---
name: ranger-retro
description: |
  Short retrospective: captures lessons from the session/build and saves them as durable
  instructions (CLAUDE.md, skill, hook or eval)
argument-hint: <optional scope>
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
disable-model-invocation: true
---

# /ranger-retro — Capturing Durable Lessons

Applies the `retrospective` skill to the recent conversation/build to capture lessons and
save them as durable instructions: CLAUDE.md, skill, hook or eval.

## Flow

1. **Quick retro** — the retrospective skill's questions:
   - What did the loop get wrong, or what needed a human correction?
   - Which instruction would have prevented it?
   - Where should that instruction live?

2. **Routing** — propose a list of lessons → destination (CLAUDE.md/skill/hook/eval):
   - Short, universal convention → one imperative line in CLAUDE.md
   - Reusable procedure → skill
   - Deterministic check → hook
   - AI failure → eval (regression set)

3. **Human approval** — ask: "Lessons captured: [list]. Proposed destinations: [routing]. Approve?"

4. **Apply the approved edits** — write to the destinations, check for duplication/contradiction.

5. **Commit** — `chore(retro): <summary of the lessons>`

6. **Final report** — list of lessons saved and where they live.

## Special cases

- **No durable lesson**: report that and save NOTHING; do not invent bureaucracy.
- **Team lesson** (not product-specific): propose it upstream to StackRangers as a PR,
  citing the retro that produced it.

## Anti-patterns

- ❌ Duplicated lesson (check before saving)
- ❌ Vague lesson ("Be careful with X")
- ❌ A paragraph in CLAUDE.md when one line is enough
- ❌ A lesson that contradicts another without removing the old one

---

See the `retrospective` skill for routing details and the flow back to StackRangers.
