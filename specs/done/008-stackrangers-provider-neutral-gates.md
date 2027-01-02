---
id: 008
repo: stackrangers
theme: fidelity
title: Gates that do not favor one provider
status: done
created: 2027-01-02
spec_version: 3
---
# Gates that do not favor one provider

## Request
The gate rules leaned on Supabase (three rules) and Render (one), so the same action passed on Heroku, Railway, Fly.io, Neon, Azure and others. Rules should follow the kind of action, for any provider, without loosening any rule.

## Behavior change
### Added
- gate B-1: the gate decides by the kind of action, not by the vendor whose CLI runs it

## Decisions
- D-1: deleting a whole hosted project, app or database is deny on every platform, because `supabase projects delete` was already deny and lowering it would loosen a rule; rejected: ask everywhere.
- D-2: a production migration is recognized by the tool (`liquibase update`, `atlas migrate apply`, `php artisan migrate --force`) or by a production environment variable on the same command; local and test migrations stay routine; rejected: asking for every `migrate`, which would fire on each local run.
- D-3: the Supabase and Render rules stay as they were and the provider-neutral deletion rule includes Supabase, so no command that asked or was denied before is now allowed.

## Acceptance criteria
- [x] AC-1: When the same dangerous action is written for different providers, then the gate gives the same decision, and a read-only command of the same CLI stays allowed — check: `python -m unittest discover -s tests -p test_gate_guard.py`
- [x] AC-2: When the deploy card is read, then each case it states matches the policy — check: `python -m unittest discover -s tests -p test_guardrail_cards.py`

## Progress log
| Date | Result | Next step |
|---|---|---|
| 2027-01-02 | built and tested | maintainer review |
