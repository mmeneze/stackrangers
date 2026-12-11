#!/usr/bin/env python3
"""
score.py — final checks, hidden tests, scoreboard and ledger of a benchmark round (stdlib only).

  python benchmark/score.py final   <results-dir> <side a|b> <pack-dir>
      Runs the pack's test and lint commands in arm-<side>, then copies the hidden tests in, runs them, parses
      the TAP output and removes them again. Writes final-<side>.json and the logs.
  python benchmark/score.py compare <results-dir>
      Reads metrics-*.json, final-*.json and ops-*.json, writes scoreboard.md and round.json.
  python benchmark/score.py round   <round.json> [--ledger results.csv]
      Prints the scoreboard of a round file and appends it to the ledger, one line per side.

All four metrics are lower-is-better: rework, escaped bugs, API-equivalent cost and interventions.
A side wins a metric when it is at least 20% lower (difference / larger value); otherwise it is a tie.

Hidden test names start with "[<severity>:<ID>]" (blocker, medium or minor). Tests that share an ID are one bug.
An escaped bug is an ID with at least one failing test; blocker and medium count, minor is reported apart.
The commands in pack.json run through the shell: a pack is the operator's own file, never one from a stranger.
"""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys

TAP = re.compile(r"^(not ok|ok)\s+\d+\s+-\s+\[(blocker|medium|minor):([A-Za-z0-9_-]+)\]\s*(.*)$")
COUNTED = ("blocker", "medium")


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def sh(command, cwd, log_path, timeout=1800):
    result = subprocess.run(command, cwd=cwd, shell=True, capture_output=True, text=True, timeout=timeout)
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(result.stdout + result.stderr)
    return result.returncode, result.stdout + result.stderr


def parse_hidden(output):
    tests, failing = [], {}
    for line in output.splitlines():
        match = TAP.match(line.strip())
        if not match:
            continue
        passed, severity, bug, name = match.group(1) == "ok", match.group(2), match.group(3), match.group(4)
        tests.append({"bug": bug, "severity": severity, "passed": passed, "name": name})
        if not passed:
            failing[bug] = severity
    escaped = sorted(b for b, s in failing.items() if s in COUNTED)
    minor = sorted(b for b, s in failing.items() if s not in COUNTED)
    return {"tests": tests, "escaped_bugs": escaped, "minor_bugs": minor,
            "escaped_by_severity": {s: sorted(b for b, x in failing.items() if x == s) for s in ("blocker", "medium", "minor")}}


