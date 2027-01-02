# CHANGELOG — StackRangers

The installed version is in `.claude/VERSION`. Format: SemVer. When you change the team, bump
the version here and in `VERSION`, and describe the change.

## v3.13.0 — the gates no longer favor one hosting provider
- **gate-policy, same action on any platform**: the rules were written around a few providers (three for Supabase, one for Render) and let the same action pass on others. They now follow the kind of action:
  - **deny, `deletion`**: deleting a whole hosted project, app, site or database, on Supabase, Heroku (apps and add-ons), Fly.io, Neon, PlanetScale, Turso, DigitalOcean, Netlify or Vercel. Before, only `supabase projects delete` was denied.
  - **ask, `deploy`**: `railway up`, `kamal deploy`/`rollback`, `render deploys create`, `doctl apps create-deployment`, `eb deploy`, `azd up`, `az webapp deploy`, `az containerapp up`, `heroku releases:rollback` and `container:release`.
  - **ask, `migration-prod`**: Liquibase, Atlas, Sqitch, golang-migrate with `-database`, PlanetScale deploy requests, `php artisan migrate --force`, and a migration with `RAILS_ENV`, `NODE_ENV`, `APP_ENV` (and similar) or `DJANGO_SETTINGS_MODULE` set to production on the same command.
  - **ask, `data`**: `heroku pg:reset`, `pg:backups:restore`, `pg:copy`, `neonctl branches reset`/`restore`, `fly volumes destroy`.
  - **ask, `permissions`**: `az role assignment create/delete/update`, `heroku access:add/remove/update`. **`deletion`** also asks for `doctl … delete`, as it did for `gcloud` and `az`.
- **Nothing was loosened**: every rule that existed still asks or denies the same commands; the Supabase and Render rules stay.
- **Limits**: a migration whose production setting comes from an `export` in an earlier command, a `.env` file or a script is not seen. Local and test migrations stay routine.

## v3.12.0 — living spec, architecture with rules, and a reader for any codebase
- **New `/ranger:architecture`**: reads any project, old or new, and writes `docs/architecture.md`: the patterns in use, architecture errors, gaps and risks with file:line, where new code goes and what is safe to change. With `--plan <goal>` it turns a re-architecture into small specs that ship alone and can be reverted, with characterization tests first. With no code yet, it chooses the pattern and writes the rules.
- **New agents**: `ranger-architecture-reader` (reads the codebase) and `ranger-spec-keeper` (compares request, code, specs, decisions and behavior docs). Both are read-only.
- **Architecture rules checked by a script** (`architecture.py check`): layers, who may use whom, packages a layer may not import, circles and files with no home. Existing violations become known debt in `docs/architecture-baseline.json`, which only shrinks, so an old system can adopt it on day one. With `--base` it reports a change that loosens the rules to allow itself. It reads imports in Python, JavaScript/TypeScript, Java, Kotlin, C#, Go, PHP, Ruby, C/C++ and COBOL, never runs the project, and names the languages it did not read.
- **Pattern guide** in `architecture-design`: which structure and which design pattern for which situation, and when not to use each.
- **`ranger-architect-reviewer` also reviews the finished code**, not only the plan.
- **`/ranger:build` leaves a spec in every size.** Small and medium work writes a short one, with its decisions, and updates the behavior docs. `validate_specs.py --changed <base>` fails when code changed and no spec did. This adds some cost to light mode; it has not been measured yet.
- **Regression in every mode**: the whole suite runs once after the last edit, and each fixed bug needs a test that failed first. Without them the build is NO-GO until you decide.
- **`/ranger:build` is half as long** (2,323 to about 1,200 words). It says who answers for each part and what must be proven, and no longer tells the model how to write code.
- **`/ranger:check`** also compares the change with the architecture rules, the specs and the behavior docs, when the project has them.
- **Measured once**, on a private product of 638 source files with Sonnet 5.5. The independent reviewer found a business rule in a route, a limit that contradicted a spec and an unrecorded decision in 5 of 5 reviews each, and raised no false alarm in 5 reviews of a correct change. The tests and the rules script passed in all of them, so only the review caught these. The defects were small and easy to see, all in one module. Reading the whole product took 13.5 minutes and US$7.54: 11 of its 12 findings were right and one was partly wrong.
- **Fixed from that run**: reviewers cite the line in the file, not in the diff (6 of 15 got it wrong); the reader searches the whole project before it says something does not exist; the scan lists imports that point to no file.
- **Not measured yet**: `/ranger:check`, the dedicated agents of large work, and what the short spec adds to the cost of small and medium work.

## v3.11.0 — forced removal of worktrees and branches asks first
- **gate-policy `ask`, group `deletion`**: `git worktree remove --force` (or `-f`) and `git branch -D` (also `-d -f`, `--delete --force`) now need approval, because they delete uncommitted files or unmerged commits. `git worktree remove` and `git branch -d` stay routine: git itself refuses when work would be lost.

