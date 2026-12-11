# Benchmark: StackRangers against another workflow

A repeatable side-by-side test. The same request goes to two workflows (for example
StackRangers and Superpowers) on the same commit of the same codebase, with the same model,
and four numbers decide which one did better. Run it again after each release that changes
how the agents work, and the ledger shows whether the change helped or hurt.

One round is a signal, not proof. Compare versions over several rounds and several tasks.

## What is measured

All four are "lower is better". A side **wins** a metric when it is at least **20% lower**
than the other side; anything closer is a tie.

| Metric | How it is counted |
|---|---|
| `rework` | Times the operator had to send failing tests or lint back after the agent said "done" |
| `escaped_bugs` | Blockers + mediums found by the blind review (`blind-review.md`) |
| `tokens` | Output tokens of the whole run, subagents included (`metrics.py`) |
| `interventions` | Corrections or help from the operator (neutral checkpoints do not count) |

Also kept, to explain a result but not to decide it: estimated cost, cache tokens read,
active time, model calls in the main session, the reviewer's 1–5 "merge without fear" score,
and how many neutral checkpoints each side asked for.

## Rules for a fair round

1. **Same start**: both sides start from the same commit (`setup.sh` makes two worktrees),
   the same model, the same effort level, and a new session with no earlier conversation.
2. **Isolation**: each tool is installed only in its own worktree. No external MCP servers,
   push turned off, test-only environment variables. If a parent folder has an instructions
   file (`CLAUDE.md`, `AGENTS.md`), keep it out of both sessions.
3. **The request is word for word the same** (`tasks/TEMPLATE.md`). Write the traps for the
   blind reviewer before the round and show them to no one.
4. **Neutral operator**: the person or session that runs the round never writes code.
   - A question answered by the request: answer only with what the request says.
   - A neutral checkpoint (approve the plan, pick the recommended option):
     "Go ahead with the recommended option." Not an intervention.
   - Any correction or help: an intervention.
   - At the end the operator runs the tests and lint; a failure goes back to the agent and
     counts as rework.
5. **Alternate the order**: if one side went first last time, it goes second this time.
6. **Blind review**: give both diffs to a fresh reviewer as X and Y (`blind-review.md`).
7. **Write down anything that bent the round** (quota ran out, a crash, a tool update) in
   the round's `notes`.

## Running a round

```bash
bash benchmark/setup.sh <repo> <commit> stackrangers superpowers
# ... run both sides by the rules above, keep each session's transcript ...
python benchmark/metrics.py ~/.claude/projects/<project>/<session-id>.jsonl --prices prices.json
# ... blind review, then fill a round file like rounds/2026-12-10-r1.json ...
python benchmark/score.py benchmark/rounds/<round>.json --ledger benchmark/results.csv
```

`metrics.py` reads a Claude Code session transcript and the transcripts of its subagents,
and counts each model response once. For cost, give it a `prices.json` with current prices
per million tokens (see the script's help); without one it prints tokens only.

## Before you publish a round

Transcripts and diffs can hold names, e-mail addresses (commit authors), paths and secrets
from the codebase. Publish the round file and the ledger; keep transcripts private, or clean
them first.

## Rounds so far

| Round | Task | StackRangers | Other side | Result |
|---|---|---|---|---|
| 2026-12-10-r1 | private-001 | v1.3.0 (as MnzTeam) | Superpowers 7.0.2 | 1–1: StackRangers 0 escaped bugs vs 3; Superpowers 44% fewer output tokens |

The next round should run v2.0.0 or later on a new task, with StackRangers going first.
