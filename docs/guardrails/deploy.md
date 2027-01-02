# Guardrail: deploy (gate)

**What it does:** before the agent runs a command, the gate reads its text. If the command
publishes or pushes code toward production, you get a one-tap approval: approve and the agent runs
it, deny and nothing runs.

**When it acts:** every Bash or PowerShell command, and MCP tools whose action name is deploy,
publish, promote and the like. In Codex, Cursor and Kiro an approval becomes a block, and the agent
hands you the command to run yourself.

## Decisions

| Decision | Exact case | Proof |
|---|---|---|
| Asks | `git push origin main`, `git push origin feat:"main"` | `tests/test_gate_guard.py` scenarios, `test_push_reasons` |
| Asks | `git push`, `git push origin HEAD` (no explicit branch) | `tests/test_gate_guard.py` scenarios |
| Asks | `git${IFS}push origin main` and other shell spellings or aliases | `tests/test_gate_guard.py` `ShellExpansion` |
| Asks | `git push --force origin x`, `git push -f origin feat`, `--force-with-lease` | scenarios; `DEPLOY_RULES` |
| Asks | `git push origin :feat`, `--delete`, `+feat`, `--mirror`, `--all` | `tests/test_guardrail_cards.py` `DEPLOY_RULES` |
| Asks | `npm publish`, `cargo publish`, `twine upload dist/*`, `gem push app.gem` | scenarios, `RiskyCommands`; `DEPLOY_RULES` |
| Asks | `render deploy`, `fly deploy`, `vercel --prod`, `netlify deploy --prod` | `DEPLOY_RULES` |
| Asks | `wrangler deploy`, `firebase deploy`, `gh workflow run deploy.yml`, `gh release create v1` | `DEPLOY_RULES`; `RiskyCommands` |
| Asks | `railway up`, `kamal deploy`, `az webapp deploy`, `heroku releases:rollback`, `git push heroku main` | `DEPLOY_RULES`; `RiskyCommands` |
| Asks | MCP action `deploy-edge-function` | `tests/test_gate_guard.py` `McpAndRead` |
| Allows | `git push origin feature/x`, `git push -u origin feature/x` | scenarios |
| Allows | `vercel`, `netlify deploy` (preview deploys) | `DEPLOY_RULES` |

## If the gate itself fails

It blocks. A missing or broken policy, a bad pattern or unreadable hook input denies the call with
the reason. Proof: `GatePolicy.test_missing_policy_fails_closed`, `test_broken_json_fails_closed`,
`test_bad_regex_fails_closed`, `test_unreadable_input_fails_closed`.

## What protects the gate

The agent cannot edit the policy or the hooks, from the shell or with its file tools. Proof:
`FileEdits.test_guardrails_are_denied`, `FileEdits.test_plugin_root_is_denied`, and the `deny`
scenarios such as `cp x ./.claude/settings.json`.

## Known limits

All pinned in `tests/test_guardrail_cards.py` `DEPLOY_LIMITS`.

| Limit | Case, as it behaves today |
|---|---|
| It reads text, it is not a sandbox: wrappers and scripts are not inspected | `npm run deploy`, `make deploy`, `./deploy.sh`, `ssh prod ./deploy.sh` are allowed |
| Only `main` and `master` are protected branches, and the list is in the engine, not the policy | `git push origin develop`, `git push origin release/1.0` are allowed |
| Tools not in the policy pass | `docker push example/app:latest`, `aws s3 sync dist s3://site` are allowed |
| `--dry-run` is handled unevenly | `npm publish --dry-run` asks; `pnpm publish --dry-run` is allowed |

Git aliases already in your git config are not visible either (see the manual). The defense for
all of these is to lock the target: keep production credentials out of the agent's environment.

## Breaches found so far

- **Up to v3.3.5:** `git${IFS}push` and other shell spellings of a push passed (#34). Fixed in
  v3.3.6. Regression: `ShellExpansion` cases.
- **v3.3.2 to v3.3.4:** the new push scanner missed nested forms such as
  `(git push origin feat && git push)` and `x=$(git push origin feat; git push)` (#33). Fixed in
  v3.3.3 to v3.3.5. Regression: the subshell and substitution scenarios.
- **v3.9.0 to v3.10.0:** a redirection such as `2>&1` before a path let inline `python -c` or
  `node -e` write to `.claude/settings.json`, which protects this gate. Fixed in v3.10.1 (#60).
  Regression: `tests/test_build_contract.py::test_inline_code_stops_at_the_end_of_its_command`.

## Why

"Approval is always human; execution can be the agent's." (from `claude/hooks/gate-guard.py`)

**Verified:** v3.13.0, `python -m unittest discover -s tests`.
