---
capability: gate
repo: stackrangers
updated: 2027-01-02
specs: [008]
---
# Gate

## Purpose
Stop or ask before a command that is hard to undo, on any platform the project uses.

## Behaviors
### B-1: same action, any provider
The gate MUST decide by the kind of action, not by the vendor whose CLI runs it. Deleting a whole hosted project, app, site or database MUST be denied; a platform deploy or rollback, a migration against production, a reset or overwrite of a hosted database and a change of cloud access MUST ask.
- When a provider is added to a rule, then the rules that existed MUST keep every decision they made.

## Out of scope
Wrappers and scripts the agent writes (`npm run deploy`, `./deploy.sh`), and a production setting that comes from an earlier `export`, a `.env` file or a script: the gate reads command text.
