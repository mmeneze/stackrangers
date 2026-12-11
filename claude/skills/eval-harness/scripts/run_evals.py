#!/usr/bin/env python3
"""
run_evals.py — the team's eval runner (stdlib-only, no pip install).

Convention in the PRODUCT (root of the repo where the runner runs):
  evals/tasks/*.json                    # one task per file (or a list of tasks per file)
  evals/baseline.json                   # reference verdict per task id
  evals/results/<timestamp>.json        # result of each run
  evals/results/pending-judgement.json  # queue for the agent to judge (llm_judge tasks)

Task format (see resources/tasks-schema.md for full examples):
  {
    "id": "unique-slug",
    "kind": "regression" | "capability",
    "input": "the case input",
    "check": {
      "type": "exact" | "contains" | "regex" | "command" | "llm_judge",
      "command": "cmd that receives input on stdin", # required for exact/contains/regex/command
      "expected": "...",                            # exact / contains
      "pattern": "...",                             # regex
      "criteria": "..."                             # llm_judge (judging criterion)
    },
    "budget": { "max_seconds": 30, "max_tokens": 4000 }
  }

Policy (non-negotiable):
  - kind=regression must pass ~100%; ANY regression => exit 1 (blocks the merge).
  - kind=capability measures progress; a regression is reported but does not change the exit code.
  - A blown budget (budget.max_seconds) counts as a task FAILURE.
  - llm_judge: this runner does NOT call any API. It queues the case in
    pending-judgement.json; the agent (ranger-eval-runner subagent) judges it, fills in "pass"
    on each entry and runs again with --judgements evals/results/pending-judgement.json.

--update-baseline: promotes the current results to the baseline. AN ACTION THAT NEEDS HUMAN
APPROVAL — never run it on the agent's own decision; the baseline only changes when the human
explicitly approves.
"""

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

EXIT_OK = 0
EXIT_REGRESSION = 1
EXIT_USAGE = 2


def load_tasks(tasks_dir: Path) -> list:
    """Loads every task from evals/tasks/*.json (a single object or a list per file)."""
    tasks = []
    seen = set()
    for path in sorted(tasks_dir.glob("*.json")):
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        for task in data if isinstance(data, list) else [data]:
            tid = task.get("id")
            if not tid:
                raise ValueError(f"{path}: task without 'id'")
            if tid in seen:
                raise ValueError(f"{path}: duplicate id '{tid}'")
            if task.get("kind") not in ("regression", "capability"):
                raise ValueError(f"{path}: task '{tid}' has an invalid kind (use regression|capability)")
            seen.add(tid)
            tasks.append(task)
    return tasks


def run_command(command: str, input_text: str, timeout: float):
    """Runs the command with input on stdin. Returns (exit_code, stdout, seconds, timed_out)."""
    start = time.monotonic()
    try:
        proc = subprocess.run(
            command, shell=True, input=input_text, capture_output=True,
            text=True, timeout=timeout,
        )
        return proc.returncode, proc.stdout, time.monotonic() - start, False
    except subprocess.TimeoutExpired:
        return None, "", time.monotonic() - start, True


