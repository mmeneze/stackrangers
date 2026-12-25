---
project: stackrangers
updated: 2026-12-25
commit: f1275a5
status: draft
---
# Architecture of StackRangers

> How this repository is built today, and the rules new code follows. What it does is in
> `docs/behavior/`. Change this file in the same PR as the structure.

## 1. In short
StackRangers is a plugin made of prompts (agents and skills in Markdown) plus a few Python scripts that use only
the standard library. The scripts run on the user's machine, inside the coding agent's hooks or when a skill
calls them. There is no server, no database and no build step for the payload. Merging to `main` publishes
`claude/` to the `dist` branch.

## 2. Pattern
- **In use:** independent single-file scripts behind one launcher, with policy as data. Verified:
  `claude/hooks/py.sh` finds Python for every script; `claude/hooks/gate-policy.json` holds the gate's patterns;
  `scripts/install.py` translates one payload into each host's layout (an adapter per host).
- **Intended:** the same. Each script must work alone, because the installers copy folders separately.

## 3. Modules
| Module | Responsibility | Uses |
|---|---|---|
| `claude/hooks` | gate before a command, completion check when a turn ends | its policy file |
| `claude/skills/*/scripts` | one script per skill, called by the prompts | nothing in the project |
| `claude/skills`, `claude/agents` | the method: what to do and who checks | the scripts, by path |
| `scripts` | installers and the release pin | the payload, as files |
| `benchmark` | side-by-side test kit and its ledger | nothing in the payload |
| `website` | public site | links to the payload on GitHub |

## 4. Main flows
1. The agent runs a command → host hook → `py.sh` → `gate-guard.py` → allow, ask or deny.
2. `/ranger:build` → prompt → `validate_specs.py` and `architecture.py` → reviewers → GO or NO-GO.
3. `install.py --target X` → pinned release → rewritten paths → the project's folder.

## 5. Data and integrations
| What | Where it is touched | If it fails |
|---|---|---|
| the pinned release on GitHub | `scripts/install.sh`, `scripts/install.py` | a different commit stops the install |
| the user's git repository | `scan_diff.py`, `architecture.py`, `validate_specs.py` | "cannot check", never a pass |
| the session transcript | `claude/hooks/stop-guard.py` | the turn is allowed to end |

## 6. Rules
Checked by `architecture.py check` in CI.

```json rules
{
  "layers": {
    "hooks": {"paths": ["claude/hooks/**"], "forbid": ["requests", "yaml", "urllib", "socket"]},
    "skill scripts": {"paths": ["claude/skills/**"], "forbid": ["requests", "yaml", "urllib", "socket"]},
    "installers": {"paths": ["scripts/**"], "forbid": ["requests", "yaml"]},
    "benchmark": {"paths": ["benchmark/**"]},
    "website": {"paths": ["website/**"]}
  },
  "no_cycles": true,
  "unmapped": "error"
}
```

For the reviewers:
- The payload uses only the Python 3.8 standard library and never opens a network connection itself.
- A guard that cannot decide denies (`gate-guard.py`); a reminder that cannot decide lets go (`stop-guard.py`).
- Subagents read and verify. Only the blind acceptance tester writes, and only tests.
- Each capability ships once: a command or a skill, not both.

## 7. Where new code goes
| You are adding | It goes in | Copy the style of |
|---|---|---|
| a command pattern for the gate | `claude/hooks/gate-policy.json`, with a scenario in `tests/test_gate_guard.py` | its neighbours |
| a check a prompt needs | `claude/skills/<skill>/scripts/` | `validate_specs.py` |
| a rule for reviewers | the agent's file, plus `build/reviewers/combined.md` for medium work | |
| a new command | `claude/skills/<name>/` and the command lists of both installers | `check` |
| support for a new host | `scripts/install.py`, with a contract test | `cursor` |

## 8. Findings
| # | Kind | What and where | Verified? | What it causes | Direction |
|---|---|---|---|---|---|
| A-1 | risk | the command list is written in `scripts/install.py` and three times in `scripts/install.sh` | verified | a new command can be missing from one installer | a test compares them (`tests/test_check.py`); a single list would be better |
| A-2 | gap | host payloads for Codex, Cursor and Kiro are tested by contract, not on live hosts (`README.md`) | verified | a host change can switch the gate off unnoticed | a live check per host before a release |
| A-3 | risk | the gate reads command text (`claude/hooks/gate-guard.py`), so a script the agent writes is not inspected | verified | a destructive script can pass | documented; production credentials stay out of the environment |
| A-4 | gap | whether the prompts work is known only by runs with a real model; tests check their text | verified | a prompt can get worse with green tests | planted-error runs, the open criteria of specs 001 to 004 |

## 9. Safe to change?
| Area | Tests that protect it | Before touching it |
|---|---|---|
| `claude/hooks` | good, on three systems | a scenario that must match and a close one that must not |
| `claude/skills/*/scripts` | good, except `run_evals.py`, which no test runs | add tests to `run_evals.py` first |
| prompts | text contracts only | run it with a real model |
| installers | good | both, on Windows too |

## 10. Open questions
- Status is `draft` until the maintainer confirms section 2.

## 11. Not read
Shell scripts are counted, not parsed. The benchmark's private tasks are in no public file.
