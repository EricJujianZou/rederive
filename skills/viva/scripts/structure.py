#!/usr/bin/env python3
"""Summarize a repo's code structure: entry points, the internal import graph and the packages it leans on.

Usage: python3 -I structure.py <repo path>
Prints entry points, the internal import graph (most imported files, files that import
the most, edges among the central files), when the central files first appeared, and the
external packages used most.
Covers JS/TS (with tsconfig path aliases and workspace packages), Vue, Svelte, Python, Go,
Rust, C/C++, Java, Kotlin and Dart. C#, Ruby, PHP and Swift are counted but not linked.
Output is capped so it fits in context.

Derived from rederive's structure.py (c) 2026 Eric Zou, MIT License.
"""
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict

repo = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")

C_HEADER_EXT = {".h", ".hh", ".hpp", ".hxx"}
C_SOURCE_EXT = [".c", ".cc", ".cpp", ".cxx"]
C_EXT = C_HEADER_EXT | set(C_SOURCE_EXT)
JS_EXT = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"]
JS_LIKE = set(JS_EXT) | {".vue", ".svelte"}
JVM_EXT = {".java", ".kt"}
# Counted for size and entry points, but their imports are not resolved.
UNLINKED_EXT = {".cs", ".rb", ".php", ".swift"}
SOURCE_EXT = JS_LIKE | {".py", ".go", ".rs", ".dart"} | JVM_EXT | C_EXT | UNLINKED_EXT
STDLIB = getattr(sys, "stdlib_module_names", frozenset())
NOISE = re.compile(
    r"(^|/)(node_modules|vendor|dist|build|\.next|\.nuxt|\.svelte-kit|\.dart_tool|target|third_party|__pycache__|\.venv|venv|site-packages)/"
    r"|\.min\.js$|\.d\.ts$|\.g\.dart$|\.freezed\.dart$|_pb2(_grpc)?\.py$|\.pb\.go$"
)
# C projects keep vendored libraries in deps/ (redis, h2o). Only C files there count as noise.
C_NOISE = re.compile(r"(^|/)deps/.*\.(c|h|cc|cpp|cxx|hpp|hh|hxx)$")
ENTRY_NAMES = re.compile(
    r"(^|/)(main|index|app|server|cli|__main__|manage|wsgi|asgi|handler|lambda_function|background|content|popup|worker"
    r"|Program|Application|AppDelegate)\.[a-z]+$"
    r"|(^|/)(app|pages)/(page|layout|index|_app)\.[jt]sx?$"
)

JS_IMPORT = re.compile(
    r"""(?:import\s[^'"]*?from\s*|import\s*\(?\s*|require\s*\(\s*|export\s[^'"]*?from\s*)['"]([^'"]+)['"]"""
)
PY_FROM = re.compile(r"^\s*from\s+(\.*[\w.]*)\s+import\s+([\w*, ()]+)", re.M)
PY_IMPORT = re.compile(r"^\s*import\s+([\w., ]+)", re.M)
GO_IMPORT_BLOCK = re.compile(r"import\s*\(([^)]*)\)", re.S)
GO_IMPORT_ONE = re.compile(r'import\s+(?:\w+\s+)?"([^"]+)"')
# `mod x;` (a module in its own file) and `mod x {` (an inline module), in one pass.
RS_MOD = re.compile(r"^[ \t]*(?:#\[[^\]]*\][ \t]*)*(?:pub(?:\([^)]*\))?[ \t]+)?mod[ \t]+(\w+)[ \t]*([;{])", re.M)
# The tree must start like a path, so a string line such as "use a larger buffer;" is skipped.
RS_USE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?use\s+((?:::)?(?:r#)?\w+(?:\s*::[^;]*|\s+as\s+\w+)?)\s*;", re.M)
RS_PACKAGE = re.compile(r"^\[package\][ \t]*$(.*?)(?=^\[|\Z)", re.M | re.S)
RS_NAME = re.compile(r'^name\s*=\s*"([^"]+)"', re.M)
# Comments, strings and char literals, blanked before counting braces.
RS_NOISE = re.compile(r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])'", re.S)
RS_ROOT_DIRS = ("bin", "benches", "examples", "tests")
C_INCLUDE = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', re.M)
C_MAIN = re.compile(r"\bint\s+main\s*\(")
PY_MAIN = re.compile(r"""^if\s+__name__\s*==\s*['"]__main__['"]""", re.M)
JVM_IMPORT = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+?)(?:\.\*)?\s*;?\s*$", re.M)
DART_IMPORT = re.compile(r"""^\s*(?:import|export|part)\s+['"]([^'"]+)['"]""", re.M)
# main() in the languages where the file name does not give the entry point away.
OTHER_MAIN = {
    ".java": re.compile(r"\bstatic\s+void\s+main\s*\("),
    ".kt": re.compile(r"^\s*(?:suspend\s+)?fun\s+main\s*\(", re.M),
    ".dart": re.compile(r"^\s*(?:void|Future<void>)?\s*main\s*\(", re.M),
    ".go": re.compile(r"^func\s+main\s*\(\s*\)", re.M),
    ".cs": re.compile(r"\bstatic\s+(?:async\s+)?(?:void|int|Task)\S*\s+Main\s*\("),
}


