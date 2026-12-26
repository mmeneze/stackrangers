---
capability: living-spec
repo: stackrangers
updated: 2026-12-25
specs: [003]
---
# Living spec

## Purpose
Keep what was asked, decided and done true to the code.

## Behaviors
### B-1: every size leaves a spec
A change in behavior MUST leave a spec with criteria and decisions, in S, M and L.
- When only text, comments or formatting change, then no spec is needed.

### B-2: code without a spec fails
`validate_specs.py --changed <base>` MUST exit 1 when code changed and no spec did, or when the spec has no Decisions.

### B-3: contradictions are reported
`ranger-spec-keeper` MUST compare request, code, specs and behavior docs and cite both lines. It MUST NOT edit files.

## Out of scope
Whether a decision was a good one.
