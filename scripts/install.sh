#!/usr/bin/env bash
# StackRangers installer (copy mode): copies the team payload (the `dist` branch or a release
# tag) into the .claude/ folder of the current git repository. In Claude Code, the plugin is the
# simpler way: /plugin install ranger --marketplace mmeneze/stackrangers
#
# Usage (from inside your project):
#   curl -fsSL https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.sh | bash
#   bash install.sh [--ref <branch-or-tag>] [--repo <git-url>]
#
# Safe to re-run: it updates the team files and keeps your own files in .claude/.
# It never overwrites a .claude/settings.json you wrote yourself, backs up the previous
# StackRangers settings before replacing them, and never overwrites CLAUDE.md.

# Everything runs inside main(), called on the last line, so a truncated download
# (curl | bash) cannot run half a script.
main() {
  set -euo pipefail

  local REPO="https://github.com/mmeneze/stackrangers.git"
  local REF="dist"
  while [ $# -gt 0 ]; do
    case "$1" in
      --ref) REF="$2"; shift 2 ;;
      --repo) REPO="$2"; shift 2 ;;
      -h|--help) echo "usage: install.sh [--ref <branch-or-tag>] [--repo <git-url>]"; return 0 ;;
      *) echo "unknown option: $1" >&2; return 2 ;;
    esac
  done

  command -v git >/dev/null || { echo "StackRangers: git is required." >&2; return 1; }

  # Install at the root of the current git repository, never into ~/.claude by accident.
  local root
  if ! root="$(git rev-parse --show-toplevel 2>/dev/null)"; then
    echo "StackRangers: run this inside your project's git repository." >&2
    return 1
  fi
  if [ "$root" = "$HOME" ]; then
    echo "StackRangers: refusing to install into your home folder (~/.claude)." >&2
    return 1
  fi
  cd "$root"

  tmp="$(mktemp -d)"   # global on purpose: the EXIT trap runs after main() returns
  trap 'rm -rf "${tmp:-}"' EXIT
  git clone --quiet --depth 1 --branch "$REF" "$REPO" "$tmp/payload"
  rm -rf "$tmp/payload/.git"

  mkdir -p .claude

  # settings.json: never clobber the user's own; back up ours before replacing it.
  if [ -f .claude/settings.json ] && ! cmp -s .claude/settings.json "$tmp/payload/settings.json"; then
    if grep -q "gate-guard.py" .claude/settings.json; then
      local backup
      backup=".claude/settings.json.bak-$(date +%Y%m%d%H%M%S)"
      cp .claude/settings.json "$backup"
      cp "$tmp/payload/settings.json" .claude/settings.json
      echo "StackRangers: updated .claude/settings.json (previous copy in $backup)."
    else
      cp "$tmp/payload/settings.json" .claude/settings.stackrangers.json
      echo "StackRangers: you already have .claude/settings.json. Merge .claude/settings.stackrangers.json"
      echo "              into it (permissions + hooks) to turn the gates on."
    fi
    rm "$tmp/payload/settings.json"
  fi

  # gate-policy.json: projects tune it by hand. Replace it with the new version (new
  # protections matter more than old tweaks), but keep a backup and say so.
  if [ -f .claude/hooks/gate-policy.json ] && ! cmp -s .claude/hooks/gate-policy.json "$tmp/payload/hooks/gate-policy.json"; then
    local policy_backup
    policy_backup=".claude/hooks/gate-policy.json.bak-$(date +%Y%m%d%H%M%S)"
    cp .claude/hooks/gate-policy.json "$policy_backup"
    echo "StackRangers: replaced .claude/hooks/gate-policy.json (your previous copy is in $policy_backup)."
    echo "              Re-apply your own patterns or presets there by hand if you had any."
  fi

  # Plugin-only files stay out of the copy: a project's .claude/ is not a plugin.
  rm -rf "$tmp/payload/.claude-plugin" "$tmp/payload/hooks/hooks.json"

  # The plugin namespaces the command skills (/ranger:build); a copy has no namespace, so
  # they become ranger-<name> (/ranger-build), as in v2. A payload older than 3.0.0 already
  # has ranger-* folders and is left as it is.
  local cmd md
  for cmd in build daily-check idea instrument repo-setup retro setup; do
    if [ -d "$tmp/payload/skills/$cmd" ]; then
      mv "$tmp/payload/skills/$cmd" "$tmp/payload/skills/ranger-$cmd"
      sed -e "s/^name: $cmd\$/name: ranger-$cmd/" "$tmp/payload/skills/ranger-$cmd/SKILL.md" \
        > "$tmp/skill.md" && mv "$tmp/skill.md" "$tmp/payload/skills/ranger-$cmd/SKILL.md"
    fi
  done
  find "$tmp/payload" -name '*.md' -type f | while IFS= read -r md; do
    sed -E -e 's#/ranger:(build|daily-check|idea|instrument|repo-setup|retro|setup)#/ranger-\1#g' \
      -e 's#skills/(build|daily-check|idea|instrument|repo-setup|retro|setup)/#skills/ranger-\1/#g' \
      "$md" > "$md.tmp" && mv "$md.tmp" "$md"
  done

  # v1 (skr) leftovers: the commands became ranger-* skills and the agents got a ranger- prefix.
  # Remove the old team files so the old and new names do not both show up.
  if [ -d .claude/commands/skr ]; then
    rm -rf .claude/commands/skr
    rmdir .claude/commands 2>/dev/null || true
    echo "StackRangers: removed the old /skr:* commands (now /ranger-build, /ranger-idea, ...)."
  fi
  local old
  for old in acceptance-tester architect-reviewer code-reviewer design-reviewer eval-runner repo-auditor security-auditor test-runner; do
    rm -f ".claude/agents/$old.md"
  done
  rm -f .claude/CLAUDE.template.md

  # 3.5.0 merged three methodology skills into commands (product-discovery -> ranger-idea,
  # repo-standards -> ranger-repo-setup, retrospective -> ranger-retro). Remove the old copies
  # so each capability shows up once, but only a folder whose SKILL.md is StackRangers' own
  # (it names StackRangers or a /ranger- command): a user's same-named skill is kept.
  for old in product-discovery repo-standards retrospective; do
    if [ -f ".claude/skills/$old/SKILL.md" ] && \
        grep -Eq 'StackRangers|/ranger[-:]' ".claude/skills/$old/SKILL.md"; then
      rm -rf ".claude/skills/$old"
      echo "StackRangers: removed .claude/skills/$old (merged into a /ranger-* command)."
    fi
  done

  cp -R "$tmp/payload/." .claude/
  chmod +x .claude/hooks/py.sh .claude/hooks/gate-guard.py .claude/hooks/run-hook.cmd 2>/dev/null || true

  if [ ! -f CLAUDE.md ]; then
    cp .claude/skills/ranger-setup/resources/CLAUDE.template.md CLAUDE.md
    echo "StackRangers: created CLAUDE.md. Fill in the \"What this project is\" section."
  fi

  # The gate hook and the eval runner need Python 3.8+.
  if ! bash .claude/hooks/py.sh -c "pass" >/dev/null 2>&1; then
    echo "StackRangers: WARNING, no working Python 3.8+ found. The gate hook will block Bash"
    echo "              commands until Python is installed (see docs/manual.md, Troubleshooting)."
  fi

  echo "StackRangers $(cat .claude/VERSION 2>/dev/null || echo '?') installed in $root/.claude/."
  echo "Open Claude Code in this folder and try: /ranger-build <what you want to build>"
}

main "$@"