def list_files():
    try:
        out = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-C", repo, "ls-files"], capture_output=True, text=True, check=True
        ).stdout
        files = out.splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError):
        files = []
        for root, dirs, names in os.walk(repo):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for n in names:
                files.append(os.path.relpath(os.path.join(root, n), repo))
    # A symlink can point outside the repo or at a device file, so it is never read.
    return [
        f for f in files
        if not NOISE.search(f) and not C_NOISE.search(f) and not os.path.islink(os.path.join(repo, f))
    ]


def norm(path):
    path = os.path.normpath(path).replace(os.sep, "/")
    return "" if path == "." else path


def load_jsonc(path):
    # tsconfig files allow comments and trailing commas.
    text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "", read(path), flags=re.S)
    try:
        data = json.loads(re.sub(r",(\s*[}\]])", r"\1", text))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def read(path, limit=400_000):
    try:
        with open(os.path.join(repo, path), encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


files = list_files()
fileset = set(files)
sources = [f for f in files if os.path.splitext(f)[1] in SOURCE_EXT]
# Tests import everything, so they would crowd out the real structure.
TEST = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*$|[._](test|spec)\.[a-z]+$|_test\.(go|py)$")

# Go modules by name -> folder, so a go.mod below the repo root still resolves.
go_mods = {}
for f in files:
    if os.path.basename(f) == "go.mod":
        m = re.search(r"^module\s+(\S+)", read(f), re.M)
        if m:
            go_mods[m.group(1)] = os.path.dirname(f)
go_pkgs = defaultdict(list)  # folder -> its Go files, so an import is a dict lookup
for f in sources:
    if f.endswith(".go") and not f.endswith("_test.go"):
        go_pkgs[os.path.dirname(f)].append(f)

# JS/TS path aliases: (config folder, pattern, targets) from tsconfig/jsconfig "paths" and "baseUrl".
js_alias = []
js_pkg_dirs = set()  # folders that hold a package.json
js_workspace = {}  # package name -> its folder, for monorepo imports such as "@acme/ui"
for f in files:
    name, d = os.path.basename(f), os.path.dirname(f)
    if f.count("/") > 4:
        continue
    if name == "jsconfig.json" or (name.startswith("tsconfig") and name.endswith(".json")):
        opts = load_jsonc(f).get("compilerOptions")
        if not isinstance(opts, dict):
            continue
        base_url = opts.get("baseUrl")
        root = norm(os.path.join(d, base_url if isinstance(base_url, str) else "."))
        paths = opts.get("paths")
        for pattern, targets in (paths.items() if isinstance(paths, dict) else ()):
            if isinstance(targets, list):
                js_alias.append((d, pattern, [norm(os.path.join(root, t)) for t in targets if isinstance(t, str)]))
        if isinstance(base_url, str):
            js_alias.append((d, "*", [os.path.join(root, "*") if root else "*"]))
    elif name == "package.json":
        js_pkg_dirs.add(d)
        if d and len(js_workspace) < 300:
            pkg_name = load_jsonc(f).get("name")
            if isinstance(pkg_name, str) and pkg_name:
                js_workspace[pkg_name] = d
# The nearest config wins, then the most specific pattern.
js_alias.sort(key=lambda a: (-len(a[0]), -len(a[1].split("*")[0])))


def js_file(base):
    base = norm(base)
    if base.startswith(".."):
        return None
    candidates = [base] + [base + e for e in JS_EXT] + [os.path.join(base, "index" + e) for e in JS_EXT]
    stem, ext = os.path.splitext(base)
    if ext in (".js", ".jsx", ".mjs", ".cjs"):  # TypeScript ESM code imports "./x.js" and means x.ts
        candidates += [stem + e for e in (".ts", ".tsx", ".mts", ".cts")]
    return next((c for c in candidates if c and c in fileset), None)


def js_package_root(src):
    d = os.path.dirname(src)
    while d and d not in js_pkg_dirs:
        d = os.path.dirname(d)
    return d


def resolve_js(src, spec):
    """Returns (internal file or None, True when the spec is an alias or workspace import)."""
    if spec.startswith("."):
        return js_file(os.path.join(os.path.dirname(src), spec)), True
    for cfg_dir, pattern, targets in js_alias:
        if cfg_dir and not src.startswith(cfg_dir + "/"):
            continue
        prefix, star, suffix = pattern.partition("*")
        if star:
            if not (spec.startswith(prefix) and spec.endswith(suffix) and len(spec) >= len(prefix) + len(suffix)):
                continue
            middle = spec[len(prefix):len(spec) - len(suffix)]
        elif spec != pattern:
            continue
        else:
            middle = ""
        for target in targets:
            hit = js_file(target.replace("*", middle))
            if hit:
                return hit, True
    if spec[:2] in ("@/", "~/"):  # the usual alias for the app's own source, even with no config
        root = js_package_root(src)
        for sub in ("src", "", "app"):
            hit = js_file(os.path.join(root, sub, spec[2:]))
            if hit:
                return hit, True
        return None, True
    for name, d in js_workspace.items():
        if spec == name or spec.startswith(name + "/"):
            rest = spec[len(name) + 1:]
            tries = [os.path.join(d, rest), os.path.join(d, "src", rest)] if rest else [os.path.join(d, "src", "index"), os.path.join(d, "index"), d]
            return next((h for h in map(js_file, tries) if h), None), True
    return None, spec.startswith(("#", "node:"))


py_files = [f for f in sources if f.endswith(".py")]


def py_top(f):
    # The folder a file's top package sits in: climb while the folder is a package.
    d = os.path.dirname(f)
    while d and os.path.join(d, "__init__.py") in fileset:
        d = os.path.dirname(d)
    return d


def ancestors(d):
    out = [d]
    while d:
        d = os.path.dirname(d)
        out.append(d)
    return out


# Folders that absolute imports may start from, most common first: backend/, services/api/, ...
py_common_roots = []
for top, _ in Counter(py_top(f) for f in py_files).most_common(15):
    for d in ancestors(top):
        if d not in py_common_roots:
            py_common_roots.append(d)


def resolve_py(src, module, names):
    if module.startswith("."):
        dots = len(module) - len(module.lstrip("."))
        pkg = os.path.dirname(src)
        for _ in range(dots - 1):
            pkg = os.path.dirname(pkg)
        rest = module.lstrip(".")
        base = os.path.join(pkg, *rest.split(".")) if rest else pkg
        roots = [""]
    else:
        if module.split(".")[0] in STDLIB:
            return []
        base = os.path.join(*module.split("."))
        # Imports can start from the file's own folder, any folder above it, src/, or wherever
        # the project keeps its packages (backend/app/... imported as app....).
        roots = ancestors(os.path.dirname(src)) + ["src"] + py_common_roots
    names = [n.strip(" ()").split(" as ")[0].strip() for n in names.split(",")]
    tails = [base + ".py", base + "/__init__.py"] + [os.path.join(base, n) + ".py" for n in names if n not in ("", "*")]
    seen = set()
    for root in roots:
        if root in seen:
            continue
        seen.add(root)
        hits = [t for t in (norm(os.path.join(root, tail)) for tail in tails) if t in fileset]
        if hits:
            # "from pkg import mod" points at mod, not at the package's __init__.
            specific = [h for h in hits if not h.endswith("__init__.py")]
            return specific or hits
    return []


def rs_paths(tree):
    # "crate::{a, b::{c, d}}" -> ["crate::a", "crate::b::c", "crate::b::d"]
    tree = re.sub(r"\s+", "", re.sub(r"//[^\n]*|\s+as\s+\w+", "", tree))
    out = []

    def walk(prefix, part):
        i = part.find("{")
        if i < 0:
            out.append(prefix + part)
            return
        head, body, depth, start = prefix + part[:i], part[i + 1:part.rfind("}")], 0, 0
        for j, ch in enumerate(body + ","):
            depth += (ch == "{") - (ch == "}")
            if ch == "," and depth == 0:
                if body[start:j]:
                    walk(head, body[start:j])
                start = j + 1

    walk("", tree)
    return out


def rs_root_dir(d):
    # bin/, benches/, examples/ or tests/ right under a package (or its src/), not any folder with that name.
    return os.path.basename(d) in RS_ROOT_DIRS and os.path.dirname(d) in rs_root_parents


def rs_is_root(path):
    # A crate root file: the package's lib.rs/main.rs, build.rs next to Cargo.toml, a file directly
    # in bin/, benches/, examples/ or tests/, or main.rs of a folder there (src/bin/tool/main.rs).
    stem = os.path.splitext(os.path.basename(path))[0]
    here = os.path.dirname(path)
    if rs_root_dir(here):
        return True
    if stem == "build":
        return os.path.join(here, "Cargo.toml") in fileset
    return stem in ("lib", "main") and (here in crate_srcs or here == "src" or rs_root_dir(os.path.dirname(here)))


def rs_crate_src(path):
    # The folder crate:: starts from: the nearest binary, bench or example root, else the package's src/.
    here = d = os.path.dirname(path)
    while d:
        if d in crate_srcs:
            return d
        if rs_root_dir(os.path.dirname(d)) and os.path.join(d, "main.rs") in fileset:
            return d
        if d == here and rs_root_dir(d):
            return d
        d = os.path.dirname(d)
    return "src"


def rs_mod_dir(path):
    # Folder that holds a module's children: src/a/mod.rs and src/a.rs both own src/a/,
    # and a crate root owns its own folder.
    stem = os.path.splitext(os.path.basename(path))[0]
    here = os.path.dirname(path)
    return here if stem == "mod" or rs_is_root(path) else os.path.join(here, stem)


def rs_module_file(d):
    return next((c for c in (d + ".rs", os.path.join(d, "mod.rs")) if c in fileset), None)


def rs_file(base, segs):
    # The longest prefix of the path that is a module file: crate::a::b::Item -> src/a/b.rs.
    for n in range(len(segs), 0, -1):
        hit = rs_module_file(os.path.join(base, *segs[:n]))
        if hit:
            return hit
    return None


def rs_inline_spans(text, inline):
    # (start, end) of each inline `mod name { ... }` body, with braces in comments and literals ignored.
    # Only the text from the first inline mod on is scanned; it is usually `mod tests` at the end.
    if not inline:
        return []
    base = inline[0].start()
    clean = RS_NOISE.sub(lambda m: " " * (m.end() - m.start()), text[base:])
    close, stack = {}, []
    for m in re.finditer(r"[{}]", clean):
        if m.group() == "{":
            stack.append(m.start())
        elif stack:
            close[stack.pop()] = m.start()
    return [(m.end(), base + close.get(m.end() - 1 - base, len(clean))) for m in inline]


def resolve_rs(src, path, inline=0, local=()):
    """Returns (internal file or None, external crate name or None) for one use path.
    inline is how many inline `mod x { }` blocks the use sits in; each one uses up a super.
    local holds the modules this file declares, so `mod x; use x::Y;` stays inside the crate."""
    segs = [x[2:] if x.startswith("r#") else x for x in path.split("::") if x and x != "*"]
    if len(segs) > 1 and segs[-1] == "self":  # use a::b::{self} means a::b
        segs = segs[:-1]
    if not segs:
        return None, None
    first = segs[0]
    if first == "crate":
        # ponytail: an item at the crate root (crate::Foo -> lib.rs) gets no edge, lib.rs is mostly re-exports.
        return rs_file(rs_crate_src(src), segs[1:]), None
    if first in ("self", "super"):
        if first == "self" and inline:
            return None, None  # self:: inside an inline mod points into this same file
        supers = next((i for i, x in enumerate(segs) if x != "super"), len(segs))
        if first == "super" and supers <= inline:
            return None, None  # super:: that only climbs out of inline mods stays in this file
        segs = segs[inline:] if first == "super" else segs
        base = rs_mod_dir(src)
        if first == "self":
            segs = segs[1:]
        while segs and segs[0] == "super":
            base, segs = os.path.dirname(base), segs[1:]
        hit = rs_file(base, segs)
        if not hit and base != rs_crate_src(src):
            hit = rs_module_file(base)  # super::Item lives in the parent module's own file
        return hit, None
    if first in local:
        return rs_file(rs_mod_dir(src), segs), None
    if first in crate_by_name:
        return rs_file(crate_by_name[first], segs[1:]), None
    if first in ("std", "core", "alloc") or first[0].isupper():  # use Enum::* is not a crate
        return None, None
    return None, first


def resolve_c(src, spec):
    # Without the build's include paths, try the including file's folder, then any file
    # whose path ends with the spec, closest folder first.
    near = os.path.normpath(os.path.join(os.path.dirname(src), spec))
    if near in fileset:
        return near
    spec = re.sub(r"^(\.\.?/)+", "", spec)  # "../x/y.h" that missed above: match it as "x/y.h"
    hits = [f for f in by_name.get(os.path.basename(spec), ()) if f == spec or f.endswith("/" + spec)]
    if not hits:
        return None
    here = os.path.dirname(src).split("/")

    def shared(f):
        n = 0
        for a, b in zip(here, os.path.dirname(f).split("/")):
            if a != b:
                break
            n += 1
        return n

    return min(hits, key=lambda f: (-shared(f), len(f), f))


def impl_for(header):
    stem, ext = os.path.splitext(header)
    if ext not in C_HEADER_EXT:
        return None
    return next((stem + e for e in C_SOURCE_EXT if stem + e in fileset), None)


def resolve_go(spec):
    """Returns (files of the imported package, True when the import is inside this repo)."""
    for module, d in go_mods.items():
        if spec == module or spec.startswith(module + "/"):
            return go_pkgs.get(norm(os.path.join(d, spec[len(module) + 1:])), []), True
    return [], False


def resolve_jvm(spec):
    # com.acme.billing.Invoice -> any file whose path ends with com/acme/billing/Invoice.java|kt.
    # A static import adds a member name, so shorter prefixes are tried too.
    segs = spec.split(".")
    for n in range(len(segs), 1, -1):
        if not segs[n - 1][:1].isupper():
            continue
        tail = "/".join(segs[:n])
        for ext in (".java", ".kt"):
            want = tail + ext
            hits = [f for f in by_name.get(segs[n - 1] + ext, ()) if f == want or f.endswith("/" + want)]
            if hits:
                return min(hits, key=lambda f: (len(f), f))
    return None


dart_pkgs = {}  # package name -> folder that holds its pubspec.yaml
for f in files:
    if os.path.basename(f) == "pubspec.yaml":
        m = re.search(r"^name:\s*([\w.-]+)", read(f), re.M)
        if m:
            dart_pkgs[m.group(1)] = os.path.dirname(f)


def resolve_dart(src, spec):
    """Returns (internal file or None, external package name or None)."""
    if spec.startswith("dart:"):
        return None, None
    if spec.startswith("package:"):
        name, _, rest = spec[len("package:"):].partition("/")
        if name in dart_pkgs:
            hit = norm(os.path.join(dart_pkgs[name], "lib", rest))
            return (hit if hit in fileset else None), None
        return None, name
    hit = norm(os.path.join(os.path.dirname(src), spec))
    return (hit if hit in fileset else None), None


edges = defaultdict(set)
external = Counter()
# Each Cargo package's source folder (src/, or the package folder when it has none), by crate
# name, so workspaces resolve crate:: and each other.
crate_by_name = {}
rs_dirs = {os.path.dirname(f) for f in sources if f.endswith(".rs")}
for f in files:
    if os.path.basename(f) == "Cargo.toml":
        pkg = RS_PACKAGE.search(read(f))
        name = pkg and RS_NAME.search(pkg.group(1))
        if name:
            root = os.path.dirname(f)
            src_dir = os.path.join(root, "src")
            crate_by_name[name.group(1).replace("-", "_")] = src_dir if src_dir in rs_dirs else root
crate_srcs = set(crate_by_name.values())
rs_root_parents = crate_srcs | {os.path.dirname(d) for d in crate_srcs} | {"", "src"}
by_name = defaultdict(list)  # basename -> files, so an include is a dict lookup, not a scan of every file
for f in files:
    by_name[os.path.basename(f)].append(f)

line_count = {}
has_main = set()
for src in sources:
    text = read(src)
    ext = os.path.splitext(src)[1]
    line_count[src] = text.count("\n")
    if ext in C_SOURCE_EXT:
        # main() is often at the end of a large C file, past the usual read limit.
        if C_MAIN.search(text) or (len(text) >= 400_000 and C_MAIN.search(read(src, 4_000_000))):
            has_main.add(src)
    elif ext in OTHER_MAIN and OTHER_MAIN[ext].search(text):
        has_main.add(src)
    elif ext == ".py" and PY_MAIN.search(text):
        has_main.add(src)
    if ext in JS_LIKE:
        for spec in JS_IMPORT.findall(text):
            target, internal = resolve_js(src, spec)
            if target:
                edges[src].add(target)
            elif not internal:
                parts = spec.split("/")
                external[("/".join(parts[:2]) if spec.startswith("@") else parts[0])] += 1
    elif ext == ".py":
        for module, names in PY_FROM.findall(text):
            hits = resolve_py(src, module, names)
            edges[src].update(hits)
            if not hits and not module.startswith(".") and module.split(".")[0] not in STDLIB:
                external[module.split(".")[0]] += 1
        for group in PY_IMPORT.findall(text):
            for module in group.split(","):
                module = module.strip().split(" ")[0]
                if not module:
                    continue
                hits = resolve_py(src, module, "")
                edges[src].update(hits)
                if not hits and module.split(".")[0] not in STDLIB:
                    external[module.split(".")[0]] += 1
    elif ext == ".go":
        specs = GO_IMPORT_ONE.findall(text)
        for block in GO_IMPORT_BLOCK.findall(text):
            specs += re.findall(r'"([^"]+)"', block)
        for spec in specs:
            targets, internal = resolve_go(spec)
            edges[src].update(targets)
            if not internal and "." in spec.split("/")[0]:  # no dot in the first part: standard library
                external[spec] += 1
    elif ext == ".rs":
        mods = list(RS_MOD.finditer(text))
        for m in mods:
            hit = m.group(2) == ";" and rs_module_file(os.path.normpath(os.path.join(rs_mod_dir(src), m.group(1))))
            if hit:
                edges[src].add(hit)
        spans = rs_inline_spans(text, [m for m in mods if m.group(2) == "{"])
        local = {m.group(1) for m in mods}
        for m in RS_USE.finditer(text):
            crates = set()
            inline = sum(a <= m.start() <= b for a, b in spans)
            for path in rs_paths(m.group(1)):
                hit, crate = resolve_rs(src, path, inline, local)
                if hit:
                    edges[src].add(hit)
                elif crate:
                    crates.add(crate)
            external.update(crates)  # once per use statement, as before
    elif ext in C_EXT:
        for spec in C_INCLUDE.findall(text):
            target = resolve_c(src, spec)
            if target:
                edges[src].add(target)
            elif not spec.startswith("."):  # a relative path is never an outside package
                external[spec.split("/")[0]] += 1
    elif ext in JVM_EXT:
        for spec in JVM_IMPORT.findall(text):
            target = resolve_jvm(spec)
            if target:
                edges[src].add(target)
            elif not spec.startswith(("java.", "javax.", "kotlin.", "kotlinx.")):
                external[".".join(spec.split(".")[:2])] += 1
    elif ext == ".dart":
        for spec in DART_IMPORT.findall(text):
            target, package = resolve_dart(src, spec)
            if target:
                edges[src].add(target)
            elif package:
                external[package] += 1

for src in list(edges):
    edges[src].discard(src)
    if TEST.search(src):
        del edges[src]

# Sorted, so files with equal counts come out in the same order on every run.
indegree = Counter(t for targets in edges.values() for t in sorted(targets))


def lines(path):
    if path not in line_count:
        line_count[path] = read(path).count("\n")
    return line_count[path]


def label(path):
    impl = impl_for(path)
    extra = f", impl: {impl}, {lines(impl)} lines" if impl else ""
    return f"{path} ({lines(path)} lines{extra})"


print("## Code size")
print(f"source files: {len(sources)} ({sum(1 for f in sources if TEST.search(f))} tests, left out of the graph) | internal import edges: {sum(len(t) for t in edges.values())}")
by_ext = Counter(os.path.splitext(f)[1] for f in sources)
print("by type: " + ", ".join(f"{e} {n}" for e, n in by_ext.most_common(6)))

print()
print("## Entry points")
entries = []
if "package.json" in fileset:
    try:
        pkg = json.loads(read("package.json"))
        for key in ("main", "module", "bin"):
            val = pkg.get(key)
            if isinstance(val, str):
                entries.append(f"package.json {key}: {val}")
            elif isinstance(val, dict):
                entries += [f"package.json bin {k}: {v}" for k, v in val.items()]
        for k, v in list(pkg.get("scripts", {}).items())[:6]:
            entries.append(f"package.json script {k}: {v[:100]}")
    except ValueError:
        pass
for f in files:
    if f.endswith("manifest.json") and f.count("/") <= 2:
        entries.append(f"extension or app manifest: {f}")
for f in files:
    base = os.path.basename(f)
    if f.count("/") <= 2 and (base in ("Dockerfile", "Procfile", "pubspec.yaml") or base.startswith("docker-compose")):
        entries.append(f"run or build file: {f}")
for f in sources:
    if os.path.splitext(f)[1] in C_HEADER_EXT or TEST.search(f):
        continue
    # A real main() counts however deep it sits (Java keeps it under src/main/java/com/...);
    # a file that only looks like an entry point by its name has to sit near the top.
    main = f in has_main
    if main or (f.count("/") <= 3 and ENTRY_NAMES.search(f)):
        entries.append(f"{f} ({lines(f)} lines, imported by {indegree[f]}{', has main' if main else ''})")
for e in entries[:25]:
    print(e)
if not entries:
    print("none found by name; start from the files that import the most")

print()
print("## Most imported internal files (top 15): the shared core")
for f, n in indegree.most_common(15):
    print(f"{n:3d}  {label(f)}")

print()
print("## Files that import the most internal files (top 10): the orchestrators")
for f, t in sorted(edges.items(), key=lambda kv: -len(kv[1]))[:10]:
    if t:
        print(f"{len(t):3d}  {label(f)}")

print()
print("## Largest source files (top 10)")
for f in sorted(sources, key=lines, reverse=True)[:10]:
    print(f"{lines(f):5d}  {f}")

central = {f for f, _ in indegree.most_common(12)} | {f for f, _ in sorted(edges.items(), key=lambda kv: -len(kv[1]))[:6]}
print()
print("## Edges among the central files (who imports whom)")
shown = 0
for src in sorted(central):
    targets = sorted(t for t in edges.get(src, ()) if t in central)
    if targets and shown < 25:
        print(f"{src} -> {', '.join(targets)}")
        shown += 1

print()
print("## History of the central files (the commit that added each path, and how often it changed since)")
budget = time.time() + 30
shown = 0
for f in sorted(central, key=lambda f: (-indegree[f], f)):
    if time.time() > budget or shown >= 15:
        break
    try:
        out = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-C", repo, "log", "--format=%h %ad %s", "--date=short", "--", f],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip().splitlines()
    except (OSError, subprocess.SubprocessError):
        break
    if out:
        later = f" | changed in {len(out) - 1} later commits, last {out[0][:60]}" if len(out) > 1 else ""
        print(f"{f}: added {out[-1][:90]}{later}")
        shown += 1
if not shown:
    print("no git history for these files")

print()
print("## External packages used most (top 15)")
print(", ".join(f"{p} ({n})" for p, n in external.most_common(15)) or "none found")
