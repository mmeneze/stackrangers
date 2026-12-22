# StackRangers

StackRangers adds a verification layer to Claude Code. It reviews finished changes, builds
features with tests and separate reviewers, and stops risky commands until you approve them.

## What you can do with it

- `/ranger:check 42` reviews pull request 42 and ends in GO or NO-GO. It treats the change as
  untrusted: it never checks it out or runs its code. With no number, it reviews your current
  branch.
- `/ranger:build add CSV export to the reports page` sets acceptance criteria, implements the
  feature, runs your tests and fixes what the review finds. Small tasks use a lighter flow with no
  subagents.
- `/ranger:instrument src/api` audits error handling and logging and proposes where to add log
  points. It changes nothing.

Type `/ranger:` to see the other skills.

## The approval gate

A hook checks shell commands, MCP tool calls, edits to the guardrails and reads of `.env` files
before they run.

- It asks you first about deploys, infrastructure and database changes, permission changes, access
  to secrets files, downloaded scripts, and merging or skipping checks.
- It always denies commands such as deleting a root or home folder, disk wipes and `DROP TABLE`,
  and opening `.env` with the Read tool.

The gate matches command text. It is not a sandbox: it does not inspect a script the agent writes
and then runs. Keep production credentials out of the agent's environment.

## What it costs

The full build flow uses more tokens than a lighter workflow. In three benchmark rounds against
another workflow plugin, it cost 1.3 to 3.8 times as much. On one task it let 0 and 1 serious bugs
through, against 3. On a second, small task quality was equal, so the extra cost bought nothing.
Two tasks are a signal, not proof. The light flow has not been measured yet.
[All the numbers](https://github.com/mmeneze/stackrangers/tree/main/benchmark).

## What runs on your machine

- A **PreToolUse hook** runs the gate with your local Python 3.8 or later, using only the standard
  library. Without Python, it blocks shell commands instead of letting them through.
- A **Stop hook** checks the structure of the project's specs and behavior docs. It never blocks a
  session.
- A **SessionStart hook** prints a short reminder of how the gate works.

`settings.json` in this folder is the template that the copy installer (`scripts/install.sh`)
writes to a project's `.claude/settings.json` for installs without the plugin. The plugin's own
hooks are the three above, in `hooks/hooks.json`.

## Data and network

StackRangers has no telemetry and sends nothing to its authors. To review a pull request,
`/ranger:check` fetches it from the repository's GitHub remote with git, and may read its CI status
with the GitHub CLI, using the access you already have. It saves the collected diff on your machine,
outside the repository. Builds write code, tests, specs and docs in your project and run your
project's own commands, which may use the network.

## Install from its own marketplace

```sh
claude plugin marketplace add mmeneze/stackrangers
claude plugin install ranger@stackrangers
```

Then open a new Claude Code session in your project and run `/ranger:setup`, or go straight to
`/ranger:check`.

## Support

- [Site](https://stackrangers.mnzailabs.com)
- [Manual](https://github.com/mmeneze/stackrangers/blob/main/docs/manual.md), also for Copilot,
  Codex, Cursor and Kiro
- [Issues](https://github.com/mmeneze/stackrangers/issues)
- [Security reports](https://github.com/mmeneze/stackrangers/security)

Apache-2.0. Built by MnzAI Labs.
