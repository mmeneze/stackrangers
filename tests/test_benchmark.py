"""Tests for benchmark/metrics.py and benchmark/score.py (stdlib unittest)."""

import csv
import json
import os
import shutil
import subprocess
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


    def test_time_adds_up_over_result_events_but_cost_does_not(self):
        """A run woken by a background task writes several results: cost is cumulative, time and turns are not."""
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "run-a-1-turn1.jsonl"), "w", encoding="utf-8") as handle:
                for cost, turns, ms in ((2.0, 30, 1000), (2.5, 4, 200)):
                    handle.write(json.dumps({"type": "result", "total_cost_usd": cost, "num_turns": turns,
                                             "duration_ms": ms}) + "\n")
            out = metrics.aggregate(tmp, "a-1")
        self.assertEqual((out["cost_usd_equivalent"], out["model_turns"], out["active_ms"]), (2.5, 34, 1200))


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

    def three_sides(self, tmp, cost_c3=2.0):
        """Three sides, three runs each: c is the cheapest by median, b skipped its review in b-2 and b-3."""
        pack = {"id": "r7", "task": "private-003", "runs": 3, "arms": {
            "a": {"name": "StackRangers"},
            "b": {"name": "Superpowers", "expects_skills": ["sp:review"]},
            "c": {"name": "Claude Code"}}}
        costs = {"a": (5, 6, 20), "b": (9, 4, 4), "c": (2.0, 2.5, cost_c3)}

        def dump(name, data):
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as handle:
                json.dump(data, handle)

        dump("pack.json", pack)
        for side, values in costs.items():
            for n, cost in enumerate(values, 1):
                run = f"{side}-{n}"
                skills = {"sp:tdd": 1, **({"sp:review": 1} if n == 1 else {})} if side == "b" else {}
                plugins = [] if side == "c" else [{"name": "p-" + side, "path": "/home/someone/p"}]
                dump(f"metrics-{run}.json", {"cost_usd_equivalent": cost, "skills": skills, "active_ms": 60000,
                                             "subagents": {}, "init": {"plugins": plugins}})
                bugs = ["F1"] if side == "c" and n > 1 else []
                dump(f"final-{run}.json", {"checks": {}, "hidden": {"escaped_bugs": bugs, "minor_bugs": []}})

    def test_three_sides_with_three_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.three_sides(tmp)
            score.compare(tmp)
            with open(os.path.join(tmp, "round.json"), encoding="utf-8") as handle:
                text = handle.read()
            with open(os.path.join(tmp, "scoreboard.md"), encoding="utf-8") as handle:
                board = handle.read()
            ledger = os.path.join(tmp, "results.csv")
            score.round_main([os.path.join(tmp, "round.json"), "--ledger", ledger])
            with open(ledger, newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        a, b, c = json.loads(text)["sides"]
        self.assertEqual([s["metrics"]["cost_usd"] for s in (a, b, c)], [6, 4, 2.0])
        self.assertEqual([s["metrics"]["escaped_bugs"] for s in (a, b, c)], [0, 0, 1])
        self.assertEqual([r["process"]["missing_skills"] for r in b["runs"]], [[], ["sp:review"], ["sp:review"]])
        self.assertEqual(c["runs"][0]["process"]["plugins"], [])
        self.assertNotIn("/home/someone", text)
        self.assertIn("| 2.0 (2.0, 2.5, 2.0) | Claude Code |", board)
        self.assertIn("Wins: StackRangers 0, Superpowers 0, Claude Code 1.", board)   # bugs: a and b tie
        self.assertEqual([r["runs"] for r in rows], ["3", "3", "3"])
        self.assertEqual(rows[1]["skills"], "sp:tdd (3/3); sp:review (1/3)")

    def test_a_missing_run_gives_no_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.three_sides(tmp)
            os.remove(os.path.join(tmp, "metrics-c-3.json"))
            os.remove(os.path.join(tmp, "final-c-3.json"))
            score.compare(tmp)
            with open(os.path.join(tmp, "scoreboard.md"), encoding="utf-8") as handle:
                self.assertIn("Wins: StackRangers 0, Superpowers 0, Claude Code 0.", handle.read())

    def test_check_counts_in_both_node_reporters(self):
        expected = {"tests": 3, "pass": 2, "fail": 1}
        for mark in ("#", "\u2139"):
            self.assertEqual(score.check_counts(f"{mark} tests 3\n{mark} pass 2\n{mark} fail 1\n"), expected)

    def test_expected_skill_can_have_alternatives(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "metrics-a.json"), "w", encoding="utf-8") as handle:
                json.dump({"skills": {"sp:inline": 1}}, handle)
            run = score.read_run(tmp, "a", ["sp:subagents|sp:inline", "sp:plan|sp:design"])
        self.assertEqual(run["process"]["missing_skills"], ["sp:plan|sp:design"])

    def test_diff_includes_uncommitted_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = os.path.join(tmp, "arm-a")
            git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a],  # noqa: E731
                                            cwd=tree, check=True, capture_output=True, text=True).stdout.strip()
            os.mkdir(tree)
            git("init", "-q")
            for name in ("base", "committed", "left"):
                with open(os.path.join(tree, name + ".txt"), "w", encoding="utf-8") as handle:
                    handle.write(name + "\n")
                if name != "left":
                    git("add", "-A")
                    git("commit", "-qm", name)
                if name == "base":
                    base = git("rev-parse", "HEAD")
            stat = score.snapshot_diff(tree, base, tmp, "a")
            self.assertIn("2 files changed, 2 insertions(+)", stat)
            self.assertEqual(git("status", "--porcelain"), "?? left.txt")   # the real index is untouched
            self.assertTrue(os.path.getsize(os.path.join(tmp, "final-a.diff")))

    def test_run_names(self):
        for name in ("a", "b-2", "c-10"):
            self.assertTrue(score.RUN_ID.match(name) and metrics.RUN_ID.match(name), name)
        for name in ("", "../a", "a-", "A", "a b"):
            self.assertFalse(score.RUN_ID.match(name) or metrics.RUN_ID.match(name), name)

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
