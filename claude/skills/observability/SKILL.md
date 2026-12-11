---
name: observability
description: >
  Error handling and event logging conventions, so failures can be tracked in production.
  Use when a change adds or touches error paths, external calls (HTTP, DB, queues, LLM APIs),
  background jobs, request handlers or anything that can fail silently, when writing the
  "Observability" section of a spec, and when /ranger-instrument audits a project. Defines what an
  error event must contain, where to emit it, what never goes into it, and how to classify
  errors. Applied by the main session; ranger-code-reviewer checks it.
---

# Observability: errors you can track

**Goal:** when something fails in production, there is **one structured event** that says what
failed, where, for whom (without personal data) and why, and it can be found by its id. A
failure that leaves no event is a bug, even if the code "handles" it.

This skill does not pick a vendor. The project chooses the **sink** (stdout as JSON lines, a
log file, a database table such as `log_events`, Sentry, OpenTelemetry…). The conventions
below apply to any of them. If the project has no sink yet, the first spec that needs one
creates a small `logEvent()` / `log_event()` helper and every call site uses it.

## 1. The error event (required fields)

| Field | What it holds |
|---|---|
| `event` | stable, dot-separated name: `<area>.<action>.<outcome>`, e.g. `billing.invoice_parse.failed` |
| `level` | `error` (needs attention), `warn` (degraded but handled), `info` (business milestone) |
| `error_class` | `expected` or `unexpected` (see §3) |
| `error_code` | short stable code you can alert on, e.g. `UPSTREAM_TIMEOUT` |
| `message` | one line, for humans; no secrets, no personal data |
| `correlation_id` | request/job/run id that ties every event of one operation together |
| `context` | small object with the ids needed to reproduce: entity id, route, job name, attempt, duration |
| `ts` | timestamp in UTC, ISO 8601 |

Stack traces go only to `unexpected` errors, and only to the sink, never to a user-facing
response.

## 2. Where to emit (log points)

Emit at **boundaries**, once per failure, where the context is known:
- **Entry points**: HTTP/webhook handlers, CLI commands, message consumers. Generate or
  propagate the `correlation_id` here.
- **External calls**: HTTP clients, database, queues, file system, LLM/AI APIs. Log failures
  with the dependency name, duration and attempt number; log retries as `warn`, the final
  failure as `error`.
- **Background jobs and schedulers**: start/finish as `info` with duration; every failure as
  `error`. A job that dies without an event is invisible.
- **State transitions that matter to the business** (payment captured, order shipped, message
  sent): `info`, so a missing event is itself a signal.

Do **not** log the same error at every layer it passes through: log where you handle it, and
re-throw with context (wrap the cause) where you do not.

## 3. Classify the error

- **Expected** (validation failed, not found, rate limited, user cancelled): return a clear
  result to the caller; `warn` or `info`; no stack trace; never alert on a single one.
- **Unexpected** (bug, broken invariant, dependency down): `error` with stack trace; it should
  page or show up in a daily report; the user gets a generic message with the
  `correlation_id` so support can find it.

## 4. Never

- An **empty `catch`**, or a `catch` that only does `console.log(e)` / `print(e)` and moves on.
- **Swallowing** an error and returning a default that looks like success (`[]`, `0`, `null`)
  without an event.
- **Secrets or personal data** in events: tokens, passwords, API keys, full card or document
  numbers, emails, phone numbers, message bodies. Log an internal id or a hash instead.
- **Unbounded payloads**: whole request bodies, whole LLM prompts/responses. Log sizes, ids and
  a truncated, sanitized excerpt at most.
- **Log-and-continue on invariants**: if the state is inconsistent, fail loudly.

## 5. In the spec

Every spec that touches an error path fills its **Observability** section: the events the
change emits (`event` names and level), the `error_code`s, where the `correlation_id` comes
from, and how someone would find a failure of this change in production (query, dashboard or
alert). An acceptance criterion should prove at least one failure path emits its event, e.g.
a test that forces the dependency to fail and asserts the event was written.

## 6. Checklist (used by ranger-code-reviewer and /ranger-instrument)

- [ ] Every new `catch`/`except`/error branch either recovers **with an event** or re-throws with context.
- [ ] External calls have a timeout and log the final failure with dependency name and duration.
- [ ] Jobs log start/finish/failure with a `correlation_id`.
- [ ] Events use the shared helper and the required fields; names follow `<area>.<action>.<outcome>`.
- [ ] No secrets or personal data in messages or context.
- [ ] Expected vs. unexpected is explicit; only unexpected errors carry stack traces.
- [ ] At least one test proves a failure path emits its event.

See [`resources/event-examples.md`](resources/event-examples.md) for helper sketches in
JavaScript and Python.
