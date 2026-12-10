# CHANGELOG — StackRangers

The installed version is in `.claude/VERSION`. Format: SemVer. When you change the team, bump
the version here and in `VERSION`, and describe the change.

## v1.0.0 — first release as StackRangers
StackRangers continues MnzTeam (v1.5.0), a private agentic engineering team used on production
projects since mid-2026, now renamed, generalized and in English.

- **Commands under the `skr:` namespace**: `/skr:build`, `/skr:idea`, `/skr:instrument`,
  `/skr:retro`, `/skr:daily-check`, `/skr:repo-setup`.
- **New `observability` skill**: structured error events (`<area>.<action>.<outcome>`, level,
  expected/unexpected class, error code, correlation id, sanitized context), log points at
  boundaries, and what never goes into a log. Helper sketches for JavaScript and Python.
- **New `/skr:instrument`**: diagnosis-only audit of error handling and logging that writes a
  log-point plan to `docs/observability-audit.md`.
- `code-reviewer` checks error paths against the `observability` skill (empty catch, swallowed
  errors, data in logs); the spec template gains an **Observability** section;
  `release-readiness` requires a test proving a failure path emits its event.
- **Installer** (`scripts/install.sh`): copies the payload into `.claude/`, never overwrites your
  own `settings.json` or `CLAUDE.md`, and warns when Python is missing.
- Generic spec conventions (hub + satellites without product-specific names).

### Carried over from MnzTeam
- Loop: goal → spec & plan → implement → verify → fix & repeat → readiness → stop at the gate,
  with a verifiable stop condition and turn ceiling.
- Seven read-only agents with capped reports and delta-mode re-reviews; `release-readiness`
  reuses evidence on the current commit.
- `gate-guard` hook (`ask`/`deny` groups, self-protection) run through `py.sh`, which finds a
  working Python 3.8+ (skipping the Windows Store shortcut) and fails closed without one.
- Stdlib-only eval runner with baseline, budgets and LLM-judge queue.
- Spec template v2 with checkable criteria and a progress log for resuming across sessions.
