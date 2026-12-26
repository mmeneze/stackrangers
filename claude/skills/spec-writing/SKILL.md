---
name: spec-writing
description: >
  Writes a short design doc/PRD before implementing any non-trivial change. Use whenever you
  start a feature, a behavior change or an integration that is not an obvious tweak, even
  without an explicit request. Focuses on problem clarity and acceptance criteria.
---

# Short design doc

The spec is the project's memory: what was asked, what was decided, what was done. Every change in
behavior leaves one, whatever its size. Only text, comments and formatting need none.

Resume an existing spec from its first unchecked criterion and its Progress log.

## Short form (S and M)
At most 25 lines besides the request, in `specs/<id>-<repo>-<short-description>.md`:

`````markdown
---
id: 004
repo: app
theme: csv-export
title: Export reports as CSV
status: draft
created: 2026-01-31
spec_version: 3
---
# Export reports as CSV
## Request
````text
<the request, word for word; use a longer fence if it contains one>
````
## Behavior change
### Added
- reports B-new: a report can be downloaded as CSV
## Decisions
- D-1: dates in ISO 8601, because the spreadsheet of the finance team reads it; rejected: local format.
## Acceptance criteria
- [ ] AC-1: When a report is exported, then the file has one row per item — check: `npm test -- export`
## Progress log
`````

Criteria the user wrote stay word for word: copy them, add the check, do not rewrite them.

## Decisions (required, any form)
One line for each choice the request left open and someone could question later: a limit, a library, a
format, what happens on error, something left out. `D-n: <what>, because <why>; rejected: <other>.`
Write `none: the request settled everything` when that is true. A decision about structure is an ADR
(`architecture-design`), and this line links to it.

## Full form (L)
Before coding something non-trivial, produce a lean document (1 page). **Do not write it from
memory**: copy the template in [`resources/spec-template.md`](resources/spec-template.md) and
fill in each section. The template is v3: a Behavior change section, criteria written as
scenario + check, and a progress log. Specs already written in v2 stay valid; v3 is for new
specs.

Sections (all in the template):

- **Problem** — what we are solving and why; who is affected.
- **Context** — relevant constraints (technical, product, timeline).
- **Alternatives considered** — at least two, with why one was chosen.
- **Approach** — the chosen one, in a few lines.
- **Decisions** — see above.
- **Behavior change** — what the product starts, stops or changes doing, pointing at the
  behavior map (see below).
- **Acceptance criteria** — **checkable items** (see below).
- **Risks and blast radius** — what can go wrong and what breaks in the worst case.
- **Success metrics** — how we will know it worked.
- **Progress log** — the resume table (see below).

Keep it short. The goal is to align before spending effort, not to produce bureaucracy.

## Checkable acceptance criteria (required)
Each acceptance criterion is a checklist item that describes the **observable behavior** and
keeps the **command/objective check** that proves it; `/ranger:build` derives the goal (stop
condition) from these:

```
- [ ] AC-1: When <action or condition>, then <observable result> — check: `<command>`
```

"Given <context>," at the start is optional. The check is never optional.

Mark `[x]` **only** with the evidence of the execution visible in the transcript. Never mark a
criterion without running its check.

## Behavior map
The specs tell the history of changes; the **behavior map** says what the product does now.

- **Where:** `docs/behavior/<capability>.md` at the root of the repository whose code it
  describes (in a hub + satellites setup, the map stays next to the code in the satellite;
  the spec still goes to the hub). One file per durable capability, never per task. Model:
  [`resources/behavior-template.md`](resources/behavior-template.md).
- **Before writing a spec:** read the map files of the capabilities the change touches, so the
  Behavior change section names the right `B-n`.
- **Behavior change items:** `- [<repo>:]<capability> <B-n | B-new>: <sentence>` under
  `### Added`, `### Changed` (`before → after`) or `### Removed` (why). A change with no
  observable effect (refactor, tooling, docs) sets `no_behavior_change: true` and lists no
  items; never invent behavior to fill the section.
- **Creating a capability:** the first Added item of a capability creates its file.
- **Consolidation** happens in `/ranger:build`, in the same PR as the code and before readiness;
  the map never waits for "later".

## Validator
Run `bash "${CLAUDE_PLUGIN_ROOT}/hooks/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/spec-writing/scripts/validate_specs.py"` first if the plugin root is set and the file exists. Only for copy installs use `bash .claude/hooks/py.sh .claude/skills/spec-writing/scripts/validate_specs.py` instead (in PowerShell without bash: `./.claude/hooks/run-hook.cmd` with the same script). The launcher picks a working Python; never call `python3` directly, since on Windows it is often the Microsoft Store shortcut. Use the first existing path, with `--root . --spec <file>` for one spec. Never retry a failed check via another path.
Add `--changed <base commit>` at the end of a change: it fails when code changed and no spec did, or when the
spec has no Decisions. In a satellite of a hub, run it in the hub without that option.
The validator checks the frontmatter, the file name, the criteria format, the Behavior change section and its links to
`docs/behavior/`, and the `specs/INDEX.md` row. It runs in readiness, in the Stop hook (warns
only) and in `/ranger:daily-check`. It checks structure, not truth: it does not replace the
reviewers or the tests behind each criterion.

