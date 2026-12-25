# Contributing to StackRangers

Thanks for helping. A few rules keep the team coherent.

## Principles
- **The main session builds; subagents only verify.** A new agent must be read-only and
  return a short verdict. Methodology the main session applies belongs in a skill.
- **Gates are security code.** Changes to `claude/hooks/` (the engine, `gate-policy.json`, the
  presets, `py.sh`, `run-hook.cmd`) or `claude/settings.json` need a scenario in
  `tests/test_gate_guard.py` (command → expected `ask`/`deny`/`allow`) and a maintainer review.
  Cover Windows and PowerShell forms when the command has one. CI runs on Linux, macOS and Windows.
- **Keep prompts short.** Every line in an agent or skill is read on every call. Prefer a
  checklist item to a paragraph.

- **This repository follows its own method.** A change in behavior leaves a spec in `specs/` and updates
  `docs/behavior/`; the structure and its rules are in `docs/architecture.md`.

## Workflow
1. Fork and branch from `main`.
2. Edit under `claude/` (the payload), `docs/` or `scripts/`.
3. Bump the version in `README.md`, `claude/VERSION`, `claude/.claude-plugin/plugin.json` and
   `.claude-plugin/marketplace.json` (a test checks they match) and add an entry to
   `claude/CHANGELOG.md`.
4. Check locally:
   ```bash
   python3 -m py_compile claude/hooks/gate-guard.py claude/hooks/stop-guard.py claude/skills/eval-harness/scripts/run_evals.py \
     claude/skills/spec-writing/scripts/validate_specs.py claude/skills/architecture/scripts/architecture.py
   bash -n claude/hooks/py.sh claude/hooks/run-hook.cmd scripts/install.sh
   python3 -c "import json; json.load(open('claude/settings.json')); json.load(open('claude/hooks/gate-policy.json'))"
   python3 -m unittest discover -s tests -v
   python3 claude/skills/spec-writing/scripts/validate_specs.py --root . --changed origin/main
   python3 claude/skills/architecture/scripts/architecture.py check --base origin/main
   ```
5. Open a PR. When it merges, `publish-dist` republishes the `dist` branch.

## After a release (maintainers)
Run `python3 scripts/pin_release.py vX.Y.Z` and open a PR with the result. It points both installers
at the new tag and its commit. Until then they keep installing the previous release.

## Lessons from your projects
`/ranger-retro` can turn a lesson into a team change. If it is useful beyond your project, open a
PR here citing the situation that produced it.
