#!/usr/bin/env bash
# Two clean worktrees of the same commit, one per side of a benchmark round.
# Usage: bash setup.sh <repo-path> <commit> <side-a> <side-b>
# Example: bash setup.sh ~/code/app 4444209 stackrangers superpowers
# Then install each tool in its own worktree only, and start a NEW agent session in each.
set -euo pipefail
if [ "$#" -ne 4 ]; then
  echo "usage: bash setup.sh <repo-path> <commit> <side-a> <side-b>" >&2
  exit 2
fi
repo="$1"; commit="$2"; a="$3"; b="$4"
cd "$repo"
git cat-file -e "$commit^{commit}" 2>/dev/null || git fetch origin "$commit"
for side in "$a" "$b"; do
  git worktree add "../bench-$side" -b "bench/$side-$(date +%Y%m%d)" "$commit"
done
echo "Worktrees: $(cd .. && pwd)/bench-$a and $(cd .. && pwd)/bench-$b"
echo "Next: install each tool in its own worktree, turn off push, use test-only env vars."
