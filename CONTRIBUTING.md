# Contributing to StackRangers

Thanks for helping. A few rules keep the team coherent.

## Principles
- **The main session builds; subagents only verify.** A new agent must be read-only and
  return a short verdict. Methodology the main session applies belongs in a skill.
- **Gates are security code.** Changes to `claude/hooks/gate-guard.py`, `claude/hooks/py.sh` or
  `claude/settings.json` need a test scenario in the PR description (command → expected
  `ask`/`deny`/allowed) and a maintainer review.
- **Keep prompts short.** Every line in an agent or skill is read on every call. Prefer a
  checklist item to a paragraph.

## Workflow
1. Fork and branch from `main`.
2. Edit under `claude/` (the payload), `docs/` or `scripts/`.
3. Bump the version in `claude/VERSION` and add an entry to `claude/CHANGELOG.md`.
4. Check locally:
   ```bash
   python3 -m py_compile claude/hooks/gate-guard.py claude/skills/eval-harness/scripts/run_evals.py \
     claude/skills/spec-writing/scripts/validate_specs.py
   bash -n claude/hooks/py.sh scripts/install.sh
   python3 -c "import json; json.load(open('claude/settings.json'))"
   bash tests/gate_guard_test.sh
   python3 -m unittest discover -s tests
   ```
5. Open a PR. When it merges, `publish-dist` republishes the `dist` branch.

## Lessons from your projects
`/skr:retro` can turn a lesson into a team change. If it is useful beyond your project, open a
PR here citing the situation that produced it.
