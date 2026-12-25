#!/usr/bin/env bash
# Clean repositories at the same commit, one per run of a benchmark round: <results-dir>/arm-a and
# <results-dir>/arm-b, or arm-a-1, arm-a-2... when the pack has "runs" above 1. The pack is copied
# into <results-dir>.
# Usage: bash setup.sh <repo-path> <pack-dir> <results-dir>
# The pack's "prepare" command runs in every one of them. Then neutralize framework mentions in the product's instructions files.
set -euo pipefail
# python3 can be the Microsoft Store alias on Windows (it exists but does not run): take the first one that runs.
PY=${PYTHON:-}
if [ -z "$PY" ]; then
  for c in python3 python; do "$c" -c '' > /dev/null 2>&1 && { PY=$c; break; }; done
fi
[ -n "$PY" ] || { echo "no working python3 or python on PATH" >&2; exit 2; }
if [ "$#" -ne 3 ]; then
  echo "usage: bash setup.sh <repo-path> <pack-dir> <results-dir>" >&2
  exit 2
fi
repo=$(cd "$1" && pwd); pack=$(cd "$2" && pwd); mkdir -p "$3"; out=$(cd "$3" && pwd)
read_pack() { "$PY" -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]) or "")' "$pack/pack.json" "$1"; }
commit=$(read_pack base_commit); id=$(read_pack id); prepare=$(read_pack prepare)
[ -n "$commit" ] || { echo "pack.json has no base_commit" >&2; exit 2; }
cp "$pack/pack.json" "$out/pack.json"
cd "$repo"
git cat-file -e "$commit^{commit}" 2>/dev/null || git fetch origin "$commit"
runs=$("$PY" -c '
import json, sys
pack = json.load(open(sys.argv[1]))
n = int(pack.get("runs") or 1)
print(" ".join(s if n == 1 else "%s-%d" % (s, i) for i in range(1, n + 1) for s in (pack.get("arms") or "ab")))
' "$pack/pack.json")
for side in $runs; do
  # Not a worktree: worktrees share branches and Claude Code's auto memory, so one run could read another's work.
  # Fetching only the commit leaves out every other branch: no solution can be read from git. No remote either.
  tree="$out/arm-$side"
  [ -e "$tree" ] && { echo "refusing to reuse $tree" >&2; exit 2; }
  git init -q "$tree"
  git -C "$tree" fetch -q --no-tags "$repo" "$commit"
  git -C "$tree" checkout -q -b "bench/$id" "$commit"
  rm -f "$tree/.git/FETCH_HEAD"
  if [ -n "$prepare" ]; then (cd "$out/arm-$side" && bash -c "$prepare"); fi
done
echo "Ready in $out: $runs"