## v3.10.1 — inline code with a redirection is checked again
- **gate-guard, self-protect**: since v3.9.0 the check on inline `python -c` / `node -e` stopped at the `&` of a redirection such as `2>&1`, `&>` or `>&2`, so `python -c "...open(sys.argv[1],'w')..." 2>&1 ".claude/settings.json"` was allowed and could empty the settings file. A redirection no longer ends the command, and a guardrail path in the same command now counts whether or not a quote follows it. A guardrail path in the next command still does not count.

## v3.10.0 — no finishing with untested code
- **New completion check** (`hooks/stop-guard.py`, Claude Code only): when a turn ends, a Stop hook reads the session transcript. If code was edited and no test ran after the last edit, it blocks the stop once and names the files and what is missing. If the turn still ends untested, you see a warning.
- **Never loops**: it lets the turn end whenever Claude Code is already continuing because of a Stop hook.
- **Stays quiet** for conversation, docs, config, styles, ignored or deleted files, files outside a repository, projects with no tests, and while a test or a subagent still runs in the background.
- **Counts the whole session**: edits and tests by subagents, edits in git worktrees, and common shell edits (`sed -i`, `> file.py`, `tee`, `Set-Content`).
- **Works in any session**, with or without `/ranger:build`, and next to Superpowers.
- **Settings**: `RANGER_STOP_GUARD=off` turns it off, `RANGER_TEST_COMMAND` (a regex) adds a test command it does not recognize.
- **Replaces the reminder** the Stop hook used to print. Claude Code never passed that text to the agent.
- **Limits**: it checks that a test ran, not that it passed or covers the change. Edits made by a script the agent runs are not seen. Its effect on bugs and cost has not been measured.

## v3.9.1 — the spec validator reads criteria that wrap
- **Spec validator, S5 and S10**: only the first line of an acceptance criterion was read, so a `— check:` (or a "then") on a wrapped line or nested item was reported as missing. The whole criterion is read now, up to a blank line, a heading or the next item. A criterion with no check of its own is still an error.

## v3.9.0 — light mode for medium tasks, and the defects of rounds 4 to 6
- **`/ranger:build` runs M tasks light by default**, including a new endpoint or MCP tool that reuses an existing auth check or scope unchanged. L work, auth changes, secrets, payments, migrations, deploys, new integrations and surface that is public or needs new access rules still run full. `--full` forces the complete flow. In round 5 light mode matched Superpowers in quality and cost, where the full flow cost 1.7 times as much. This default itself has not been measured yet.
- **M tasks keep one independent reviewer in light mode**: a single foreground agent that gets the diff as a file, the request word for word and the review checklist, not the author's summary. S tasks still review their own diff.
- **A finding that breaks the request blocks GO**, in every mode and size, whatever severity the reviewer gave it. Reviewers now read the request, try to break each prohibition and criterion with a concrete input, and quote the rule. In round 6 a reviewer saw a leak the request forbade, called it minor, and the build shipped it.
- **New "Not fixed" list** in the build report: every finding left open and the reason, or `none`. The readiness line counts them.
- **Checks run in the foreground**: the build never ends a turn to wait for a background command. In a headless run that stopped the work halfway (the one intervention of round 5).
- **Spec validator, S8**: when a behavior is missing from the map, the message shows the expected heading, `### B-1: <short name>`. The build may read `behavior-template.md` when it creates a map.
- **gate-guard, false positive**: inline `python -c` / `node -e` code was denied when a guardrail path appeared only in a *later* command of the same line. The rule now stops at the end of that command. Arguments, glued quotes and code with `$( )`, `$''` or backticks are checked as before.
- **Reviewers**: items that were shown before and now disappear are a BLOCKER even when it was on purpose, unless the request asks for it. Filters for personal data in free text are tried with an @handle, an e-mail and a profile link with and without `https://`.
- **Upgrading a copy install**: if you edited your `gate-policy.json`, take the first `deny_whole` entry from `gate-policy.json.new`. Plugin installs get it on update.

## v3.8.2 — an accurate plugin listing
- **Plugin README**: said StackRangers makes no network calls, but `/ranger:check <PR>` fetches the pull request from GitHub and may read its CI status. The new "Data and network" section says so.
- **Plugin README**: now shows what the full build flow costs, including the rounds it lost, and that the gate is not a sandbox.
- **`plugin.json`**: the description says what the plugin does and that it needs Python 3.8+.
- No change in behavior.

## v3.8.1 — the check scanner closes the gaps its first live run found
- **Hidden instructions**: invisible tag characters after a black flag emoji were not reported. Only the flags of England, Scotland and Wales pass now. Runs of variation selectors are a BLOCKER, and more invisible characters are flagged.
- **Long lines**: a credential or install script after the 20,000th character of a line was missed. Whole lines are scanned now, in every file type.
- **Download and run**: also catches `| /bin/bash`, `| sudo -E bash`, `bash <(curl …)`, `bash -c "$(curl …)"`, `| tee f | bash` and `iex (irm …)`, in any letter case. `| python3 -m json.tool` and similar filters are not flagged.
- **Renamed files** are scanned whole, and paths containing ` b/` are read correctly.
- **Your own secrets**: an untracked `.env` or key file is reported without copying its content to the temporary diff.
- **Skill**: says that exit code 1 means findings, not failure, that a small change still gets a reviewer, and which defects are always a BLOCKER.

