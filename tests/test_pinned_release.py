"""The installers install one pinned release and refuse a tag that moved (stdlib unittest)."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)

import install  # noqa: E402
import pin_release  # noqa: E402


def read(name):
    with open(os.path.join(SCRIPTS, name), encoding="utf-8") as handle:
        return handle.read()


class PinnedRelease(unittest.TestCase):
    def test_both_installers_pin_the_same_release(self):
        text = read("install.sh")
        self.assertEqual(re.search(r'PINNED_REF="([^"]+)"', text).group(1), install.PINNED_REF)
        self.assertEqual(re.search(r'PINNED_COMMIT="([^"]+)"', text).group(1), install.PINNED_COMMIT)
        self.assertRegex(install.PINNED_REF, r"^v\d+\.\d+\.\d+$")
        self.assertRegex(install.PINNED_COMMIT, r"^[0-9a-f]{40}$")

    def test_pin_rewrites_both_files(self):
        for name in ("install.sh", "install.py"):
            text = pin_release.pin(read(name), "v9.9.9", "a" * 40)
            self.assertIn("v9.9.9", text)
            self.assertIn("a" * 40, text)
            self.assertNotIn(install.PINNED_COMMIT, text)
        with self.assertRaises(ValueError):
            pin_release.pin("no pin here", "v9.9.9", "a" * 40)


@unittest.skipUnless(shutil.which("git"), "needs git")
class FetchPayload(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "repo")
        os.mkdir(self.repo)
        self.git("init", "-q")
        self.git("commit", "-q", "--allow-empty", "-m", "one")
        self.git("tag", "-a", "v1.0.0", "-m", "annotated")
        self.commit = self.git("rev-parse", "HEAD")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                              cwd=self.repo, check=True, capture_output=True,
                              text=True).stdout.strip()

    def fetch(self, name, commit):
        folder = os.path.join(self.tmp, name)
        os.mkdir(folder)
        return install.fetch_payload("v1.0.0", folder, commit, repo=self.repo)

    def test_commit_is_checked(self):
        self.assertTrue(os.path.isdir(self.fetch("same", self.commit)))
        self.git("commit", "-q", "--allow-empty", "-m", "two")
        self.git("tag", "-f", "v1.0.0")
        with self.assertRaises(install.CommitMismatch):
            self.fetch("moved", self.commit)

    def test_resolve_follows_an_annotated_tag(self):
        self.assertEqual(pin_release.resolve("v1.0.0", self.repo), self.commit)
        self.assertEqual(pin_release.resolve("v2.0.0", self.repo), "")


if __name__ == "__main__":
    unittest.main()
