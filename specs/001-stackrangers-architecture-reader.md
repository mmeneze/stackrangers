---
id: 001
repo: stackrangers
theme: fidelity
title: A reader for any codebase
status: approved
created: 2026-12-25
spec_version: 3
---
# A reader for any codebase

## Request
An agent that reads any project, understands it and documents its architecture: patterns in use, architecture errors, gaps and risks. New features, specs and a re-architecture start from it. For complex legacy systems nobody dares to refactor, and for new systems too.

## Behavior change
### Added
- architecture B-1: any project gets a documented architecture
- architecture B-2: a re-architecture becomes a queue of reversible specs

## Decisions
- D-1: a script measures the structure and the agent interprets it, because facts must not be guessed; rejected: an agent alone.
- D-2: the agent is read-only and the main session writes, because subagents only verify and read; rejected: an agent that writes the document.
- D-3: one document per project, because two drift apart; rejected: one file per module.

## Acceptance criteria
- [x] AC-1: When a project in any of the ten supported languages is scanned, then its modules, circles, SQL and hotspots are listed — check: `python -m unittest discover -s tests -p test_architecture.py`
- [ ] AC-2: When a real legacy project is read 5 times, then each planted architecture error is reported every time — check: manual run with a real model

## Progress log
| Date | Result | Next step |
|---|---|---|
| 2026-12-25 | built, scripts and contracts tested | the measured criterion, with a real model |
| 2026-12-25 | measured with a real model: one full read of a private product, 11 of 12 findings right | a legacy system with planted errors |