## v3.8.0 — check any change before merge
- **New `/ranger:check`** (`/ranger-check` in the other agents): reviews a finished change, whoever or whatever wrote it, and ends in GO or NO-GO. It takes a pull request number, a `base..head` range, or nothing for the current branch. No spec or setup needed.
- **Read-only, and the change is untrusted**: a PR is fetched, never checked out; its code and tests are never run (CI is read instead); text in it that tries to instruct the reviewer is a BLOCKER. The skill declares no `allowed-tools`, so it pre-approves nothing.
- **New `skills/check/scripts/scan_diff.py`** (standard library only): collects the diff and flags hidden or bidirectional characters, credentials (never printed), install scripts, CI workflows and unpinned actions, `pull_request_target`, agent configuration, dependencies from outside the usual registry, download-and-run lines, obfuscated code, binaries, symlinks and skipped or deleted tests. If the change cannot be collected it exits 2 instead of reporting it clean.
- **Limits**: the scan matches patterns, so a clean scan is not proof. `--pr` needs a GitHub remote named `origin`.

## v3.7.0 — the gate covers infrastructure, data, secrets, remote code and MCP
- **New `ask` groups**: `infra` (Terraform, OpenTofu, Terragrunt, kubectl, Helm, Pulumi, CDK), `data` (`prisma migrate reset`, framework database resets, SQL that writes through a client), `secrets` (printing, sending or committing `.env`, private keys and cloud credentials), `remote-code` (`curl … | bash`, `bash <(curl …)`, `iex (irm …)`, download then run) and `review-bypass` (`gh pr merge`, `gh pr review --approve`, `--no-verify`).
- **MCP tools are gated** (`mcp__.*`): by action name (`mcp_ask`), by SQL (`DROP`/`TRUNCATE` denied, other writes ask), by the shell command they carry, and by the guardrail paths they write. Before, an MCP tool could apply a migration with no prompt from the gate. The Codex and Cursor adapters register MCP calls too.
- **`.env` in the plugin**: opening a `.env` file with Read is now denied in plugin installs, as copy installs already did. `.env.example`, `.sample`, `.template` and `.dist` pass.
- **More `deletion`**: `git checkout -- .`, `git restore .`, `git stash drop`, `xargs rm`, `docker compose down -v`, bucket and cloud resource deletion ask. `terraform -chdir=… destroy` and `apply -destroy` are now denied; they slipped past the old rule.
- **Policy file**: new optional lists `ask_whole`, `mcp_ask` and `sql_ask`.
- **Upgrading**: plugin installs get this on update. Copy installs: if you edited `gate-policy.json`, merge the new lists from `gate-policy.json.new`, and if you wrote your own `settings.json`, add the `mcp__.*` hook. For Codex and Cursor, run the installer again.
- **Still not caught**: scripts the agent writes and then runs, inline code (`python -c "open('.env')"`), globs (`cat .en*`), and MCP actions whose name hides what they do. Expect a prompt when a commit message quotes a gated command.

## v3.6.0 — architecture reviewer gets reference lenses
- **New `architecture-design/resources/review-lenses.md`**: a compact checklist of mainstream design principles, grouped by change type (boundaries and dependencies, SOLID, data and migrations, contracts and APIs, integrations, security by design, runtime and operations, patterns and fitness functions), each line with an id, and the primary sources at the end (Clean Architecture, ports and adapters, Parnas, Ousterhout, GoF, DDD, ISO/IEC 25010, RFC 9457, Saltzer & Schroeder, OWASP A06, Twelve-Factor, Release It!, evolutionary architecture). A short section lists debated practices that never block on their own.
- **`ranger-architect-reviewer`**: classifies the plan by change type, reads section A plus only the matching sections, and cites the lens id in each finding. Output block unchanged; if neither install path reads it falls back to its built-in checks and says so. It never searches the project for the file, so a same-named file in the repository under review cannot pose as the reference.
- **`architecture-design` skill**: links the lenses for ADR authors.

## v3.5.0 — each capability ships once
- **Merged duplicates**: three methodology skills repeated what a command already did, so a project showed both (e.g. `ranger-retro` next to `retrospective`). Each pair is now one skill under the command's name:
  - `retrospective` → **`retro`** (`/ranger:retro`): the full lesson routing lives in the command.
  - `product-discovery` → **`idea`** (`/ranger:idea`): the PRD method lives in the command.
  - `repo-standards` → **`repo-setup`** (`/ranger:repo-setup`): the P0/P1/P2 standard moved to `skills/repo-setup/resources/standard.md`, its only copy; `ranger-repo-auditor` reads it from there.
