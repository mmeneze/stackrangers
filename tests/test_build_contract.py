"""Observable contracts for the build loop and plugin guard."""

from pathlib import Path
import unittest
import runpy

from test_gate_guard import decision


class BuildContract(unittest.TestCase):
    def test_verbatim_spec_can_contain_fenced_examples(self):
        script = Path(__file__).resolve().parents[1] / "claude/skills/spec-writing/scripts/validate_specs.py"
        strip = runpy.run_path(str(script))["strip_fences"]
        source = ["````text", "```py", "example", "```", "- [ ] AC-1: original", "````"]
        self.assertEqual(strip(source + ["## Acceptance criteria"]), [""] * 6 + ["## Acceptance criteria"])

    def test_build_routes_and_stop(self):
        skills = Path(__file__).resolve().parents[1] / "claude" / "skills"
        build = (skills / "build" / "SKILL.md").read_text(encoding="utf-8")
        triage, loop = build.split("## Loop", 1)
        self.assertIn("Size: M —", triage)
        self.assertIn("| Explore | direct reads | foreground | foreground |", triage)
        self.assertIn("| Code review | combined once | combined once | dedicated |", triage)
        self.assertTrue((skills / "build" / "reviewers" / "combined.md").is_file())
        stop = loop.split("## Stop", 1)[1]
        for marker in ("How the team reasoned", "12 lines", "120 characters"):
            self.assertIn(marker, stop)
        for skill in ("build", "spec-writing"):
            text = (skills / skill / "SKILL.md").read_text(encoding="utf-8")
            script = "/skills/spec-writing/scripts/validate_specs.py"
            self.assertLess(text.index('${CLAUDE_PLUGIN_ROOT}' + script), text.index(".claude" + script))

    def test_light_mode(self):
        skills = Path(__file__).resolve().parents[1] / "claude" / "skills"
        build = (skills / "build" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("argument-hint: \"[--light|--full]", build)
        light = build.split("## Light mode", 1)[1].split("\n## ", 1)[0]
        for marker in ("S and M run light by default", "reuses an existing auth check or scope", "`--light`", "`--full`", "never run",
                       "No spec file", "No subagents, except one reviewer for M", "One review",
                       "one independent reviewer", "Not fixed",
                       "Final gate (mandatory)", "never deploys", "Escalate", "15 turns",
                       "How the team reasoned"):
            self.assertIn(marker, light)
        for trigger in ("L,", "auth", "secrets", "payments", "migrations", "deploys"):
            self.assertIn(trigger, light)
        self.assertIn("Mode: light", build.split("## Light mode", 1)[0])
        self.assertIn("Light mode stops at its own report", build.split("## Stop", 1)[1])

    def test_findings_are_judged_against_the_request(self):
        root = Path(__file__).resolve().parents[1] / "claude"
        build = (root / "skills/build/SKILL.md").read_text(encoding="utf-8")
        rules = build.split("## Findings against the request", 1)[1].split("\n## ", 1)[0]
        for marker in ("in every mode and size", "**BLOCKER**", "Never declare GO with a known violation",
                       "**Not fixed** list", "or `none`", "must not break another rule"):
            self.assertIn(marker, rules)
        review = build.split("## Independent review", 1)[1].split("\n## ", 1)[0]
        for marker in ("One foreground", "`review.diff`", "`request.md`", "reviewers/combined.md", "no agents"):
            self.assertIn(marker, review)
        self.assertIn("**Not fixed**", build.split("## Stop", 1)[1])
        ready = "Reviews: <verdicts; no open BLOCKER; findings not fixed: n>"
        self.assertIn(ready, build)
        self.assertIn(ready, (root / "skills/release-readiness/SKILL.md").read_text(encoding="utf-8"))
        for path in ("skills/build/reviewers/combined.md", "agents/ranger-code-reviewer.md",
                     "agents/ranger-security-auditor.md"):
            with self.subTest(path=path):
                text = (root / path).read_text(encoding="utf-8")
                for marker in ("prohibition and criterion", "concrete", "BLOCKER, however small", "Quote the rule"):
                    self.assertIn(marker, text.replace("\n  ", " "))

    def test_validator_runs_through_the_python_launcher(self):
        skills = Path(__file__).resolve().parents[1] / "claude" / "skills"
        for skill in ("build", "spec-writing", "daily-check"):
            with self.subTest(skill=skill):
                text = (skills / skill / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn('bash "${CLAUDE_PLUGIN_ROOT}/hooks/py.sh"', text)
                self.assertIn("bash .claude/hooks/py.sh .claude/skills/spec-writing", text)
                self.assertNotIn("python3 .claude/skills", text)

    def test_shell_variables_and_mixed_commands(self):
        for root in ("${CLAUDE_PLUGIN_ROOT}", "$CLAUDE_PLUGIN_ROOT", "$env:CLAUDE_PLUGIN_ROOT"):
            with self.subTest(root=root):
                run = f'python "{root}/skills/spec-writing/scripts/validate_specs.py"'
                self.assertEqual(decision(run), "allow")
                self.assertEqual(decision(run + f' && echo x >> "{root}/hooks/x"'), "deny")
                self.assertEqual(decision(run + ' && git push origin main'), "ask")
                self.assertEqual(decision(f'cp "{root}/a" ./copy'), "allow")
                self.assertEqual(decision(f'cp foo "{root}"/settings.json'), "deny")
        self.assertEqual(decision('cp foo ".claude/hooks"/x'), "deny")

    def test_agent_report_is_last_and_compact(self):
        agents = sorted((Path(__file__).resolve().parents[1] / "claude" / "agents").glob("ranger-*.md"))
        self.assertTrue(agents)
        for agent in agents:
            with self.subTest(agent=agent.name):
                lines = agent.read_text(encoding="utf-8").strip().splitlines()
                if lines[-1].strip() == "```":
                    lines.pop()
                labels = ("VERDICT:", "REASONING:", "FINDINGS:", "COST:")
                self.assertEqual([line.split()[0] for line in lines[-6:]
                                  if line.startswith(labels)], list(labels))
                self.assertTrue(lines[-1].startswith("COST:"))

    def test_plugin_shell_access(self):
        for tool, root in (("Bash", "/opt/Ranger Plugin"),
                           ("PowerShell", r"C:\Program Files\Ranger"),
                           ("Bash", "/home/me/.claude/plugins/cache/ranger/3.2.0")):
            script = f'{root}/skills/spec-writing/scripts/validate_specs.py'
            hook = f'{root}/hooks/gate-guard.py'
            cases = [
                ("allow", f'python "{script}" --root . --spec x.md'),
                ("allow", f'cat "{hook}"'),
                ("deny", f'echo x > "{hook}"'),
                ("deny", f'python - <<EOF\nopen("{root}/hooks/x","w")\nEOF'),
                ("deny", f'cp foo "{root}/settings.json"'),
                ("deny", f'mv foo "{hook}"'),
                ("deny", f'rm "{hook}"'),
                ("deny", f'python "{script}" > ".claude/settings.json"'),
            ]
            for expected, command in cases:
                with self.subTest(tool=tool, command=command):
                    self.assertEqual(decision(command, tool=tool,
                                              env={"CLAUDE_PLUGIN_ROOT": root}), expected)

    def test_inline_code_stops_at_the_end_of_its_command(self):
        root = "/opt/Ranger Plugin"
        launch = f'V="{root}/skills/spec-writing/scripts/validate_specs.py"; H="{root}/hooks/py.sh"; bash "$H" "$V" --root .'
        edit = """node -e "
const fs=require('fs');const p='specs/004.md';let s=fs.readFileSync(p,'utf8');
s=s.replace('a: B-new','a B-new:');fs.writeFileSync(p,s);
" """
        cases = [
            ("allow", f'cd "/work/app" && {edit}&& {launch} 2>&1 | grep -E "004|SUMMARY"; sed -n 1,9p specs/004.md'),
            ("allow", "python -c 'open(\"a;b\",\"w\")'; cat \".claude/settings.json\""),
            # The same command, its arguments and glued quotes still count.
            ("deny", f'{edit}&& node -e "require(\'fs\').writeFileSync(\'{root}/hooks/x\',\'\')"'),
            ("deny", f'python -c "import sys; open(sys.argv[1],\'w\')" "{root}/hooks/x"'),
            ("deny", 'python -c "a=1; b=2 | 3; open(\'.claude/hooks/x\',\'w\')"'),
            ("deny", 'python -c "x=\\"a\\"; open(\'.claude/hooks/x\',\'w\')"'),
            ("deny", 'python -c "open(\'""".claude/hooks/x""\',\'w\')"'),
            ("deny", "python -c 'x=1; open(\"'\".claude/hooks/x\"'\",\"w\")'"),
            # A redirection such as 2>&1, &> or >| does not end the command.
            ("deny", 'python -c "import sys; open(sys.argv[1],\'w\')" 2>&1 ".claude/settings.json"'),
            ("deny", 'python3 -c "import sys,os; os.remove(sys.argv[1])" &>/dev/null .claude/hooks/x'),
            ("deny", f'node -e "require(\'fs\').writeFileSync(process.argv[1],\'\')" >|out 2>&1 "{root}/hooks/x"'),
            ("deny", "python -c 'import sys; open(sys.argv[1],\"w\")' >&2 \".claude/settings.json\""),
            ("allow", 'python -c "print(1)" 2>&1 | tee log.txt; cat ".claude/settings.json"'),
            # Repeated redirections must not hang the scan: a hook that times out lets the command run.
            ("ask", 'npm publish # python -c "x" ' + '>&' * 60),
            # With a substitution, quotes nest: the whole text counts, as before.
            ("deny", 'python -c "$(echo "x=1; open(\'.claude/hooks/x\',\'w\')")"'),
        ]
        for expected, command in cases:
            with self.subTest(command=command):
                self.assertEqual(decision(command, env={"CLAUDE_PLUGIN_ROOT": root}), expected)

    def test_native_edits_remain_blocked(self):
        root = "/opt/Ranger Plugin"
        for path in (f"{root}/hooks/x", ".claude/settings.json", ".claude/settings.local.json"):
            for tool in ("Write", "Edit"):
                with self.subTest(tool=tool, path=path):
                    self.assertEqual(decision("", tool=tool, tool_input={"file_path": path},
                                              env={"CLAUDE_PLUGIN_ROOT": root}), "deny")


class ArchitectureLenses(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1] / "claude"
    LENSES = "skills/architecture-design/resources/review-lenses.md"

    def test_lenses_cover_each_change_type_with_ids(self):
        text = (self.ROOT / self.LENSES).read_text(encoding="utf-8")
        for section in "ABCDEFGHIJ":
            self.assertRegex(text, rf"(?m)^## {section}\. ", section)
        for lens in ("A1", "B3", "C5", "D3", "E1", "F1", "G3", "H1", "I4"):
            self.assertIn(f"**{lens} ", text)
        self.assertIn("## Sources", text)
        self.assertLess(len(text), 16000)

    def test_architect_reads_the_lenses_by_change_type(self):
        agent = (self.ROOT / "agents" / "ranger-architect-reviewer.md").read_text(encoding="utf-8")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/" + self.LENSES, agent)
        self.assertIn(".claude/" + self.LENSES, agent)
        self.assertLess(agent.index("${CLAUDE_PLUGIN_ROOT}/" + self.LENSES), agent.index(".claude/" + self.LENSES))
        self.assertIn("cite the lens id", agent)
        self.assertIn("Never search the project", agent)
        self.assertNotIn("**/architecture-design", agent)
