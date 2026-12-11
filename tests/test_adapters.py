"""Contract tests for the Copilot and Kiro adapters: the gate's input/output per agent and
the layout scripts/install.py writes (stdlib unittest)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
GATE = os.path.join(ROOT, "claude", "hooks", "gate-guard.py")
INSTALL = os.path.join(ROOT, "scripts", "install.py")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import install  # noqa: E402


def gate(agent, payload):
    data = payload if isinstance(payload, str) else json.dumps(payload)
    result = subprocess.run([sys.executable, GATE, "--agent", agent], input=data.encode("utf-8"),
                            capture_output=True, timeout=30)
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8", "replace")


def decision(out):
    if not out.strip():
        return None
    data = json.loads(out)
    assert data["permissionDecision"] == data["hookSpecificOutput"]["permissionDecision"]
    return data["permissionDecision"]


class CopilotGate(unittest.TestCase):
    def test_camel_case_input_with_string_args(self):
        code, out, _ = gate("copilot", {"toolName": "bash",
                                        "toolArgs": json.dumps({"command": "git push origin main"})})
        self.assertEqual((code, decision(out)), (0, "ask"))

    def test_pascal_case_alias(self):
        code, out, _ = gate("copilot", {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                        "tool_input": {"command": "rm -rf ~"}})
        self.assertEqual((code, decision(out)), (0, "deny"))

    def test_powershell_and_vscode_terminal_tools(self):
        for tool in ("powershell", "run_in_terminal"):
            _, out, _ = gate("copilot", {"toolName": tool,
                                         "toolArgs": {"command": "Remove-Item C:\\ -Recurse -Force"}})
            self.assertEqual(decision(out), "deny", tool)

    def test_patch_on_the_guardrails_is_denied(self):
        patch = "*** Begin Patch\n*** Update File: .github/hooks/stackrangers.json\n@@\n-a\n+b\n"
        _, out, _ = gate("copilot", {"tool_name": "Edit", "tool_input": {"input": patch}})
        self.assertEqual(decision(out), "deny")

    def test_edit_of_hook_folder_by_path_is_denied(self):
        for path in (".github/hooks/stackrangers/gate-policy.json", ".github/copilot/settings.json",
                     "/home/u/.copilot/hooks/x.json"):
            _, out, _ = gate("copilot", {"toolName": "create", "toolArgs": {"path": path}})
            self.assertEqual(decision(out), "deny", path)

    def test_routine_calls_pass(self):
        for payload in ({"toolName": "create", "toolArgs": {"path": "src/app.ts", "file_text": "x"}},
                        {"toolName": "view", "toolArgs": {"path": ".github/hooks/stackrangers.json"}},
                        {"toolName": "bash", "toolArgs": {"command": "npm test"}},
                        {"toolName": "ask_user", "toolArgs": {"question": "ok?"}}):
            code, out, _ = gate("copilot", payload)
            self.assertEqual((code, out.strip()), (0, ""), payload)

    def test_unreadable_input_fails_closed(self):
        _, out, _ = gate("copilot", "not json")
        self.assertEqual(decision(out), "deny")


class KiroGate(unittest.TestCase):
    def test_deny_blocks_with_exit_2_and_reason_on_stderr(self):
        code, out, err = gate("kiro", {"hook_event_name": "PreToolUse", "tool_name": "executeBash",
                                       "tool_input": {"command": "dropdb prod"}})
        self.assertEqual((code, out), (2, ""))
        self.assertIn("GATE [", err)

    def test_ask_also_blocks_and_says_why(self):
        code, _, err = gate("kiro", {"tool_name": "executeBash",
                                     "tool_input": {"command": "git push origin main"}})
        self.assertEqual(code, 2)
        self.assertIn("cannot ask for approval", err)
        self.assertNotIn("Approve to run it", err)

    def test_write_to_kiro_hooks_is_blocked(self):
        code, _, _ = gate("kiro", {"tool_name": "fsWrite",
                                   "tool_input": {"path": ".kiro/hooks/stackrangers-gate.json"}})
        self.assertEqual(code, 2)

    def test_routine_and_unreadable(self):
        self.assertEqual(gate("kiro", {"tool_name": "executeBash",
                                       "tool_input": {"command": "git status"}})[0], 0)
        self.assertEqual(gate("kiro", "")[0], 2)

    def test_unknown_option_fails_closed(self):
        result = subprocess.run([sys.executable, GATE, "--agent", "nope"], input=b"{}",
                                capture_output=True, timeout=30)
        self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")


class Installer(unittest.TestCase):
    def setUp(self):
        self.dest = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dest, ignore_errors=True)

    def run_install(self, target):
        result = subprocess.run([sys.executable, INSTALL, "--target", target, "--dest", self.dest],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def path(self, *parts):
        return os.path.join(self.dest, *parts)

    def assert_skills(self, root):
        skills = os.listdir(self.path(root, "skills"))
        self.assertIn("ranger-build", skills)
        self.assertNotIn("ranger-setup", skills)
        for skill in skills:
            with open(self.path(root, "skills", skill, "SKILL.md"), encoding="utf-8") as handle:
                text = handle.read()
            name = re.search(r"(?m)^name:\s*(\S+)", text).group(1)
            self.assertEqual(name, skill)
            self.assertRegex(name, r"^[a-z0-9-]{1,64}$")
            self.assertNotRegex(text, r"\.claude/(hooks|skills|agents)/", skill)
        reviewers = os.listdir(self.path(root, "skills", "ranger-build", "reviewers"))
        self.assertIn("ranger-code-reviewer.md", reviewers)

    def test_copilot_layout_and_hook_contract(self):
        out = self.run_install("copilot")
        self.assert_skills(".github")
        with open(self.path(".github", "hooks", "stackrangers.json"), encoding="utf-8") as handle:
            config = json.load(handle)
        self.assertEqual(config["version"], 1)
        (entry,) = config["hooks"]["PreToolUse"]
        self.assertEqual(entry["type"], "command")
        for shell in ("bash", "powershell"):
            self.assertIn("--agent copilot", entry[shell])
            for ref in re.findall(r"[.\w\\/-]+\.(?:py|sh|cmd)", entry[shell]):
                rel = ref[2:] if ref.startswith(".\\") else ref
                self.assertTrue(os.path.isfile(self.path(*re.split(r"[\\/]", rel))), ref)
        agent = self.path(".github", "agents", "ranger-code-reviewer.agent.md")
        with open(agent, encoding="utf-8") as handle:
            head = handle.read().split("---")[1]
        self.assertIn("name: ranger-code-reviewer", head)
        self.assertNotIn("model:", head)
        self.assertRegex(head, r"tools: \['read', 'search', 'execute'\]")
        self.assertTrue(os.path.isfile(self.path("AGENTS.md")))
        self.assertIn("AGENTS.md created", out)

    def test_kiro_layout_and_hook_contract(self):
        self.run_install("kiro")
        self.assert_skills(".kiro")
        with open(self.path(".kiro", "hooks", "stackrangers-gate.json"), encoding="utf-8") as handle:
            config = json.load(handle)
        (hook,) = config["hooks"]
        self.assertEqual((hook["trigger"], hook["action"]["type"]), ("PreToolUse", "command"))
        self.assertIn("--agent kiro", hook["action"]["command"])
        self.assertFalse(os.path.exists(self.path(".github")))

    def test_reinstall_keeps_a_changed_policy(self):
        self.run_install("copilot")
        policy = self.path(".github", "hooks", "stackrangers", "gate-policy.json")
        with open(policy, "a", encoding="utf-8") as handle:
            handle.write("\n")
        with open(self.path("AGENTS.md"), "w", encoding="utf-8") as handle:
            handle.write("mine\n")
        out = self.run_install("copilot")
        self.assertTrue(os.path.isfile(policy + ".new"))
        with open(self.path("AGENTS.md"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "mine\n")
        self.assertIn("kept your changed", out)

    def test_warns_about_a_copied_claude_gate(self):
        os.makedirs(self.path(".claude"))
        with open(self.path(".claude", "settings.json"), "w", encoding="utf-8") as handle:
            handle.write('{"hooks": "gate-guard.py"}')
        self.assertIn("WARNING", self.run_install("copilot"))

    def test_installed_hook_commands_run(self):
        """Runs the exact hook command the agent would run, from the project root."""
        self.run_install("copilot")
        self.run_install("kiro")
        with open(self.path(".github", "hooks", "stackrangers.json"), encoding="utf-8") as handle:
            entry = json.load(handle)["hooks"]["PreToolUse"][0]
        with open(self.path(".kiro", "hooks", "stackrangers-gate.json"), encoding="utf-8") as handle:
            kiro = json.load(handle)["hooks"][0]["action"]["command"]
        push = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push origin main"}})
        if sys.platform == "win32":
            runs = [(["powershell", "-NoProfile", "-NonInteractive", "-Command", entry["powershell"]],
                     "copilot"),
                    (["powershell", "-NoProfile", "-NonInteractive", "-Command", kiro], "kiro-ps"),
                    (["cmd.exe", "/d", "/c", kiro], "kiro")]
        else:
            runs = [(["bash", "-c", entry["bash"]], "copilot"), (["bash", "-c", kiro], "kiro")]
        for command, agent in runs:
            result = subprocess.run(command, cwd=self.dest, input=push.encode("utf-8"),
                                    capture_output=True, timeout=60)
            if agent == "copilot":
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["permissionDecision"], "ask")
            elif agent == "kiro-ps":  # PowerShell reports any native failure as 1: still blocks
                self.assertNotEqual(result.returncode, 0, result.stderr)
                self.assertIn(b"GATE [deploy]", result.stderr)
            else:
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(b"GATE [deploy]: git push to main or master - human", result.stderr)

    def test_kiro_command_per_system(self):
        hooks = ".kiro/hooks/stackrangers"
        self.assertTrue(install.kiro_command(hooks, windows=True).startswith(
            ".\\.kiro\\hooks\\stackrangers\\run-hook.cmd .kiro/hooks/stackrangers/gate-guard.py"))
        self.assertTrue(install.kiro_command(hooks, windows=False).startswith(
            "./.kiro/hooks/stackrangers/run-hook.cmd"))

    def test_downloaded_installer_ignores_a_stray_claude_folder(self):
        project = os.path.join(self.dest, "parent", "project")
        os.makedirs(os.path.join(self.dest, "parent", "claude", "hooks"))
        os.makedirs(project)
        stray = os.path.join(self.dest, "parent", "project", "install.py")
        shutil.copy(INSTALL, stray)
        os.makedirs(os.path.join(self.dest, "parent", "scripts"))
        decoy = os.path.join(self.dest, "parent", "scripts", "install.py")
        shutil.copy(INSTALL, decoy)
        self.assertEqual(install.local_payload(stray), "")
        self.assertEqual(install.local_payload(decoy), "")   # claude/ there is not StackRangers
        self.assertTrue(install.local_payload(INSTALL).endswith("claude"))

    def test_rewrite(self):
        self.assertEqual(install.rewrite("bash .claude/hooks/py.sh .claude/skills/x", "kiro"),
                         "bash .kiro/hooks/stackrangers/py.sh .kiro/skills/x")


if __name__ == "__main__":
    unittest.main()
