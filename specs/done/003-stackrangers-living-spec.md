---
id: 003
repo: stackrangers
theme: fidelity
title: Living spec at every task size
status: done
created: 2026-12-25
spec_version: 3
---
# Living spec at every task size

## Request
Documentation that is always alive: what to do, what was done and the decisions. Someone has to take care of the spec.

## Behavior change
### Added
- living-spec B-1: every size leaves a spec
- living-spec B-2: code without a spec fails
- living-spec B-3: contradictions are reported

## Decisions
- D-1: small and medium work writes a short form, because the full one costs more than the change; rejected: no spec below L.
- D-2: for medium work the one independent reviewer also compares the documents, because a second agent would raise the cost; rejected: the spec keeper in every size.
- D-3: the script asks for a spec and its decisions, and cannot judge if they are true: that is the reviewer.

## Acceptance criteria
- [x] AC-1: When code changes and no spec does, then the validator exits 1 — check: `python -m unittest discover -s tests -p test_validate_specs.py`
- [x] AC-2: When a contradiction between a behavior doc and the code is planted 5 times, then it is found 5 times — check: manual run with a real model

## Progress log
| Date | Result | Next step |
|---|---|---|
| 2026-12-25 | built, scripts and contracts tested | the measured criterion, with a real model |
| 2026-12-25 | measured with a real model: 5 of 5 found | none |