- **They still start on their own**: `retro`, `idea` and `repo-setup` no longer carry `disable-model-invocation`, so they trigger in the same situations the old skills did (a repeated correction, an idea without a spec, a new repository or an audit request) as well as by name. On Codex they no longer get `allow_implicit_invocation: false`. They also drop `allowed-tools`, so an automatic trigger pre-approves nothing: writes and shell commands go through your normal permission prompts and the gate.
- **Upgrading**: `scripts/install.py` and `scripts/install.sh` remove the old `product-discovery`, `repo-standards` and `retrospective` folders only when StackRangers provably wrote them: the install marker, or (for older copy installs, which had no marker) a SKILL.md identical to a version StackRangers shipped, compared by sha256. A user's own skill with one of those names is kept, and `install.sh` says so. `install.sh` now writes the marker into every skill it copies. Plugin installs get it on update.
- **Kept on purpose**: `/ranger:instrument` (one-off audit of an existing project) and the `observability` skill (the convention followed while writing code) stay separate; their descriptions now say which is which. Reviewer agents and the skills they audit against (`design-excellence` and `ranger-design-reviewer`, `architecture-design` and `ranger-architect-reviewer`) are writer/checker pairs, not duplicates.
- **Docs**: README, manual and website list 6 methodology skills and the merged commands.
## v3.4.3 — no bundled presets
- **gate-policy**: the optional preset that shipped in `hooks/policies/` was out of scope for a general dev team and is gone. The preset mechanism stays for policies of your own (`"presets": ["<name>"]` reads `hooks/policies/<name>.json`).
- **Docs and examples**: the eval-harness examples, the acceptance tester's budget and the release checklist now use neutral examples; a test cap tied to one benchmark task is gone.
- **Upgrading**: the installer replaces `hooks/policies/` with the bundled one, so a preset you kept there must be copied back by hand; a `gate-policy.json` that still names a missing preset fails closed and says so.

## v3.4.2 — every shipped text in English
- **Agent report block**: the four closing labels are now `VERDICT:`, `REASONING:`, `FINDINGS:` and `COST:` (were Portuguese), and `COST:` reads `<n> files, <n> commands`. All eight `ranger-*` agents and `reviewers/combined.md` use them; nothing in the hooks or installer parses them.
- **`/ranger-build`**: the triage line is `Size: S|M|L — <reason>` (size classes were P/M/G), the mode line is `Mode: light` / `Mode: full`, the closing block is **How the team reasoned**, and supplied rules may use "Done when". Same rules, only the words changed.
- **Upgrading**: if a script or prompt of yours reads the old labels (`VEREDITO`, `Tamanho`, `Modo`, P/G), switch it to the new ones.

## v3.4.0 — stricter gate for local deletions
- **gate-policy `ask`, group `deletion`**: three local commands that throw work away now need approval: `git clean` (except `-n` / `--dry-run`), `find … -delete` or `find … -exec/-execdir/-ok rm|unlink|shred` in any folder (`find /` and `find ~` stay `deny`), and `git reset --hard`. A new `{GIT}` macro accepts git's global options, so `git -C repo clean -fd` asks too.
- **Changed scenario**: `find /tmp/x -name "*.tmp" -delete` was `allow` and is now `ask`, on purpose.
- **Docs**: README, manual and SECURITY say plainly that the gate reads command text, so a script the agent writes and runs (`bash cleanup.sh`, `python -c "…shutil.rmtree…"`) is not inspected, and recommend locking the target: production credentials out of the agent's environment.
- **Upgrading a copy install**: if you edited your `gate-policy.json`, the installer keeps yours and writes the new one as `gate-policy.json.new`; merge the three new `ask` entries and the `GIT` macro by hand. Plugin installs get them on update.
- **Next (not in this version)**: inspecting script contents before they run (text matching cannot solve it; sandboxing and out-of-reach credentials do); `git checkout -- .`, `git restore .`, `git stash drop`, `git branch -D`, which also discard work and still pass; `find … | xargs rm`, where `rm` sits alone in the segment after `|` and passes.