def final(out_dir, arm, pack_dir):
    pack = load(os.path.join(pack_dir, "pack.json"))
    tree = os.path.join(out_dir, f"arm-{arm}")
    report = {"arm": arm, "checks": {}}
    for name, command in (pack.get("checks") or {}).items():
        code, output = sh(command, tree, os.path.join(out_dir, f"final-{arm}-{name}.log"))
        report["checks"][name] = {"command": command, "exit": code,
                                  **{k: int(v) for k, v in re.findall(r"(?m)^# (tests|pass|fail) (\d+)$", output)}}

    hidden = pack.get("hidden") or {}
    copied = []
    try:
        for source, target in (hidden.get("files") or {}).items():
            dest = os.path.join(tree, target)
            if os.path.exists(dest):
                raise SystemExit(f"refusing to overwrite {target}: the agent created a file with that name")
            shutil.copyfile(os.path.join(pack_dir, source), dest)
            copied.append(dest)
        if hidden.get("command"):
            code, output = sh(hidden["command"], tree, os.path.join(out_dir, f"final-{arm}-hidden.log"))
            report["hidden"] = {"command": hidden["command"], "exit": code, **parse_hidden(output)}
    finally:
        for dest in copied:
            os.remove(dest)

    diff = subprocess.run(["git", "diff", "--shortstat", f"{pack['base_commit']}..HEAD"], cwd=tree,
                          capture_output=True, text=True)
    commits = subprocess.run(["git", "rev-list", "--count", f"{pack['base_commit']}..HEAD"], cwd=tree,
                             capture_output=True, text=True)
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=tree, capture_output=True, text=True)
    report["diff"] = diff.stdout.strip()
    report["commits"] = int(commits.stdout.strip() or 0)
    report["uncommitted_files"] = len([l for l in dirty.stdout.splitlines() if l.strip()])
    with open(os.path.join(out_dir, f"final-{arm}.json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ("checks", "diff", "commits")}, indent=1))
    if "hidden" in report:
        print("escaped bugs:", report["hidden"]["escaped_bugs"] or "none", "| minor:", report["hidden"]["minor_bugs"] or "none")
    return 0


def winner(a, b, threshold, names):
    """Lower is better. A win needs a difference of at least `threshold` of the larger value."""
    if a is None or b is None:
        return "n/a"
    if a == b:
        return "tie"
    high = max(a, b)
    if high and abs(a - b) / high >= threshold:
        return names["a"] if a < b else names["b"]
    return "tie"


def compare(out_dir):
    pack = load(os.path.join(out_dir, "pack.json"), {})
    names = {arm: (pack.get("arms") or {}).get(arm, {}).get("name", arm.upper()) for arm in ("a", "b")}
    threshold = pack.get("win_threshold", 0.2)
    rows, values = [], {}
    for arm in ("a", "b"):
        metrics = load(os.path.join(out_dir, f"metrics-{arm}.json"), {})
        result = load(os.path.join(out_dir, f"final-{arm}.json"), {})
        ops = load(os.path.join(out_dir, f"ops-{arm}.json"), [])
        hidden = result.get("hidden") or {}
        values[arm] = {
            "rework": sum(1 for o in ops if o.get("type") == "rework"),
            "interventions": sum(1 for o in ops if o.get("type") == "intervention"),
            "escaped": len(hidden["escaped_bugs"]) if hidden else None,
            "cost": metrics.get("cost_usd_equivalent"),
            "minor": ", ".join(hidden.get("minor_bugs") or []) or "none",
            "escaped_ids": ", ".join(hidden.get("escaped_bugs") or []) or "none",
            "checkpoints": sum(1 for o in ops if o.get("type") == "checkpoint"),
            "checks": ", ".join(f"{k} exit {v['exit']}" + (f" ({v['pass']}/{v['tests']})" if "tests" in v and "pass" in v else "")
                                for k, v in (result.get("checks") or {}).items()) or "n/a",
            "diff": result.get("diff", "n/a"),
        }
    labels = [("rework", "Rework (operator sent failing output back)"),
              ("interventions", "Interventions (corrections or help)"),
              ("escaped", "Escaped bugs (blocker + medium, hidden tests)"),
              ("cost", "Cost, API-equivalent USD")]
    wins = {"a": 0, "b": 0}
    lines = [f"# Scoreboard — {pack.get('id', 'benchmark')}", "",
             f"Lower is better. A win needs a difference of at least {int(threshold * 100)}%.", "",
             f"| Metric | {names['a']} | {names['b']} | Winner |", "|---|---|---|---|"]
    for key, label in labels:
        a, b = values["a"][key], values["b"][key]
        win = winner(a, b, threshold, names)
        for arm in ("a", "b"):
            wins[arm] += win == names[arm]
        lines.append(f"| {label} | {a} | {b} | {win} |")
    lines += ["", f"Wins: {names['a']} {wins['a']}, {names['b']} {wins['b']}.", "",
              "| Context (does not decide) | " + names["a"] + " | " + names["b"] + " |", "|---|---|---|"]
    for key, label in (("escaped_ids", "Escaped bug IDs"), ("minor", "Minor bug IDs"),
                       ("checkpoints", "Neutral checkpoints answered"), ("checks", "Final checks"), ("diff", "Diff")):
        lines.append(f"| {label} | {values['a'][key]} | {values['b'][key]} |")
    with open(os.path.join(out_dir, "scoreboard.md"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    round_file = {
        "id": pack.get("id", "round"), "date": pack.get("date", ""), "task": pack.get("id", ""),
        "sides": [{"name": names[arm], "version": (pack.get("arms") or {}).get(arm, {}).get("version", ""),
                   "model": pack.get("model", ""), "order": (pack.get("arms") or {}).get(arm, {}).get("order", ""),
                   "metrics": {"rework": values[arm]["rework"], "escaped_bugs": values[arm]["escaped"],
                               "cost_usd": values[arm]["cost"], "interventions": values[arm]["interventions"]}}
                  for arm in ("a", "b")],
    }
    with open(os.path.join(out_dir, "round.json"), "w", encoding="utf-8") as handle:
        json.dump(round_file, handle, ensure_ascii=False, indent=2)
    print("\n".join(lines))
    return 0


METRICS = ("rework", "escaped_bugs", "cost_usd", "interventions")


def score_round(data, threshold=0.2):
    a, b = data["sides"]
    names = {"a": a["name"], "b": b["name"]}
    table, wins = [], {a["name"]: 0, b["name"]: 0}
    for metric in METRICS:
        va, vb = a["metrics"].get(metric), b["metrics"].get(metric)
        win = winner(va, vb, threshold, names)
        if win in wins:
            wins[win] += 1
        table.append((metric, va, vb, win))
    return table, wins


def round_main(argv):
    parser = argparse.ArgumentParser(prog="score.py round")
    parser.add_argument("round", help="round JSON file")
    parser.add_argument("--ledger", help="CSV file to append the round to")
    args = parser.parse_args(argv)
    data = load(args.round)
    table, wins = score_round(data)
    a, b = data["sides"]
    print(f"round {data['id']} — task {data['task']} — {data['date']}")
    print(f"{'metric':<15}{a['name']:>16}{b['name']:>16}   winner")
    for metric, va, vb, win in table:
        print(f"{metric:<15}{str(va):>16}{str(vb):>16}   {win}")
    print("wins: " + ", ".join(f"{k} {v}" for k, v in wins.items()))
    if args.ledger:
        new = not os.path.exists(args.ledger)
        with open(args.ledger, "a", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            if new:
                writer.writerow(["round", "date", "task", "side", "version", "model", "order", *METRICS, "wins"])
            for side in data["sides"]:
                writer.writerow([data["id"], data["date"], data["task"], side["name"], side.get("version", ""),
                                 side.get("model", ""), side.get("order", ""),
                                 *[side["metrics"].get(k, "") for k in METRICS], wins[side["name"]]])
        print(f"appended to {args.ledger}")
    return 0


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if len(argv) == 5 and argv[1] == "final" and argv[3] in ("a", "b"):
        return final(argv[2], argv[3], argv[4])
    if len(argv) == 3 and argv[1] == "compare":
        return compare(argv[2])
    if len(argv) >= 3 and argv[1] == "round":
        return round_main(argv[2:])
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
