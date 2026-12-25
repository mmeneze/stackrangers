#!/usr/bin/env python3
"""Token, cost and time metrics of one side of a benchmark round (stdlib only, Python 3.8+).

Two sources:

  python metrics.py headless <results-dir> <run>
      Headless rounds (run_turn.sh). <run> is a side of the pack (a) or one repetition of it (a-2).
      Reads run-<run>-turnN.jsonl (stream-json), timeline.jsonl and ops-<run>.json, and writes
      metrics-<run>.json. In one headless process the
      `total_cost_usd` and `modelUsage` of a `result` event are CUMULATIVE and already include
      subagents, so the LAST result event of each turn is taken and the turns are summed.

  python metrics.py session <session.jsonl> [--prices prices.json] [--idle-cap 300] [--json]
      Interactive rounds. Claude Code keeps one JSONL file per session under
      ~/.claude/projects/<project>/ and its subagents under <session-id>/subagents/*.jsonl.
      One model response can be written as several lines that share a message id and usage,
      so usage is counted once per message id. Interactive transcripts carry no cost: give
      prices.json ({"<model id>": {"input": .., "output": .., "cache_write": .., "cache_read": ..}},
      US$ per million tokens, from the provider's current price page) to estimate it.
"""

import argparse
import collections
import glob
import json
import os
import re
import sys
from datetime import datetime

RUN_ID = re.compile(r"^[a-z][a-z0-9]*(-\d+)?$")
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


def session_main(argv=None):
    parser = argparse.ArgumentParser(prog="metrics.py session")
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


# ---- headless (stream-json) ----

def events(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                yield json.loads(line)
            except ValueError:
                continue


def aggregate(out_dir, arm):
    files = sorted(glob.glob(os.path.join(out_dir, f"run-{arm}-turn*.jsonl")),
                   key=lambda p: int(re.search(r"turn(\d+)", p).group(1)))
    skills, agents, tools = collections.Counter(), collections.Counter(), collections.Counter()
    gate_prompts, last_result, init = 0, {}, None
    turns, duration = 0, 0
    for path in files:
        for ev in events(path):
            kind, sub = ev.get("type"), ev.get("subtype")
            if kind == "system" and sub == "init" and init is None:
                init = {k: ev.get(k) for k in ("model", "plugins", "agents", "claude_code_version", "permissionMode")}
            if kind == "assistant":
                for block in (ev.get("message") or {}).get("content") or []:
                    if block.get("type") != "tool_use":
                        continue
                    tools[block["name"]] += 1
                    data = block.get("input") or {}
                    if block["name"] == "Skill":
                        skills[data.get("skill") or data.get("command") or "?"] += 1
                    if block["name"] in ("Task", "Agent"):
                        agents[data.get("subagent_type") or "general-purpose"] += 1
            if kind == "user" and "GATE [" in json.dumps(ev.get("message"), ensure_ascii=False):
                gate_prompts += 1
            if kind == "result":
                last_result[path] = ev
                # Unlike the cost, these two count only the stretch since the previous result event.
                turns += ev.get("num_turns") or 0
                duration += ev.get("duration_ms") or 0

    cost, usage = 0.0, collections.Counter()
    by_model = {}
    for ev in last_result.values():
        cost += ev.get("total_cost_usd") or 0
        for model, mu in (ev.get("modelUsage") or {}).items():
            agg = by_model.setdefault(model, collections.Counter())
            for key in ("inputTokens", "outputTokens", "cacheCreationInputTokens", "cacheReadInputTokens", "costUSD"):
                agg[key] += mu.get(key) or 0
    for mu in by_model.values():
        for key in ("inputTokens", "outputTokens", "cacheCreationInputTokens", "cacheReadInputTokens"):
            usage[key] += mu[key]

    timeline_path = os.path.join(out_dir, "timeline.jsonl")
    timeline = [json.loads(l) for l in open(timeline_path, encoding="utf-8") if l.strip()] if os.path.exists(timeline_path) else []
    mine = [t for t in timeline if t.get("arm") == arm]
    ops_path = os.path.join(out_dir, f"ops-{arm}.json")
    ops = json.load(open(ops_path, encoding="utf-8")) if os.path.exists(ops_path) else []

    return {
        "arm": arm,
        "operator_turns": len(files),
        "start": min((t["start"] for t in mine if "start" in t), default=None),
        "end": max((t["end"] for t in mine if "end" in t), default=None),
        "operator_messages": ops,
        "operator_messages_by_type": dict(collections.Counter(o.get("type") for o in ops)),
        "cost_usd_equivalent": round(cost, 4),
        "tokens": dict(usage),
        "by_model": {m: dict(v) for m, v in by_model.items()},
        "model_turns": turns,
        "active_ms": duration,
        "skills": dict(skills),
        "subagents": dict(agents),
        "tools": dict(tools),
        "gate_prompts_seen": gate_prompts,
        "init": init,
    }


def headless_main(argv):
    if len(argv) != 2 or not RUN_ID.match(argv[1]):
        print("usage: python metrics.py headless <results-dir> <run, for example a or a-2>", file=sys.stderr)
        return 2
    out = aggregate(argv[0], argv[1])
    with open(os.path.join(argv[0], f"metrics-{argv[1]}.json"), "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False, indent=2)
    print(json.dumps({k: out[k] for k in ("cost_usd_equivalent", "tokens", "model_turns", "skills", "subagents")},
                     ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if argv and argv[0] == "headless":
        return headless_main(argv[1:])
    if argv and argv[0] == "session":
        return session_main(argv[1:])
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main())
