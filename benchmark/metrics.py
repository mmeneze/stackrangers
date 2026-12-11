#!/usr/bin/env python3
"""Token and time metrics from Claude Code session transcripts (stdlib only, Python 3.8+).

Claude Code writes one JSONL file per session under ~/.claude/projects/<project>/, and the
subagents of a session under <session-id>/subagents/*.jsonl. Pass the main session file;
its subagent files are found and counted too.

One model response can be written as several lines (one per content block) that share the
same message id and usage, so usage is counted once per message id.

Usage:
  python metrics.py <session.jsonl> [--prices prices.json] [--idle-cap 300] [--json]

prices.json (optional): {"<model id>": {"input": 3.0, "output": 15.0,
  "cache_write": 3.75, "cache_read": 0.30}} in US$ per million tokens. Fill it from the
  provider's current price page; without it, no cost is printed.
"""

import argparse
import glob
import json
import os
import sys
from datetime import datetime

FIELDS = ("input", "output", "cache_write", "cache_read")


def _ts(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def read_file(path):
    """Return ({message_id: (model, usage)}, [timestamps]) for one transcript file."""
    messages, stamps = {}, []
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict):
                continue
            stamp = _ts(entry.get("timestamp"))
            if stamp:
                stamps.append(stamp)
            if entry.get("type") != "assistant":
                continue
            message = entry.get("message") or {}
            model = message.get("model") or "unknown"
            usage = message.get("usage") or {}
            if model == "<synthetic>" or not usage:
                continue
            key = message.get("id") or entry.get("requestId") or entry.get("uuid")
            messages[key] = (model, {
                "input": usage.get("input_tokens") or 0,
                "output": usage.get("output_tokens") or 0,
                "cache_write": usage.get("cache_creation_input_tokens") or 0,
                "cache_read": usage.get("cache_read_input_tokens") or 0,
            })
    return messages, stamps


def active_seconds(stamps, idle_cap):
    """Wall time with every gap longer than idle_cap seconds counted as idle_cap."""
    stamps = sorted(stamps)
    total = 0.0
    for before, after in zip(stamps, stamps[1:]):
        total += min((after - before).total_seconds(), idle_cap)
    return total


def collect(session_path, prices=None, idle_cap=300):
    base = os.path.splitext(session_path)[0]
    files = [session_path] + sorted(glob.glob(os.path.join(base, "subagents", "*.jsonl")))
    result = {"files": len(files), "calls": 0, "main_calls": 0, "by_model": {},
              "tokens": dict.fromkeys(FIELDS, 0), "active_seconds": 0.0, "cost_usd": None}
    main_stamps = []
    for index, path in enumerate(files):
        messages, stamps = read_file(path)
        if index == 0:
            main_stamps = stamps
            result["main_calls"] = len(messages)
        result["calls"] += len(messages)
        for model, usage in messages.values():
            per_model = result["by_model"].setdefault(model, dict.fromkeys(FIELDS, 0))
            for field in FIELDS:
                per_model[field] += usage[field]
                result["tokens"][field] += usage[field]
    result["active_seconds"] = round(active_seconds(main_stamps, idle_cap), 1)
    if prices is not None:
        cost, missing = 0.0, []
        for model, usage in result["by_model"].items():
            price = prices.get(model)
            if price is None:
                missing.append(model)
                continue
            cost += sum(usage[f] * float(price.get(f, 0)) for f in FIELDS) / 1_000_000
        result["cost_usd"] = round(cost, 2)
        result["models_without_price"] = missing
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("session", help="main session .jsonl")
    parser.add_argument("--prices", help="prices.json, US$ per million tokens per model")
    parser.add_argument("--idle-cap", type=float, default=300,
                        help="seconds; longer gaps count as this much (default 300)")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    prices = None
    if args.prices:
        with open(args.prices, encoding="utf-8") as handle:
            prices = json.load(handle)
    result = collect(args.session, prices, args.idle_cap)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    t = result["tokens"]
    minutes, seconds = divmod(int(result["active_seconds"]), 60)
    print(f"files: {result['files']}  model calls: {result['calls']} (main session: {result['main_calls']})")
    print(f"tokens: output {t['output']:,}  cache read {t['cache_read']:,}  "
          f"cache write {t['cache_write']:,}  input {t['input']:,}")
    print(f"active time: {minutes} min {seconds:02d} s")
    if result["cost_usd"] is not None:
        print(f"estimated cost: US$ {result['cost_usd']:.2f}")
        if result.get("models_without_price"):
            print("no price for: " + ", ".join(result["models_without_price"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
