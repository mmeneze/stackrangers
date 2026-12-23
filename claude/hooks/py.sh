#!/usr/bin/env bash
# py.sh — runs a team Python script with the first Python 3 that actually works.
#
# Why it exists: on Windows, `python3` is often just the Microsoft Store shortcut
# (App Execution Alias). It is on the PATH but exits with an error without running
# anything. Called directly from settings.json, gate-guard failed with a
# "non-blocking" error and Bash went on WITHOUT the gate check (silent fail-open).
#
# Order: python3, python, py -3 (the official Windows launcher). Each candidate is
# tested by running code (not just `command -v`), which rules out the Store shortcut.
# The probe gets /dev/null as stdin, so a stub that reads stdin cannot swallow the
# hook's JSON before the real interpreter runs (the gate would then deny every call).
#
# Usage: bash py.sh <script.py> [args...]
# PY_SH_ON_MISSING: exit code when there is no Python 3 (default 1, 2 for gate-guard.py and
# 0 for stop-guard.py and validate_specs.py --hook). Plugin hooks rely on these defaults and set no variable.
# gate-guard uses 2, which BLOCKS the command in PreToolUse: a guard without Python
# fails closed, with the message below, instead of letting everything through.

set -u

probe='import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)'

for cand in "python3" "python" "py -3"; do
  # shellcheck disable=SC2086
  if command -v ${cand%% *} >/dev/null 2>&1 && $cand -c "$probe" </dev/null >/dev/null 2>&1; then
    # shellcheck disable=SC2086
    exec $cand "$@"
  fi
done

echo "StackRangers: no working Python 3.8+ found (tried python3, python and py -3)." >&2
echo "On Windows, install Python from python.org and turn off the Microsoft Store shortcut in" >&2
echo "Settings > Apps > Advanced app settings > App execution aliases." >&2
case "${1:-}" in
  *gate-guard.py) exit "${PY_SH_ON_MISSING:-2}" ;;
  # Only a quality check: without Python it fails open.
  *stop-guard.py) exit "${PY_SH_ON_MISSING:-0}" ;;
  *validate_specs.py)
    # The Stop hook (--hook) must never block a session, so it fails open without Python.
    case " $* " in *" --hook "*) exit "${PY_SH_ON_MISSING:-0}" ;; esac ;;
esac
exit "${PY_SH_ON_MISSING:-1}"
