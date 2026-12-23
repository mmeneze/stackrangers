"""Tests for claude/skills/spec-writing/scripts/validate_specs.py (stdlib unittest).

Each folder under tests/fixtures/ is a fake product root.
Run: python3 -m unittest discover -s tests -v
"""

import json
import os
import re
import subprocess
import sys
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
        self.assertLessEqual(imports, {"argparse", "collections", "json", "os", "re", "sys"})


if __name__ == "__main__":
    unittest.main()
