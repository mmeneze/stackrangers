# StackRangers

StackRangers keeps what Claude Code builds true to your spec and your architecture. It documents
how any project is built, directs and reviews changes, and stops risky commands until you approve them.

## What you can do with it

- `/ranger:architecture` reads the project, old or new, and writes `docs/architecture.md`: patterns,
  errors, gaps, risks, and rules that a script then checks. It changes no product code.
- `/ranger:check 42` reviews pull request 42 and ends in GO or NO-GO. It treats the change as
  untrusted: it never checks it out or runs its code. With no number, it reviews your current
  branch.
- `/ranger:build add CSV export to the reports page` sets acceptance criteria, implements the
  feature, runs your tests, fixes what the review finds and keeps the spec up to date. Small and medium tasks use a
  lighter flow; medium ones still get one independent reviewer.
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

The full build flow costs more than a lighter workflow. In our latest benchmark (v3.8.1, December
2026) it cost 1.7 and 2.0 times as much as another workflow plugin on two tasks and did not catch
more bugs: none escaped on either side in one, and 2 escaped against 1 in the other. The light flow,
since v3.9.0 the default for medium tasks too, matched that plugin's cost and quality on the smaller task, but needed one human intervention. In
older rounds the full flow let fewer bugs through on one of the tasks (0 and 1 against 3). These are
single runs on two tasks: a signal, not proof.
[All the numbers](https://github.com/mmeneze/stackrangers/tree/main/benchmark).

v3.12.0 also writes a short spec for small and medium tasks. Its cost has not been measured yet.

## What runs on your machine

- A **PreToolUse hook** runs the gate with your local Python 3.8 or later, using only the standard
  library. Without Python, it blocks shell commands instead of letting them through.
- Two **Stop hooks** run when a turn ends. One reads the session transcript on your machine and, if code
  was edited and no test ran after the last edit, sends the agent back once. It lets the turn end if
  Python is missing or it hits an error, and `RANGER_STOP_GUARD=off` turns it off. The other checks the
  structure of the project's specs and behavior docs and never blocks.
- A **SessionStart hook** prints a short reminder of how the gate works.

`settings.json` in this folder is the template that the copy installer (`scripts/install.sh`)
writes to a project's `.claude/settings.json` for installs without the plugin. The plugin's own
hooks are the ones above, in `hooks/hooks.json`.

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
