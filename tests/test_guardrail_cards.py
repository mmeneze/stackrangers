# Guardrail cards (docs/guardrails): each decision and each known limit a card states is pinned here.
import importlib.util, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_gate_guard as tg

_spec = importlib.util.spec_from_file_location("stop_guard", os.path.join(HERE, "..", "claude", "hooks", "stop-guard.py"))
sg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sg)

# Deploy card: policy rules that had no test of their own.
DEPLOY_RULES = [
    ('ask', 'render deploy'), ('ask', 'fly deploy'), ('ask', 'flyctl deploy'), ('ask', 'vercel --prod'),
    ('ask', 'wrangler deploy'), ('ask', 'firebase deploy'), ('ask', 'netlify deploy --prod'),
    ('ask', 'railway up'), ('ask', 'kamal deploy'), ('ask', 'az webapp deploy --src-path app.zip'),
    ('ask', 'heroku releases:rollback v12'), ('ask', 'git push heroku main'),
    ('ask', 'twine upload dist/*'), ('ask', 'gem push app.gem'), ('ask', 'gh workflow run deploy.yml'),
    ('ask', 'git push -f origin feat'), ('ask', 'git push --force-with-lease origin feat'),
    ('ask', 'git push origin +feat'), ('ask', 'git push origin :feat'), ('ask', 'git push origin --delete feat'),
    ('ask', 'git push --mirror origin'), ('ask', 'git push --all origin'),
    ('allow', 'vercel'), ('allow', 'netlify deploy'),
]
# Deploy card: known limits, pinned as they behave today. If one changes, update the card too.
DEPLOY_LIMITS = [
    ('allow', 'npm run deploy'), ('allow', 'make deploy'), ('allow', './deploy.sh'), ('allow', 'ssh prod ./deploy.sh'),
    ('allow', 'git push origin develop'), ('allow', 'git push origin release/1.0'),
    ('allow', 'docker push example/app:latest'), ('allow', 'aws s3 sync dist s3://site'),
    ('ask', 'npm publish --dry-run'), ('allow', 'pnpm publish --dry-run'),
]


class DeployCard(unittest.TestCase):
    def test_rules(self):
        for expected, command in DEPLOY_RULES:
            with self.subTest(command=command):
                self.assertEqual(tg.decision(command), expected)

    def test_known_limits(self):
        for expected, command in DEPLOY_LIMITS:
            with self.subTest(command=command):
                self.assertEqual(tg.decision(command), expected)


# Stop-guard card: known limits, pinned as they behave today.
class StopGuardCardLimits(unittest.TestCase):
    def runs(self, command):
        return any(sg.is_test(s) for s in sg.segments(command))

    def test_any_test_command_counts(self):
        for command in ("pytest -k no_such_test", "pytest tests/test_other.py", "pytest -h"):
            with self.subTest(command=command):
                self.assertTrue(self.runs(command))

    def test_edits_it_does_not_see(self):
        for command in ("cp new.py src/app.py", "mv tmp.py src/app.py", "patch -p1 < fix.diff", "git apply fix.diff",
                        "git checkout other -- src/app.py", "curl -o src/app.py https://example.com/app.py",
                        "python -c \"open('src/app.py','w')\""):
            with self.subTest(command=command):
                self.assertEqual([p for k, p in sg.shell_events(command, "/w") if k == "edit"], [])


if __name__ == "__main__":
    unittest.main()
