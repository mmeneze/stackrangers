"""Tests for benchmark/metrics.py and benchmark/score.py (stdlib unittest)."""

import csv
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "benchmark"))

import metrics  # noqa: E402
import score  # noqa: E402

SESSION = os.path.join(HERE, "fixtures", "transcripts", "s1.jsonl")
RESULTS = os.path.join(HERE, "fixtures", "bench_results")
FIRST_ROUND = os.path.join(HERE, "..", "benchmark", "rounds", "2026-12-10-r1.json")


class SessionMetrics(unittest.TestCase):
    def test_counts_each_message_once_with_subagents(self):
        result = metrics.collect(SESSION)
        self.assertEqual(result["files"], 2)
        self.assertEqual(result["main_calls"], 2)
        self.assertEqual(result["calls"], 3)
        self.assertEqual(result["tokens"], {"input": 16, "output": 170,
                                            "cache_write": 1000, "cache_read": 2500})
        self.assertNotIn("<synthetic>", result["by_model"])
        self.assertIsNone(result["cost_usd"])

    def test_idle_gaps_are_capped(self):
        # 10 s + 1 s + 49 s + 0 s + a 2-hour pause capped at 300 s
        self.assertEqual(metrics.collect(SESSION, idle_cap=300)["active_seconds"], 360.0)

    def test_cost_with_prices(self):
        prices = {"model-a": {"input": 1, "output": 10, "cache_write": 2, "cache_read": 0.1}}
        result = metrics.collect(SESSION, prices)
        expected = (15 * 1 + 150 * 10 + 1000 * 2 + 2000 * 0.1) / 1_000_000
        self.assertEqual(result["cost_usd"], round(expected, 2))
        self.assertEqual(result["models_without_price"], ["model-b"])


class HeadlessMetrics(unittest.TestCase):
    def test_last_result_per_turn_summed_across_turns(self):
        out = metrics.aggregate(RESULTS, "a")
        self.assertEqual(out["operator_turns"], 2)
        self.assertEqual(out["cost_usd_equivalent"], 3.0)      # 2.5 (last of turn 1) + 0.5
        self.assertEqual(out["tokens"]["outputTokens"], 25)
        self.assertEqual(out["skills"], {"ranger-build": 1})
        self.assertEqual(out["subagents"], {"ranger-code-reviewer": 1})
        self.assertEqual(out["gate_prompts_seen"], 1)
        self.assertEqual(out["operator_messages_by_type"], {"checkpoint": 1})


class Score(unittest.TestCase):
    NAMES = {"a": "A", "b": "B"}

    def test_twenty_percent_rule(self):
        w = lambda a, b: score.winner(a, b, 0.2, self.NAMES)  # noqa: E731
        self.assertEqual(w(0, 0), "tie")
        self.assertEqual(w(0, 3), "A")
        self.assertEqual(w(100, 81), "tie")   # 19% lower
        self.assertEqual(w(100, 80), "B")     # 20% lower
        self.assertEqual(w(None, 3), "n/a")

    def test_hidden_tests_tap(self):
        out = "\n".join([
            "ok 1 - [blocker:F1] average scores 1.0",
            "not ok 2 - [medium:F2] empty cells stay",
            "not ok 3 - [medium:F2] same bug, second test",
            "not ok 4 - [minor:F5] long numbers kept",
            "ok 5 - unrelated test",
        ])
        parsed = score.parse_hidden(out)
        self.assertEqual(parsed["escaped_bugs"], ["F2"])
        self.assertEqual(parsed["minor_bugs"], ["F5"])
        self.assertEqual(len(parsed["tests"]), 4)

    def test_compare_writes_scoreboard_and_round(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = os.path.join(tmp, "r")
            shutil.copytree(RESULTS, work)
            with open(os.path.join(work, "metrics-a.json"), "w", encoding="utf-8") as handle:
                json.dump(metrics.aggregate(work, "a"), handle)
            score.compare(work)
            with open(os.path.join(work, "round.json"), encoding="utf-8") as handle:
                data = json.load(handle)
            with open(os.path.join(work, "scoreboard.md"), encoding="utf-8") as handle:
                self.assertIn("Wins: StackRangers 4, Other 0.", handle.read())
        a, b = data["sides"]
        self.assertEqual(a["metrics"], {"rework": 0, "escaped_bugs": 0, "cost_usd": 3.0, "interventions": 0})
        self.assertEqual(b["metrics"], {"rework": 1, "escaped_bugs": 2, "cost_usd": 5.0, "interventions": 1})

    def test_first_round_and_ledger(self):
        with open(FIRST_ROUND, encoding="utf-8") as handle:
            data = json.load(handle)
        _, wins = score.score_round(data)
        self.assertEqual(wins, {"stackrangers": 1, "superpowers": 1})
        with tempfile.TemporaryDirectory() as tmp:
            ledger = os.path.join(tmp, "results.csv")
            score.round_main([FIRST_ROUND, "--ledger", ledger])
            with open(ledger, newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        self.assertEqual([r["side"] for r in rows], ["stackrangers", "superpowers"])
        self.assertEqual(rows[1]["escaped_bugs"], "3")


if __name__ == "__main__":
    unittest.main()
