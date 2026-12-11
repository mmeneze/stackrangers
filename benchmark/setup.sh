#!/usr/bin/env bash
# Two clean worktrees of the same commit, one per side of a benchmark round:
# <results-dir>/arm-a and <results-dir>/arm-b, plus the pack copied into <results-dir>.
# Usage: bash setup.sh <repo-path> <pack-dir> <results-dir>
# The pack's "prepare" command runs in both worktrees. Then install each tool in its own
# worktree only, and neutralize framework mentions in the product's instructions files.
set -euo pipefail
if [ "$#" -ne 3 ]; then
  echo "usage: bash setup.sh <repo-path> <pack-dir> <results-dir>" >&2
  exit 2
fi
repo=$(cd "$1" && pwd); pack=$(cd "$2" && pwd); mkdir -p "$3"; out=$(cd "$3" && pwd)
read_pack() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]) or "")' "$pack/pack.json" "$1"; }
commit=$(read_pack base_commit); id=$(read_pack id); prepare=$(read_pack prepare)
[ -n "$commit" ] || { echo "pack.json has no base_commit" >&2; exit 2; }
cp "$pack/pack.json" "$out/pack.json"
cd "$repo"
git cat-file -e "$commit^{commit}" 2>/dev/null || git fetch origin "$commit"
for side in a b; do
  git worktree add "$out/arm-$side" -b "bench/$id-$side-$(date +%Y%m%d%H%M)" "$commit"
  if [ -n "$prepare" ]; then (cd "$out/arm-$side" && bash -c "$prepare"); fi
done
echo "Worktrees: $out/arm-a and $out/arm-b"
