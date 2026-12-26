"""Tests for claude/skills/architecture/scripts/architecture.py (stdlib unittest): the imports it
reads per language, the rules, the baseline that only shrinks, and a change that loosens the rules."""

import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPT = os.path.join(ROOT, "claude", "skills", "architecture", "scripts", "architecture.py")
TEMPLATE = os.path.join(ROOT, "claude", "skills", "architecture", "resources", "architecture-template.md")
MODULE = runpy.run_path(SCRIPT)

RULES = {"layers": {"domain": {"paths": ["src/domain/**"], "may_use": [], "forbid": ["sqlalchemy", "requests"]},
                    "application": {"paths": ["src/application/**"], "may_use": ["domain"]},
                    "infrastructure": {"paths": ["src/infrastructure/**"], "may_use": ["domain", "application"]},
                    "web": {"paths": ["src/web/**"], "may_use": ["application", "domain"]}},
         "no_cycles": True, "unmapped": "error"}
CLEAN = {
    "src/domain/order.py": "from decimal import Decimal\n\n\nclass Order:\n    total = Decimal(0)\n",
    "src/application/place_order.py": "from src.domain.order import Order\n",
    "src/infrastructure/orders_db.py": "import sqlalchemy\nfrom src.application import place_order\nfrom ..domain.order import Order\n",
    "src/web/orders.py": "from src.application.place_order import Order\n",
    "tests/test_order.py": "from src.infrastructure.orders_db import Order\nfrom src.domain.order import Order as O\n",
}


def document(rules):
    return "# Architecture\n\n```json rules\n" + json.dumps(rules, indent=2) + "\n```\n"


def imports_of(files):
    """{(file, name): targets} for the given sources."""
    configs = {p: t for p, t in files.items() if os.path.basename(p) in ("go.mod", "package.json", "tsconfig.json")}
    code = {p: t for p, t in files.items() if p not in configs}
    return {(i.file, i.name): i.targets for i in MODULE["Imports"](code, configs).found}


