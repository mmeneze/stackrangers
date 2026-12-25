---
capability: check
repo: stackrangers
updated: 2026-12-25
specs: [004]
---
# Check

## Purpose
Review a finished change before merge, whoever wrote it.

## Behaviors
### B-1: changes nothing
`/ranger:check` MUST NOT edit, check out, install, comment, approve or merge.

### B-2: compares with the architecture
When the base has rules, it MUST run them on the exact commit, without a checkout, using the base to detect loosened rules.

### B-3: compares with the documents
When the project has specs, ADRs or behavior docs, it MUST report where the code contradicts them.

## Out of scope
A guarantee: a GO is a review.
