# Guardrail: completion check (stop-guard)

**What it does:** when the agent is about to end a turn, it reads the session transcript. If code
was edited and no test ran after the last edit, it stops the turn from ending once and names the
files. It judges what ran, not what the agent says it ran.

**When it acts:** at the end of every turn, in Claude Code only. Both installs register it.
Proof: `tests/test_stop_guard.py` `Wiring.test_both_installs_register_it`.

## Decisions

All in `tests/test_stop_guard.py`.

| Decision | Exact case | Proof |
|---|---|---|
| Blocks once | a code edit and no test after it | `test_edit_without_a_test_blocks_and_says_what_is_missing`, `test_edit_after_the_last_test_blocks` |
| Blocks once | a shell edit: `sed -i 's/1/2/' src/app.py`, `> file.py`, `tee`, `Set-Content` | `test_shell_edit_blocks`, `TestCommands.test_shell_edits` |
| Blocks once | an edit by a subagent, or in a git worktree outside the project | `test_subagent_edits_and_tests_count`, `test_worktree_outside_the_project_blocks` |
| Blocks once | a test that never ran: denied, `Exit code 127`, a shell syntax error | `test_failing_run_counts_but_a_command_that_never_ran_does_not` |
| Warns | the agent tries to end again, still untested | `test_blocks_once_then_warns_the_person` |
| Lets end | `pytest -q` after the last edit, even when it fails (`Exit code 1`) | `test_test_after_the_last_edit_ends`, `test_failing_run_counts_...` |
| Lets end | only docs or config changed; a failed edit; an ignored, removed or scratch file | `test_conversation_and_docs_end`, `test_failed_edit_ignored_removed_and_scratch_files_end` |
| Lets end | a project with no tests (Markdown specs are not tests) | `test_project_without_tests_ends`, `test_markdown_specs_are_not_tests` |
| Lets end | a test or a subagent still running in the background | `test_running_work_is_a_pause` |
| Lets end | `RANGER_STOP_GUARD=off` | `test_settings` |

## If the check itself fails

It lets the turn end. It is a quality check, so a bug in it must never trap a session.
Proof: `test_fails_open`.

## What protects the check

The agent cannot switch it off in the settings, because the gate denies writes to
`.claude/settings.json` and the hooks (see [deploy.md](deploy.md)). No test ties the two together
directly: `NO TEST`.

## Known limits

Pinned in `tests/test_guardrail_cards.py` `StopGuardCardLimits`, unless noted.

| Limit | Case, as it behaves today |
|---|---|
| Any recognized test command counts, even one that tests nothing related | `pytest -k no_such_test`, `pytest tests/test_other.py`, `pytest -h` let the turn end |
| Some ways of changing code are not seen as edits | `cp`, `mv`, `patch`, `git apply`, `git checkout other -- src/app.py`, `curl -o`, `python -c` that writes a file |
| A test command it does not recognize causes a false block | `./verify-all` blocks until `RANGER_TEST_COMMAND` matches it (`test_settings`) |
| It blocks once, by design | the second stop ends the turn with a warning (`test_blocks_once_then_warns_the_person`) |

It runs in Claude Code only.

## Breaches found so far

None recorded since it shipped in v3.10.0.

## Why

"The check is that the agent looked, not that it is green." (from `claude/hooks/stop-guard.py`)

**Verified:** v3.12.0, `python -m unittest discover -s tests`.
