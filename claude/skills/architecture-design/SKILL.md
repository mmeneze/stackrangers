---
name: architecture-design
description: >
  Chooses the architecture or design pattern for the situation, records the decision as an ADR and
  runs a system design checklist. Use whenever a change affects system structure, technology choice, a contract between services, the data
  model or anything hard to reverse, even without an explicit request.
---

# Choosing a pattern, ADR and system design checklist

## Choose the pattern
Read `docs/architecture.md` first: the project's pattern wins unless this decision changes it. For a
new system, module or boundary, use [`resources/pattern-guide.md`](resources/pattern-guide.md): the
simplest row that covers a need of today. An existing project with no `docs/architecture.md` needs
`/ranger:architecture` before a structural decision.

## ADR (Architecture Decision Record)
Save it as `docs/adr/<NNN>-<short-title>.md`, one decision per file, never rewritten: a new ADR
supersedes the old one. When it is accepted, update `docs/architecture.md` (pattern, rules) in the same
PR. Short format:
- **Title** and date.
- **Context** — the force that calls for the decision.
- **Decision** — what was decided.
- **Consequences** — the trade-offs accepted; what gets easier and what gets harder.
- **Status** — proposed / accepted / superseded.

## System design checklist
- **Trade-offs** made explicit between the options.
- **Scale** — does it handle the expected growth? Where does it break first?
- **Cost** — operational and in complexity.
- **Failure modes** — what happens when a dependency goes down?
- **Blast radius** — how far the damage reaches in the worst case.
- **Reversibility** — can it be undone? If not, it becomes a human gate.

Design principles by change type (boundaries, SOLID, data, contracts, integrations, security,
runtime, patterns), with sources: [`resources/review-lenses.md`](resources/review-lenses.md).

The `ranger-architect-reviewer` subagent validates this design before implementation, and the finished
diff against it.
