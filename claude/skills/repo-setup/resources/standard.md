# Repository standard

The standard is a list of verifiable items, each with a severity. The `ranger-repo-auditor`
subagent audits a repo against this list (read-only); `/ranger:repo-setup` applies the file
fixes in the main session. This file is the only copy of the standard: edit it here.

## P0 — blocks (the repo is not considered standardized)
1. `CLAUDE.md` at the root, derived from the `setup` skill template (`CLAUDE.template.md`), with the "What this project is"
   section filled in (it cannot still hold the template placeholder).
2. `.claude/` present **and on the team's current version**: compare `.claude/CHANGELOG.md`
   with the latest StackRangers release. An outdated version is P0 because it means outdated gates.
3. `.gitignore` covering, at minimum: `.env`, `.env.*` (with `!.env.example`), credentials,
   build artifacts and `node_modules/`/`build/`/`dist/` depending on the stack.
4. No committed secrets: run the available secret check (the `ranger-security-auditor` covers the
   diff; here it is the whole repo).
5. CI that runs lint + tests on PRs (`.github/workflows/`), if the repo has executable code.

## P1 — should have, does not block
6. `gitleaks` (or equivalent) in CI.
7. `CODEOWNERS`. **Record honestly** that without branch protection it is decorative (see P2-13).
8. `docs/adr/` for structural decisions and `specs/` for design docs, in the team's format.
9. `README.md` with: what it is, setup, how to run, how to test, ADR index.
10. PR and issue templates in `.github/`.
11. A declared `LICENSE`.
12. Default branch named `main`.

## P2 — depends on plan/context; report as N/A when unavailable
13. Branch protection / ruleset on the main branch. **Not a failure when unavailable:** on a
    **private** repository of a **free** account, branch protection and rulesets do not exist
    (they require GitHub Pro, or a public repo). In that case the item is
    `N/A — unavailable on the plan`, with the reason written down. Reporting it as FAIL would be
    recurring noise and would train the user to ignore the report.
14. A coherent merge convention: **merge commit** in repositories that use `git subtree`
    (squash or rebase break the subtree metadata); squash elsewhere.
15. The ecosystem's standard labels.

## Detecting how `.claude/` is installed
The ecosystem can have more than one convention side by side (e.g. files committed directly,
gitignored + a bootstrap script, or `git subtree` from StackRangers' `dist` branch). Identify which
one the audited repo uses and report the inconsistency between ecosystem repos, without
imposing a migration on your own: the choice of mechanism belongs to the product owner.
