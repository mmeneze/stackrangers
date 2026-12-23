#!/usr/bin/env bash
# Clean worktrees of the same commit, one per run of a benchmark round: <results-dir>/arm-a and
# <results-dir>/arm-b, or arm-a-1, arm-a-2... when the pack has "runs" above 1. The pack is copied
# into <results-dir>.
# Usage: bash setup.sh <repo-path> <pack-dir> <results-dir>
# The pack's "prepare" command runs in every worktree. Then install each tool in its own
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
runs=$(python3 -c '
import json, sys
pack = json.load(open(sys.argv[1]))
n = int(pack.get("runs") or 1)
print(" ".join(s if n == 1 else "%s-%d" % (s, i) for i in range(1, n + 1) for s in (pack.get("arms") or "ab")))
' "$pack/pack.json")
for side in $runs; do
  git worktree add "$out/arm-$side" -b "bench/$id-$side-$(date +%Y%m%d%H%M)" "$commit"
  if [ -n "$prepare" ]; then (cd "$out/arm-$side" && bash -c "$prepare"); fi
done
echo "Worktrees in $out: $runs"
