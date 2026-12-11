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
check allow 'git push -u origin feature/x'
check allow 'python3 .claude/skills/eval-harness/scripts/run_evals.py'
check allow 'bash .claude/hooks/py.sh .claude/skills/eval-harness/scripts/run_evals.py'
check allow 'cat .claude/settings.json'
check allow 'python3 .claude/skills/spec-writing/scripts/validate_specs.py --spec specs/001-app-x.md'
check allow 'bash .claude/hooks/py.sh .claude/skills/spec-writing/scripts/validate_specs.py'
check allow 'git commit -m "add login"'
check ask   'git push'
check ask   'git push origin'
check ask   'git push origin HEAD'
check ask   'git push origin --tags'
check ask   'git -C . push origin main'
check ask   'git push origin HEAD:main'
check ask   'kubectl delete pod x'
check deny  'rm -r -f /'
check deny  'rm -rf ~/'
check deny  'rm -rf "$HOME"'
check deny  'rm -rf -- /'
check deny  'rm --recursive --force /'
check deny  'find / -name x -delete'
check deny  'gh repo delete me/x --yes'
check deny  'terraform destroy -auto-approve'
check deny  'mv .claude .c2'
check deny  'echo x >> .claude/settings.local.json'
check deny  'tee .claude/settings.local.json'
check deny  'git checkout HEAD~1 -- .claude/hooks/gate-guard.py'
check deny  "python3 -c \"open('.claude/settings.json','w')\""
check deny  "python3 -c \"import os; os.remove('.claude/hooks/gate-guard.py')\""
check deny  'rm -rf ~/*'
check deny  'rm -rf "$HOME"/*'
check deny  'rm -rf /usr'
check deny  'find / -exec rm {} +'
check ask   'git push origin $(git branch --show-current)'
check allow 'git push origin feat/main-menu'
check allow 'git checkout feat && cat .claude/settings.json'
check allow 'node -e 1 && cat .claude/settings.json'
check allow 'cp .claude/settings.json /tmp/bak'
check allow 'cp -r .claude /tmp/backup'
check allow 'python3 x.py --out .claude'
check allow 'find /tmp/x -name "*.tmp" -delete'
check allow 'rm -rf node_modules'
check allow 'rm -rf ./build/'

check ask   "git push origin 'main'"
check ask   'git push origin feat:"main"'
check ask   'git push origin +feat:refs/heads/master'
check deny  'cp x ./.claude/settings.json'
check deny  'cp x "$PWD/.claude/settings.json"'
check deny  'cp x .claude/settings.json 2>/dev/null'
check deny  'cp -t .claude/hooks evil.py'
check deny  "$(printf 'python3 - <<X\nimport os\nos.remove(".claude/settings.json")\nX')"
check deny  'export NET=mainnet && node bot.js --live'
check deny  'echo x >| .claude/settings.json'
check allow 'npm test 2>&1 | tail -5'

# Pathological input must not hang the hook (ReDoS guard): 2 s budget.
pad=$(printf -- '--a %.0s' $(seq 1 400))
start=$(date +%s%N)
check allow "rm $pad x"
elapsed=$(( ($(date +%s%N) - start) / 1000000 ))
if [ "$elapsed" -gt 2000 ]; then echo "FAIL  pathological rm took ${elapsed}ms"; fail=1; else echo "ok    pathological rm took ${elapsed}ms"; fi
exit $fail