## v3.3.6 — push gate sees through shell expansion
- **gate-guard**: commands are also read as the shell will run them, so `git${IFS}push` (reported in #34), `$IFS$9`, backslash, empty-quote, `$'\x..'`, brace-list, line-continuation, cmd `^` and PowerShell backtick spellings of `git push` are caught; policy patterns get the same reading (`npm${IFS}publish` asks, `rm${IFS}-rf${IFS}/` is denied). The rewritten copies only add matches: the raw text is still checked and the strictest result wins.
- **gate-guard**: a git call that hides what it runs asks as `deploy-push-hidden`: the command word or subcommand is an expansion (`$G push`, `git $X`, `git pu${x}sh`), an alias is defined or used (`git -c alias.p=push p`, `git config alias.p push`) or `xargs` supplies the arguments.
- **gate-guard / policy**: `git.exe push` and quoted binaries such as `"C:\Program Files\Git\cmd\git.exe" push origin main` now match the push rules (Windows).

## v3.3.5 — push gate can never be looser than the old split
- **gate-guard push gate**: the decision is now the strictest of the scanner split and the previous flat `re.split(r"[;&|\n]+")`, so nesting forms the scanner keeps whole (e.g. `$(...)` inside `${...}`) can only add `ask`, never drop one that `main` caught. Pinned with `echo ${X:-$(git push origin feat; git push)}`.

## v3.3.4 — substitutions split like groups
- **gate-guard push gate**: `;`, `&&`, `||`, `|` and newlines are now also split inside `$(...)` (a substitution is a command list), so `x=$(git push origin feat; git push)` is caught again; `${...}`, quotes and backticks stay intact.

## v3.3.3 — group splitting inside subshells
- **gate-guard push gate**: inside a plain `( ... )` group the split still cuts on `;`, `&&`, `||`, `|` and newlines (only `$(...)`, `${...}` and quoted text are protected), so `(git push origin feat && git push)` is caught again. Scanner-based, with the maintainer's examples pinned as scenarios.

## v3.3.2 — push gate covers subshells and substitutions
- **gate-guard push gate**: `(git push ...)` subshells and quoted binaries (`'git' push ...`) are caught again, while `$(...)`, `${...}` and quoted text are never split, so `git -C ${REPO} push` and friends stay `ask` (they already were on main). The split is a small scanner instead of a blind regex; scenarios cover both directions.

## v3.3.1 — ready for Anthropic's plugin directory
- **Listing**: `plugin.json` gets `displayName`, an icon (`.claude-plugin/icon.png`), the site as
  homepage, documentation and support links, and a description that leads with what it is. The
  plugin folder gets its own `README.md`, which the directory shows as the listing text.
- **Plugin hooks without extra variables**: the directory requires a subfolder plugin's hook
  commands to use only `${CLAUDE_PLUGIN_ROOT}`. `hooks.json` drops the `PY_SH_ON_MISSING=`
  prefixes and `--root "$CLAUDE_PROJECT_DIR"`: `py.sh` now defaults to 0 for
  `validate_specs.py --hook` (it already defaulted to 2 for gate-guard), and the validator in
  `--hook` mode reads `CLAUDE_PROJECT_DIR` itself when `--root` is not given. Copy installs
  (`settings.json`) are unchanged.

## v3.3.0 — light mode, Windows-safe Python
Driven by round D (same hidden-test score as Superpowers at ~3.8x the cost and 2.9x the time,
plus one gate intervention).
- **`/ranger:build` light mode**: P tasks run light by default, `--light` extends it to M,
  `--full` turns it off. No spec file, archive, behavior map or validator; no subagents; tests
  first (≤2 per AC); one review pass in the main session against `reviewers/combined.md`;
  the full test suite and six-line readiness stay mandatory. G and anything touching auth,
  secrets, payments, migrations, deploys, new integrations or new exposed surface never run
  light, and light work escalates the moment it hits one of them.
- **Python launcher everywhere**: the build, spec-writing and daily-check skills run the spec
  validator through `hooks/py.sh` (or `run-hook.cmd` in PowerShell), which skips the Windows
  Microsoft Store `python3` shortcut. The launcher's probe no longer reads stdin, so a broken
  shortcut cannot swallow the hook input and make the gate deny every call.
- **gate-guard**: the inline-code and heredoc self-protect rules now also cover `py`,
  `py -3`, `python.exe` and versioned names such as `python3.12`.

## v3.2.0 — proportional builds
- Route P/M/G builds by risk, reuse supplied specs verbatim and keep no-deploy checks short.
- Combine P/M code and security review. Cap blind acceptance tests and reuse test helpers.
- Run the validator from the plugin root first, with a copy-install fallback. Protect
  custom plugin paths against shell writes while allowing reads and script execution.
- End agent reports with compact verdicts and builds with a closing reasoning block (renamed in v3.4.2).

## v3.1.0 — cheaper loop, blind acceptance tests
Driven by the round 2 measurements (the main session was 88% of the tokens, and one bug
slipped past the reviewers).
- **Cost rules in `/ranger:build`**: explore through a read-only subagent, read line ranges
  instead of whole files, chain shell commands, run the area's tests while building and the
  full suite once, never run reviewers in the background (a late result wakes the main session
  at full context size), and compact the state before the long steps.
- **`ranger-acceptance-tester`**: a new blind agent that writes tests from the spec before
  implementing (mixed populations, empty, one item, extremes). Used when the change decides
  what data is kept, grouped, filtered, scored or shown.
- **`ranger-code-reviewer`**: new "silent data loss" check (a condition that lets one item
  change the treatment of all the others is a BLOCKER without a mixed-population test), and
  the threshold check must now compute the worst case with real numbers.
- **gate-guard**: a read-only look at the installed plugin cache from inline `python -c` or a
  heredoc is no longer denied (it was a false positive on running the plugin's validator).
  Any write verb, any other guardrail path or a `..` in the path still denies. New policy
  key `unless` on an entry.

## v3.0.0 — short command names in the Claude Code plugin
- **Breaking (plugin only):** the command skills drop the repeated prefix inside the plugin's
  namespace: `/ranger:ranger-build` is now **`/ranger:build`**, and likewise `/ranger:setup`,
  `/ranger:idea`, `/ranger:instrument`, `/ranger:repo-setup`, `/ranger:daily-check` and
  `/ranger:retro`. Update with `claude plugin marketplace update stackrangers` and
  `claude plugin update ranger@stackrangers`, then restart Claude Code.
- Hosts without a plugin namespace keep the prefix, so generic names like `/build` stay free:
  `install.py` (Copilot, Cursor, Kiro: `/ranger-build`; Codex: `$ranger-build`) and the copy
  mode (`install.sh`: `/ranger-build`) write the command skills as `ranger-<name>`, exactly as
  in v2. Installed projects need no change; re-running the installer is enough.
- `install.py` ends with the next steps for the target.

## v2.5.0 — gate-guard --explain
- **`gate-guard.py --explain "<command>"`**: prints the decision (`ask`/`deny`/`allow`), the matched group, the exact pattern and its source (policy file or preset), without reading hook input on stdin. The built-in git-push gate is reported as such. Hook behaviour is unchanged (#14).

## v2.4.0 — install.py --uninstall
- **`install.py --uninstall --target copilot|kiro|codex|cursor`**: removes only StackRangers'
  own files for that agent (the `ranger-*` and methodology skills, `ranger-*.agent.md`, the
  `stackrangers` hook folder and its hook config), keeps other tools' hooks in the shared
  `.codex/hooks.json` and `.cursor/hooks.json` (deleting the file when nothing else is left
  in it) and never removes `AGENTS.md`. It needs no payload, so a downloaded `install.py`
  can uninstall, and running it twice is a no-op. Codex and Cursor share `.agents/skills/`:
  uninstalling one keeps those skills while the other still has StackRangers hook entries.
  A skill folder is removed only when it carries the marker `install()` wrote into it, so a
  user's own skill with a generic name (e.g. `spec-writing`) is kept.

## v2.3.0 — install.py --dry-run
- **`install.py --dry-run`**: prints every file that would be created, replaced or merged
  (skills, reviewers, gate hook files and policies, the hook config, and `AGENTS.md`), shows
  the merged hook config for Codex and Cursor, and writes nothing.

## v2.2.0 — OpenAI Codex and Cursor
- **`install.py --target codex|cursor`**: both get the skills in the shared `.agents/skills/`
  folder (Codex calls them as `$ranger-build`, Cursor as `/ranger-build`). The `ranger-*` skills
  carry `agents/openai.yaml` with `allow_implicit_invocation: false`, so Codex runs them only when
  you call them. The gate goes in `.codex/hooks.json` (`PreToolUse` on `Bash|apply_patch`, with a
  `commandWindows` form) and in `.cursor/hooks.json` (`beforeShellExecution` and `preToolUse` on
  file tools, one command that runs in sh and in PowerShell). Both files are merged: entries of
  other tools stay, and an unreadable file is left alone with an error.
- **`gate-guard.py --agent codex|cursor`**: Codex gets the minimal `hookSpecificOutput` it
  accepts; Cursor gets `permission`, `user_message` and `agent_message`. Neither can be trusted
  with "ask" from a hook (Codex treats it as a failed hook and runs the call; Cursor ignores it
  in some modes), so there sensitive commands are blocked with a reason that tells the agent to
  hand you the command. Kiro works the same way.
- Self-protection covers `.codex/hooks.json`, `.codex/hooks/`, `.codex/config.toml`,
  `.cursor/hooks.json` and `.cursor/hooks/`.
- `py.sh` and `run-hook.cmd` exit 2 when there is no Python and the script is the gate, so the
  gate fails closed in every agent without an extra variable.

## v2.1.1 — fixes from the Windows smoke test
- `install.py` downloaded into a project used a stray `claude/` folder of a parent folder as the
  payload and stopped ("older than 2.1.0"). It now uses a local payload only when it runs from
  `scripts/` of a StackRangers checkout, and `--ref` always clones.
- Kiro hook: the command is written for the system it is installed on. On Windows it is
  `.\.kiro\hooks\stackrangers\run-hook.cmd ...`, which runs in cmd and PowerShell (the old
  `./...` form failed in cmd). A team on both systems keeps that file out of git and runs the
  installer on each machine; the installer says so.
- Kiro block messages are plain ASCII (the Windows console garbled the dash).

## v2.1.0 — GitHub Copilot and Kiro
Pilot release for teams that mix Claude Code, GitHub Copilot (VS Code) and Kiro, on macOS and
Windows.

- **New installer for other agents**: `python install.py --target copilot|kiro` (stdlib Python,
  runs the same on macOS, Linux and Windows). Copilot gets the skills in `.github/skills/`, the
  reviewers as custom agents in `.github/agents/*.agent.md` and the gate in
  `.github/hooks/stackrangers.json` (a `bash` command for macOS/Linux and a `powershell` one for
  Windows). Kiro gets `.kiro/skills/` and a `PreToolUse` hook in
  `.kiro/hooks/stackrangers-gate.json`. Both get `AGENTS.md` from the template when the project
  has none. Paths inside the skills point at the right folders.
- **The gate speaks Copilot and Kiro**: `gate-guard.py --agent copilot|kiro` reads each agent's
  hook input (Copilot's `toolName`/`toolArgs`, the `PreToolUse` alias, Kiro's `tool_name`), knows
  their shell and edit tools (`bash`, `powershell`, `run_in_terminal`, `executeBash`, `create`,
  `apply_patch`, `fsWrite`...) and falls back to the shape of the input for tools it does not
  know. Copilot gets the decision as JSON and keeps "ask". Kiro has no "ask" from a hook, so
  "ask" blocks there too (exit 2), with a reason that tells the agent to hand you the command.
- **Self-protection covers the new homes**: `.github/hooks/`, `.github/copilot/settings*.json`,
  `~/.copilot/hooks|settings.json` and `.kiro/hooks/`, for shell commands and file edits
  (including paths inside an `apply_patch`).
- **Portable reviewers**: `/ranger-build` says what to do when a `ranger-*` reviewer is not a
  subagent of the tool in use: run a general subagent with `reviewers/<name>.md` (installed next
  to the skill), and hand it the diff as a file.
- The installer warns when `.claude/settings.json` holds the copied Claude gate: Copilot runs
  those hooks too, and on Windows they would block every command. Use the Claude Code plugin in
  projects that also use Copilot.

## v2.0.0 — Claude Code plugin and the `ranger` prefix
**Breaking:** the commands and agents are renamed.

- **Claude Code plugin**: the payload is now a plugin named `ranger`, listed in the repository's
  own marketplace (`stackrangers`). Install with
  `/plugin install ranger --marketplace mmeneze/stackrangers`. The plugin brings the skills,
  the agents and the hooks (`hooks/hooks.json`, with `${CLAUDE_PLUGIN_ROOT}`). Copying with
  `install.sh` still works.
- **`ranger-` prefix, with a hyphen**: `/skr:build` → `/ranger-build`, and the same for `idea`,
  `instrument`, `retro`, `daily-check` and `repo-setup`. The commands are now skills (the Agent
  Skills format other coding agents read too), user-invoked only. The seven agents are
  `ranger-architect-reviewer`, `ranger-code-reviewer`, `ranger-design-reviewer`,
  `ranger-eval-runner`, `ranger-repo-auditor`, `ranger-security-auditor`, `ranger-test-runner`.
- **New `/ranger-setup`**: checks Python for the gate, creates `CLAUDE.md` from the template
  (now in `skills/ranger-setup/resources/`), warns when the plugin and a copied team are both
  installed, and prints the optional allowlist (plugins cannot set permissions).
- **Gate on file edits**: plugins cannot ship `permissions.deny`, so in the plugin the gate also
  checks Edit, Write, MultiEdit and NotebookEdit and denies changes to the guardrails: any
  `.claude/hooks/`, `.claude/settings.json`, `.claude/settings.local.json`, the installed
  plugins (`~/.claude/plugins/`) and the plugin's own folder.
- **Fails closed on unreadable input**: hook input that is not a JSON object is now denied
  (it used to pass), and a UTF-8 byte order mark in front of the JSON is accepted (Windows
  PowerShell 5.1 adds one when it pipes text: without this the gate let everything through).
- `git push` to `main`/`master` gets its own reason instead of "without an explicit branch".
- **Self-protection** in the shell also covers `~/.claude/plugins/` and denies
  `claude plugin disable|uninstall`.
- The installer removes the v1 leftovers (`.claude/commands/skr/`, the unprefixed agents) and
  leaves the plugin manifest out of a copied team.
- Tests check that the version matches in `VERSION`, `plugin.json` and `marketplace.json`, that
  every hook points at a file that exists, and that skills stay under 20,000 characters.

**Upgrading:** in Claude Code, install the plugin and run `/ranger-setup`; if you had copied the
team before, remove the copy (`/ranger-setup` explains how) so the gate does not run twice. To
stay on the copy instead, run the installer again: it removes the old `/skr:*` files.

## v1.2.0 — portable gate: policy as data, Windows and macOS
- **Gate policy as data**: the patterns moved from `gate-guard.py` to
  `hooks/gate-policy.json` (`deny`, `deny_whole`, `ask`, shared macros). The engine fails
  **closed** when the policy is missing, invalid or names an unknown preset, and also when the
  hook itself breaks: every shell command is denied with the reason, instead of running
  unchecked.
- **Presets**: optional extra policy files in `hooks/policies/<name>.json`, off by default.
- **Windows and PowerShell**: the hook now also checks Claude Code's PowerShell tool (matcher
  `Bash|PowerShell`). New deny patterns for `Remove-Item -Recurse`, `rd /s`, `del /s` of a drive
  root, `Windows`, `Users`, `Program Files` or the profile, `format D:`, `Format-Volume`,
  `Clear-Disk`, `vssadmin delete shadows`. Self-protection covers PowerShell verbs and `\` paths.
- **macOS and Linux disks**: `diskutil eraseDisk/eraseVolume`, `mkfs`, `dd of=/dev/<disk>` are
  denied.
- **`hooks/run-hook.cmd`**: a cmd/bash polyglot that finds Python 3.8+ on Windows without bash
  (for harnesses that run hooks through PowerShell or cmd), never from the current folder,
  passes the script's exit code through and fails closed like `py.sh`.
- **Tests**: the gate scenarios moved to `tests/test_gate_guard.py` (stdlib unittest), with the
  new Windows and macOS cases, the policy failure cases and the Python finders. CI runs on
  Linux, macOS and Windows; the required `checks` status waits for all three.
- The installer backs up a `gate-policy.json` you changed before replacing it.
- `validate_specs.py` and `run_evals.py` no longer crash on Windows consoles with a legacy code
  page: characters the console cannot show are replaced.

**Upgrading:** run the installer again. If you keep your own
`settings.json`, change the gate hook's matcher from `Bash` to `Bash|PowerShell`. If you had
edited the patterns in `gate-guard.py`, move them into `gate-policy.json`.

## v1.1.0 — living behavior map and spec validator
- **Behavior map**: `docs/behavior/<capability>.md` says how the product behaves today, one file
  per durable capability, with numbered behaviors (`B-n`, never reused) written as
  MUST / MUST NOT / MAY rules. New model: `spec-writing/resources/behavior-template.md`.
- **Spec template v3**: a **Behavior change** section (Added / Changed / Removed, pointing at
  `B-n`), `no_behavior_change: true` for changes with no observable effect, and acceptance
  criteria written as "When …, then …" plus their check. v2 specs stay valid.
- **`/skr:build`** reads the map before writing the spec and gains a **Consolidate behavior**
  step before readiness: the map changes in the same PR as the code, and the archived spec is
  validated again.
- **`release-readiness`** gains the item "Specs and behavior map valid".
- **Spec validator** (`spec-writing/scripts/validate_specs.py`, stdlib-only): file name,
  frontmatter, `— check:` on every criterion, Behavior change format, spec ↔ map links and
  `specs/INDEX.md` rows. Runs in readiness, in `/skr:daily-check` (errors become P1), in the
  Stop hook (shows errors, never blocks, fails open) and in this repository's CI with its own
  tests.
- `spec-writing` now spells out the `specs/INDEX.md` columns.

**Upgrading:** run the installer again. If you keep your own `settings.json`, copy the new Stop
hook and the two `validate_specs.py` allowlist entries from `settings.stackrangers.json`.
Existing specs need no change.

## v1.0.0 — first release as StackRangers
StackRangers grows out of an earlier internal version of the same team (MnzTeam v1.5.0), now
renamed, generalized and in English.

- **Commands under the `skr:` namespace**: `/skr:build`, `/skr:idea`, `/skr:instrument`,
  `/skr:retro`, `/skr:daily-check`, `/skr:repo-setup`.
- **New `observability` skill**: structured error events (`<area>.<action>.<outcome>`, level,
  expected/unexpected class, error code, correlation id, sanitized context), log points at
  boundaries, and what never goes into a log. Helper sketches for JavaScript and Python.
- **New `/skr:instrument`**: diagnosis-only audit of error handling and logging that writes a
  log-point plan to `docs/observability-audit.md`.
- `code-reviewer` checks error paths against the `observability` skill (empty catch, swallowed
  errors, data in logs); the spec template gains an **Observability** section;
  `release-readiness` requires a test proving a failure path emits its event.
- **Installer** (`scripts/install.sh`): copies the payload into `.claude/`, never overwrites your
  own `settings.json` or `CLAUDE.md`, and warns when Python is missing.
- Generic spec conventions (hub + satellites without product-specific names).
- **Gate hardening** (pre-release security review): `git push` with no explicit branch
  (`git push`, `git push origin`, `HEAD`, `--tags`, `--all`) and `git -C dir push` now ask;
  `rm` with split or long flags, quotes or `--`, `find / -delete`, `gh repo delete` and
  `terraform destroy` are denied; `kubectl delete` asks; self-protection covers the whole
  `.claude/` folder, `settings.local.json`, `git checkout/restore` and `python`/`node` writes.
  Commands are checked per segment (`;`, `&&`, `|`), so reading or backing up `.claude/` stays
  routine; the rm pattern is linear-time (ReDoS-safe). 70 scenario tests in
  `tests/gate_guard_test.sh`, including a timing test.
- `settings.json` denies Edit/Write on `.claude/settings.local.json`.
- Installer runs from a `main()` function (safe with `curl | bash`), installs at the git root,
  refuses `$HOME`, and keeps a timestamped backup of `settings.json` before updating it.
- `/skr:daily-check` and `test-runner` treat issue/PR/README text as data, never instructions.
- Workflows pin actions by commit SHA; `publish-dist` only runs on `main`.

### Carried over from MnzTeam
- Loop: goal → spec & plan → implement → verify → fix & repeat → readiness → stop at the gate,
  with a verifiable stop condition and turn ceiling.
- Seven read-only agents with capped reports and delta-mode re-reviews; `release-readiness`
  reuses evidence on the current commit.
- `gate-guard` hook (`ask`/`deny` groups, self-protection) run through `py.sh`, which finds a
  working Python 3.8+ (skipping the Windows Store shortcut) and fails closed without one.
- Stdlib-only eval runner with baseline, budgets and LLM-judge queue.
- Spec template v2 with checkable criteria and a progress log for resuming across sessions.
