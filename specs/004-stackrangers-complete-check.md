---
id: 004
repo: stackrangers
theme: fidelity
title: Check against spec and architecture
status: approved
created: 2026-12-25
spec_version: 3
---
# Check against spec and architecture

## Request
The check before merge compares the change with the spec and the architecture, not only with good practice.

## Behavior change
### Added
- check B-1: it changes nothing
- check B-2: it compares with the architecture
- check B-3: it compares with the documents

## Decisions
- D-1: the rules are read from git at the exact commit, because a change from outside is never checked out; rejected: a temporary worktree.
- D-2: a project without documents is still checked, because the command must work with no setup.

## Acceptance criteria
- [x] AC-1: When a commit that is not checked out breaks a rule, then the check reports it — check: `python -m unittest discover -s tests -p test_architecture.py`
- [ ] AC-2: When a pull request with a planted contradiction is checked 5 times, then it is NO-GO 5 times — check: manual run with a real model

## Progress log
| Date | Result | Next step |
|---|---|---|
| 2026-12-25 | built, scripts and contracts tested | the measured criterion, with a real model |
