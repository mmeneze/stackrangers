#!/usr/bin/env python3
"""Score one benchmark round: two sides, four metrics, the 20% rule (stdlib, Python 3.8+).

Input: a round file (JSON) like rounds/example.json. Every metric is "lower is better".
A side wins a metric when it is at least 20% lower than the other side
(difference / larger value >= 0.20); otherwise the metric is a tie. Two zeros tie.

Usage:
  python score.py <round.json> [--ledger results.csv]

With --ledger, one line per side is appended to the CSV, so rounds over time
(and over versions) can be compared.
"""

import argparse
import csv
import json
import os
import sys

METRICS = ("rework", "escaped_bugs", "tokens", "interventions")
THRESHOLD = 0.20


def winner(a, b):
    """Return "a", "b" or "tie" for one lower-is-better metric."""
    if a == b:
        return "tie"
    larger = max(a, b)
    if larger <= 0 or abs(a - b) / larger < THRESHOLD:
        return "tie"
    return "a" if a < b else "b"


def score(round_data):
    sides = round_data["sides"]
    if len(sides) != 2:
        raise ValueError("a round has exactly two sides")
    a, b = sides
    table = []
    wins = {a["name"]: 0, b["name"]: 0}
    for metric in METRICS:
        va, vb = float(a["metrics"][metric]), float(b["metrics"][metric])
        w = winner(va, vb)
        name = {"a": a["name"], "b": b["name"]}.get(w, "tie")
        if name != "tie":
            wins[name] += 1
        table.append((metric, va, vb, name))
    return table, wins


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("round", help="round JSON file")
    parser.add_argument("--ledger", help="CSV file to append the round to")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    with open(args.round, encoding="utf-8") as handle:
        data = json.load(handle)
    table, wins = score(data)
    a, b = data["sides"]
    print(f"round {data['id']} — task {data['task']} — {data['date']}")
    print(f"{'metric':<15}{a['name']:>22}{b['name']:>22}   winner")
    for metric, va, vb, name in table:
        print(f"{metric:<15}{va:>22g}{vb:>22g}   {name}")
    print("wins: " + ", ".join(f"{k} {v}" for k, v in wins.items()))
    if args.ledger:
        new = not os.path.exists(args.ledger)
        with open(args.ledger, "a", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            if new:
                writer.writerow(["round", "date", "task", "side", "version", "model", "order",
                                 *METRICS, "cost_usd", "wins"])
            for side in data["sides"]:
                m = side["metrics"]
                writer.writerow([data["id"], data["date"], data["task"], side["name"],
                                 side.get("version", ""), side.get("model", ""),
                                 side.get("order", ""), *[m[k] for k in METRICS],
                                 m.get("cost_usd", ""), wins[side["name"]]])
        print(f"appended to {args.ledger}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
