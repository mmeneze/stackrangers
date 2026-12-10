#!/usr/bin/env bash
# StackRangers installer: copies the team payload (the `dist` branch) into ./.claude/.
#
# Usage (from your project's root):
#   curl -fsSL https://raw.githubusercontent.com/mmeneze/stackrangers/main/scripts/install.sh | bash
#   bash install.sh [--ref <branch-or-tag>] [--repo <git-url>]
#
# Safe to re-run: it updates the team files and keeps your own files in .claude/.
# It never overwrites an existing .claude/settings.json or CLAUDE.md: it writes the
# StackRangers version next to them and tells you to merge.

set -euo pipefail

REPO="https://github.com/mmeneze/stackrangers.git"
REF="dist"
while [ $# -gt 0 ]; do
  case "$1" in
    --ref) REF="$2"; shift 2 ;;
    --repo) REPO="$2"; shift 2 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

command -v git >/dev/null || { echo "StackRangers: git is required." >&2; exit 1; }

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
git clone --quiet --depth 1 --branch "$REF" "$REPO" "$tmp/payload"
rm -rf "$tmp/payload/.git"

mkdir -p .claude

# settings.json: never clobber the user's own.
if [ -f .claude/settings.json ] && ! cmp -s .claude/settings.json "$tmp/payload/settings.json"; then
  if grep -q "gate-guard.py" .claude/settings.json; then
    cp "$tmp/payload/settings.json" .claude/settings.json
  else
    cp "$tmp/payload/settings.json" .claude/settings.stackrangers.json
    echo "StackRangers: you already have .claude/settings.json. Merge .claude/settings.stackrangers.json"
    echo "              into it (permissions + hooks) to turn the gates on."
  fi
  rm "$tmp/payload/settings.json"
fi

cp -R "$tmp/payload/." .claude/
chmod +x .claude/hooks/py.sh .claude/hooks/gate-guard.py 2>/dev/null || true

if [ ! -f CLAUDE.md ]; then
  cp .claude/CLAUDE.template.md CLAUDE.md
  echo "StackRangers: created CLAUDE.md. Fill in the \"What this project is\" section."
fi

# Python check (the gate hook and the eval runner need Python 3.8+).
if ! bash .claude/hooks/py.sh -c "pass" >/dev/null 2>&1; then
  echo "StackRangers: WARNING, no working Python 3.8+ found. The gate hook will block Bash"
  echo "              commands until Python is installed (see docs/manual.md, Troubleshooting)."
fi

echo "StackRangers $(cat .claude/VERSION 2>/dev/null || echo '?') installed in .claude/."
echo "Open Claude Code in this folder and try: /skr:build <what you want to build>"
