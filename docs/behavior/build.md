---
capability: build
repo: stackrangers
updated: 2026-12-25
specs: [005, 006]
---
# Build

## Purpose
Direct a change from the request to a GO or NO-GO.

## Behaviors
### B-1: directs, does not teach
`/ranger:build` MUST say who answers for each part and what must be proven. It MUST NOT tell the model how to write code.

### B-2: whole suite at the end
The build MUST run the whole test suite after the last edit, in every mode.
- When it cannot, then it is NO-GO until the user decides.

### B-3: a bug gets a failing test
Each fixed bug MUST have a test that failed before the fix.
- When there is none, then readiness says why and the user decides.

### B-4: never deploys alone
The build MUST NOT deploy without an explicit yes.

## Out of scope
Choosing the model or its coding style.
