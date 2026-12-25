"""Tests for claude/skills/spec-writing/scripts/validate_specs.py (stdlib unittest).

Each folder under tests/fixtures/ is a fake product root.
Run: python3 -m unittest discover -s tests -v
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "claude", "skills", "spec-writing", "scripts", "validate_specs.py")
FIXTURES = os.path.join(HERE, "fixtures")


def run(fixture, *args):
    result = subprocess.run(
        [sys.executable, SCRIPT, "--root", os.path.join(FIXTURES, fixture), *args],
        capture_output=True, text=True, timeout=30,
    )
    return result.returncode, result.stdout


class ValidateSpecs(unittest.TestCase):
    def assertRule(self, out, level, code):
        self.assertRegex(out, rf"(?m)^{level}\s.* — {code} — ", out)

    def assertNoRule(self, out, code):
        self.assertNotRegex(out, rf"— {code} — ", out)

    def test_valid_v3_consolidated(self):
        code, out = run("valid")
        self.assertEqual(code, 0, out)
        self.assertIn("OK — 1 specs and 1 capabilities valid", out)

    def test_ac_without_check(self):
        code, out = run("no_check")
        self.assertEqual(code, 1)
        self.assertRule(out, "ERROR", "S5")
        self.assertIn(":14 —", out)  # points at the line of AC-2
        self.assertRule(out, "WARN", "S10")

    def test_criterion_wrapped_over_several_lines(self):
        code, out = run("multiline_check")
        self.assertEqual(code, 1)
        # AC-1 to AC-3 declare the check on a later line; AC-4 to AC-6 have none of their own
        self.assertEqual(re.findall(r"S5 — AC-(\d+)", out), ["4", "5", "6"], out)
        self.assertNoRule(out, "S10")

    def test_done_outside_done_folder(self):
        code, out = run("done_misplaced")
        self.assertEqual(code, 1)
        self.assertRule(out, "ERROR", "S3")

    def test_v3_without_behavior_section(self):
        code, out = run("no_section")
        self.assertEqual(code, 1)
        self.assertRule(out, "ERROR", "S6")

    def test_missing_ref_in_done_spec_is_error(self):
        code, out = run("missing_ref_done")
        self.assertEqual(code, 1)
        self.assertRule(out, "ERROR", "S8")

    def test_missing_ref_in_draft_spec_is_warning(self):
        code, out = run("missing_ref_draft")
        self.assertEqual(code, 0, out)
        self.assertRule(out, "WARN", "S8")
        self.assertIn("not consolidated yet", out)
        self.assertRegex(out, r"`### B-\d+: <short name>`")

    def test_capability_of_other_repo_not_verified(self):
        code, out = run("other_repo")
        self.assertEqual(code, 0, out)
        self.assertRule(out, "WARN", "S9")
        self.assertIn("NOT VERIFIED", out)
        self.assertNoRule(out, "S8")

    def test_valid_v2_skips_v3_rules(self):
        code, out = run("v2_valid")
        self.assertEqual(code, 0, out)
        for rule in ("S6", "S7", "S8", "S10"):
            self.assertNoRule(out, rule)

    def test_legacy_only_is_ignored(self):
        code, out = run("legacy_only")
        self.assertEqual(code, 0, out)
        self.assertIn("2 legacy files ignored", out)

    def test_duplicate_behavior_in_map(self):
        code, out = run("dup_map")
        self.assertEqual(code, 1)
        self.assertRule(out, "ERROR", "M2")
        self.assertRule(out, "WARN", "M2")  # B-2 has no MUST/MAY

    def test_other_rules(self):
        code, out = run("mixed")
        self.assertEqual(code, 1)
        for level, rule in (("ERROR", "S4"), ("ERROR", "S7"), ("ERROR", "M1"), ("WARN", "S11")):
            self.assertRule(out, level, rule)

    def test_single_spec_mode(self):
        spec = os.path.join(FIXTURES, "valid", "specs", "done", "001-shop-expired-coupons.md")
        code, out = run("valid", "--spec", spec)
        self.assertEqual(code, 0, out)
        code, out = run("valid", "--spec", os.path.join(FIXTURES, "valid", "nope.md"))
        self.assertEqual(code, 1)

    def test_hook_mode_never_blocks(self):
        code, out = run("no_section", "--hook")
        self.assertEqual(code, 0)
        message = json.loads(out)["systemMessage"]
        self.assertIn("S6", message)

    def test_hook_mode_silent_when_valid(self):
        code, out = run("valid", "--hook")
        self.assertEqual((code, out), (0, ""))

    def test_hook_mode_fails_open(self):
        code, out = run("does-not-exist", "--hook")
        self.assertEqual(code, 0)

    def test_stdlib_only(self):
        with open(SCRIPT, encoding="utf-8") as handle:
            imports = {line.split()[1].split(".")[0] for line in handle
                       if line.startswith(("import ", "from "))}
        self.assertLessEqual(imports, {"argparse", "collections", "json", "os", "re", "subprocess", "sys"})


SPEC = """---
id: 001
repo: shop
theme: discount
title: Discount
status: draft
created: 2026-01-01
spec_version: 3
no_behavior_change: true
---
# Discount
{decisions}
## Acceptance criteria
- [ ] AC-1: When x, then y \u2014 check: `true`
"""


class LivingSpec(unittest.TestCase):
    """--changed: code that changes leaves a spec with its decisions."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.git("init", "-q")
        self.write("src/price.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.run(["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@example.com",
                               "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, text=True).stdout.strip()

    def write(self, path, text):
        full = os.path.join(self.root, *path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)

    def validate(self, base=None):
        run = subprocess.run([sys.executable, SCRIPT, "--root", self.root, "--changed", base or self.base],
                             capture_output=True, encoding="utf-8", errors="replace", timeout=30)
        return run.returncode, run.stdout

    def test_code_without_a_spec(self):
        for path in ("src/price.py", "src/new.py"):      # edited, and not even added to git
            with self.subTest(path):
                self.write(path, "x = 2\n")
                code, out = self.validate()
                self.assertEqual(code, 1, out)
                self.assertIn("C1", out)

    def test_a_spec_needs_its_decisions(self):
        self.write("src/price.py", "x = 2\n")
        for text, ok in (("", False), ("## Decisions\n", False), ("## Decisions\n> One line per choice\n- D-n\n", False),
                         ("## Decisions\n- D-1: 2, because the law says so; rejected: 1.\n", True),
                         ("## Decisions\nnone: the request settled everything\n", True)):
            with self.subTest(text):
                self.write("specs/001-shop-discount.md", SPEC.format(decisions=text))
                code, out = self.validate()
                self.assertEqual(code, 0 if ok else 1, out)
                self.assertEqual("C2" in out, not ok, out)

    def test_docs_and_tests_alone_need_no_spec(self):
        self.write("README.md", "hello\n")
        self.write("tests/test_price.py", "x = 1\n")
        self.assertEqual(self.validate()[0], 0)

    def test_an_unknown_base_is_an_error(self):
        for base in ("nope", "--output=x"):
            run = subprocess.run([sys.executable, SCRIPT, "--root", self.root, "--changed=" + base],
                                 capture_output=True, encoding="utf-8", errors="replace", timeout=30)
            self.assertEqual(run.returncode, 1)
            self.assertIn("C3", run.stdout)


if __name__ == "__main__":
    unittest.main()
