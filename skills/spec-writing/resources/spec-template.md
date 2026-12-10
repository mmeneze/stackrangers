---
id: <NNN>            # 3 digits, computed when saving — never reserved ahead of time
repo: <slug>          # the project's slug (or the satellite's, in a hub ecosystem)
tema: <stable-slug>   # theme: the same in every phase of the same effort; in a single phase,
                       # repeats the short description from the file name
fase: <N>              # phase: omit if the change has a single phase
depende_de: <id>       # depends on: omit if there is no previous phase
title: <short title of the change>
status: draft        # draft | approved | done
created: <YYYY-MM-DD>
spec_version: 2
---

# <title>

## Problem
<what we are solving and why; who is affected>

## Context
<relevant constraints: technical, product, timeline>

## Alternatives considered
<at least two, with why one was chosen>

## Decision
<the chosen approach, in a few lines>

## Acceptance criteria
> Each item is **checkable**: declare the command/objective check that proves it passed.
> `/skr:build` derives the goal (stop condition) from here. Mark `[x]` only with the evidence of
> the execution visible in the transcript.

- [ ] AC-1: <verifiable criterion> — check: `<command or objective check>`
- [ ] AC-2: <verifiable criterion> — check: `<command or objective check>`
- [ ] AC-3: <verifiable criterion> — check: `<command or objective check>`

## Observability
<events this change emits (`<area>.<action>.<outcome>`, level, error_code), where the
correlation id comes from, and how a failure of this change is found in production. Write
"none: no new error path" if that is the case. See the `observability` skill.>

## Risks and blast radius
<what can go wrong and what breaks in the worst case>

## Success metrics
<how we will know it worked>

## Progress log
> One line per session/item. Resuming across sessions reads this log + the checkboxes above and
> continues from the first unchecked item; it never starts over.

| Date / session | Item worked on | Result | Next step |
|---|---|---|---|
| <YYYY-MM-DD> | — | spec created (draft) | implement AC-1 |
