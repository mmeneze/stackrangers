---
id: 006
repo: stackrangers
theme: fidelity
title: The build as conductor
status: done
created: 2026-12-25
spec_version: 3
---
# The build as conductor

## Request
The build may direct the model and trigger the roles, but it is not the one that builds. It must be clear that this is not StackRangers against the model.

## Behavior change
### Added
- build B-1: it directs and does not teach
- build B-4: it never deploys alone

## Decisions
- D-1: one table of roles by size replaces two separate flows, because they repeated each other; rejected: keeping light mode as its own section.

## Acceptance criteria
- [x] AC-1: When the build text is measured, then it is at least 40% shorter than v3.11.0 and names every role — check: `python -m unittest discover -s tests -p test_build_contract.py`

## Progress log
| Date | Result | Next step |
|---|---|---|
| 2026-12-25 | built and tested | none |