## Resuming across sessions (long-running harness)
The spec is the team's **working memory**: the environment (files + git + the checkboxes) is
the state, not the conversation. Therefore:

- **When opening work on a spec that already exists:** first **read the Progress log and the
  checkboxes**; continue from the **first unchecked item**. **NEVER start over.**
- **Incremental work, one item at a time:** implement AC-n → verify it with the declared
  `check` → mark `[x]` → add a line to the Progress log → move on to the next item.
  **Commit** for each cohesive group of criteria (message `feat(<slug>): AC-n..m <summary>`) and
  always before a long step (reviewers, readiness): one commit per AC costs turns for no gain.
- The session can die at any moment: since the verified items are already checked and
  committed in groups, the next session resumes from the first unchecked one, losing at most
  the group in progress.

## Where to save (required)
Always **save the spec as a file**, inside a `specs/` folder, but **not necessarily in the
project where the session is running**. Two situations:

**Satellite repo of a hub** (the current repo's `CLAUDE.md` says it is a satellite of a hub
repo, e.g. one domain split out of a larger product): the spec does **NOT** go to a local
`specs/` in the satellite; it goes to the **hub's** `specs/`, even with the session running
inside the satellite. Why: one `specs/` per satellite fragments tracking; it becomes hard to
know what has been done without opening repo after repo. If
the session does not have the hub available locally, **stop and ask for access**
(clone/`add_repo`) before saving anywhere else; never create a new `specs/` in a satellite.

**Standalone project** (no hub, the common case): the spec is saved at the project's own root.

### File name
```
<id>-<repo>-<short-description>[-phaseN].md
```
Example: `043-billing-planned-vs-actual-phase2.md`.

- **`id`** — 3 digits, sequential, **computed when saving**: count how many `.md` files already
  exist in the destination's `specs/` + `specs/done/` and use the next number. **Never reserve
  an id ahead of time**: two parallel sessions collide.
- **`repo`** — short, stable slug of the change's target: the project's own slug, or in a hub
  ecosystem the satellite's slug (`hub` slug for cross-cutting changes).
- **`short-description`** — kebab-case, a few words.
- **`-phaseN`** — only when the change has more than one phase (see the rule below). Omit it
  for a single phase.

### One phase per file (required for multi-phase work)
If while planning you notice the change has 2+ phases with their own acceptance criteria/gate
(e.g. P1 = pure engine, P2 = web channel, P3 = screens), do **not** write "Phase 1 / Phase 2 /
Phase 3" as sections inside the same file. Write **one file per phase**, each with its own
`status`/criteria/log, linked by the same `tema:` (theme) in the frontmatter. That is what makes
tracking work: a single-phase spec that is "done" or "open" reads in 1 second; a spec with 5
phases mixed in different states requires opening the whole file to know what is left, and it
tends to never be archived, because no single phase closes the whole document.

### Frontmatter (besides `status`/`created`/`spec_version`, see the template)
The keys keep their original names for compatibility with existing products' checks.
- `id:` / `repo:` — the same values as in the file name.
- `tema:` (theme) — stable slug, **the same in every phase of the same effort** (e.g.
  `billing-planned-vs-actual`). In a single-phase spec it can repeat the `short-description`.
- `fase:` (phase) — the phase number (omit for a single phase).
- `depende_de:` (depends on) — the id of the previous phase, if the order matters (omit otherwise).
- `no_behavior_change: true` — only when the change has no observable effect (see Behavior map).

- Start from [`resources/spec-template.md`](resources/spec-template.md).
- **Create the `specs/` folder if it does not exist yet** (first run in the hub/project).
- One spec per file. Reuse the same file when iterating within the same phase (do not create
  duplicates).

### `specs/INDEX.md` (keep it up to date)
Create `specs/INDEX.md` if it does not exist yet: a table with exactly these columns,
`id | repo | theme | phase | description | status | note`. When saving a new spec, add a
row. `/ranger:build` updates the row to `done` when it archives the spec (see the `/ranger:build`
command); this skill is only responsible for the initial row, `status: draft` or `approved`.

> The previous convention (`specs/<YYYY-MM-DD>-<slug>.md`) still exists in older specs; do not
> rename the history, this rule applies only to new specs from now on.

Active specs live in `specs/`. When `/ranger:build` finishes executing a spec (readiness GO), the
file is moved to `specs/done/`; see the `/ranger:build` command.
