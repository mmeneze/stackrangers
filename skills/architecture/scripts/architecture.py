#!/usr/bin/env python3
"""
architecture.py: measures a project's structure and checks it against docs/architecture.md.

Standard library only, Python 3.8+. It reads source as text and git history. It never runs,
imports or builds the project, so it is safe on code you do not trust.

  architecture.py scan     [--root DIR] [--ref COMMIT] [--depth N] [--json]
      Facts for writing the document: languages, modules and who uses whom, cycles, broken imports, files that
      change most, entry points, SQL, outside packages, modules no test imports.
  architecture.py check    [--root DIR] [--ref COMMIT] [--base COMMIT]
      Checks the imports against the rules in docs/architecture.md. With --base it also says what
      the change allows that the base did not (LOOSENED).
  architecture.py baseline [--root DIR] [--accept]
      Records today's violations as known debt, so only new ones fail. When a baseline exists it
      only shrinks; --accept lets it grow, which is a person's decision.

The rules are one fenced block, opened with ```json rules, in docs/architecture.md:

  {"layers": {"domain": {"paths": ["src/domain/**"], "may_use": [], "forbid": ["sqlalchemy"]},
              "web":    {"paths": ["src/web/**"], "may_use": ["domain"]}},
   "no_cycles": true, "unmapped": "warn", "ignore": ["scripts/**"]}

  paths     globs; a file belongs to the first layer that matches it
  may_use   the other layers it may import from (same layer is always fine)
  forbid    outside packages it may not import, by prefix ("django.db" also covers django.db.models)
  no_cycles folders may not import each other in a circle
  unmapped  a code file in no layer: "error", "warn" (default) or "off"
  ignore    globs left out. Test files are always left out.

Exit codes of check: 0 follows the rules, 1 does not, 2 could not check, 3 there are no rules yet.

It reads the imports written in the source. It does not see reflection, dependency injection by
name, framework autoloading or calls over the network, and it says which languages it only counted.
"""

import argparse
import ast
import json
import os
import posixpath
import re
import subprocess
import sys
from collections import Counter, defaultdict

DOC = "docs/architecture.md"
BASELINE = "docs/architecture-baseline.json"
MAX_BYTES = 1_000_000
SHOWN = 60

JS = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte")
# Languages whose imports are read.
READ = {".py": "Python", ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".go": "Go", ".php": "PHP",
        ".rb": "Ruby", ".cbl": "COBOL", ".cob": "COBOL", ".cpy": "COBOL"}
READ.update({ext: "JavaScript/TypeScript" for ext in JS})
READ.update({ext: "C/C++" for ext in (".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh")})
# Languages that are only counted.
COUNTED = {".rs": "Rust", ".swift": "Swift", ".dart": "Dart", ".scala": "Scala", ".vb": "Visual Basic",
           ".bas": "Visual Basic", ".frm": "Visual Basic", ".cls": "Visual Basic", ".pas": "Delphi/Pascal",
           ".pl": "Perl", ".pm": "Perl", ".ex": "Elixir", ".exs": "Elixir", ".clj": "Clojure", ".lua": "Lua",
           ".jsp": "JSP", ".asp": "ASP", ".aspx": "ASP.NET", ".cshtml": "Razor", ".erb": "ERB",
           ".sql": "SQL", ".pks": "PL/SQL", ".pkb": "PL/SQL", ".abap": "ABAP", ".rpg": "RPG",
           ".rpgle": "RPG", ".groovy": "Groovy", ".sh": "Shell", ".ps1": "PowerShell"}

SKIP_DIR = re.compile(r"(?:^|/)(?:node_modules|vendor|third_party|bower_components|\.git|\.venv|venv|"
                      r"__pycache__|site-packages|\.next|\.nuxt)/")
WALK_SKIP = {"dist", "build", "target", "bin", "obj", "out", "coverage"}
GENERATED = re.compile(r"\.min\.js$|\.bundle\.js$|\.designer\.cs$|\.g\.cs$|_pb2(?:_grpc)?\.py$|\.pb\.go$|\.d\.ts$", re.I)
TEST = re.compile(r"(?:^|/)(?:tests?|__tests__|specs?|e2e|cypress|testing)/|(?:^|/)(?:test_[^/]*|conftest)\.py$|"
                  r"[._-](?:test|spec)\.\w+$|_test\.(?:go|py|rb)$|_spec\.rb$|(?:^|/)[^/]*[a-z0-9](?:Test|Tests|IT)\.(?:java|kt|cs|php)$")
MANIFEST = re.compile(r"(?:^|/)(?:package\.json|pyproject\.toml|requirements[^/]*\.txt|setup\.py|pom\.xml|build\.gradle(?:\.kts)?|"
                      r"[^/]+\.(?:csproj|sln|tf)|go\.mod|composer\.json|Gemfile|Cargo\.toml|Dockerfile[^/]*|"
                      r"docker-compose[^/]*\.ya?ml|Procfile|Makefile|openapi\.\w+|serverless\.ya?ml)$")
