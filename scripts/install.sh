#!/usr/bin/env bash
# StackRangers installer (copy mode): copies the team payload (a pinned release, or the
# branch or tag you name) into the .claude/ folder of the current git repository. In Claude Code, the plugin is the
# simpler way: /plugin install ranger --marketplace mmeneze/stackrangers
#
# Usage (from inside your project):
#   curl -fsSL https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.sh | bash
#   bash install.sh [--ref <branch-or-tag>] [--commit <full-sha>] [--repo <git-url>]
#
# With no option it installs the release pinned below and stops if the tag no longer points at
# the pinned commit. With --ref you choose the version; add --commit to check it as well.
#
# Safe to re-run: it updates the team files and keeps your own files in .claude/.
# It never overwrites a .claude/settings.json you wrote yourself, backs up the previous
# StackRangers settings before replacing them, and never overwrites CLAUDE.md.

# True when folder $1 is a StackRangers skill named $2: it has the marker an installer writes,
# or its SKILL.md hashes to one of the sha256 values in $3 (CR stripped, so CRLF copies match).
stackrangers_skill() {
  local folder="$1" name="$2" hashes="$3" marker sum
  marker="$folder/.stackrangers-installed"
  if [ -f "$marker" ] && grep -Eqx "StackRangers skill '$name' installed by install\.(py|sh)" "$marker"; then
    return 0
  fi
  [ -f "$folder/SKILL.md" ] || return 1
  if command -v sha256sum >/dev/null 2>&1; then
    sum="$(tr -d '\r' < "$folder/SKILL.md" | sha256sum | cut -c1-64)"
  elif command -v shasum >/dev/null 2>&1; then
    sum="$(tr -d '\r' < "$folder/SKILL.md" | shasum -a 256 | cut -c1-64)"
  else
    return 1
  fi
  case " $hashes " in *" $sum "*) return 0 ;; esac
  return 1
}

# Everything runs inside main(), called on the last line, so a truncated download
# (curl | bash) cannot run half a script.
main() {
  set -euo pipefail

  local REPO="https://github.com/mmeneze/stackrangers.git"
  # The pinned release. Update with scripts/pin_release.py, never by hand.
  local PINNED_REF="v3.12.0"
  local PINNED_COMMIT="e06f686b15f0efe37a191b92fd8f86188917ee4a"
  local REF="" COMMIT=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --ref|--repo|--commit)
        [ -n "${2:-}" ] || { echo "StackRangers: $1 needs a value." >&2; return 2; }
        case "$1" in
          --ref) REF="$2" ;;
          --repo) REPO="$2" ;;
          --commit) COMMIT="$2" ;;
        esac
        shift 2 ;;
      -h|--help) echo "usage: install.sh [--ref <branch-or-tag>] [--commit <full-sha>] [--repo <git-url>]"; return 0 ;;
      *) echo "unknown option: $1" >&2; return 2 ;;
    esac
  done

  if [ -z "$REF" ]; then
    REF="$PINNED_REF"
    COMMIT="${COMMIT:-$PINNED_COMMIT}"
  fi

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
  git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$REF" -- "$REPO" "$tmp/clone"

  # Nothing is written to the project before this check: a tag can be moved, a commit cannot.
  local got
  got="$(git -C "$tmp/clone" rev-parse HEAD)"
  if [ -n "$COMMIT" ] && [ "$got" != "$COMMIT" ]; then
    echo "StackRangers: STOPPED, nothing was installed. $REF points at $got," >&2
    echo "              but the expected commit is $COMMIT." >&2
    echo "              Report it: https://github.com/mmeneze/stackrangers/security" >&2
    return 1
  fi

  # The dist branch is the payload itself; main and newer release tags have it under claude/.
  if [ -f "$tmp/clone/claude/hooks/gate-guard.py" ]; then
    mv "$tmp/clone/claude" "$tmp/payload"
  else
    rm -rf "$tmp/clone/.git"
    mv "$tmp/clone" "$tmp/payload"
  fi
  if [ ! -f "$tmp/payload/hooks/gate-guard.py" ]; then
    echo "StackRangers: $REF is not a StackRangers payload. Nothing was installed." >&2
    return 1
  fi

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
  for cmd in architecture build check daily-check idea instrument repo-setup retro setup; do
    if [ -d "$tmp/payload/skills/$cmd" ]; then
      mv "$tmp/payload/skills/$cmd" "$tmp/payload/skills/ranger-$cmd"
      sed -e "s/^name: $cmd\$/name: ranger-$cmd/" "$tmp/payload/skills/ranger-$cmd/SKILL.md" \
        > "$tmp/skill.md" && mv "$tmp/skill.md" "$tmp/payload/skills/ranger-$cmd/SKILL.md"
    fi
  done
  find "$tmp/payload" -name '*.md' -type f | while IFS= read -r md; do
    sed -E -e 's#/ranger:(architecture|build|check|daily-check|idea|instrument|repo-setup|retro|setup)#/ranger-\1#g' \
      -e 's#skills/(architecture|build|check|daily-check|idea|instrument|repo-setup|retro|setup)/#skills/ranger-\1/#g' \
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
  # repo-standards -> ranger-repo-setup, retrospective -> ranger-retro). Remove an old copy only
  # when it is provably StackRangers': it carries the install marker, or its SKILL.md is
  # byte for byte a version StackRangers shipped (sha256 below, line endings ignored). Anything
  # else is a skill of the user's own with the same name and stays.
  local retired_hashes="dbfcc8767c62bd99885f137f6b20aad2fa59c46651fbbc241078d2e142faebb1 f5a7ea5f6bb1868247febd8feb1fb1b109e56742f66bd40fe241dec62a75ec10 f7bf1d52ff028516bc302824d645fc6ed8d8a428c37cc98473d58ea9528ee84c 223a3daf0b2a79e21152b158805a65d7d145eb52c38b309b5242062df5dd5a34 8c889721dcfb64c6768ee84c0ecab8a03bcd91a962e3771c467deafddf3ed0e9 a0904534e0f5b209b4af2ef4e39dbb79b0ba7731f1736f09d88978876649cdb9 c598eb36580fdb75d7b86489765a0c241f34ab396d45684ebce32989be2d6b2b 8fd405c76043097412f37ae74b5528b333b41ffe9e11d50c8127abafad1e4154 b8c85ddf04ec062d3c13eb1bb7663ad32fa7c9a051da78271637a78881f0902d bb57c4d0576a620256a3269ffa68bad0d30b45436670e19586e867c527dae89f"
  for old in product-discovery repo-standards retrospective; do
    [ -d ".claude/skills/$old" ] || continue
    if stackrangers_skill ".claude/skills/$old" "$old" "$retired_hashes"; then
      rm -rf ".claude/skills/$old"
      echo "StackRangers: removed .claude/skills/$old (merged into a /ranger-* command)."
    else
      echo "StackRangers: kept .claude/skills/$old: it is not a copy StackRangers installed. If it is"
      echo "              an old StackRangers skill you edited, delete it; /ranger-* covers it now."
    fi
  done

  cp -R "$tmp/payload/." .claude/
  # Marker that proves to a later install or upgrade that StackRangers wrote the skill folder.
  local skill
  for skill in "$tmp/payload/skills"/*/; do
    skill="$(basename "$skill")"
    printf "StackRangers skill '%s' installed by install.sh\n" "$skill" \
      > ".claude/skills/$skill/.stackrangers-installed"
  done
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
  echo "Source: $REF, commit $got$([ -n "$COMMIT" ] && echo ' (verified)')"
  echo "Open Claude Code in this folder and try: /ranger-build <what you want to build>"
}

main "$@"
