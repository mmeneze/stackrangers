---
id: 007
repo: stackrangers
theme: fidelity
title: This repository follows its own method
status: done
created: 2026-12-25
spec_version: 3
no_behavior_change: true
---
# This repository follows its own method

## Request
StackRangers uses its own specs, architecture document and behavior docs.

## Behavior change

## Decisions
- D-1: behavior docs are written for the capabilities these specs touch, and the others when a change touches them; rejected: documenting everything from memory at once.

## Acceptance criteria
- [x] AC-1: When CI runs, then it checks the specs and the architecture rules of this repository — check: `python claude/skills/architecture/scripts/architecture.py check`

## Progress log
| Date | Result | Next step |
|---|---|---|
| 2026-12-25 | built and tested | none |