class Case(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)

    def write(self, files):
        for path, text in files.items():
            full = os.path.join(self.root, *path.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)

    def git(self, *args):
        return subprocess.run(["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@example.com",
                               "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self):
        if not os.path.isdir(os.path.join(self.root, ".git")):
            self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        return self.git("rev-parse", "HEAD")

    def run_it(self, *args):
        run = subprocess.run([sys.executable, SCRIPT, args[0], "--root", self.root, *args[1:]],
                             capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(run.stderr, "")
        return run.returncode, run.stdout


class Check(Case):
    def setUp(self):
        super().setUp()
        self.write(dict(CLEAN, **{"docs/architecture.md": document(RULES)}))

    def test_code_that_follows_the_rules_passes(self):
        code, out = self.run_it("check")
        self.assertEqual(code, 0, out)
        self.assertIn("ARCHITECTURE: follows its rules", out)

    def test_shortcuts_are_found(self):
        planted = {
            "a database in the domain": ("src/domain/discount.py", "import sqlalchemy.orm\n", "domain may not use sqlalchemy"),
            "the domain reaches outward": ("src/domain/discount.py", "from src.infrastructure import orders_db\n",
                                           "domain may not use infrastructure"),
            "a relative import": ("src/domain/discount.py", "from ..infrastructure.orders_db import Order\n",
                                  "domain may not use infrastructure"),
            "an import hidden in a function": ("src/domain/discount.py", "def f():\n    import requests\n",
                                               "src/domain/discount.py:2: domain may not use requests"),
            "the screen skips the use case": ("src/web/report.py", "from src.infrastructure import orders_db\n",
                                              "web may not use infrastructure"),
            "code with no home": ("src/helpers/misc.py", "import os\n", "in no layer"),
        }
        for name, (path, text, message) in planted.items():
            with self.subTest(name):
                self.write({path: text})
                code, out = self.run_it("check")
                self.assertEqual(code, 1, out)
                self.assertIn(message, out)
                os.remove(os.path.join(self.root, *path.split("/")))

    def test_circle(self):
        self.write({"src/web/a/x.py": "from src.web.b import y\n", "src/web/b/y.py": "from src.web.a import x\n"})
        code, out = self.run_it("check")
        self.assertEqual(code, 1)
        self.assertIn("src/web/a, src/web/b", out)

    def test_known_debt_only_shrinks(self):
        self.write({"src/domain/old.py": "import requests\n", "src/domain/older.py": "import sqlalchemy\n"})
        self.assertEqual(self.run_it("check")[0], 1)
        self.assertIn("2 accepted", self.run_it("baseline")[1])
        code, out = self.run_it("check")
        self.assertEqual(code, 0, out)
        self.assertIn("Known debt: 2", out)
        self.write({"src/domain/new.py": "import requests\n"})
        code, out = self.run_it("check")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("ERROR"), 1, out)
        code, out = self.run_it("baseline")
        self.assertEqual(code, 1)
        self.assertIn("1 new violations were NOT accepted", out)
        os.remove(os.path.join(self.root, "src", "domain", "new.py"))
        os.remove(os.path.join(self.root, "src", "domain", "old.py"))
        self.assertIn("1 listed but gone", self.run_it("check")[1])
        self.assertIn("1 accepted (was 2)", self.run_it("baseline")[1])

    def test_a_circle_that_shrinks_is_the_same_debt(self):
        ring = {"src/web/a/x.py": "from src.web.b import y\nfrom src.web.c import z\n",
                "src/web/b/y.py": "from src.web.a import x\n", "src/web/c/z.py": "from src.web.a import x\n"}
        self.write(ring)
        self.run_it("baseline")
        self.write({"src/web/c/z.py": "import os\n"})
        code, out = self.run_it("check")
        self.assertEqual(code, 0, out)

    def test_loosening_the_rules_is_reported(self):
        base = self.commit()
        loose = json.loads(json.dumps(RULES))
        loose["layers"]["domain"]["forbid"] = []
        shortcut = {"src/domain/new.py": "import requests\n"}
        self.write(dict(shortcut, **{"docs/architecture.md": document(loose)}))
        self.assertEqual(self.run_it("check")[0], 0)
        code, out = self.run_it("check", "--base", base)
        self.assertEqual(code, 1)
        self.assertIn("LOOSENED src/domain/new.py:1: domain may not use requests", out)
        # So is hiding it in the baseline, or deleting the rules.
        self.write({"docs/architecture.md": document(RULES)})
        self.run_it("baseline")
        self.assertIn("LOOSENED", self.run_it("check", "--base", base)[1])
        os.remove(os.path.join(self.root, "docs", "architecture.md"))
        code, out = self.run_it("check", "--base", base)
        self.assertEqual(code, 1)
        self.assertIn("this change removes them", out)

    def test_reads_a_commit_without_a_checkout(self):
        base = self.commit()
        self.git("checkout", "-q", "-b", "topic")
        self.write({"src/domain/new.py": "import requests\n"})
        head = self.commit()
        self.git("checkout", "-q", base)
        self.assertEqual(self.run_it("check")[0], 0)
        code, out = self.run_it("check", "--ref", head, "--base", base)
        self.assertEqual(code, 1)
        self.assertIn("src/domain/new.py:1", out)

    def test_never_passes_what_it_could_not_check(self):
        broken = {
            "not JSON": "```json rules\n{\n```\n",
            "two blocks": document(RULES) + document(RULES),
            "a layer that does not exist": document({"layers": {"a": {"paths": ["src/**"], "may_use": ["b"]}}}),
            "a misspelled rule": document({"layers": {"a": {"paths": ["src/**"]}}, "nocycles": True}),
            "a misspelled key": document({"layers": {"a": {"paths": ["src/**"], "mayuse": []}}}),
            "no imports to test": document({"layers": {"a": {"paths": ["src/**"]}}, "ignore": ["src/**"]}),
        }
        for name, text in broken.items():
            with self.subTest(name):
                self.write({"docs/architecture.md": text})
                code, out = self.run_it("check")
                self.assertEqual(code, 2, out)
                self.assertIn("CANNOT CHECK", out)
        self.write({"docs/architecture.md": "# Architecture\n"})
        self.assertEqual(self.run_it("check")[0], 3)
        self.write({"docs/architecture.md": document(RULES), "docs/architecture-baseline.json": "[]"})
        self.assertEqual(self.run_it("check")[0], 2)
        self.assertEqual(self.run_it("check", "--ref=--output=x")[0], 2)

    def test_a_layer_that_matches_nothing_and_languages_not_read_are_said(self):
        rules = json.loads(json.dumps(RULES))
        rules["layers"]["jobs"] = {"paths": ["src/jobz/**"]}
        self.write({"docs/architecture.md": document(rules), "src/web/view.swift": "import UIKit\n"})
        code, out = self.run_it("check")
        self.assertEqual(code, 0, out)
        self.assertIn("layer jobs matches no file", out)
        self.assertIn("Imports NOT read in: 1 Swift", out)


class Languages(unittest.TestCase):
    def test_python(self):
        got = imports_of({
            "app/models/user.py": "", "app/models/__init__.py": "", "app/__init__.py": "",
            "app/views.py": "from app.models import user\nfrom .models.user import User\nfrom django.db import models\n",
            "old/print.py": "print 'python 2'\nimport os, legacy_db\n", "old/legacy_db.py": "",
            "scripts/run.py": '"""\nimport fake\n"""\nimport app.views\n'})
        self.assertEqual(got[("app/views.py", "app.models.user")], ["app/models/user.py"])
        self.assertEqual(got[("app/views.py", ".models.user.User")], ["app/models/user.py"])
        self.assertEqual(got[("app/views.py", "django.db.models")], [])
        self.assertEqual(got[("old/print.py", "legacy_db")], ["old/legacy_db.py"])
        self.assertEqual(got[("scripts/run.py", "app.views")], ["app/views.py"])
        self.assertNotIn(("scripts/run.py", "fake"), got)

    def test_javascript(self):
        got = imports_of({
            "tsconfig.json": '{ // paths\n "compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["src/*"],}} }',
            "packages/core/package.json": '{"name": "@acme/core"}', "packages/core/src/index.ts": "",
            "src/db/pool.ts": "", "src/ui/index.tsx": "", "src/lib.vue": "",
            "src/page.tsx": ("import React, {\n  useState, // state\n} from 'react'\nimport type { P } from '@/db/pool'\n"
                             "// import x from './gone'\nconst q = `select * from \"users\"`\nexport * from './ui'\n"
                             "const m = await import('./lib.vue')\nimport '@acme/core'\nconst f = require('node:fs')\n"
                             "import p from './db/pool.js'\n")})
        page = {name: targets for (path, name), targets in got.items() if path == "src/page.tsx"}
        self.assertEqual(page, {"react": [], "@/db/pool": ["src/db/pool.ts"], "./ui": ["src/ui/index.tsx"],
                                "./lib.vue": ["src/lib.vue"], "@acme/core": ["packages/core/src/index.ts"],
                                "fs": [], "./db/pool.js": ["src/db/pool.ts"]})

    def test_java_kotlin_csharp_go(self):
        got = imports_of({
            "src/a/Order.java": "package shop.a;\nimport shop.b.Repo;\nimport static shop.b.Repo.find;\nimport java.sql.*;\n",
            "src/b/Repo.java": "package shop.b;\n", "src/c/Use.kt": "package shop.c\nimport shop.b.Repo\n",
            "Web/Page.cs": "using System;\nusing Shop.Data;\nnamespace Shop.Web;\nclass P { void M() { using (var x = y) {} } }\n",
            "Data/Db.cs": "namespace Shop.Data { }\n",
            "go.mod": "module example.com/shop\n", "main.go": 'package main\nimport (\n\t"fmt"\n\tdb "example.com/shop/internal/db"\n)\n',
            "internal/db/db.go": "package db\n"})
        self.assertEqual(got[("src/a/Order.java", "shop.b.Repo")], ["src/b/Repo.java"])
        self.assertEqual(got[("src/a/Order.java", "shop.b.Repo.find")], ["src/b/Repo.java"])
        self.assertEqual(got[("src/a/Order.java", "java.sql")], [])
        self.assertEqual(got[("src/c/Use.kt", "shop.b.Repo")], ["src/b/Repo.java"])
        self.assertEqual(got[("Web/Page.cs", "Shop.Data")], ["Data/Db.cs"])
        self.assertEqual(got[("Web/Page.cs", "System")], [])
        self.assertEqual(got[("main.go", "example.com/shop/internal/db")], ["internal/db/db.go"])
        self.assertEqual(got[("main.go", "fmt")], [])

    def test_php_ruby_c_cobol(self):
        got = imports_of({
            "app/Http/C.php": "<?php\nnamespace App\\Http;\nuse App\\Domain\\{Order, Item as I};\nrequire_once 'lib/db.php';\n",
            "app/Domain/Order.php": "<?php\nnamespace App\\Domain;\n", "lib/db.php": "<?php\n",
            "lib/a.rb": "require_relative 'b'\nrequire 'json'\n", "lib/b.rb": "",
            "src/m.c": '#include <stdio.h>\n#include "util.h"\n', "include/util.h": "",
            "cbl/PAY.cbl": "      * CALL 'GONE'\n           CALL 'TAXCALC' USING X.\n           COPY CUSTREC.\n",
            "cbl/TAXCALC.cbl": "", "copy/custrec.cpy": ""})
        self.assertEqual(got[("app/Http/C.php", "App\\Domain\\Order")], ["app/Domain/Order.php"])
        self.assertEqual(got[("app/Http/C.php", "App\\Domain\\Item")], [])
        self.assertEqual(got[("app/Http/C.php", "lib/db.php")], ["lib/db.php"])
        self.assertEqual(got[("lib/a.rb", "b")], ["lib/b.rb"])
        self.assertEqual(got[("src/m.c", "util.h")], ["include/util.h"])
        self.assertEqual(got[("cbl/PAY.cbl", "TAXCALC")], ["cbl/TAXCALC.cbl"])
        self.assertEqual(got[("cbl/PAY.cbl", "CUSTREC")], ["copy/custrec.cpy"])
        self.assertNotIn(("cbl/PAY.cbl", "GONE"), got)

    def test_a_namespace_in_two_layers_is_not_a_violation(self):
        rules = MODULE["Rules"](document({"layers": {"web": {"paths": ["web/**"], "may_use": ["core"]},
                                                     "core": {"paths": ["core/**"]}, "data": {"paths": ["data/**"]}}}))

        class Source:
            files = {"web/p.cs": "using Shop.Shared;\nusing Shop.Data;\n", "core/a.cs": "namespace Shop.Shared;\n",
                     "data/a.cs": "namespace Shop.Shared;\n", "data/b.cs": "namespace Shop.Data;\n"}
            paths = sorted(files)

            def read(self, paths):
                return {p: self.files[p] for p in paths}
        found = MODULE["violations"](MODULE["Project"](Source()), rules)[0]
        self.assertEqual([v.key for v in found], [("layer", "web/p.cs", "data/b.cs")])


class Scan(Case):
    def test_facts(self):
        self.write(dict(CLEAN, **{"src/web/admin.py": 'q = "select id from orders where x = 1"\n'}))
        self.commit()
        self.write({"src/web/orders.py": CLEAN["src/web/orders.py"] + "x = 1\n"})
        self.commit()
        code, out = self.run_it("scan", "--json")
        self.assertEqual(code, 0)
        facts = json.loads(out)
        self.assertEqual(facts["sql"], [{"file": "src/web/admin.py:1", "statements": 1}])
        self.assertEqual(facts["changes_most"][0], {"file": "src/web/orders.py", "commits": 2, "lines": 3})
        self.assertEqual(facts["modules"]["src/web"]["uses"], {"src/application": 1})
        self.assertFalse(facts["modules"]["src/web"]["imported_by_tests"])
        self.assertTrue(facts["modules"]["src/domain"]["imported_by_tests"])
        code, text = self.run_it("scan")
        self.assertEqual(code, 0)
        for title in ("Languages", "Modules, largest first", "Files with SQL", "Changes most", "is not seen): src/application, src/web"):
            self.assertIn(title, text)

    def test_imports_that_point_to_no_file(self):
        self.write({"src/a.js": ("import x from './gone.js'\nimport y from './b'\nimport './style.css'\nimport z from './data.json'\n"
                                 "import q from '../prompts/rules.js'\nimport react from 'react'\nimport w from './b.js?worker'\n"),
                    "src/b.js": "", "prompts/domain/rules.js": "",
                    "tests/a.test.js": "import x from './missing.js'\n",
                    "pkg/__init__.py": "", "pkg/m.py": "from . import name\nfrom .gone.deep import f\nfrom .n import g\n", "pkg/n.py": ""})
        facts = json.loads(self.run_it("scan", "--json")[1])
        self.assertEqual(facts["broken_imports"], [{"file": "pkg/m.py:2", "import": ".gone.deep.f"},
                                                   {"file": "src/a.js:1", "import": "./gone.js"},
                                                   {"file": "src/a.js:5", "import": "../prompts/rules.js"}])
        self.assertIn("src/a.js:5 imports ../prompts/rules.js", self.run_it("scan")[1])

    def test_works_without_git_and_on_an_empty_project(self):
        self.assertEqual(self.run_it("scan")[0], 0)
        self.write(CLEAN)
        self.assertIn("src/domain", self.run_it("scan")[1])

    def test_a_link_out_of_the_project_is_not_read(self):
        outside = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, outside, ignore_errors=True)
        with open(os.path.join(outside, "secret.py"), "w") as handle:
            handle.write("import top_secret_package\n")
        self.write({"a.py": "import os\n"})
        try:
            os.symlink(os.path.join(outside, "secret.py"), os.path.join(self.root, "b.py"))
        except OSError:
            self.skipTest("links need a permission on this system")
        self.assertNotIn("top_secret_package", self.run_it("scan")[1])


class Contract(unittest.TestCase):
    def test_stdlib_only(self):
        with open(SCRIPT, encoding="utf-8") as handle:
            names = set(re.findall(r"(?m)^(?:import|from) (\w+)", handle.read()))
        self.assertLessEqual(names, {"argparse", "ast", "collections", "json", "os", "posixpath", "re", "subprocess", "sys"})

    def test_the_template_has_valid_rules(self):
        with open(TEMPLATE, encoding="utf-8") as handle:
            rules = MODULE["Rules"](handle.read())
        self.assertIn("domain", rules.layers)


if __name__ == "__main__":
    unittest.main()
