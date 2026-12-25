---
capability: architecture
repo: stackrangers
updated: 2026-12-25
specs: [001, 002]
---
# Architecture

## Purpose
Understand how a project is built, write it down, and keep new code inside the rules.

## Behaviors
### B-1: reads any project
`/ranger:architecture` MUST write `docs/architecture.md` with patterns, errors, gaps, risks, rules and open questions.
- It MUST NOT run the project or change product code.
- When a claim was not opened in the code, then it is marked inferred.

### B-2: plans a re-architecture
With `--plan`, it MUST stop after an ADR and a queue of specs that each ship alone and can be reverted.
- When leaving the system alone is better, then it says so.

### B-3: checks the rules
`architecture.py check` MUST exit 1 for a new import that breaks a layer, a forbidden package, a new circle or, when set, a file in no layer.
- When the rules cannot be read or no import was read, then it exits 2, never 0.
- When there are no rules, then it exits 3.

### B-4: known debt only shrinks
`architecture.py baseline` MUST NOT add a violation to an existing baseline without `--accept`.

### B-5: a loosened rule is reported
With `--base`, the check MUST report as LOOSENED what the base forbade and the change edited the rules, or the baseline, to allow.

### B-6: reviews the finished code
`ranger-architect-reviewer` MUST review the plan before and the finished diff after a large change.

## Out of scope
Reflection, injection by name, autoloading and calls over the network. Rules that need judgement belong to the reviewer.
