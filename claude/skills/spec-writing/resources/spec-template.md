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
spec_version: 3
# no_behavior_change: true   # only for refactors, tooling or docs; then leave the section
#                            # below with no items, never invent behavior to fill it
---

# <title>

## Problem
<what we are solving and why; who is affected>

## Context
<relevant constraints: technical, product, timeline>

## Alternatives considered
<at least two, with why one was chosen>

## Approach
<the chosen one, in a few lines>

## Decisions
> One line per choice the request left open: what, why and what was rejected. Add to it while building.
> A decision about structure is an ADR: link it. `none: the request settled everything` if that is true.
- D-1: <what>, because <why>; rejected: <other option>.

## Behavior change
> Which behaviors of the product this change adds, changes or removes, pointing at the
> behavior map (`docs/behavior/<capability>.md`). Read those files before writing this.
> Item format: `- [<repo>:]<capability> <B-n | B-new>: <short sentence>`
> - Added: `B-new` (the map gives it the next number when it is consolidated; write that
>   number back here) or the B-n already assigned.
> - Changed: the B-n it touches, written as `before → after`.
> - Removed: the B-n it removes, and why.
> - `<repo>:` only when the capability belongs to another repository (hub + satellites).
> Examples: `- checkout B-new: an expired coupon shows why it was refused`,
> `- checkout B-2: free shipping from $50 → free shipping from $80`.

### Added
- <capability> B-new: <what the product now does>

### Changed
- <capability> B-<n>: <before> → <after>

### Removed
- <capability> B-<n>: <why it goes away>

## Acceptance criteria
> Each item is a **scenario plus the check that proves it**: "When <action or condition>, then
> <observable result>" ("Given <context>," at the start is optional), followed by the command or
> objective check. `/ranger:build` derives the goal (stop condition) from here. Mark `[x]` only
> with the evidence of the execution visible in the transcript.

- [ ] AC-1: When <action or condition>, then <observable result> — check: `<command>`
- [ ] AC-2: Given <context>, when <action>, then <observable result> — check: `<command>`
- [ ] AC-3: When <edge case>, then <observable result> — check: `<command>`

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
