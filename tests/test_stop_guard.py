"""Stop hook: a turn does not end with code edited after the last test run (blocks once)."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(REPO, "claude", "hooks", "stop-guard.py")
spec = importlib.util.spec_from_file_location("stop_guard", HOOK)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def runs_tests(command):
    return any(guard.is_test(s) for s in guard.segments(command))


class TestCommands(unittest.TestCase):
    def test_recognized(self):
        for command in (
                "pytest", "pytest -q tests/test_a.py", "python -m pytest -x", "python3 -m unittest discover -s tests",
                "py -3 -m pytest", "uv run pytest", "poetry run python -m pytest", "python manage.py test app",
                "python tests/test_a.py", "tox -e py312", "npm test", "npm t", "npm run test:unit -- --run",
                "npm run test", "npm --prefix web test", "npm run unit:test", "pnpm test", "pnpm -r test",
                "pnpm --filter web test", "yarn test", "yarn jest", "bun test", "npx vitest run", "npx --yes jest a",
                "npx playwright test", "node --test", "node --test test/a.js", "node a.test.js", "deno test",
                "./node_modules/.bin/jest", "go test ./...", "cargo test --all", "cargo nextest run",
                "dotnet test", "mix test", "swift test", "flutter test", "./gradlew test", "gradle :app:testDebug",
                "mvn -q verify", "./mvnw test", "bundle exec rspec", "bin/rails test", "rails test", "vendor/bin/phpunit",
                "php artisan test", "composer test", "make test", "make -C api test", "make check", "just test",
                "ctest --output-on-failure", "bats tests", "xcodebuild -scheme App test", "bash tests/run.sh",
                "./run_tests.sh", "./scripts/test.sh", "cd api && npm test", "CI=1 npm test 2>&1 | tail -20",
                "cd web; timeout 120 npx vitest run", "time make test", "docker compose exec -T app pytest -q",
                "docker compose run --rm app npm test", 'bash -lc "cd x && npm test"', "(cd api && go test ./...)",
                "npm run lint && npm test", ".venv/bin/pytest", ".venv/Scripts/python.exe -m pytest",
                "cat > a.py <<'EOF' && pytest\nx = 1\nEOF", "python skills/eval-harness/scripts/run_evals.py x"):
            with self.subTest(command=command):
                self.assertTrue(runs_tests(command))

    def test_not_a_test_run(self):
        for command in (
                "ls tests", "cat tests/test_a.py", "grep -rn pytest .", "pip install pytest", "npm install jest",
                "npm install --save-dev vitest", "npm run lint", "npm run build", "npm run dev", "tsc --noEmit",
                "git commit -m 'npm test'", 'git commit -m "fix; pytest passes"', "echo pytest", 'echo "run: npm test"',
                "pytest --version", "pytest --collect-only", "npx jest --help", "git add tests/test_a.py",
                "python app.py", "node server.js", "go build ./...", "cargo build", "which pytest", "make build",
                "cat > run.sh <<'EOF'\npytest\nnpm test\nEOF", "python -m py_compile tests/test_a.py",
                "rm -rf tests", "curl https://example.com/test", "docker compose up -d", "test -f package.json"):
            with self.subTest(command=command):
                self.assertFalse(runs_tests(command))

    def test_long_commands_stay_fast(self):
        start = time.time()
        for command in ("docker exec " + "a " * 5000, "npm " + "-x y " * 3000, "node " + "x" * 50000,
                        "A=1 " * 3000 + "zzz", "gradle " + "a " * 5000, "echo " + "'x' > " * 3000):
            runs_tests(command)
            list(guard.shell_events(command, "/w"))
        self.assertLess(time.time() - start, 5)

    def test_shell_edits(self):
        def edits(command):
            return [os.path.normpath(v).replace(os.sep, "/") for k, v in guard.shell_events(command, "/w") if k == "edit"]
        self.assertEqual(edits("cat > src/a.py <<'EOF'\nprint(1 > 0)\nEOF"), ["/w/src/a.py"])
        self.assertEqual(edits("cd src && sed -i 's/a/b/' a.py"), ["/w/src/a.py"])
        self.assertEqual(edits("echo x | tee -a b.ts"), ["/w/b.ts"])
        self.assertEqual(edits("Set-Content -Path c.cs -Value x"), ["/w/c.cs"])
        for command in ("cat a.py", "sed -n 1,5p a.py", "ls > out.txt", "npm run build 2>&1", "python a.py > /dev/null"):
            with self.subTest(command=command):
                self.assertEqual(edits(command), [])


class Session(unittest.TestCase):
    """Runs the hook as Claude Code does: JSON on stdin and a transcript on disk."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.project = os.path.join(self.tmp, "my app")
        self.write("src/app.py", "x = 1\n")
        self.write("tests/test_app.py", "def test_x(): pass\n")
        subprocess.run(["git", "init", "-q", self.project], check=True)
        self.transcript = os.path.join(self.tmp, "session.jsonl")
        self.clock = 0
        open(self.transcript, "w").close()

    def write(self, name, text, base=None):
        path = os.path.join(base or self.project, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def call(self, tool, tool_input, error=None, agent=None, result=True):
        self.clock += 1
        stamp = f"2026-12-23T10:00:{self.clock:02d}.000Z"
        path = self.transcript
        if agent:
            path = os.path.join(self.tmp, "session", "subagents", f"agent-{agent}.jsonl")
            os.makedirs(os.path.dirname(path), exist_ok=True)
        ident = f"toolu_{self.clock}"
        lines = [{"type": "assistant", "timestamp": stamp, "cwd": self.project, "message": {"role": "assistant",
                  "content": [{"type": "tool_use", "id": ident, "name": tool, "input": tool_input}]}}]
        if result:
            lines.append({"type": "user", "timestamp": stamp, "cwd": self.project, "message": {"role": "user",
                          "content": [{"type": "tool_result", "tool_use_id": ident, "is_error": bool(error),
                                       "content": error or "ok"}]}})
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines))

    def edit(self, name="src/app.py", **kwargs):
        self.call("Edit", {"file_path": os.path.join(self.project, *name.split("/"))}, **kwargs)

    def bash(self, command, **kwargs):
        self.call("Bash", {"command": command}, **kwargs)

    def stop(self, env=None, raw=None, **extra):
        data = {"hook_event_name": "Stop", "transcript_path": self.transcript, "cwd": self.project,
                "stop_hook_active": False, "background_tasks": [], **extra}
        environ = {k: v for k, v in os.environ.items() if not k.startswith("RANGER_")}
        environ.update({"CLAUDE_PROJECT_DIR": self.project, **(env or {})})
        done = subprocess.run([sys.executable, HOOK], input=(raw or json.dumps(data)).encode("utf-8"),
                              capture_output=True, timeout=60, env=environ)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        return json.loads(done.stdout) if done.stdout.strip() else {}

    def assertBlocks(self, *names, **kwargs):
        out = self.stop(**kwargs)
        self.assertEqual(out.get("decision"), "block", out)
        for name in names:
            self.assertIn(name, out["reason"])

    def assertEnds(self, **kwargs):
        self.assertEqual(self.stop(**kwargs), {})

    def test_edit_without_a_test_blocks_and_says_what_is_missing(self):
        self.edit()
        self.assertBlocks("src/app.py", "no test ran")

    def test_edit_after_the_last_test_blocks(self):
        self.bash("pytest")
        self.edit()
        self.assertBlocks()

    def test_test_after_the_last_edit_ends(self):
        self.edit()
        self.bash("pytest -q")
        self.assertEnds()

    def test_failing_run_counts_but_a_command_that_never_ran_does_not(self):
        self.edit()
        for error in ("The user doesn't want to proceed with this tool use.", "Exit code 127\npytest: not found",
                      "Exit code 2\n/usr/bin/bash: -c: line 9: unexpected EOF while looking for matching `''"):
            self.bash("pytest", error=error)
            self.assertBlocks()
        self.bash("pytest", error="Exit code 1\n1 failed")
        self.assertEnds()

    def test_blocks_once_then_warns_the_person(self):
        self.edit()
        out = self.stop(stop_hook_active=True)
        self.assertNotIn("decision", out)
        self.assertIn("src/app.py", out["systemMessage"])

    def test_conversation_and_docs_end(self):
        self.assertEnds()
        self.bash("ls")
        for name in ("README.md", "docs/a.md", "config.json"):
            self.write(name, "x")
            self.edit(name)
        self.assertEnds()

    def test_failed_edit_ignored_removed_and_scratch_files_end(self):
        self.edit(error="String to replace not found")
        self.edit(result=False)
        self.write(".gitignore", "gen/\n")
        self.write("gen/out.py", "x")
        self.edit("gen/out.py")
        self.edit("src/removed.py")
        self.call("Write", {"file_path": self.write("scratch/probe.py", "x", base=self.tmp)})
        self.assertEnds()

    def test_project_without_tests_ends(self):
        shutil.rmtree(os.path.join(self.project, "tests"))
        self.edit()
        self.assertEnds()
        self.write("package.json", json.dumps({"scripts": {"test": 'echo "Error: no test specified" && exit 1'}}))
        self.assertEnds()
        self.write("package.json", json.dumps({"scripts": {"test": "node check.js"}}))
        self.assertBlocks()

    def test_markdown_specs_are_not_tests(self):
        shutil.rmtree(os.path.join(self.project, "tests"))
        self.write("specs/001-app-x.md", "# spec")
        self.edit()
        self.assertEnds()

    def test_project_without_git(self):
        shutil.rmtree(os.path.join(self.project, ".git"), ignore_errors=True)
        if os.path.exists(os.path.join(self.project, ".git")):
            self.skipTest("read-only git files")
        self.edit()
        self.assertBlocks("src/app.py")

    def test_worktree_outside_the_project_blocks(self):
        other = os.path.join(self.tmp, "worktree")
        self.write("tests/test_a.py", "x", base=other)
        path = self.write("lib/a.py", "x", base=other)
        subprocess.run(["git", "init", "-q", other], check=True)
        self.call("Edit", {"file_path": path})
        self.assertBlocks("lib/a.py")

    def test_subagent_edits_and_tests_count(self):
        self.edit(agent="impl")
        self.assertBlocks()
        self.bash("pytest", agent="runner")
        self.assertEnds()

    def test_shell_edit_blocks(self):
        self.bash("pytest")
        self.bash("sed -i 's/1/2/' src/app.py")
        self.assertBlocks("src/app.py")
        self.bash("cat > src/app.py <<'EOF' && pytest\nx = 3\nEOF")
        self.assertEnds()

    def test_running_work_is_a_pause(self):
        self.edit()
        self.assertEnds(background_tasks=[{"id": "1", "type": "subagent", "status": "running"}])
        self.assertEnds(background_tasks=[{"id": "1", "type": "shell", "command": "npm test"}])
        self.assertBlocks(background_tasks=[{"id": "1", "type": "shell", "command": "npm run dev"}])

    def test_accented_paths(self):
        self.write("src/ação.py", "x")
        self.edit("src/ação.py")
        self.assertBlocks("src/ação.py")

    def test_settings(self):
        self.edit()
        self.assertEnds(env={"RANGER_STOP_GUARD": "off"})
        self.bash("./verify-all")
        self.assertBlocks()
        self.assertEnds(env={"RANGER_TEST_COMMAND": r"^\./verify-all\b"})

    def test_fails_open(self):
        self.edit()
        self.assertEnds(raw="not json")
        self.assertEnds(raw="[]")
        self.assertEnds(transcript_path=os.path.join(self.tmp, "missing.jsonl"))
        self.assertEnds(env={"RANGER_TEST_COMMAND": "("})
        with open(self.transcript, "a", encoding="utf-8") as handle:
            handle.write('{"type":"assistant","message":{"content":[{"type":"tool_use","na')
        self.assertBlocks()  # a half-written last line is skipped

    def test_late_transcript_is_read_again(self):
        self.edit()
        real, guard.time.sleep = guard.time.sleep, lambda _s: self.bash("pytest")
        try:
            self.assertIsNone(guard.decide({"transcript_path": self.transcript}, {"CLAUDE_PROJECT_DIR": self.project}))
        finally:
            guard.time.sleep = real


class Wiring(unittest.TestCase):
    def test_both_installs_register_it(self):
        for name in ("hooks/hooks.json", "settings.json"):
            with open(os.path.join(REPO, "claude", *name.split("/")), encoding="utf-8") as handle:
                hooks = json.load(handle)["hooks"]
            commands = [h["command"] for g in hooks["Stop"] for h in g["hooks"]]
            self.assertEqual(sum("stop-guard.py" in c for c in commands), 1, name)
            self.assertNotIn("SubagentStop", hooks)


if __name__ == "__main__":
    unittest.main()
