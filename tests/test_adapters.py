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


class CodexGate(unittest.TestCase):
    def test_ask_becomes_a_minimal_deny(self):
        code, out, _ = gate("codex", {"hook_event_name": "PreToolUse", "turn_id": "t1",
                                      "tool_name": "Bash",
                                      "tool_input": {"command": "git push origin main"}})
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(list(data), ["hookSpecificOutput"])
        self.assertEqual(sorted(data["hookSpecificOutput"]),
                         ["hookEventName", "permissionDecision", "permissionDecisionReason"])
        self.assertEqual(data["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("cannot ask for approval", data["hookSpecificOutput"]["permissionDecisionReason"])

    def test_patch_and_argv_command(self):
        patch = "*** Begin Patch\n*** Add File: .codex/hooks.json\n+{}\n*** End Patch"
        _, out, _ = gate("codex", {"tool_name": "apply_patch", "tool_input": {"command": patch}})
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")
        _, out, _ = gate("codex", {"tool_name": "shell",
                                   "tool_input": {"command": ["bash", "-lc", "rm -rf ~"]}})
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(gate("codex", {"tool_name": "Bash",
                                        "tool_input": {"command": "npm test"}})[1], "")


class CursorGate(unittest.TestCase):
    def test_before_shell_execution(self):
        _, out, _ = gate("cursor", {"hook_event_name": "beforeShellExecution",
                                    "command": "git push origin main", "cwd": "/p"})
        data = json.loads(out)
        self.assertEqual(data["permission"], "deny")
        self.assertEqual(data["user_message"], data["agent_message"])
        self.assertEqual(gate("cursor", {"hook_event_name": "beforeShellExecution",
                                         "command": "git status"})[1], "")

    def test_pre_tool_use_on_the_guardrails(self):
        for path in (".cursor/hooks.json", ".cursor/hooks/stackrangers/gate-policy.json",
                     ".codex/config.toml"):
            _, out, _ = gate("cursor", {"hook_event_name": "preToolUse", "tool_name": "Write",
                                        "tool_input": {"file_path": path}})
            self.assertEqual(json.loads(out)["permission"], "deny", path)


class Installer(unittest.TestCase):
    def setUp(self):
        self.dest = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dest, ignore_errors=True)

    def run_install(self, target, dest=None):
        result = subprocess.run([sys.executable, INSTALL, "--target", target,
                                 "--dest", dest or self.dest],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def run_dry_run(self, target):
        result = subprocess.run([sys.executable, INSTALL, "--target", target, "--dest", self.dest,
                                 "--dry-run"], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def run_uninstall(self, target, dest=None, script=None):
        result = subprocess.run([sys.executable, script or INSTALL, "--uninstall",
                                 "--target", target, "--dest", dest or self.dest],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def write_file(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def assert_hook_denies(self, dest, target):
        """Runs target's installed hook command as the agent would; a push must be denied."""
        paths = install.layout(target)
        with open(os.path.join(dest, paths["hook_config"]), encoding="utf-8") as handle:
            config = json.load(handle)
        if target == "cursor":
            command = config["hooks"]["beforeShellExecution"][0]["command"]
            payload = {"command": "git push origin main"}
        else:
            entry = config["hooks"]["PreToolUse"][0]["hooks"][0]
            command = entry["commandWindows"] if sys.platform == "win32" else entry["command"]
            payload = {"tool_name": "Bash", "tool_input": {"command": "git push origin main"}}
        if sys.platform == "win32":
            argv = ["powershell", "-NoProfile", "-NonInteractive", "-Command", command]
        elif target == "cursor":
            argv = ["sh", "-c", command]
        else:
            argv = ["bash", "-c", command]
        if target == "codex":
            subprocess.run(["git", "init", "-q"], cwd=dest, check=True)
        result = subprocess.run(argv, cwd=dest, input=json.dumps(payload).encode("utf-8"),
                                capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        got = data["permission"] if target == "cursor" else data["hookSpecificOutput"]["permissionDecision"]
        self.assertEqual(got, "deny", target)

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
        self.assertIn("Next steps:", out)
        self.assertIn("/ranger-build", out)

    def test_install_prints_next_steps_per_target(self):
        out = self.run_install("codex")
        self.assertIn("Next steps:", out)
        self.assertIn("$ranger-build", out)
        self.assertNotIn("Next steps:", self.run_dry_run("cursor"))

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

    def test_dry_run_writes_nothing(self):
        out = self.run_dry_run("copilot")
        self.assertEqual(os.listdir(self.dest), [])
        for expected in (".github/skills/ranger-build/SKILL.md",
                         ".github/skills/ranger-build/reviewers/ranger-code-reviewer.md",
                         ".github/agents/ranger-code-reviewer.agent.md",
                         ".github/hooks/stackrangers/gate-guard.py",
                         ".github/hooks/stackrangers/gate-policy.json",
                         ".github/hooks/stackrangers/policies/trading.json",
                         ".github/hooks/stackrangers.json",
                         "AGENTS.md"):
            self.assertIn(expected, out)
        self.assertIn("--agent copilot", out)   # the hook config that would be written
        self.assertIn("nothing was written", out)

    def test_dry_run_shows_the_merged_hook_config_and_changes_nothing(self):
        os.makedirs(self.path(".cursor"))
        mine = {"version": 1, "hooks": {"beforeShellExecution": [{"command": "./audit.sh"}]}}
        before = json.dumps(mine)
        with open(self.path(".cursor", "hooks.json"), "w", encoding="utf-8") as handle:
            handle.write(before)
        out = self.run_dry_run("cursor")
        self.assertIn("merge .cursor/hooks.json", out)
        self.assertIn("./audit.sh", out)
        self.assertIn("--agent cursor", out)
        with open(self.path(".cursor", "hooks.json"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), before)
        found = [os.path.relpath(os.path.join(root, name), self.dest).replace("\\", "/")
                 for root, _dirs, files in os.walk(self.dest) for name in files]
        self.assertEqual(found, [".cursor/hooks.json"])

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

    def test_codex_and_cursor_share_agent_skills(self):
        self.run_install("codex")
        self.run_install("cursor")
        self.assert_skills(".agents")
        policy = self.path(".agents", "skills", "ranger-build", "agents", "openai.yaml")
        with open(policy, encoding="utf-8") as handle:
            self.assertIn("allow_implicit_invocation: false", handle.read())
        self.assertFalse(os.path.exists(self.path(".agents", "skills", "spec-writing", "agents")))
        with open(self.path(".codex", "hooks.json"), encoding="utf-8") as handle:
            (group,) = json.load(handle)["hooks"]["PreToolUse"]
        self.assertEqual(group["matcher"], "Bash|apply_patch")
        self.assertIn("--agent codex", group["hooks"][0]["command"])
        self.assertIn("--agent codex", group["hooks"][0]["commandWindows"])
        with open(self.path(".cursor", "hooks.json"), encoding="utf-8") as handle:
            cursor = json.load(handle)
        self.assertEqual(cursor["version"], 1)
        for event in ("beforeShellExecution", "preToolUse"):
            (entry,) = cursor["hooks"][event]
            self.assertIn("--agent cursor", entry["command"])
            self.assertNotIn("failClosed", entry)

    def test_shared_config_is_merged_not_replaced(self):
        os.makedirs(self.path(".cursor"))
        mine = {"version": 1, "hooks": {"beforeShellExecution": [{"command": "./audit.sh"}],
                                        "stop": [{"command": "./notify.sh"}]}}
        with open(self.path(".cursor", "hooks.json"), "w", encoding="utf-8") as handle:
            json.dump(mine, handle)
        self.run_install("cursor")
        self.run_install("cursor")   # twice: no duplicate StackRangers entries
        with open(self.path(".cursor", "hooks.json"), encoding="utf-8") as handle:
            hooks = json.load(handle)["hooks"]
        self.assertEqual([e["command"][:9] for e in hooks["beforeShellExecution"]],
                         ["./audit.s", "./.cursor"])
        self.assertEqual(hooks["stop"], [{"command": "./notify.sh"}])
        self.assertEqual(len(hooks["preToolUse"]), 1)

    def test_unreadable_shared_config_is_left_alone(self):
        os.makedirs(self.path(".codex"))
        with open(self.path(".codex", "hooks.json"), "w", encoding="utf-8") as handle:
            handle.write("[not json")
        result = subprocess.run([sys.executable, INSTALL, "--target", "codex", "--dest", self.dest],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 2)
        with open(self.path(".codex", "hooks.json"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "[not json")

    def test_codex_and_cursor_hook_commands_run(self):
        """Runs the installed commands as each agent would, from the project root."""
        self.run_install("codex")
        self.run_install("cursor")
        subprocess.run(["git", "init", "-q"], cwd=self.dest, check=True)
        with open(self.path(".codex", "hooks.json"), encoding="utf-8") as handle:
            codex = json.load(handle)["hooks"]["PreToolUse"][0]["hooks"][0]
        with open(self.path(".cursor", "hooks.json"), encoding="utf-8") as handle:
            cursor = json.load(handle)["hooks"]["beforeShellExecution"][0]["command"]
        push = {"tool_name": "Bash", "tool_input": {"command": "git push origin main"}}
        if sys.platform == "win32":
            shell = ["powershell", "-NoProfile", "-NonInteractive", "-Command"]
            runs = [(shell + [codex["commandWindows"]], push, "codex"),
                    (shell + [cursor], {"command": "git push origin main"}, "cursor")]
        else:
            runs = [(["bash", "-c", codex["command"]], push, "codex"),
                    (["sh", "-c", cursor], {"command": "git push origin main"}, "cursor")]
        for command, payload, agent in runs:
            result = subprocess.run(command, cwd=self.dest, input=json.dumps(payload).encode("utf-8"),
                                    capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, (agent, result.stderr))
            data = json.loads(result.stdout)
            got = data["permission"] if agent == "cursor" else data["hookSpecificOutput"]["permissionDecision"]
            self.assertEqual(got, "deny", agent)

    def test_uninstall_copilot_removes_only_stackrangers_files(self):
        self.run_install("copilot")
        skills = self.path(".github", "skills")
        installed = sorted(os.listdir(skills))
        self.write_file(self.path(".github", "skills", "my-skill", "SKILL.md"), "name: my-skill\n")
        self.write_file(self.path(".github", "agents", "my-agent.agent.md"), "mine\n")
        self.write_file(self.path(".github", "hooks", "my-hook.txt"), "mine\n")
        self.write_file(self.path("AGENTS.md"), "mine\n")
        out = self.run_uninstall("copilot")
        self.assertIn("skills removed from .github/skills/", out)
        for name in installed:   # ranger-* commands and the methodology skills alike
            self.assertFalse(os.path.exists(os.path.join(skills, name)), name)
        self.assertTrue(os.path.isfile(self.path(".github", "skills", "my-skill", "SKILL.md")))
        self.assertFalse(os.path.exists(self.path(".github", "agents", "ranger-code-reviewer.agent.md")))
        self.assertTrue(os.path.isfile(self.path(".github", "agents", "my-agent.agent.md")))
        self.assertFalse(os.path.exists(self.path(".github", "hooks", "stackrangers")))
        self.assertFalse(os.path.exists(self.path(".github", "hooks", "stackrangers.json")))
        self.assertTrue(os.path.isfile(self.path(".github", "hooks", "my-hook.txt")))
        with open(self.path("AGENTS.md"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "mine\n")

    def test_uninstall_kiro_removes_only_its_files(self):
        self.run_install("kiro")
        self.write_file(self.path(".kiro", "skills", "my-skill", "SKILL.md"), "name: my-skill\n")
        self.write_file(self.path("AGENTS.md"), "mine\n")
        self.run_uninstall("kiro")
        self.assertFalse(os.path.exists(self.path(".kiro", "skills", "ranger-build")))
        self.assertFalse(os.path.exists(self.path(".kiro", "skills", "spec-writing")))
        self.assertTrue(os.path.isfile(self.path(".kiro", "skills", "my-skill", "SKILL.md")))
        self.assertFalse(os.path.exists(self.path(".kiro", "hooks", "stackrangers")))
        self.assertFalse(os.path.exists(self.path(".kiro", "hooks", "stackrangers-gate.json")))
        with open(self.path("AGENTS.md"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "mine\n")

    def test_uninstall_leaves_other_targets_alone(self):
        self.run_install("copilot")
        self.run_install("kiro")
        self.run_uninstall("copilot")
        self.assertFalse(os.path.exists(self.path(".github", "skills", "ranger-build")))
        self.assertTrue(os.path.isfile(self.path(".kiro", "skills", "ranger-build", "SKILL.md")))
        self.assertTrue(os.path.isdir(self.path(".kiro", "hooks", "stackrangers")))
        self.assertTrue(os.path.isfile(self.path(".kiro", "hooks", "stackrangers-gate.json")))

    def test_uninstall_codex_keeps_other_tools_hooks(self):
        mine = {"hooks": {"PreToolUse": [{"matcher": "Bash",
                                           "hooks": [{"type": "command", "command": "./audit.sh"}]}],
                          "SessionStart": [{"hooks": [{"type": "command", "command": "./notify.sh"}]}]}}
        self.write_file(self.path(".codex", "hooks.json"), json.dumps(mine))
        self.run_install("codex")
        self.write_file(self.path(".agents", "skills", "my-skill", "SKILL.md"), "name: my-skill\n")
        self.run_uninstall("codex")
        with open(self.path(".codex", "hooks.json"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertEqual(json.loads(text)["hooks"], mine["hooks"])
        self.assertNotIn("stackrangers", text)
        self.assertFalse(os.path.exists(self.path(".codex", "hooks", "stackrangers")))
        self.assertFalse(os.path.exists(self.path(".agents", "skills", "ranger-build")))
        self.assertFalse(os.path.exists(self.path(".agents", "skills", "spec-writing")))
        self.assertTrue(os.path.isfile(self.path(".agents", "skills", "my-skill", "SKILL.md")))
        self.assertTrue(os.path.isfile(self.path("AGENTS.md")))

    def test_uninstall_cursor_keeps_other_tools_hooks(self):
        mine = {"version": 1, "hooks": {"beforeShellExecution": [{"command": "./audit.sh"}],
                                         "stop": [{"command": "./notify.sh"}]}}
        self.write_file(self.path(".cursor", "hooks.json"), json.dumps(mine))
        self.run_install("cursor")
        self.run_uninstall("cursor")
        with open(self.path(".cursor", "hooks.json"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertEqual(json.loads(text)["hooks"], mine["hooks"])
        self.assertNotIn("stackrangers", text)
        self.assertFalse(os.path.exists(self.path(".cursor", "hooks", "stackrangers")))
        self.assertTrue(os.path.isfile(self.path("AGENTS.md")))

    def test_uninstall_removes_shared_config_when_no_other_hooks_left(self):
        for target, config in (("codex", ".codex/hooks.json"), ("cursor", ".cursor/hooks.json")):
            with self.subTest(target=target):
                dest = os.path.join(self.dest, target)
                os.makedirs(dest)
                self.run_install(target, dest=dest)
                self.assertTrue(os.path.isfile(os.path.join(dest, config)))
                self.run_uninstall(target, dest=dest)
                self.assertFalse(os.path.exists(os.path.join(dest, config)))
                hooks = install.layout(target)["hooks"].split("/")
                self.assertFalse(os.path.exists(os.path.join(dest, *hooks)))
                self.assertTrue(os.path.isfile(os.path.join(dest, "AGENTS.md")))

    def test_uninstall_one_shared_target_keeps_skills_for_the_other(self):
        # Codex and Cursor share .agents/skills/: uninstalling one must not pull the
        # skills (or the gate) out from under the other, in either order.
        for first, second in (("codex", "cursor"), ("cursor", "codex")):
            with self.subTest(first=first, second=second):
                dest = os.path.join(self.dest, first + "-then-" + second)
                os.makedirs(dest)
                self.run_install(first, dest=dest)
                self.run_install(second, dest=dest)
                out = self.run_uninstall(first, dest=dest)
                self.assertIn("skills kept in .agents/skills/", out)
                self.assertIn(second + " still uses the shared skills", out)
                self.assertTrue(os.path.isfile(os.path.join(
                    dest, ".agents", "skills", "ranger-build", "SKILL.md")))
                self.assertTrue(os.path.isfile(os.path.join(
                    dest, ".agents", "skills", "spec-writing", "SKILL.md")))
                second_paths = install.layout(second)
                self.assertTrue(os.path.isdir(os.path.join(dest, second_paths["hooks"])))
                with open(os.path.join(dest, second_paths["hook_config"]),
                          encoding="utf-8") as handle:
                    second_config = handle.read()
                self.assertIn("stackrangers", second_config)
                self.assertIn("--agent " + second, second_config)
                first_paths = install.layout(first)
                self.assertFalse(os.path.exists(os.path.join(dest, first_paths["hooks"])))
                self.assertFalse(os.path.exists(os.path.join(dest, first_paths["hook_config"])))
                self.assert_hook_denies(dest, second)   # the other target still works
                self.run_uninstall(second, dest=dest)   # last shared target: skills go now
                self.assertFalse(os.path.exists(os.path.join(
                    dest, ".agents", "skills", "ranger-build")))
                self.assertFalse(os.path.exists(os.path.join(
                    dest, ".agents", "skills", "spec-writing")))

    def test_uninstall_keeps_a_user_owned_methodology_skill(self):
        # METHODOLOGY_SKILLS are generic names: a folder is removed only when install()
        # provably wrote it (the marker), never by name alone.
        self.run_install("copilot")
        self.assertTrue(os.path.isfile(self.path(
            ".github", "skills", "spec-writing", install.SKILL_MARKER)))
        shutil.rmtree(self.path(".github", "skills", "spec-writing"))
        mine = "---\nname: spec-writing\ndescription: My own notes\n---\n\nMine.\n"
        self.write_file(self.path(".github", "skills", "spec-writing", "SKILL.md"), mine)
        self.write_file(self.path(".github", "skills", "spec-writing", "notes.md"), "mine\n")
        out = self.run_uninstall("copilot")
        self.assertIn("kept skill folders not written by StackRangers", out)
        self.assertIn("spec-writing", out)
        self.assertFalse(os.path.exists(self.path(".github", "skills", "ranger-build")))
        with open(self.path(".github", "skills", "spec-writing", "SKILL.md"),
                  encoding="utf-8") as handle:
            self.assertEqual(handle.read(), mine)
        self.assertTrue(os.path.isfile(self.path(".github", "skills", "spec-writing", "notes.md")))
        self.run_uninstall("copilot")   # again: still kept
        self.assertTrue(os.path.isfile(self.path(".github", "skills", "spec-writing", "SKILL.md")))
        # A user skill where StackRangers was never installed survives too.
        dest = os.path.join(self.dest, "fresh")
        os.makedirs(dest)
        self.write_file(os.path.join(dest, ".kiro", "skills", "retrospective", "SKILL.md"),
                        "name: retrospective\n\nMine.\n")
        self.run_uninstall("kiro", dest=dest)
        with open(os.path.join(dest, ".kiro", "skills", "retrospective", "SKILL.md"),
                  encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "name: retrospective\n\nMine.\n")

    def test_install_removes_skills_merged_into_commands(self):
        # 3.5.0 merged product-discovery, repo-standards and retrospective into commands.
        # Upgrading drops the copies an older install wrote, but never a user's own skill.
        skills = self.path(".github", "skills")
        for name in install.RETIRED_SKILLS:
            self.write_file(os.path.join(skills, name, "SKILL.md"), "name: %s\n" % name)
            self.write_file(os.path.join(skills, name, install.SKILL_MARKER),
                            install._skill_marker_text(name))
        self.write_file(self.path(".kiro", "skills", "retrospective", "SKILL.md"), "Mine.\n")
        out = self.run_install("copilot")
        for name in install.RETIRED_SKILLS:
            self.assertFalse(os.path.exists(os.path.join(skills, name)), name)
            self.assertIn(name, out)
        self.assertTrue(os.path.isfile(os.path.join(skills, "ranger-retro", "SKILL.md")))
        self.assertTrue(os.path.isfile(os.path.join(
            skills, "ranger-repo-setup", "resources", "standard.md")))
        self.run_install("kiro")
        self.assertTrue(os.path.isfile(self.path(".kiro", "skills", "retrospective", "SKILL.md")))

    def test_each_capability_ships_once(self):
        # No methodology skill may duplicate a command (the 3.5.0 merge), and the repo
        # auditor must point at the standard's one copy.
        self.assertFalse(set(install.RETIRED_SKILLS) & set(os.listdir(
            os.path.join(ROOT, "claude", "skills"))))
        with open(os.path.join(ROOT, "claude", "agents", "ranger-repo-auditor.md"),
                  encoding="utf-8") as handle:
            self.assertIn("skills/repo-setup/resources/standard.md", handle.read())
        self.run_install("copilot")
        with open(self.path(".github", "agents", "ranger-repo-auditor.agent.md"),
                  encoding="utf-8") as handle:
            self.assertIn("skills/ranger-repo-setup/resources/standard.md", handle.read())

    def test_uninstall_is_idempotent_and_needs_no_payload(self):
        self.assertIn("nothing StackRangers found", self.run_uninstall("copilot"))
        self.assertFalse(os.path.exists(self.path("AGENTS.md")))
        # A downloaded copy has no payload next to it: uninstall must not fetch one.
        script = self.path("tools", "install.py")
        os.makedirs(os.path.dirname(script))
        shutil.copy(INSTALL, script)
        self.assertIn("nothing StackRangers found", self.run_uninstall("cursor", script=script))
        self.run_install("copilot")
        self.run_uninstall("copilot")
        self.assertIn("nothing StackRangers found", self.run_uninstall("copilot"))

    def test_uninstall_leaves_an_unreadable_shared_config_alone(self):
        self.write_file(self.path(".codex", "hooks.json"), "[not json")
        self.write_file(self.path(".agents", "skills", "ranger-build", "SKILL.md"),
                        "name: ranger-build\n")
        result = subprocess.run([sys.executable, INSTALL, "--uninstall", "--target", "codex",
                                 "--dest", self.dest], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Nothing was changed", result.stdout)
        with open(self.path(".codex", "hooks.json"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "[not json")
        self.assertTrue(os.path.isfile(self.path(".agents", "skills", "ranger-build", "SKILL.md")))

    def test_methodology_skills_match_the_payload(self):
        payload = set(os.listdir(os.path.join(ROOT, "claude", "skills")))
        self.assertEqual(set(install.METHODOLOGY_SKILLS) | set(install.COMMAND_SKILLS), payload)
        self.assertFalse(set(install.METHODOLOGY_SKILLS) & set(install.COMMAND_SKILLS))

    def test_command_skills_get_the_ranger_prefix(self):
        self.run_install("cursor")
        root = self.path(".agents", "skills")
        for name in install.COMMAND_SKILLS:
            if name == "setup":
                self.assertFalse(os.path.exists(os.path.join(root, "setup")))
                self.assertFalse(os.path.exists(os.path.join(root, "ranger-setup")))
                continue
            self.assertFalse(os.path.exists(os.path.join(root, name)), name)
            with open(os.path.join(root, "ranger-" + name, "SKILL.md"), encoding="utf-8") as handle:
                text = handle.read()
            self.assertRegex(text, r"(?m)^name: ranger-" + re.escape(name) + "$")
            self.assertNotIn("/ranger:", text)

    def test_unmerge_config_keeps_other_tools_hooks(self):
        existing = {"version": 1, "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [
                {"command": "./.cursor/hooks/stackrangers/run-hook.cmd gate-guard.py"},
                {"command": "./audit.sh"}]}],
            "beforeShellExecution": [{"command": "./.cursor/hooks/stackrangers/run-hook.cmd"}],
            "stop": [{"command": "./notify.sh"}]}}
        cleaned = install.unmerge_config(existing)
        self.assertEqual(cleaned["version"], 1)
        self.assertEqual(cleaned["hooks"]["PreToolUse"][0]["hooks"], [{"command": "./audit.sh"}])
        self.assertNotIn("beforeShellExecution", cleaned["hooks"])
        self.assertEqual(cleaned["hooks"]["stop"], [{"command": "./notify.sh"}])
        self.assertEqual(len(existing["hooks"]["beforeShellExecution"]), 1)   # input untouched

    def test_rewrite(self):
        self.assertEqual(install.rewrite("bash .claude/hooks/py.sh .claude/skills/x", "kiro"),
                         "bash .kiro/hooks/stackrangers/py.sh .kiro/skills/x")


if __name__ == "__main__":
    unittest.main()
