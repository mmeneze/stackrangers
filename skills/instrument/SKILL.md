---
name: instrument
description: Audits an existing project's error handling and logging against the `observability` skill's conventions and proposes a plan of log points (diagnosis only; changes nothing). The `observability` skill is the standard used while writing code; this command is the one-off audit.
argument-hint: "[path or area, empty for the whole project]"
allowed-tools: Read, Grep, Glob, Bash
disable-model-invocation: true
---

You will audit how **$ARGUMENTS** (or the whole project, if empty) handles and records
errors, using the `observability` skill as the standard. **Diagnosis only**: do not edit
code, do not add dependencies, do not create files except the report.

## Steps

1. **Map the boundaries** — find entry points (HTTP/webhook handlers, CLI, consumers), external
   calls (HTTP clients, DB, queues, file system, LLM APIs) and background jobs/schedulers.
2. **Find the sink** — is there a shared logging helper or library? Where do events go today
   (stdout, file, table, Sentry…)? Is there a `correlation_id` (request id, job id)?
3. **Hunt the silent failures** — empty `catch`/`except`, catch-and-print, errors turned into
   default values without an event, external calls without timeout, jobs without failure
   events, secrets or personal data in log messages.
4. **Write the report** to `docs/observability-audit.md`:
   - current sink and helper (or "none");
   - findings as `P0` (silent failure or data leak in logs), `P1` (missing event at a
     boundary, no correlation id), `P2` (naming, levels, noise), one line each with `file:line`;
   - a **log-point plan**: a table `location | event name | level | error_code | context fields`;
   - if there is no helper, a recommendation of sink + helper (see the skill's examples).
5. **STOP** and print the P0/P1 count, the report path and the suggested next command:
   `/ranger:build instrument <area> following docs/observability-audit.md`.
