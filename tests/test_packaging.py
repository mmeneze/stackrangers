"""Packaging checks (stdlib unittest): one version everywhere, and the plugin and copy-mode
hooks point at files that exist. Run: python -m unittest discover -s tests -v"""

import glob
import json
import os
import re
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PAYLOAD = os.path.join(ROOT, "claude")


def load(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return json.load(handle)


def frontmatter(path):
    """Read the simple `key: value` / folded-block frontmatter of a SKILL.md (#12)."""
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    assert lines and lines[0] == "---", f"missing frontmatter: {path}"
    end = lines.index("---", 1)
    fields = {}
    index = 1
    while index < end:
        key, _, value = lines[index].partition(":")
        key, value = key.strip(), value.strip()
        if value in (">", "|"):
            folded = []
            index += 1
            while index < end and (lines[index].startswith(" ") or not lines[index].strip()):
                folded.append(lines[index].strip())
                index += 1
            fields[key] = " ".join(part for part in folded if part)
            continue
        fields[key] = value
        index += 1
    return fields


def frontmatter_errors(path):
    """Return every reason a skill's frontmatter would be rejected by an editor (#12)."""
    fields = frontmatter(path)
    name = fields.get("name", "")
    folder = os.path.basename(os.path.dirname(path))
    description = fields.get("description", "")
    errors = []
    if not re.fullmatch(r"[a-z0-9-]{1,64}", name) or name != folder:
        errors.append(f"name {name!r} must match ^[a-z0-9-]{{1,64}}$ and equal {folder!r}")
    if len(description) > 1024:
        errors.append(f"description is {len(description)} characters (limit 1024)")
    return errors


class Packaging(unittest.TestCase):
    def test_one_version(self):
        with open(os.path.join(PAYLOAD, "VERSION"), encoding="utf-8") as handle:
            version = handle.read().strip()
        plugin = load("claude", ".claude-plugin", "plugin.json")
        market = load(".claude-plugin", "marketplace.json")
        self.assertEqual(plugin["version"], version)
        self.assertEqual(market["plugins"][0]["version"], version)
        with open(os.path.join(PAYLOAD, "CHANGELOG.md"), encoding="utf-8") as handle:
            self.assertIn(f"## v{version} ", handle.read())

    def test_marketplace_points_at_the_payload(self):
        market = load(".claude-plugin", "marketplace.json")
        entry = market["plugins"][0]
        self.assertEqual((market["name"], entry["name"], entry["source"]), ("stackrangers", "ranger", "./claude"))

    def test_hook_commands_reference_existing_files(self):
        commands = []
        for data, root_var in ((load("claude", "hooks", "hooks.json"), "${CLAUDE_PLUGIN_ROOT}"),
                               (load("claude", "settings.json"), "$CLAUDE_PROJECT_DIR/.claude")):
            for groups in data["hooks"].values():
                for group in groups:
                    for hook in group["hooks"]:
                        for ref in re.findall(r'"([^"]+\.(?:py|sh))"', hook["command"]):
                            commands.append(ref.replace(root_var, PAYLOAD))
        self.assertGreaterEqual(len(commands), 4)
        for path in commands:
            self.assertTrue(os.path.isfile(path), path)

    def test_gate_matchers(self):
        plugin = load("claude", "hooks", "hooks.json")["hooks"]["PreToolUse"][0]["matcher"]
        copy = load("claude", "settings.json")["hooks"]["PreToolUse"][0]["matcher"]
        self.assertEqual(set(plugin.split("|")), {"Bash", "PowerShell", "Edit", "Write", "MultiEdit", "NotebookEdit"})
        self.assertEqual(set(copy.split("|")), {"Bash", "PowerShell"})

    def test_ranger_names(self):
        # Command skills are short in the plugin (/ranger:build); the installers add ranger-.
        for path in glob.glob(os.path.join(PAYLOAD, "skills", "*", "SKILL.md")):
            with open(path, encoding="utf-8") as handle:
                name = re.search(r"(?m)^name:\s*(\S+)", handle.read()).group(1)
            self.assertEqual(name, os.path.basename(os.path.dirname(path)), path)
            self.assertFalse(name.startswith("ranger-"), path)
        for path in glob.glob(os.path.join(PAYLOAD, "agents", "*.md")):
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            name = re.search(r"(?m)^name:\s*(\S+)", text).group(1)
            expected = os.path.basename(os.path.dirname(path)) if path.endswith("SKILL.md") \
                else os.path.splitext(os.path.basename(path))[0]
            self.assertEqual(name, expected, path)
            self.assertTrue(name.startswith("ranger-"), path)

    def test_skills_stay_short(self):
        # Claude Code re-attaches only the first 20,000 characters of a skill after compaction.
        for path in glob.glob(os.path.join(PAYLOAD, "skills", "*", "SKILL.md")):
            with open(path, encoding="utf-8") as handle:
                self.assertLess(len(handle.read()), 20000, path)

    def test_skill_frontmatter_fits_editor_limits(self):
        paths = sorted(glob.glob(os.path.join(PAYLOAD, "skills", "*", "SKILL.md")))
        self.assertGreaterEqual(len(paths), 10)
        for path in paths:
            self.assertEqual(frontmatter_errors(path), [], path)

    def test_frontmatter_guard_rejects_invalid_fixtures(self):
        # Negative control: the guard must fail on both problems it claims to catch.
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "good-folder")
            os.mkdir(folder)
            path = os.path.join(folder, "SKILL.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("---\nname: Bad_Name\ndescription: >\n  "
                             + ("x" * 1100) + "\n---\n\n# body\n")
            errors = frontmatter_errors(path)
            self.assertTrue(any("name 'Bad_Name'" in error for error in errors), errors)
            self.assertTrue(any("1100 characters" in error for error in errors), errors)

    def test_no_old_prefix(self):
        for path in glob.glob(os.path.join(PAYLOAD, "**", "*.md"), recursive=True):
            if path.endswith("CHANGELOG.md"):
                continue
            with open(path, encoding="utf-8") as handle:
                self.assertNotIn("/skr:", handle.read(), path)


if __name__ == "__main__":
    unittest.main()
