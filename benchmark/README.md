# Benchmark: StackRangers against another workflow

A repeatable side-by-side test. The same request goes to two or more workflows (for example
StackRangers, Superpowers and Claude Code with no plugin) on the same commit of the same codebase, with the same model,
and four numbers decide which one did better. Run it again after each release that changes
how the agents work, and the ledger (`results.csv`) shows whether the change helped or hurt.

One round is a signal, not proof. Compare versions over several rounds and several tasks, and give each
side several runs (`"runs": 3` in the pack): one run per side cannot tell luck from a real
difference.

## What is measured

All four are "lower is better". A side **wins** a metric when it is at least **20% lower**
than every other side; anything closer is a tie. With several runs per side the median decides, and
the scoreboard lists every run.

| Metric | How it is counted |
|---|---|
| `rework` | Times the operator had to send failing tests or lint back after the agent said "done" |
| `escaped_bugs` | Blocker and medium bugs that got through: failing **hidden tests** (or, without them, the blind review) |
| `cost_usd` | API-equivalent cost of the whole run, subagents included (`metrics.py`) |
| `interventions` | Corrections or help from the operator (neutral checkpoints do not count) |

Also kept, to explain a result but not to decide it: tokens, model turns, active time, gate prompts
seen, minor bugs, neutral checkpoints and the diff size.

**What each workflow really did** is part of the result. A plugin that is installed may still run only
part of its process, and then its cost and its bugs are not those of the process it advertises. The
scoreboard, the round file and the ledger record the plugins, skills and subagents of every run. List the
skills that make up a side's full process in `expects_skills` (`x|y` accepts either), and the scoreboard shows which ones never
ran. A slash command typed in the prompt (`/ranger:build`) is not counted as a skill call.

## A task pack

A task is a folder with `pack.json` (see `pack.example.json`), `task.md` (the request, word for
word the same for every side, format in `tasks/TEMPLATE.md`) and the **hidden tests**.

Hidden tests turn "escaped bugs" into something a script counts, so the number does not depend
on who reviews. Write them before the round, from the traps a good change must handle, and
show them to no side. Each test name starts with `[severity:ID]`, for example
`[blocker:F1] a post exactly at the average scores 1.0`. Tests that share an ID are one bug.
`blocker` and `medium` count as escaped bugs; `minor` is reported apart. The test runner must
print TAP (`ok 1 - [...]` / `not ok 2 - [...]`), as `node --test` and `pytest --tap` do.
After the run, `score.py final` copies the hidden tests in, runs them and removes them. It also saves `final-<run>.diff`, with what the
agent left uncommitted.

A pack for a private codebase stays private; only its id and the scores come here.

## Rules for a fair round

1. **Same start**: all sides start from the same commit, the same model, the same effort
   level, and a new session with no earlier conversation. Run the pack's `prepare` step
   (for example a placeholder `.env.test`) in every copy.
2. **Isolation**: each tool is loaded only by its own side (`plugin_dir` in the pack), and `SETTINGS`
   turns off the plugins of your user account. Check the Plugins column: plain Claude Code must show none. No external MCP servers
   (`run_turn.sh` uses `--strict-mcp-config`), push turned off, test-only environment variables.
3. **Neutral instructions**: no instructions file may describe either workflow. Keep any
   parent-folder `CLAUDE.md`/`AGENTS.md` out of every session, and remove mentions of either
   framework (its commands, agents or steps) from the product's own `CLAUDE.md`/`AGENTS.md` in
   **every** copy. In the first round the product's `CLAUDE.md` described the StackRangers
   loop, and the other side obeyed it.
4. **The request is word for word the same.** Only the pack's `prompt_prefix` differs
   (`/ranger:build ` for StackRangers, nothing for a workflow that picks its own skills). If a prefix asks
   a workflow for its full process, say so in the round's notes.
5. **Neutral operator**: the person or session that runs the round never writes code, and logs
   every message it sends in `ops-<run>.json` (`{"type": "checkpoint" | "intervention" |
   "rework", "text": ...}`).
   - A question answered by the request: answer only with what the request says.
   - A neutral checkpoint (approve the plan, pick the recommended option):
     "Go ahead with the recommended option." Not an intervention.
   - Any correction or help: an intervention.
   - At the end the operator runs the checks; a failure goes back to the agent as rework.
6. **Alternate the order**: if one side went first last time, it goes later this time. With several runs,
   go through all sides once before the second run of any side.
7. **Write down anything that bent the round** (quota ran out, a crash, a tool update, a shim
   on `PATH`) in the pack's `known_biases`.

## Running a round (headless)

