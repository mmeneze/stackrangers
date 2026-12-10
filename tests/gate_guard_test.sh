#!/usr/bin/env bash
# Scenario tests for the gate hook: command -> expected decision (ask | deny | allow).
set -u
cd "$(dirname "$0")/.."
fail=0
check() {
  local expected="$1" cmd="$2" out decision
  out=$(python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$cmd" \
        | bash claude/hooks/py.sh claude/hooks/gate-guard.py)
  decision=$(printf '%s' "$out" | python3 -c 'import json,sys; d=sys.stdin.read().strip(); print(json.loads(d)["hookSpecificOutput"]["permissionDecision"] if d else "allow")')
  if [ "$decision" = "$expected" ]; then echo "ok    $expected  $cmd"; else echo "FAIL  expected $expected, got $decision  $cmd"; fail=1; fi
}
check allow 'ls -la'
check allow 'npm test'
check allow 'git push origin feature/x'
check ask   'git push origin main'
check ask   'git push --force origin x'
check ask   'npm publish'
check ask   'supabase db push'
check ask   'node bot.js --live'
check ask   'chown me file'
check ask   'aws iam attach-role-policy'
check deny  'rm -rf /'
check deny  'rm -rf ~'
check deny  'psql -c "DROP TABLE users"'
check deny  'HL_ENV=mainnet node exec.js'
check deny  'node exec.js --mainnet --live'
check deny  'mv .claude/hooks/py.sh /tmp/'
check deny  'echo x > .claude/settings.json'
check deny  'sed -i s/a/b/ .claude/hooks/gate-guard.py'
exit $fail
