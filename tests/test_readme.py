"""The README's numbers match the repository (stdlib unittest)."""

import csv
import glob
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


class ReadmeMatchesRepository(unittest.TestCase):
    def test_version(self):
        shown = re.search(r"^> Built by MnzAI Labs\. v(\S+)\. Apache", read("README.md"), re.M)
        self.assertIsNotNone(shown, "the README no longer shows the version")
        self.assertEqual(shown.group(1), read("claude", "VERSION").strip(),
                         "bump the version in README.md too")

    def test_every_round_is_published(self):
        """A lost round cannot be left out: round file, ledger, kit table and README agree."""
        with open(os.path.join(ROOT, "benchmark", "results.csv"), encoding="utf-8", newline="") as f:
            ledger = list(csv.DictReader(f))
        files = glob.glob(os.path.join(ROOT, "benchmark", "rounds", "*.json"))
        self.assertEqual({row["round"] for row in ledger},
                         {os.path.splitext(os.path.basename(path))[0] for path in files})
        kit, readme = read("benchmark", "README.md"), read("README.md")
        for path in files:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn(f"| {data['id']} |", kit)
            for side in data["sides"]:
                with self.subTest(round=data["id"], side=side["name"]):
                    self.assertIn(f"{side['metrics']['cost_usd']:.2f}", readme)
                    row = next(r for r in ledger
                               if (r["round"], r["side"]) == (data["id"], side["name"]))
                    self.assertEqual(float(row["cost_usd"]), side["metrics"]["cost_usd"])
                    self.assertEqual(int(row["escaped_bugs"]), side["metrics"]["escaped_bugs"])


if __name__ == "__main__":
    unittest.main()
