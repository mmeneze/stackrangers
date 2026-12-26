---
id: 005
repo: stackrangers
theme: fidelity
title: Regression in every mode
status: done
created: 2026-12-25
spec_version: 3
---
# Regression in every mode

## Request
The whole suite at the end in every mode, and a test that failed first for each fixed bug.

## Behavior change
### Added
- build B-2: the whole suite runs at the end
- build B-3: a fixed bug has a failing test

## Decisions
- D-1: an impossible or very slow suite is NO-GO until the user decides, because an automatic exception would become the rule; rejected: a time limit.

## Acceptance criteria
- [x] AC-1: When the build text is read, then every mode asks for the whole suite after the last edit and a failing test per bug — check: `python -m unittest discover -s tests -p test_build_contract.py`

## Progress log
| Date | Result | Next step |
|---|---|---|
| 2026-12-25 | built and tested | none |