def evaluate_task(task: dict, judgements: dict) -> dict:
    """Evaluates ONE task. Returns {id, kind, pass, seconds, detail} (pass=None => pending)."""
    check = task.get("check") or {}
    ctype = check.get("type")
    budget = task.get("budget") or {}
    max_seconds = float(budget.get("max_seconds", 120))
    input_text = str(task.get("input", ""))
    result = {"id": task["id"], "kind": task["kind"], "pass": None, "seconds": 0.0, "detail": ""}

    if ctype == "llm_judge":
        # The verdict comes from the agent via --judgements; without it, the task stays pending.
        if task["id"] in judgements:
            entry = judgements[task["id"]]
            result["pass"] = bool(entry.get("pass"))
            result["seconds"] = float(entry.get("seconds", 0.0))
            result["detail"] = entry.get("detail", "judged by the agent")
            tokens = entry.get("tokens")
            if tokens is not None:
                result["tokens"] = tokens
                max_tokens = budget.get("max_tokens")
                if max_tokens is not None and tokens > max_tokens:
                    result["pass"] = False
                    result["detail"] += f" | BUDGET EXCEEDED: {tokens} > max_tokens={max_tokens}"
        else:
            result["detail"] = "awaiting judgement (pending-judgement.json)"
        return result

    if ctype not in ("exact", "contains", "regex", "command"):
        result["pass"] = False
        result["detail"] = f"unknown check.type: {ctype!r}"
        return result

    command = check.get("command")
    if not command:
        result["pass"] = False
        result["detail"] = f"check.type={ctype} requires check.command"
        return result

    exit_code, stdout, seconds, timed_out = run_command(command, input_text, max_seconds)
    result["seconds"] = round(seconds, 3)
    if timed_out:
        result["pass"] = False
        result["detail"] = f"BUDGET EXCEEDED: went over max_seconds={max_seconds}"
        return result

    actual = stdout.strip()
    if ctype == "command":
        result["pass"] = exit_code == 0
        result["detail"] = f"exit={exit_code}"
    elif ctype == "exact":
        expected = str(check.get("expected", "")).strip()
        result["pass"] = actual == expected
        result["detail"] = "ok" if result["pass"] else f"expected={expected!r} got={actual!r}"
    elif ctype == "contains":
        expected = str(check.get("expected", ""))
        result["pass"] = expected in actual
        result["detail"] = "ok" if result["pass"] else f"does not contain {expected!r}"
    elif ctype == "regex":
        pattern = str(check.get("pattern", ""))
        result["pass"] = re.search(pattern, actual) is not None
        result["detail"] = "ok" if result["pass"] else f"does not match /{pattern}/"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="The team's eval runner (stdlib-only). Compares with the baseline and "
                    "exits with code 1 if a kind=regression task regressed.",
        epilog="--update-baseline promotes the current results to the baseline. AN ACTION "
               "THAT NEEDS HUMAN APPROVAL: the agent never runs it on its own; the baseline "
               "only changes when the human explicitly approves.",
    )
    parser.add_argument("--evals-dir", default="evals",
                        help="the product's evals folder (default: evals/)")
    parser.add_argument("--judgements", metavar="FILE",
                        help="JSON with the agent's verdicts for llm_judge tasks "
                             "(usually the filled-in evals/results/pending-judgement.json)")
    parser.add_argument("--update-baseline", action="store_true",
                        help="promotes the current results to the baseline (REQUIRES human approval)")
    args = parser.parse_args()
    # Windows consoles often use a legacy code page without the arrow the report prints.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    evals_dir = Path(args.evals_dir)
    tasks_dir = evals_dir / "tasks"
    if not tasks_dir.is_dir():
        print(f"error: {tasks_dir}/ does not exist — bootstrap: create evals/tasks/*.json "
              f"(see resources/tasks-schema.md)", file=sys.stderr)
        return EXIT_USAGE
    results_dir = evals_dir / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    try:
        tasks = load_tasks(tasks_dir)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"error loading tasks: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if not tasks:
        print(f"error: no tasks in {tasks_dir}/*.json", file=sys.stderr)
        return EXIT_USAGE

    judgements = {}
    if args.judgements:
        try:
            with open(args.judgements, encoding="utf-8") as fh:
                entries = json.load(fh)
            if not isinstance(entries, list):
                raise ValueError("expected a list of judgements")
            for entry in entries:
                if "task_id" not in entry:
                    raise ValueError(f"entry without 'task_id': {entry!r}")
                if entry.get("pass") is not None:
                    judgements[entry["task_id"]] = entry
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"error reading --judgements {args.judgements}: {exc}", file=sys.stderr)
            return EXIT_USAGE

    baseline_path = evals_dir / "baseline.json"
    baseline = {}
    if baseline_path.is_file():
        with baseline_path.open(encoding="utf-8") as fh:
            baseline = json.load(fh)

    # Run every task
    results, pending = [], []
    for task in tasks:
        res = evaluate_task(task, judgements)
        results.append(res)
        if res["pass"] is None:
            output = ""
            command = (task.get("check") or {}).get("command")
            if command:
                max_seconds = float((task.get("budget") or {}).get("max_seconds", 120))
                _, output, _, timed_out = run_command(command, str(task.get("input", "")),
                                                      max_seconds)
                if timed_out:
                    # A blown budget is always flagged: the judge cannot blindly
                    # assess an output that is empty because of a timeout.
                    output = f"TIMEOUT (>max_seconds={max_seconds}) — budget exceeded; judge it as a FAILURE.\n{output}"
            pending.append({
                "task_id": task["id"],
                "input": task.get("input", ""),
                "output": output.strip(),
                "criteria": (task.get("check") or {}).get("criteria", ""),
                "pass": None,
                "detail": "",
            })

    if pending:
        pending_path = results_dir / "pending-judgement.json"
        with pending_path.open("w", encoding="utf-8") as fh:
            json.dump(pending, fh, ensure_ascii=False, indent=2)
        print(f"PENDING  {len(pending)} llm_judge task(s) awaiting the agent's judgement "
              f"in {pending_path} — fill in 'pass' on each entry and run again with "
              f"--judgements {pending_path}")

    # Compare with the baseline
    regressions, improved, kept = [], [], []
    for res in results:
        if res["pass"] is None:
            continue
        base = baseline.get(res["id"])
        base_pass = bool(base.get("pass")) if isinstance(base, dict) else None
        if base_pass is True and res["pass"] is False:
            regressions.append(res)
        elif base_pass is False and res["pass"] is True:
            improved.append(res)
        else:
            kept.append(res)

    for res in regressions:
        print(f"REGRESSION  {res['id']} ({res['kind']}) — baseline PASS → current FAIL — {res['detail']}")
    for res in results:
        if res["pass"] is False and res not in regressions:
            print(f"FAIL       {res['id']} ({res['kind']}) — {res['detail']}")
    total_seconds = round(sum(r["seconds"] for r in results), 2)
    total_tokens = sum(r.get("tokens", 0) for r in results)
    scored = [r for r in results if r["pass"] is not None]
    print(f"SUMMARY: {len(regressions)} regressed, {len(kept)} held, {len(improved)} improved "
          f"({len(scored)} scored, {len(pending)} pending) | "
          f"cost: {total_seconds}s, {total_tokens} tokens")

    # Save the run result
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_payload = {
        "timestamp": timestamp,
        "results": results,
        "summary": {"regressions": len(regressions), "kept": len(kept),
                    "improved": len(improved), "pending": len(pending),
                    "total_seconds": total_seconds, "total_tokens": total_tokens},
    }
    with (results_dir / f"{timestamp}.json").open("w", encoding="utf-8") as fh:
        json.dump(run_payload, fh, ensure_ascii=False, indent=2)

    if args.update_baseline:
        if pending:
            print("error: do not update the baseline with pending judgements.", file=sys.stderr)
            return EXIT_USAGE
        new_baseline = {r["id"]: {"pass": r["pass"], "seconds": r["seconds"]} for r in results}
        with baseline_path.open("w", encoding="utf-8") as fh:
            json.dump(new_baseline, fh, ensure_ascii=False, indent=2)
        print(f"BASELINE updated at {baseline_path} — confirm there was human approval.")

    reg_blocking = [r for r in regressions if r["kind"] == "regression"]
    return EXIT_REGRESSION if reg_blocking else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
