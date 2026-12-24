---
name: verify
description: End-to-end check that a change to StackRangers works. Use before finishing any task in this repository.
---

# Verify StackRangers

1. `python3 -m py_compile scripts/install.py claude/hooks/gate-guard.py claude/hooks/stop-guard.py`
2. `bash -n claude/hooks/py.sh scripts/install.sh`
3. `python3 -m unittest discover -s tests`
4. `python3 claude/skills/spec-writing/scripts/validate_specs.py --root .`
5. Site changes: `cd website && npm ci && npm test && npm run build`, then `npm run preview` and check the page on desktop and mobile widths.
6. Gate changes: add the scenario to `tests/test_gate_guard.py`, one command that must match and one close to it that must not.
7. If anything fails, fix it and start again from step 1.

CI also runs on macOS and Windows: say so when only one system was tested.
