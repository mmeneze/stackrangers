---
name: repo-setup
description: >
  Audits repositories against the team's repository standard (P0/P1/P2 items) or sets up a new
  repository to meet it. Use when the user runs /ranger:repo-setup, creates a new repository,
  or asks for a repository audit or standardization.
argument-hint: <new <name> | audit [repo…]>
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, Task
---

You will run **repo setup**: it applies or audits the repository standard in
[`resources/standard.md`](resources/standard.md), using the `ranger-repo-auditor` subagent for
verification. Pass the subagent the full path of that file. With no argument, assume `audit`
mode on the current repo.

## `audit [repo…]` mode (default when there is no argument)
1. Run the `ranger-repo-auditor` subagent on each target repo.
2. Consolidate into a prioritized **P0/P1/P2** report, one line per item with its source repo.
3. **STOP and present the report.** Do not fix anything without approval: this mode is
   diagnostic, like `/ranger:daily-check`.
4. Ask which items to apply; once approved, move on to the **Apply phase** below.

## `new <name>` mode
1. Apply the standard (`resources/standard.md`) to generate the initial content (`CLAUDE.md` from the
   template, `.gitignore`, CI, `CODEOWNERS`, PR/issue templates, `README.md`, `docs/adr/`,
   `specs/`).
2. Run the `ranger-architect-reviewer` subagent on the repo plan (stack, structure); a BLOCKER goes
   back to step 1.
3. Run the `ranger-repo-auditor` subagent on the result and iterate until there are zero P0 items.
4. **STOP at the gate:** present what will be created/changed and what needs human action.

## Apply phase (shared by both modes)
- The main session applies the **file** changes (those under git control).
- **GitHub settings** changes (creating a repository, changing a collaborator/permission,
  branch protection/ruleset, changing the default branch, changing visibility) are **not**
  applied directly: they fall in the `gate-guard`'s `permissions` group (`ask`),
  with the report up front and explicit approval per action.
- **Deleting anything stays `deny`.** This command never removes a repository, a protected
  branch or a file outside the standard's scope.
- At the end, run `ranger-repo-auditor` again and print the verdict. Do not declare "standardized"
  without a green second pass.

## Batch apply
When running on several repos, present **one** consolidated plan and ask for approval **once
per repo**, never a blind "apply to all". A repo outside the approved list is not touched.
