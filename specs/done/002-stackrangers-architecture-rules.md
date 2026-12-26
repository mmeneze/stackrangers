---
id: 002
repo: stackrangers
theme: fidelity
title: Architecture recorded and checked
status: done
created: 2026-12-25
spec_version: 3
---
# Architecture recorded and checked

## Request
One document per project with the pattern, the layers and where things live. The architect chooses the pattern for each situation and also reviews the finished code. No shortcuts that ignore the architecture.

## Behavior change
### Added
- architecture B-3: a script checks the rules
- architecture B-4: known debt only shrinks
- architecture B-5: loosened rules are reported
- architecture B-6: the finished code is reviewed

## Decisions
- D-1: the rules live inside docs/architecture.md, because a separate file would drift from the text; rejected: a config file.
- D-2: existing violations become a baseline, because an old system must be able to start today; rejected: failing until all is fixed.
- D-3: standard library and text parsing, because the plugin installs nothing; rejected: one parser per language.
- D-4: a namespace that lives in several layers is not a violation unless all of them are forbidden, because a false block teaches people to ignore the check.

## Acceptance criteria
- [x] AC-1: When the domain imports a database, an outer layer or a hidden import inside a function, then the check exits 1 with file:line — check: `python -m unittest discover -s tests -p test_architecture.py`
- [x] AC-2: When a change edits the rules or the baseline to pass, then it is reported as LOOSENED — check: `python -m unittest discover -s tests -p test_architecture.py`
- [x] AC-3: When a business rule is planted in a screen 5 times, then the reviewer blocks all 5 and passes a correct change — check: manual run with a real model

## Progress log
| Date | Result | Next step |
|---|---|---|
| 2026-12-25 | built, scripts and contracts tested | the measured criterion, with a real model |
| 2026-12-25 | measured with a real model: 5 of 5 found, 0 of 5 false alarms | none |
