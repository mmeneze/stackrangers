#!/usr/bin/env python3
"""
score.py — final checks, hidden tests, scoreboard and ledger of a benchmark round (stdlib only).

  python benchmark/score.py final   <results-dir> <run> <pack-dir>
      Runs the pack's test and lint commands in arm-<run>, then copies the hidden tests in, runs them, parses
      the TAP output and removes them again. Writes final-<run>.json and the logs. <run> is a side (a) or one repetition of it (a-2).
  python benchmark/score.py compare <results-dir>
      Reads metrics-*.json, final-*.json and ops-*.json, writes scoreboard.md and round.json. Takes two or more
      sides; with several runs per side the median decides and every run is listed.
  python benchmark/score.py round   <round.json> [--ledger results.csv]
      Prints the scoreboard of a round file and appends it to the ledger, one line per side.

All four metrics are lower-is-better: rework, escaped bugs, API-equivalent cost and interventions.
A side wins a metric when it is at least 20% lower than every other side (difference / larger value);
otherwise it is a tie.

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
import statistics
import subprocess
import sys

RUN_ID = re.compile(r"^[a-z][a-z0-9]*(-\d+)?$")
TAP = re.compile(r"^(not ok|ok)\s+\d+\s+-\s+\[(blocker|medium|minor):([A-Za-z0-9_-]+)\]\s*(.*)$")
COUNTED = ("blocker", "medium")


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def sh(command, cwd, log_path, timeout=1800):
    result = subprocess.run(command, cwd=cwd, shell=True, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=timeout)
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(result.stdout + result.stderr)
    return result.returncode, result.stdout + result.stderr


def check_counts(output):
    """Totals of `node --test`: "# pass 3" in TAP, "\u2139 pass 3" in the spec reporter."""
    return {k: int(v) for k, v in re.findall(r"(?m)^(?:#|\u2139) (tests|pass|fail) (\d+)\s*$", output)}


def snapshot_diff(tree, base, out_dir, arm):
    """Diff from the base to what the agent left, committed or not. Uses a throwaway index, so the real one stays."""
    index = os.path.abspath(os.path.join(out_dir, f"final-{arm}.index"))
    env = {**os.environ, "GIT_INDEX_FILE": index}
    git = lambda *args: subprocess.run(["git", *args], cwd=tree, env=env, capture_output=True).stdout  # noqa: E731
    try:
        git("read-tree", "HEAD")
        git("add", "-A")
        with open(os.path.join(out_dir, f"final-{arm}.diff"), "wb") as handle:
            handle.write(git("diff", "--cached", base))
        return git("diff", "--cached", "--shortstat", base).decode("utf-8", "replace").strip()
    finally:
        if os.path.exists(index):
            os.remove(index)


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
                                  **check_counts(output)}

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

    commits = subprocess.run(["git", "rev-list", "--count", f"{pack['base_commit']}..HEAD"], cwd=tree,
                             capture_output=True, text=True)
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=tree, capture_output=True, text=True)
    report["diff"] = snapshot_diff(tree, pack["base_commit"], out_dir, arm)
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


METRICS = ("rework", "escaped_bugs", "cost_usd", "interventions")
LABELS = {"rework": "Rework (operator sent failing output back)",
          "interventions": "Interventions (corrections or help)",
          "escaped_bugs": "Escaped bugs (blocker + medium, hidden tests)",
          "cost_usd": "Cost, API-equivalent USD"}


def run_ids(pack, side):
    count = int(pack.get("runs") or 1)
    return [side] if count == 1 else [f"{side}-{n}" for n in range(1, count + 1)]


def read_run(out_dir, run, expected):
    """Everything recorded about one run: the four metrics, what the workflow did and the context."""
    metrics = load(os.path.join(out_dir, f"metrics-{run}.json"))
    result = load(os.path.join(out_dir, f"final-{run}.json"))
    ops = load(os.path.join(out_dir, f"ops-{run}.json"), [])
    recorded = metrics is not None or result is not None
    metrics, result = metrics or {}, result or {}
    hidden = result.get("hidden") or {}
    count = lambda kind: sum(1 for o in ops if o.get("type") == kind) if recorded else None  # noqa: E731
    skills = metrics.get("skills") or {}
    return {
        "run": run,
        "metrics": {"rework": count("rework"), "escaped_bugs": len(hidden["escaped_bugs"]) if hidden else None,
                    "cost_usd": metrics.get("cost_usd_equivalent"), "interventions": count("intervention")},
        "process": {"skills": skills, "subagents": metrics.get("subagents") or {},
                    "plugins": sorted(p.get("name") or "?" for p in (metrics.get("init") or {}).get("plugins") or []),
                    "missing_skills": [s for s in expected if not any(name in skills for name in s.split("|"))]
                    if metrics else None},
        "active_minutes": round((metrics.get("active_ms") or 0) / 60000, 1) if metrics else None,
        "escaped_ids": hidden.get("escaped_bugs") or [],
        "minor_ids": hidden.get("minor_bugs") or [],
        "checkpoints": count("checkpoint"),
        "checks": {k: v["exit"] for k, v in (result.get("checks") or {}).items()},
        "diff": result.get("diff", "n/a"),
    }


def middle(values):
    """Median of the runs, or None if any run has no value: a missing run must not pass for a good one."""
    if not values or any(v is None for v in values):
        return None
    value = round(statistics.median(values), 4)
    return int(value) if value == int(value) and not any(isinstance(v, float) for v in values) else value


def names_of(counter):
    return ", ".join(f"{k} x{v}" if v > 1 else k for k, v in counter.items()) or "none"


def compare(out_dir):
    pack = load(os.path.join(out_dir, "pack.json"), {})
    arms = pack.get("arms") or {"a": {}, "b": {}}
    threshold = pack.get("win_threshold", 0.2)
    sides = []
    for key, arm in arms.items():
        runs = [read_run(out_dir, run, arm.get("expects_skills") or []) for run in run_ids(pack, key)]
        sides.append({"name": arm.get("name", key.upper()), "version": arm.get("version", ""),
                      "model": pack.get("model", ""), "order": arm.get("order", ""),
                      "metrics": {m: middle([r["metrics"][m] for r in runs]) for m in METRICS}, "runs": runs})
    data = {"id": pack.get("id", "round"), "date": pack.get("date", ""),
            "task": pack.get("task") or pack.get("id", ""), "sides": sides}
    table, wins = score_round(data, threshold)
    several = int(pack.get("runs") or 1) > 1

    lines = [f"# Scoreboard — {pack.get('id', 'benchmark')}", "",
             f"Lower is better. A win needs a difference of at least {int(threshold * 100)}%"
             + (" from every other side." if len(sides) > 2 else ".")
             + (f" Median of {pack['runs']} runs, each run in brackets." if several else ""), "",
             "| Metric | " + " | ".join(s["name"] for s in sides) + " | Winner |", "|---" * (len(sides) + 2) + "|"]
    for metric, values, win in table:
        cells = [f"{v} ({', '.join(str(r['metrics'][metric]) for r in s['runs'])})" if several else str(v)
                 for v, s in zip(values, sides)]
        lines.append(f"| {LABELS[metric]} | " + " | ".join(cells) + f" | {win} |")
    lines += ["", "Wins: " + ", ".join(f"{name} {n}" for name, n in wins.items()) + ".", "",
              "What each run did (does not decide):", "",
              "| Side | Run | Plugins | Skills | Subagents | Expected skills not used | Minutes | Escaped | Minor "
              "| Checkpoints | Checks (exit) | Diff |", "|---" * 12 + "|"]
    for side in sides:
        for r in side["runs"]:
            p = r["process"]
            missing = "n/a" if p["missing_skills"] is None else ", ".join(p["missing_skills"]) or "none"
            lines.append("| " + " | ".join(str(x) for x in (
                side["name"], r["run"], ", ".join(p["plugins"]) or "none", names_of(p["skills"]),
                names_of(p["subagents"]), missing, r["active_minutes"], ", ".join(r["escaped_ids"]) or "none",
                ", ".join(r["minor_ids"]) or "none", r["checkpoints"],
                ", ".join(f"{k} {v}" for k, v in r["checks"].items()) or "n/a", r["diff"])) + " |")
    with open(os.path.join(out_dir, "scoreboard.md"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    with open(os.path.join(out_dir, "round.json"), "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
    print("\n".join(lines))
    return 0


def best(values, threshold, names):
    """The side at least `threshold` lower than every other one, "tie", or "n/a" if a value is missing."""
    if any(v is None for v in values):
        return "n/a"
    order = sorted(range(len(values)), key=lambda i: values[i])
    first, second = order[0], order[1]
    return winner(values[first], values[second], threshold, {"a": names[first], "b": names[second]})


def score_round(data, threshold=0.2):
    names = [s["name"] for s in data["sides"]]
    table, wins = [], dict.fromkeys(names, 0)
    for metric in METRICS:
        values = [s["metrics"].get(metric) for s in data["sides"]]
        win = best(values, threshold, names)
        if win in wins:
            wins[win] += 1
        table.append((metric, values, win))
    return table, wins


def process_columns(side):
    """Skills and subagents for the ledger: "name (runs that used it/runs)", or "not recorded"."""
    runs = side.get("runs") or ([{"process": side["process"]}] if side.get("process") else [])
    if not runs:
        return ["not recorded", "not recorded"]
    columns = []
    for kind in ("skills", "subagents"):
        used = {}
        for run in runs:
            for name in run["process"].get(kind) or {}:
                used[name] = used.get(name, 0) + 1
        columns.append("; ".join(f"{n} ({c}/{len(runs)})" for n, c in used.items()) or "none")
    return columns


def round_main(argv):
    parser = argparse.ArgumentParser(prog="score.py round")
    parser.add_argument("round", help="round JSON file")
    parser.add_argument("--ledger", help="CSV file to append the round to")
    args = parser.parse_args(argv)
    data = load(args.round)
    table, wins = score_round(data)
    sides = data["sides"]
    print(f"round {data['id']} — task {data['task']} — {data['date']}")
    print(f"{'metric':<15}" + "".join(f"{s['name']:>16}" for s in sides) + "   winner")
    for metric, values, win in table:
        print(f"{metric:<15}" + "".join(f"{str(v):>16}" for v in values) + f"   {win}")
    print("wins: " + ", ".join(f"{k} {v}" for k, v in wins.items()))
    if args.ledger:
        new = not os.path.exists(args.ledger)
        with open(args.ledger, "a", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            if new:
                writer.writerow(["round", "date", "task", "side", "version", "model", "order", *METRICS, "wins", "runs", "skills", "subagents"])
            for side in data["sides"]:
                writer.writerow([data["id"], data["date"], data["task"], side["name"], side.get("version", ""),
                                 side.get("model", ""), side.get("order", ""),
                                 *[side["metrics"].get(k, "") for k in METRICS], wins[side["name"]],
                                 len(side.get("runs") or [None]), *process_columns(side)])
        print(f"appended to {args.ledger}")
    return 0


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if len(argv) == 5 and argv[1] == "final" and RUN_ID.match(argv[3]):
        return final(argv[2], argv[3], argv[4])
    if len(argv) == 3 and argv[1] == "compare":
        return compare(argv[2])
    if len(argv) >= 3 and argv[1] == "round":
        return round_main(argv[2:])
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