```bash
bash benchmark/setup.sh <repo> <pack-dir> results  # one clean copy per run (arm-a-1, arm-b-1...), prepare step
bash benchmark/run_turn.sh results a-1 1 prompt-a.md # one operator turn; prints the session id to resume
bash benchmark/run_turn.sh results a-1 2 next.md <session-id>
# ... same for every run; with "runs": 1 the run is just the side: a, b ...
python benchmark/metrics.py headless results a-1     # writes metrics-a-1.json
python benchmark/score.py final results a-1 <pack-dir> # checks + hidden tests
python benchmark/score.py compare results            # scoreboard.md and round.json
python benchmark/score.py round results/round.json --ledger benchmark/results.csv
```

`run_turn.sh` runs `claude -p` with stream-json output and `--permission-mode bypassPermissions`,
so run it only in throwaway copies with test-only credentials. The gate's "ask" prompts are
counted (`gate_prompts_seen`), not answered.

**Interactive rounds** work too: `python benchmark/metrics.py session
~/.claude/projects/<project>/<session-id>.jsonl --prices prices.json` reads a session and its
subagents. Interactive transcripts carry no cost, so give it current prices per million tokens.

## Before you publish a round

Transcripts and diffs can hold names, e-mail addresses (commit authors), paths and secrets
from the codebase. Publish the round file and the ledger; keep transcripts, packs of private
codebases and their hidden tests private.

## Rounds so far

| Round | Task | StackRangers | Other side | Result |
|---|---|---|---|---|
| 2026-12-10-r1 | private-001 | v1.3.0 (as MnzTeam) | Superpowers 7.0.2 | 1–1: StackRangers 0 escaped bugs vs 3; Superpowers 31% cheaper |
| 2026-12-14-r2 | private-001 | v3.0.0 (ranger plugin) | Superpowers 7.0.2 (round 1 result, not re-run) | 1–1: StackRangers 1 escaped bug vs 3; Superpowers 25% cheaper |
| 2026-12-14-r3 | private-002 | v3.1.0 | Superpowers 7.0.2 | 0–2: no escaped bugs on either side; Superpowers 74% cheaper, 65% faster and no intervention vs 1 |
| 2026-12-22-r4 | private-002 | v3.8.1 (default) | Superpowers 7.1.0 | 0–1: no escaped bugs on either side; Superpowers 40% cheaper |
| 2026-12-22-r5 | private-002 | v3.8.1 (`--light`) | Superpowers 7.1.0 (same run as round 4) | 0–1: no escaped bugs, same cost; StackRangers needed 1 intervention |
| 2026-12-22-r6 | private-001 | v3.8.1 (default) | Superpowers 7.1.0 | 0–2: StackRangers 2 escaped bugs vs 1; Superpowers 51% cheaper |
| 2026-12-25-r7 | private-003 | v3.10.1 (light mode by default) | Superpowers 7.1.0 (asked for its full process) and Claude Code 2.1.220 (no plugin) | Claude Code 1, others 0: no escaped bugs on any side; Claude Code 32% cheaper than StackRangers and 55% cheaper than Superpowers (medians of 3) |

**What Superpowers ran.** Its transcripts were read again on 2026-12-22. In round 1 it ran its full process:
brainstorming, plan, execution, TDD and a reviewer. In rounds 3, 4 and 6 it ran **only its TDD skill**
(round 5 reuses the round 4 run): no plan and no reviewer. So its cost in those rounds is not the cost of
its full process, and the drop from US$13.16 to 5.42 on private-001 cannot be credited to version 7.1.0
alone. In round 7 the request asked for its full process, and all three runs used it. The ledger lists the
skills and subagents of every round, read from the transcripts.

Round 2 replays the same task against the recorded round 1 result. Its hidden tests found one medium bug in StackRangers 3.0.0 that its own reviewers missed (the hour map drops unscored posts once one post has a score).

Round 3 used a new task that neither side had seen. It was small and well specified, and
StackRangers lost it: the same quality at 3.8 times the cost. Light mode (v3.3.0) was built in response.

Rounds 4 to 6 ran on the same day with Superpowers 7.1.0. Default mode was named as the deciding run
before anything started, so light mode is its own round. StackRangers got cheaper on both tasks
(US$12.40 to 7.88, and 17.64 to 11.00) but missed both cost targets, and on private-001 it let two bugs
through. Superpowers' own cost on private-002 went from US$3.27 to 4.73 between versions, so small
differences between rounds mean little. One bug in round 6 is debatable: StackRangers left unscored
posts out of the hour map on purpose; without it the bugs tie at 1 and Superpowers still wins on cost.

Round 7 is the first with plain Claude Code, with three runs per side and on a third task. Every run passed all
23 hidden tests. In calibration a naive solution failed 7 of them, but the model avoided every trap with no
plugin, so the task could not tell the sides apart on quality, only on cost. Costs varied a lot inside one side
(US$6.29 to 12.87 for Superpowers), which is why one run per side is not enough. One defect outside the hidden
tests was found in eight of the nine runs; only one Superpowers run fixed it, after its reviewer subagent. **The
next task has to be one that plain Claude Code gets wrong in calibration**, or it will measure cost alone.
