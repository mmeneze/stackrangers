---
name: design-excellence
description: >
  Raises the visual and usability standard of any interface (web, mobile, TUI). Use whenever
  you create or change UI, even without an explicit request. The ranger-design-reviewer audits
  adherence to this skill before readiness.
---

# Design excellence (UI/UX)

## Fundamentals (required in every UI)
- **Clear visual hierarchy**: the eye finds the main thing first; one focal point per screen.
- **Spacing on a consistent scale**: 4/8px base; no one-off values per screen.
- **Typography**: at most **2 families**; a defined size scale, not ad hoc.
- **Palette with defined roles**: primary, neutrals and semantic colors (success/warning/error);
  **WCAG AA** contrast at minimum.
- **Required states for EVERY interactive component**: default, hover, focus, disabled,
  loading, **empty** and **error**. A component without these states is incomplete.
- **Mobile-first responsiveness**: design for the smallest viewport and expand.

## Design tokens (before the first component)
Define colors, spacing and typography as **tokens** (CSS vars or the framework's theme) before
writing the first component. **No loose magic values** (`#3b82f6`, `margin: 13px`) in the
middle of the code: every visual value references a token.

## Visual iteration (recommended practice)
Give the agent a **visual TARGET** (mock, reference screenshot or a precise description) and
iterate by comparing the **screenshot of the result** (Playwright, simulator or the project's
runner) against the target. **2 to 3 rounds** of comparison; do not stop at the first version
"that compiles".

## Minimum accessibility
Full keyboard navigation; labels on inputs; `alt` on images; AA contrast; **visible focus**
(never remove the outline without a replacement).

## Anti-patterns (reject in review)
- Looking like a **generic bootstrap template**, with no identity.
- Too many colors/shadows/borders: visual noise.
- **Technical jargon in the UI**: the user does not know the system's internal terms.
- **Empty state without guidance**: a blank screen that does not say what to do.
- **Error without a next step**: a message that does not say how to fix it.

The `ranger-design-reviewer` subagent audits each item above when the diff touches the interface.
