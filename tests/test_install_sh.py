"""scripts/install.sh (copy install into .claude/): upgrading removes the skills merged into
commands in 3.5.0 only when StackRangers provably wrote them (stdlib unittest)."""

import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
INSTALL_SH = os.path.join(ROOT, "scripts", "install.sh")


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, timeout=60)


@unittest.skipIf(os.name == "nt" or not shutil.which("bash") or not shutil.which("git"),
                 "needs a POSIX bash and git")
class CopyInstallUpgrade(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        # The payload repo: claude/ at its root on a dist branch, as publish-dist builds it.
        self.payload = os.path.join(self.tmp, "payload")
        shutil.copytree(os.path.join(ROOT, "claude"), self.payload)
        git("init", "-q", "-b", "dist", cwd=self.payload)
        git("-c", "user.name=t", "-c", "user.email=t@t", "add", "-A", cwd=self.payload)
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "payload",
            cwd=self.payload)
        self.project = os.path.join(self.tmp, "project")
        os.makedirs(self.project)
        git("init", "-q", cwd=self.project)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def skill(self, name, text, marker=None):
        folder = os.path.join(self.project, ".claude", "skills", name)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "SKILL.md"), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        if marker is not None:
            with open(os.path.join(folder, ".stackrangers-installed"), "w") as f:
                f.write(marker)
        return folder

    def run_install(self):
        env = dict(os.environ, HOME=self.tmp)
        result = subprocess.run(["bash", INSTALL_SH, "--repo", self.payload, "--ref", "dist"],
                                cwd=self.project, capture_output=True, text=True, timeout=120,
                                env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_upgrade_removes_only_provable_copies(self):
        # 1. a byte-for-byte copy of a shipped version (CRLF, as on Windows), no marker
        with open(os.path.join(HERE, "fixtures", "retired_skill", "SKILL.md"),
                  encoding="utf-8", newline="") as f:
            shipped = f.read()   # retrospective/SKILL.md as v3.4.0 shipped it
        retro = self.skill("retrospective", shipped.replace("\n", "\r\n"))
        # 2. a marker written by an installer
        standards = self.skill("repo-standards", "anything\n",
                               marker="StackRangers skill 'repo-standards' installed by install.py\n")
        # 3. the user's own skill that mentions a /ranger: command: must survive
        mine = "---\nname: product-discovery\n---\nMy notes. Then run /ranger:idea. StackRangers.\n"
        discovery = self.skill("product-discovery", mine)
        out = self.run_install()
        self.assertFalse(os.path.exists(retro), out)
        self.assertFalse(os.path.exists(standards), out)
        with open(os.path.join(discovery, "SKILL.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), mine)
        self.assertIn("kept .claude/skills/product-discovery", out)
        # Every installed skill now carries the marker for the next upgrade.
        skills = os.path.join(self.project, ".claude", "skills")
        for name in ("ranger-retro", "ranger-idea", "spec-writing"):
            with open(os.path.join(skills, name, ".stackrangers-installed")) as f:
                self.assertEqual(f.read(), f"StackRangers skill '{name}' installed by install.sh\n")
        self.assertTrue(os.path.isfile(os.path.join(
            skills, "ranger-repo-setup", "resources", "standard.md")))

    def install(self, *args):
        return subprocess.run(["bash", INSTALL_SH, "--repo", self.payload, *args],
                              cwd=self.project, capture_output=True, text=True, timeout=120,
                              env=dict(os.environ, HOME=self.tmp))

    def head(self):
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.payload, check=True,
                              capture_output=True, text=True).stdout.strip()

    def test_expected_commit_is_verified(self):
        result = self.install("--ref", "dist", "--commit", self.head())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"commit {self.head()} (verified)", result.stdout)

    def test_moved_tag_installs_nothing(self):
        # The pinned tag exists here but points at another commit, as if someone had moved it.
        with open(INSTALL_SH, encoding="utf-8") as f:
            pinned = f.read().split('PINNED_REF="')[1].split('"')[0]
        git("tag", pinned, cwd=self.payload)
        for args in ([], ["--ref", "dist", "--commit", "0" * 40]):
            with self.subTest(args=args):
                result = self.install(*args)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("STOPPED, nothing was installed", result.stderr)
                self.assertEqual(os.listdir(self.project), [".git"])

    def test_ref_with_the_whole_repository(self):
        # main and the tags cut from it have the payload under claude/, not at the root.
        moved = os.path.join(self.payload, "claude")
        os.mkdir(moved)
        for name in os.listdir(self.payload):
            if name not in (".git", "claude"):
                shutil.move(os.path.join(self.payload, name), moved)
        with open(os.path.join(self.payload, "LICENSE"), "w") as f:
            f.write("x")
        git("add", "-A", cwd=self.payload)
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "main", cwd=self.payload)
        result = self.install("--ref", "dist")
        self.assertEqual(result.returncode, 0, result.stderr)
        installed = os.listdir(os.path.join(self.project, ".claude"))
        self.assertIn("hooks", installed)
        self.assertNotIn("claude", installed)
        self.assertNotIn("LICENSE", installed)

    def test_not_a_payload_installs_nothing(self):
        git("rm", "-rq", "hooks", cwd=self.payload)
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", cwd=self.payload)
        result = self.install("--ref", "dist")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(os.listdir(self.project), [".git"])


if __name__ == "__main__":
    unittest.main()
