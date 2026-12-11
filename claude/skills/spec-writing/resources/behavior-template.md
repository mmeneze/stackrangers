---
capability: <slug>     # same as the file name: docs/behavior/<slug>.md
repo: <slug>           # the repository whose code this file describes
updated: <YYYY-MM-DD>
specs: [<id>]          # every spec that created or changed this capability
---
# <Readable name of the capability>

> One file per durable capability of the product (`auth`, `checkout`, `price-alerts`), never
> one per task. It says how the product behaves **today**; the specs tell how it got here.
> - Describe observable behavior, not implementation.
> - MUST = required, MUST NOT = forbidden, MAY = optional.
> - A B-n is never reused: a removed behavior leaves the file and its number stays vacant.
> - Changed only in the same PR as the code, while `/ranger-build` consolidates the spec's
>   Behavior change section. `validate_specs.py` checks the links.

## Purpose
<1–3 sentences: what it is for and for whom>

## Behaviors
### B-1: <short name>
The product MUST | MUST NOT | MAY <behavior>.
- When <condition>, then <result>.
- When <edge case>, then <result>.

## Out of scope
<what this capability deliberately does not do>
