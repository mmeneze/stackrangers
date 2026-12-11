#!/usr/bin/env bash
# Runs ONE operator turn of one arm in headless Claude Code and records the full stream-json transcript.
#
# Usage: bash benchmark/run_turn.sh <results-dir> <arm a|b> <turn> <prompt-file> [session-id-to-resume]
# Env:   MODEL (default from pack.json), EXTRA_PATH (prepended to PATH, e.g. a python3 shim; must be the same
#        for both arms and recorded in the report).
set -u
OUT=$(cd "$1" && pwd); arm=$2; turn=$3; prompt_file=$4; sid=${5:-}
MODEL=${MODEL:-$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("model","claude-sonnet-5-5"))' "$OUT/pack.json")}
[ -n "${EXTRA_PATH:-}" ] && export PATH="$EXTRA_PATH:$PATH"
cd "$OUT/arm-$arm" || exit 1

log="$OUT/run-$arm-turn$turn"
echo "{\"arm\":\"$arm\",\"turn\":$turn,\"start\":\"$(date -u +%FT%TZ)\"}" >> "$OUT/timeline.jsonl"
cp "$prompt_file" "$log.prompt.md"
args=(-p "$(cat "$prompt_file")" --model "$MODEL" --output-format stream-json --verbose
      --permission-mode bypassPermissions --strict-mcp-config --mcp-config '{"mcpServers":{}}')
[ -n "$sid" ] && args+=(--resume "$sid")
claude "${args[@]}" < /dev/null > "$log.jsonl" 2> "$log.stderr"
rc=$?
echo "{\"arm\":\"$arm\",\"turn\":$turn,\"end\":\"$(date -u +%FT%TZ)\",\"rc\":$rc}" >> "$OUT/timeline.jsonl"
sid_out=$(python3 - "$log.jsonl" <<'PY'
import json, sys
sid = ""
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    try:
        ev = json.loads(line)
    except ValueError:
        continue
    if ev.get("type") == "result":
        sid = ev.get("session_id") or sid
print(sid)
PY
)
echo "rc=$rc session=$sid_out  (resume with: bash benchmark/run_turn.sh $1 $arm $((turn + 1)) <next-prompt> $sid_out)"
