"""Tests for benchmark/metrics.py and benchmark/score.py (stdlib unittest)."""

import csv
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "benchmark"))

import metrics  # noqa: E402
import score  # noqa: E402

SESSION = os.path.join(HERE, "fixtures", "transcripts", "s1.jsonl")


class Metrics(unittest.TestCase):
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


class Score(unittest.TestCase):
    def test_twenty_percent_rule(self):
        self.assertEqual(score.winner(0, 0), "tie")
        self.assertEqual(score.winner(0, 3), "a")
        self.assertEqual(score.winner(100, 81), "tie")   # 19% lower
        self.assertEqual(score.winner(100, 80), "b")     # 20% lower
        self.assertEqual(score.winner(255000, 143000), "b")

    def test_first_round_and_ledger(self):
        path = os.path.join(HERE, "..", "benchmark", "rounds", "2026-12-10-r1.json")
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        table, wins = score.score(data)
        self.assertEqual(wins, {"stackrangers": 1, "superpowers": 1})
        with tempfile.TemporaryDirectory() as tmp:
            ledger = os.path.join(tmp, "results.csv")
            score.main([path, "--ledger", ledger])
            with open(ledger, newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        self.assertEqual([r["side"] for r in rows], ["stackrangers", "superpowers"])
        self.assertEqual(rows[1]["escaped_bugs"], "3")


if __name__ == "__main__":
    unittest.main()
