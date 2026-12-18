---
name: architecture-design
description: >
  Records architecture decisions as ADRs and runs a system design checklist. Use whenever a
  change affects system structure, technology choice, a contract between services, the data
  model or anything hard to reverse, even without an explicit request.
---

# ADR + system design checklist

## ADR (Architecture Decision Record)
Record the decision in a short format:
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

The `ranger-architect-reviewer` subagent validates this design before implementation.