ENTRY = re.compile(r"""^\s*if __name__ == ['"]__main__['"]|^func main\(|\bstatic\s+(?:async\s+)?(?:void|int|Task)\s+[Mm]ain\s*\(|"""
                   r"""^\s*fun main\(|\b(?:app|server)\.listen\(|\bcreateRoot\(|\bFastAPI\(|\bFlask\(__name__|"""
                   r"""WebApplication\.CreateBuilder|@SpringBootApplication|^\s*PROCEDURE DIVISION\b""", re.M)
SQL = re.compile(r"\bselect\s[^;]{1,300}?\sfrom\s|\binsert\s+into\s|\bupdate\s+[\w.\"`\[\]]{1,80}\s+set\s|\bdelete\s+from\s", re.I)


class CannotCheck(Exception):
    """Nothing may be concluded about the project."""


# ---------------------------------------------------------------- reading files

def git(root, *args, data=None):
    try:
        run = subprocess.run(["git", "-C", root, "-c", "core.quotePath=false", *args], input=data,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as error:
        raise CannotCheck(f"git is not available: {error}") from None
    if run.returncode:
        raise CannotCheck(f"git {args[0]} failed: {run.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return run.stdout


class WorkTree:
    """The files on disk: tracked and new ones, without what .gitignore leaves out."""

    def __init__(self, root):
        self.root = root
        try:
            out = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
            names = set(out.decode("utf-8", "replace").split("\0")) - {""}
            self.paths = sorted(name for name in names if os.path.isfile(os.path.join(root, name)))
        except CannotCheck:
            self.paths = sorted(self.walk())

    def walk(self):
        for folder, dirs, files in os.walk(self.root):
            dirs[:] = [d for d in dirs if d not in WALK_SKIP and not d.startswith(".")]
            for name in files:
                yield os.path.relpath(os.path.join(folder, name), self.root).replace(os.sep, "/")

    def read(self, paths):
        out = {}
        for path in paths:
            full = os.path.join(self.root, path)
            # A link could point outside the project.
            if os.path.islink(full) or not os.path.isfile(full) or os.path.getsize(full) > MAX_BYTES:
                continue
            with open(full, "rb") as handle:
                out[path] = decode(handle.read())
        return out


class Commit:
    """The files of one commit, read from git without a checkout."""

    def __init__(self, root, ref):
        if ref.startswith("-"):
            raise CannotCheck(f"not a commit: {ref}")
        self.root = root
        self.sha = git(root, "rev-parse", "--verify", ref + "^{commit}").decode().strip()
        self.blobs = {}
        for row in git(root, "ls-tree", "-r", "-l", "-z", self.sha).split(b"\0"):
            if not row:
                continue
            meta, _, path = row.partition(b"\t")
            mode, kind, sha, size = meta.split()
            if kind == b"blob" and mode != b"120000" and int(size) <= MAX_BYTES:
                self.blobs[path.decode("utf-8", "replace")] = sha
        self.paths = sorted(self.blobs)

    def read(self, paths):
        wanted = [p for p in paths if p in self.blobs]
        if not wanted:
            return {}
        data = git(self.root, "cat-file", "--batch", data=b"".join(self.blobs[p] + b"\n" for p in wanted))
        out, at = {}, 0
        for path in wanted:
            end = data.index(b"\n", at)
            size = int(data[at:end].split()[2])
            out[path] = decode(data[end + 1:end + 1 + size])
            at = end + size + 2
        return out


def decode(raw):
    return raw.decode("utf-8-sig", "replace").replace("\r\n", "\n")


def extension(path):
    return posixpath.splitext(path)[1].lower()


# ---------------------------------------------------------------- imports

class Import:
    """One import: `targets` are the project files it may mean; none means an outside package."""
    __slots__ = ("file", "line", "name", "targets")

    def __init__(self, file, line, name, targets):
        self.file, self.line, self.name, self.targets = file, line, name, targets

    def label(self):
        return self.targets[0] if len(self.targets) == 1 else self.name


def plain_comments_out(text):
    """Blanks comments that fill whole lines, and line comments without quotes; keeps line numbers."""
    text = re.sub(r"(?m)^[ \t]*/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
    return re.sub(r"(?m)^[ \t]*//.*$|[ \t]//[^\n'\"`]*$", "", text)


def matches(pattern, text):
    """(line, match) for each match; the line is where the last matched group starts."""
    for match in re.finditer(pattern, text):
        at = match.start(match.lastindex or 0)
        yield text.count("\n", 0, at) + 1, match


JS_IMPORT = re.compile(r"""\b(?:import|export)\b[\w$*{},\s]{0,5000}?\bfrom\s*['"]([^'"\n]+)['"]"""
                       r"""|\bimport\s*['"]([^'"\n]+)['"]|\b(?:require|import)\s*\(\s*['"]([^'"\n]+)['"]""")


class Imports:
    def __init__(self, texts, configs):
        self.files = set(texts)
        self.configs = configs
        self.folders = defaultdict(list)
        self.stems = defaultdict(list)       # lower-case file name without extension -> files
        self.names = defaultdict(list)       # package.Class, namespace -> files
        self.packages = defaultdict(list)    # Java/Kotlin package -> files
        for path in sorted(texts):
            self.folders[posixpath.dirname(path)].append(path)
            self.stems[posixpath.splitext(posixpath.basename(path))[0].lower()].append(path)
            self.declare(path, texts[path])
        self.python_roots = self.find_python_roots()
        self.go_modules, self.js_names, self.js_aliases = {}, {}, []
        for path, text in configs.items():
            self.read_config(path, text)
        self.found = [found for path in sorted(texts) for found in self.of_file(path, texts[path])]

    def declare(self, path, text):
        ext, stem = extension(path), posixpath.splitext(posixpath.basename(path))[0]
        if ext in (".java", ".kt"):
            match = re.search(r"(?m)^\s*package\s+([\w.]+)", text)
            if match:
                self.packages[match.group(1)].append(path)
                self.names[f"{match.group(1)}.{stem}"].append(path)
        elif ext == ".cs":
            for name in set(re.findall(r"(?m)^\s*namespace\s+([\w.]+)", text)):
                self.names[name].append(path)
        elif ext == ".php":
            match = re.search(r"(?m)^\s*(?:<\?php\s+)?namespace\s+([\w\\]+)\s*[;{]", text)
            if match:
                self.names[f"{match.group(1)}\\{stem}"].append(path)

    def find_python_roots(self):
        """top-level name -> folders that hold it (a root is a folder that is not a package)."""
        roots = defaultdict(set)
        for path in self.files:
            if not path.endswith(".py"):
                continue
            folder, name = posixpath.split(path)
            top = name[:-3]
            while top == "__init__" or posixpath.join(folder, "__init__.py") in self.files:
                folder, top = posixpath.split(folder)
                if not folder:
                    break
            roots[top].add(folder)
        return roots

    def read_config(self, path, text):
        folder, name = posixpath.split(path)
        if name == "go.mod":
            match = re.search(r"(?m)^module\s+(\S+)", text)
            if match:
                self.go_modules[match.group(1)] = folder
            return
        try:
            # tsconfig allows comments and trailing commas.
            loose = re.sub(r"(?m)^\s*//.*$|(?<=[,{\[\s])/\*[^*]*\*/|\s//[^\n\"]*$", "", text)
            data = json.loads(re.sub(r",(\s*[}\]])", r"\1", loose))
        except ValueError:
            return
        if not isinstance(data, dict):
            return
        if name == "package.json":
            if isinstance(data.get("name"), str) and folder:
                self.js_names[data["name"]] = folder
            return
        options = data.get("compilerOptions")
        options = options if isinstance(options, dict) else {}
        base = posixpath.normpath(posixpath.join(folder, str(options.get("baseUrl", "."))))
        paths = options.get("paths")
        for alias, places in (paths if isinstance(paths, dict) else {}).items():
            for place in places if isinstance(places, list) else []:
                self.js_aliases.append((folder, alias.rstrip("*"), alias.endswith("*"),
                                        posixpath.normpath(posixpath.join(base, str(place).rstrip("*")))))
        if "baseUrl" in options:
            self.js_aliases.append((folder, "", True, base))

    # -- one file

    def of_file(self, path, text):
        ext = extension(path)
        reader = {".py": self.python, ".java": self.jvm, ".kt": self.jvm, ".cs": self.csharp, ".go": self.go,
                  ".php": self.php, ".rb": self.ruby, ".cbl": self.cobol, ".cob": self.cobol,
                  ".cpy": self.cobol}.get(ext) or (self.javascript if ext in JS else self.c)
        seen = set()
        for line, name, targets in reader(path, text):
            targets = sorted(set(targets) - {path})
            if not name or (name, tuple(targets)) in seen:
                continue
            seen.add((name, tuple(targets)))
            yield Import(path, line, name, targets)

    def python(self, path, text):
        rows = []
        try:
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Import):
                    rows += [(node.lineno, 0, alias.name, "") for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    rows += [(node.lineno, node.level, node.module or "", alias.name) for alias in node.names]
        except (SyntaxError, ValueError, RecursionError, MemoryError):   # Python 2, or a template
            for line, match in matches(r"(?m)^[ \t]*from[ \t]+(\.*)([\w.]*)[ \t]+import[ \t]+\(?[ \t]*(\w+|\*)", text):
                rows.append((line, len(match.group(1)), match.group(2), match.group(3)))
            for line, match in matches(r"(?m)^[ \t]*import[ \t]+([\w., \t]+)", text):
                rows += [(line, 0, part.split()[0], "") for part in match.group(1).split(",") if part.strip()]
        for line, level, module, name in sorted(rows):
            full = ".".join(part for part in (module, "" if name == "*" else name) if part)
            if level:
                folder = posixpath.dirname(path)
                for _ in range(level - 1):
                    folder = posixpath.dirname(folder)
                target = self.python_file(folder, full) or self.python_file(folder, module)
                yield line, "." * level + full, [target] if target else []
                continue
            places, folder = [], posixpath.dirname(path)
            while True:
                places.insert(0, folder)
                if not folder:
                    break
                folder = posixpath.dirname(folder)
            others = self.python_roots.get(full.split(".")[0], ())
            places += sorted(others) if len(others) == 1 else []
            hits = (self.python_file(place, wanted) for wanted in (full, module) if wanted for place in places)
            target = next((hit for hit in hits if hit), None)
            yield line, full, [target] if target else []

    def python_file(self, folder, dotted):
        base = posixpath.join(folder, *dotted.split(".")) if dotted else folder
        for candidate in (base + ".py", posixpath.join(base, "__init__.py")):
            if candidate in self.files:
                return candidate
        return None

    def javascript(self, path, text):
        for line, match in matches(JS_IMPORT, plain_comments_out(text)):
            name = match.group(match.lastindex)
            yield line, name[5:] if name.startswith("node:") else name, self.js_target(path, name)

    def js_target(self, path, name):
        if name.startswith("."):
            return self.js_file(posixpath.normpath(posixpath.join(posixpath.dirname(path), name)))
        for folder, prefix, wild, place in self.js_aliases:
            inside = not folder or path.startswith(folder + "/")
            if inside and (name.startswith(prefix) if wild else name == prefix):
                hit = self.js_file(posixpath.normpath(posixpath.join(place, name[len(prefix):])))
                if hit:
                    return hit
        for package, folder in self.js_names.items():
            if name == package or name.startswith(package + "/"):
                rest = name[len(package) + 1:]
                for base in (folder, posixpath.join(folder, "src")):
                    hit = self.js_file(posixpath.join(base, rest) if rest else base)
                    if hit:
                        return hit
                return self.folders.get(folder) or [p for p in sorted(self.files) if p.startswith(folder + "/")]
        return []

    def js_file(self, base):
        stem = re.sub(r"\.[cm]?jsx?$", "", base)     # TypeScript writes ./x.js for ./x.ts
        for candidate in [base] + [s + e for s in (base, stem) for e in JS] + [posixpath.join(base, "index" + e) for e in JS]:
            if candidate in self.files:
                return [candidate]
        return []

    def jvm(self, path, text):
        for line, match in matches(r"(?m)^\s*import\s+(?:static\s+)?([\w.]+)(?:\.\*)?", plain_comments_out(text)):
            name = match.group(1).rstrip(".")
            parts = name.split(".")
            hits = (self.names.get(".".join(parts[:size])) or self.packages.get(".".join(parts[:size]))
                    for size in range(len(parts), 1, -1))
            yield line, name, next((hit for hit in hits if hit), [])

    def csharp(self, path, text):
        pattern = r"(?m)^\s*(?:global\s+)?using\s+(?:static\s+)?(?:\w+\s*=\s*)?([A-Za-z_][\w.]*)\s*;"
        for line, match in matches(pattern, plain_comments_out(text)):
            name = match.group(1)
            yield line, name, self.names.get(name) or self.names.get(name.rpartition(".")[0], [])

    def go(self, path, text):
        text = plain_comments_out(text)
        for start, block in matches(r"(?m)^import\s*(\([^)]*\)|(?:[\w.]+\s+)?\"[^\"\n]+\")", text):
            for offset, match in matches(r'"([^"\n]+)"', block.group(1)):
                name, targets = match.group(1), []
                for module, folder in self.go_modules.items():
                    if name == module or name.startswith(module + "/"):
                        place = posixpath.normpath(posixpath.join(folder, name[len(module) + 1:]))
                        targets = [p for p in self.folders.get("" if place == "." else place, []) if p.endswith(".go")]
                yield start + offset - 1, name, targets

    def php(self, path, text):
        text = plain_comments_out(text)
        for line, match in matches(r"(?m)^use\s+(?:function\s+|const\s+)?\\?([\w\\]+?)\\?(?:\{([^}]*)\})?(?:\s+as\s+\w+)?\s*;", text):
            for part in (match.group(2) or "").split(",") if match.group(2) else [""]:
                name = "\\".join(p for p in (match.group(1), part.split(" as ")[0].strip()) if p)
                yield line, name, self.names.get(name, [])
        for line, match in matches(r"""\b(?:require|include)(?:_once)?\b[^;'"\n]*['"]([^'"\n]+\.php)['"]""", text):
            yield line, match.group(1), self.by_suffix(path, match.group(1))

    def ruby(self, path, text):
        for line, match in matches(r"""(?m)^\s*(require_relative|require)\s*\(?\s*['"]([^'"\n]+)['"]""", text):
            name = match.group(2)
            found = self.by_suffix(path, name + ".rb")
            yield line, name, found if match.group(1) == "require_relative" or "/" in name or found else []

    def c(self, path, text):
        for line, match in matches(r'(?m)^\s*#\s*include\s*(?:"([^"\n]+)"|<([^>\n]+)>)', plain_comments_out(text)):
            name = match.group(match.lastindex)
            yield line, name, self.by_suffix(path, name)

    def cobol(self, path, text):
        text = re.sub(r"(?m)^.{6}[*/].*$|^\s*\*>.*$", "", text)
        for line, match in matches(r"""(?i)\b(?:CALL\s+['"]([\w-]+)['"]|COPY\s+['"]?([\w-]+))""", text):
            name = match.group(match.lastindex)
            yield line, name, [p for p in self.stems.get(name.lower(), []) if READ.get(extension(p)) == "COBOL"]

    def by_suffix(self, path, name):
        """The file next to this one, or the only project file whose path ends with that name."""
        near = posixpath.normpath(posixpath.join(posixpath.dirname(path), name))
        if near in self.files:
            return [near]
        tail = "/" + posixpath.normpath(name).lstrip("./")
        stem = posixpath.splitext(posixpath.basename(tail))[0].lower()
        found = [p for p in self.stems.get(stem, []) if ("/" + p).endswith(tail)]
        return found if len(found) == 1 else []


class Project:
    def __init__(self, source):
        paths = [p for p in source.paths if not SKIP_DIR.search(p)]
        self.manifests = [p for p in paths if MANIFEST.search(p) and not TEST.search(p)]
        code = [p for p in paths if (extension(p) in READ or extension(p) in COUNTED) and not GENERATED.search(p)]
        self.texts = source.read(code)
        self.too_big = [p for p in code if p not in self.texts]
        self.counted = Counter(COUNTED[extension(p)] for p in self.texts if extension(p) in COUNTED)
        configs = source.read([p for p in paths if posixpath.basename(p) in
                               ("go.mod", "package.json", "tsconfig.json", "jsconfig.json", "tsconfig.base.json")])
        readable = {p: t for p, t in self.texts.items() if extension(p) in READ}
        self.imports = Imports(readable, configs).found
        self.readable = set(readable)


def broken(project, everything):
    """Relative imports of code that point to no file: that code fails when it runs."""
    for found in project.imports:
        relative = found.name.startswith(("./", "../")) or (found.file.endswith(".py") and found.name.startswith("."))
        if found.targets or not relative or TEST.search(found.file):
            continue
        place = posixpath.normpath(posixpath.join(posixpath.dirname(found.file), re.split(r"[?#]", found.name)[0]))
        if found.file.endswith(".py"):
            # `from . import name` can also bring a name, not a file.
            dots = len(found.name) - len(found.name.lstrip("."))
            place = posixpath.normpath(posixpath.join(posixpath.dirname(found.file), *[".."] * (dots - 1),
                                                      found.name.lstrip(".").split(".")[0]))
            if "." not in found.name.lstrip("."):
                continue
        # A style, an image, generated code or a file too big to read is there, or comes with the build.
        if place in everything or any(name.startswith((place + ".", place + "/")) for name in everything):
            continue
        if posixpath.splitext(place)[1] in ("", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".php", ".rb"):
            yield found


# ---------------------------------------------------------------- cycles

def circles(edges):
    """Groups of folders that reach each other (Tarjan, without recursion)."""
    graph = defaultdict(set)
    for a, b in edges:
        graph[a].add(b)
        graph.setdefault(b, set())
    index, low, stack, on_stack, groups = {}, {}, [], set(), []
    for start in sorted(graph):
        if start in index:
            continue
        work = [(start, iter(sorted(graph[start])))]
        index[start] = low[start] = len(index)
        stack.append(start)
        on_stack.add(start)
        while work:
            node, following = work[-1]
            for nxt in following:
                if nxt not in index:
                    index[nxt] = low[nxt] = len(index)
                    stack.append(nxt)
                    on_stack.add(nxt)
                    work.append((nxt, iter(sorted(graph[nxt]))))
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[node])
                if low[node] == index[node]:
                    group = []
                    while True:
                        item = stack.pop()
                        on_stack.discard(item)
                        group.append(item)
                        if item == node:
                            break
                    if len(group) > 1:
                        groups.append(sorted(group))
    return sorted(groups)


def folder_edges(imports):
    """Folder to folder, without a package and its own subfolders."""
    for found in imports:
        folders = {posixpath.dirname(t) or "." for t in found.targets}
        a = posixpath.dirname(found.file) or "."
        if len(folders) == 1:
            b = folders.pop()
            if a != b and not (a + "/").startswith(b + "/") and not (b + "/").startswith(a + "/"):
                yield a, b


# ---------------------------------------------------------------- rules

def glob(pattern):
    pattern = pattern.strip("/")
    if not re.search(r"[*?]", pattern):
        return re.compile(re.escape(pattern) + r"(?:/.*)?\Z")
    out, at = "", 0
    for match in re.finditer(r"\*\*/|\*\*|\*|\?", pattern):
        out += re.escape(pattern[at:match.start()])
        out += {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}[match.group()]
        at = match.end()
    return re.compile(out + re.escape(pattern[at:]) + r"\Z")


def words(value, where):
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise CannotCheck(f"{DOC}: {where} must be a list of names")
    return value


class Rules:
    def __init__(self, text):
        blocks = re.findall(r"(?ms)^```json rules[ \t]*\n(.*?)^```", text)
        if len(blocks) != 1:
            raise CannotCheck(f"{DOC} has {len(blocks)} ```json rules blocks; it needs exactly one")
        try:
            data = json.loads(blocks[0])
        except ValueError as error:
            raise CannotCheck(f"{DOC}: the rules block is not valid JSON: {error}") from None
        layers = data.get("layers") if isinstance(data, dict) else None
        if not isinstance(layers, dict) or not layers:
            raise CannotCheck(f"{DOC}: the rules need at least one layer")
        unknown = set(data) - {"layers", "no_cycles", "unmapped", "ignore"}
        if unknown:
            raise CannotCheck(f"{DOC}: unknown rule: {', '.join(sorted(unknown))}")
        self.data, self.layers = data, {}
        for name, layer in layers.items():
            if not isinstance(layer, dict) or set(layer) - {"paths", "may_use", "forbid"} or "paths" not in layer:
                raise CannotCheck(f"{DOC}: layer {name} takes paths, may_use and forbid")
            uses = words(layer.get("may_use", []), f"{name}.may_use")
            for other in uses:
                if other not in layers:
                    raise CannotCheck(f"{DOC}: {name}.may_use names {other}, which is not a layer")
            self.layers[name] = ([glob(p) for p in words(layer["paths"], f"{name}.paths")], set(uses),
                                 words(layer.get("forbid", []), f"{name}.forbid"))
        self.no_cycles = data.get("no_cycles", False)
        self.unmapped = data.get("unmapped", "warn")
        if self.no_cycles not in (True, False) or self.unmapped not in ("error", "warn", "off"):
            raise CannotCheck(f"{DOC}: no_cycles is true or false; unmapped is error, warn or off")
        self.ignore = [glob(p) for p in words(data.get("ignore", []), "ignore")]

    def layer(self, path):
        for name, (paths, _, _) in self.layers.items():
            if any(p.match(path) for p in paths):
                return name
        return None

    def covers(self, path):
        return not TEST.search(path) and not any(p.match(path) for p in self.ignore)


class Violation:
    def __init__(self, key, where, text, level="ERROR"):
        self.key, self.where, self.text, self.level = key, where, text, level


def package_matches(name, prefix):
    return name == prefix or (name.startswith(prefix) and name[len(prefix)] in "./\\:")


def violations(project, rules):
    files = sorted(p for p in project.texts if rules.covers(p))
    layer = {p: rules.layer(p) for p in files}
    imports = [i for i in project.imports if i.file in layer]
    out = []
    for name in rules.layers:
        if name not in layer.values():
            out.append(Violation(("empty", name, ""), DOC, f"layer {name} matches no file, so it checks nothing", "WARN"))
    for found in imports:
        own = layer[found.file]
        if own is None:
            continue
        _, may_use, forbid = rules.layers[own]
        where = f"{found.file}:{found.line}"
        others = {layer.get(target) for target in found.targets}
        if others and None not in others and not others & (may_use | {own}):
            other = "/".join(sorted(others))
            allowed = ", ".join(sorted(may_use)) or "no other layer"
            out.append(Violation(("layer", found.file, found.label()), where,
                                 f"{own} may not use {other}: it imports {found.label()} ({own} may use {allowed})"))
        for prefix in forbid if not found.targets else ():
            if package_matches(found.name, prefix):
                out.append(Violation(("forbid", found.file, prefix), where, f"{own} may not use {prefix}: it imports {found.name}"))
    if rules.no_cycles:
        for group in circles(folder_edges(imports)):
            out.append(Violation(("cycle", ", ".join(group), ""), group[0], "these folders import each other in a circle: " + ", ".join(group)))
    if rules.unmapped != "off":
        for path in files:
            if layer[path] is None and path in project.readable:
                out.append(Violation(("unmapped", path, ""), path, "this file is in no layer: say where it belongs",
                                     "ERROR" if rules.unmapped == "error" else "WARN"))
    unique = {}
    for item in out:
        unique.setdefault(item.key, item)
    return list(unique.values()), len(files), len(imports)


def known(violation, accepted):
    if violation.key in accepted:
        return True
    # A cycle that lost a folder is still the same debt.
    return violation.key[0] == "cycle" and any(
        key[0] == "cycle" and set(violation.key[1].split(", ")) <= set(key[1].split(", ")) for key in accepted)


def load_rules(source):
    """(rules or None, accepted keys)."""
    texts = source.read([p for p in (DOC, BASELINE) if p in source.paths])
    if DOC not in texts or "```json rules" not in texts[DOC]:
        return None, set()
    accepted = set()
    if BASELINE in texts:
        try:
            accepted = {tuple(row) for row in json.loads(texts[BASELINE])["accepted"]}
            if not all(len(key) == 3 and all(isinstance(part, str) for part in key) for key in accepted):
                raise ValueError("each entry has three texts")
        except (ValueError, KeyError, TypeError) as error:
            raise CannotCheck(f"{BASELINE} cannot be read: {error}") from None
    return Rules(texts[DOC]), accepted


def check(args):
    source = Commit(args.root, args.ref) if args.ref else WorkTree(args.root)
    rules, accepted = load_rules(source)
    old_rules, old_accepted = load_rules(Commit(args.root, args.base)) if args.base else (None, set())
    if rules is None and old_rules is None:
        print(f"NO RULES: {DOC} is missing or has no ```json rules block. /ranger:architecture writes it.")
        return 3
    project = Project(source)
    failures, warnings, debt = [], [], 0
    found, files, imports = violations(project, rules) if rules else ([], 0, 0)
    for item in found:
        if item.level == "WARN":
            warnings.append(item)
        elif known(item, accepted):
            debt += 1
        else:
            failures.append(("ERROR", item))
    if old_rules:
        now = {item.key for _, item in failures}
        for item in violations(project, old_rules)[0]:
            if item.level == "ERROR" and item.key not in now and not known(item, old_accepted):
                failures.append(("LOOSENED", item))
    for level, item in failures[:SHOWN]:
        print(f"{level:<8} {item.where}: {item.text}")
    if len(failures) > SHOWN:
        print(f"... and {len(failures) - SHOWN} more")
    for item in warnings[:10]:
        print(f"WARN     {item.where}: {item.text}")
    if len(warnings) > 10:
        print(f"... and {len(warnings) - 10} more warnings")
    if any(level == "LOOSENED" for level, _ in failures):
        print("LOOSENED means the base's rules forbid it and this change edited the rules or the baseline to"
              " allow it. A person decides that.")
    if rules is None:
        print(f"ERROR    {DOC}: the base has rules and this change removes them")
    fixed = len(accepted) - debt
    if accepted:
        print(f"Known debt: {debt} accepted violations" + (f" ({len(old_accepted)} at the base)" if old_rules else "")
              + (f"; {fixed} listed but gone, run `baseline` to drop them" if fixed > 0 else ""))
    print(f"Read: {files} files, {imports} imports" + not_read(project))
    bad = bool(failures) or rules is None
    if not imports and not bad:
        raise CannotCheck("no import was read, so the rules were not tested")
    print("ARCHITECTURE: " + (f"{len(failures) or 1} to fix" if bad else "follows its rules"))
    return 1 if bad else 0


def not_read(project):
    parts = [f"{count} {name}" for name, count in project.counted.most_common(6)]
    if project.too_big:
        parts.append(f"{len(project.too_big)} files over 1 MB or unreadable")
    return f". Imports NOT read in: {', '.join(parts)}" if parts else ""


def baseline(args):
    source = WorkTree(args.root)
    rules, accepted = load_rules(source)
    if rules is None:
        print(f"NO RULES: write {DOC} first.")
        return 3
    current = [item for item in violations(Project(source), rules)[0] if item.level == "ERROR"]
    first = BASELINE not in source.paths
    keep = [item for item in current if first or args.accept or known(item, accepted)]
    rows = sorted(item.key for item in keep)
    path = os.path.join(args.root, *BASELINE.split("/"))
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write('{"note": "Known architecture debt. Only shrink it; growing it is a person\'s decision.",\n "accepted": [')
        handle.write(",".join("\n  " + json.dumps(row, ensure_ascii=False) for row in rows))
        handle.write("\n ]}\n")
    print(f"{BASELINE}: {len(rows)} accepted" + ("" if first else f" (was {len(accepted)})"))
    left = len(current) - len(keep)
    if left:
        print(f"{left} new violations were NOT accepted. Fix them, or a person approves --accept.")
    return 1 if left else 0


# ---------------------------------------------------------------- scan

def module_names(files, depth):
    """Folder -> module: the folder cut to `depth` levels (by default the deepest with up to 40 modules)."""
    folders = {posixpath.dirname(f) for f in files}

    def cut(folder, levels):
        return "/".join(folder.split("/")[:levels]) or "."
    if not depth:
        depth = max((d for d in range(1, 9) if len({cut(f, d) for f in folders}) <= 40), default=1)
    return {folder: cut(folder, depth) for folder in folders}


def changes(root, ref):
    try:
        out = git(root, "log", "--no-merges", "--since=12 months ago", "-n", "3000", "--format=", "--name-only", "--relative", "-z", ref or "HEAD")
        return Counter(p.strip("\n") for p in out.decode("utf-8", "replace").split("\0") if p.strip("\n"))
    except CannotCheck:
        return Counter()


def scan(args):
    source = Commit(args.root, args.ref) if args.ref else WorkTree(args.root)
    project = Project(source)
    lines = {p: t.count("\n") + 1 for p, t in project.texts.items()}
    code = [p for p in lines if not TEST.search(p)]
    tests = [p for p in lines if TEST.search(p)]
    names = module_names(code, args.depth)
    module = {p: names[posixpath.dirname(p)] for p in code}
    languages, modules = defaultdict(lambda: [0, 0]), {}
    for path in code:
        ext = extension(path)
        for box in (languages[READ.get(ext) or COUNTED[ext]],
                    modules.setdefault(module[path], {"files": 0, "lines": 0, "uses": Counter(), "outside": Counter(),
                                                      "used_by": set(), "tested": False, "sql": 0})):
            if isinstance(box, dict):
                box["files"] += 1
                box["lines"] += lines[path]
            else:
                box[0] += 1
                box[1] += lines[path]
    for found in project.imports:
        targets = {module[t] for t in found.targets if t in module}
        if found.file not in module:
            for target in targets:
                modules[target]["tested"] = True
            continue
        own = module[found.file]
        if not found.targets and not found.name.startswith("."):
            modules[own]["outside"][re.split(r"(?<!^)[/.\\]", found.name)[0] if not found.name.startswith("@")
                                    else "/".join(found.name.split("/")[:2])] += 1
        if len(targets) == 1 and own not in targets:
            target = targets.pop()
            modules[own]["uses"][target] += 1
            modules[target]["used_by"].add(own)
    sql, entries = [], []
    for path in sorted(code):
        if extension(path) in (".sql", ".pks", ".pkb"):
            continue
        hits = [project.texts[path].count("\n", 0, m.start()) + 1 for m in SQL.finditer(project.texts[path])]
        if hits:
            sql.append((path, hits[0], len(hits)))
            modules[module[path]]["sql"] += len(hits)
        for match in list(ENTRY.finditer(project.texts[path]))[-1:]:
            start = match.start() + len(match.group()) - len(match.group().lstrip())
            entries.append(f"{path}:{project.texts[path].count(chr(10), 0, start) + 1}")
    churn = changes(args.root, args.ref)
    hot = sorted(((churn[p] * lines[p], p, churn[p]) for p in code if churn[p] > 1), reverse=True)
    groups = circles(folder_edges(i for i in project.imports if i.file in module))
    facts = {
        "languages": {k: {"files": v[0], "lines": v[1], "imports_read": k in READ.values()} for k, v in languages.items()},
        "manifests": project.manifests, "entry_points": entries,
        "modules": {k: {"files": v["files"], "lines": v["lines"], "uses": dict(v["uses"].most_common()),
                        "used_by": sorted(v["used_by"]), "outside": dict(v["outside"].most_common()),
                        "sql": v["sql"], "imported_by_tests": v["tested"]} for k, v in modules.items()},
        "broken_imports": [{"file": f"{i.file}:{i.line}", "import": i.name} for i in broken(project, set(source.paths))],
        "cycles": groups, "sql": [{"file": f"{p}:{n}", "statements": c} for p, n, c in sql],
        "changes_most": [{"file": p, "commits": c, "lines": lines[p]} for _, p, c in hot[:50]],
        "largest": [{"file": p, "lines": lines[p]} for p in sorted(code, key=lambda p: -lines[p])[:50]],
        "test_files": len(tests), "not_read": project.too_big,
        "documents": [p for p in source.paths if re.search(r"(?:^|/)(?:adrs?|decisions)/.*\.md$|^docs/(?:architecture|behavior)|"
                                                          r"^specs/|(?:^|/)(?:README|ARCHITECTURE|CLAUDE|AGENTS)\.md$", p, re.I)],
    }
    if args.json:
        print(json.dumps(facts, indent=1, ensure_ascii=False))
        return 0
    show(facts)
    return 0


def show(facts):
    def section(title, rows, limit=15):
        rows = list(rows)
        print(f"\n## {title}")
        for row in rows[:limit]:
            print("- " + row)
        if len(rows) > limit:
            print(f"- ... and {len(rows) - limit} more (--json has all)")
        if not rows:
            print("- none found")

    def few(counter, size=6):
        items = list(counter.items())
        return ", ".join(f"{k} ({v})" for k, v in items[:size]) + (f", +{len(items) - size}" if len(items) > size else "")
    print("# Structure measured from the source (facts, not judgement)")
    section("Languages", (f"{k}: {v['files']} files, {v['lines']} lines" + ("" if v["imports_read"] else ", imports NOT read")
                          for k, v in sorted(facts["languages"].items(), key=lambda kv: -kv[1]["lines"])))
    section("Manifests", facts["manifests"], 20)
    section("Entry points (guess)", facts["entry_points"])
    section("Modules, largest first", (
        f"{k}: {v['files']} files, {v['lines']} lines"
        + (f" | uses {few(v['uses'])}" if v["uses"] else "") + (f" | used by {len(v['used_by'])}" if v["used_by"] else "")
        + (f" | outside {few(v['outside'], 5)}" if v["outside"] else "") + (f" | SQL {v['sql']}" if v["sql"] else "")
        for k, v in sorted(facts["modules"].items(), key=lambda kv: -kv[1]["lines"])), 40)
    section("Folders that import each other in a circle", (", ".join(g[:12]) + (f", +{len(g) - 12}" if len(g) > 12 else "")
                                                          for g in facts["cycles"]))
    section("Imports that point to no file (broken, or made by a build)", (
        f"{b['file']} imports {b['import']}" for b in facts["broken_imports"]))
    section("Files with SQL", (f"{s['file']} ({s['statements']})" for s in sorted(facts["sql"], key=lambda s: -s["statements"])))
    section("Changes most, weighted by size (last 12 months of git history)", (
        f"{h['file']}: {h['commits']} commits, {h['lines']} lines" for h in facts["changes_most"]), 12)
    section("Largest files", (f"{h['file']}: {h['lines']} lines" for h in facts["largest"]), 10)
    print(f"\n## Tests\n- {facts['test_files']} test files")
    untested = [k for k, v in facts["modules"].items() if not v["imported_by_tests"]]
    print("- modules no test imports (a test that runs a program is not seen): "
          f"{', '.join(sorted(untested)[:25]) or 'none'}"
          + (f", +{len(untested) - 25}" if len(untested) > 25 else ""))
    section("Documents that already exist", facts["documents"], 20)
    if facts["not_read"]:
        section("Not read (over 1 MB or unreadable)", facts["not_read"], 10)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Measure and check a project's architecture.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("scan", "check", "baseline"):
        command = commands.add_parser(name)
        command.add_argument("--root", default=".")
        if name != "baseline":
            command.add_argument("--ref")
    commands.choices["scan"].add_argument("--depth", type=int, default=0)
    commands.choices["scan"].add_argument("--json", action="store_true")
    commands.choices["check"].add_argument("--base")
    commands.choices["baseline"].add_argument("--accept", action="store_true")
    args = parser.parse_args(argv)
    if args.command != "baseline" and args.ref is not None and not args.ref:
        args.ref = None
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        return {"scan": scan, "check": check, "baseline": baseline}[args.command](args)
    except CannotCheck as error:
        print(f"CANNOT CHECK: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
