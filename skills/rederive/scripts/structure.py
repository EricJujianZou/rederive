#!/usr/bin/env python3
"""Summarize a repo's code structure for when its history is too thin to read decisions from.

Usage: python3 -I structure.py <repo path>
Prints entry points, the internal import graph (most imported files, files that import
the most, edges among the central files) and the external packages used most.
Covers JS/TS, Python, Go, Rust and C/C++. Output is capped so it fits in context.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

repo = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")

C_HEADER_EXT = {".h", ".hh", ".hpp", ".hxx"}
C_SOURCE_EXT = [".c", ".cc", ".cpp", ".cxx"]
C_EXT = C_HEADER_EXT | set(C_SOURCE_EXT)
SOURCE_EXT = {".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".ts", ".tsx", ".py", ".go", ".rs"} | C_EXT
JS_EXT = [".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"]
# TypeScript ESM projects import relative modules with emitted runtime extensions (.js -> .ts/.tsx).
JS_RUNTIME_EXT = {
    ".d.ts": (".ts", ".tsx"),
    ".d.mts": (".mts",),
    ".d.cts": (".cts",),
    ".js": (".ts", ".tsx", ".js", ".jsx"),
    ".jsx": (".tsx", ".jsx", ".ts", ".js"),
    ".mjs": (".mts", ".mjs", ".ts"),
    ".cjs": (".cts", ".cjs", ".ts"),
}
EXPORT_CONDITIONS = ("source", "development", "import", "module", "node", "default", "require", "types")
JSONC_COMMENT = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', re.S)
JSONC_COMMA = re.compile(r'"(?:\\.|[^"\\])*"|(,(?=\s*[}\]]))', re.S)
NOISE = re.compile(
    r"(^|/)(node_modules|vendor|dist|build|\.next|target|third_party|__pycache__|\.venv|venv)/"
    r"|\.min\.js$|\.d\.ts$"
)
# C projects keep vendored libraries in deps/ (redis, h2o). Only C files there count as noise.
C_NOISE = re.compile(r"(^|/)deps/.*\.(c|h|cc|cpp|cxx|hpp|hh|hxx)$")
ENTRY_NAMES = re.compile(
    r"(^|/)(main|index|app|server|cli|__main__|manage|background|content|popup|worker)\.[a-z]+$"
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


def list_files():
    try:
        out = subprocess.run(["git", "-C", repo, "ls-files"], capture_output=True, text=True, check=True).stdout
        files = out.splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError):
        files = []
        for root, dirs, names in os.walk(repo):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for n in names:
                files.append(os.path.relpath(os.path.join(root, n), repo))
    return [f for f in files if not NOISE.search(f) and not C_NOISE.search(f)]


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

go_module = ""
if "go.mod" in fileset:
    m = re.search(r"^module\s+(\S+)", read("go.mod"), re.M)
    go_module = m.group(1) if m else ""


def norm_repo_path(base, rel):
    joined = os.path.normpath(os.path.join(base, rel.lstrip("/")) if base else rel.lstrip("/"))
    return "" if joined == "." else joined


def read_jsonc(path):
    raw = read(path)
    if not raw:
        return None
    no_comments = JSONC_COMMENT.sub(lambda m: m.group(0) if m.group(0).startswith('"') else "", raw)
    stripped = JSONC_COMMA.sub(lambda m: "" if m.group(1) else m.group(0), no_comments)
    try:
        data = json.loads(stripped)
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def match_wild_map(spec, mapping):
    if spec in mapping:
        yield mapping[spec], ""
    wilds = []
    for pat in mapping:
        if "*" in pat:
            prefix, suffix = pat.split("*", 1)
            wilds.append((-len(prefix), -len(suffix), prefix, suffix, mapping[pat]))
    wilds.sort()
    for _, _, prefix, suffix, val in wilds:
        if spec.startswith(prefix) and spec.endswith(suffix) and len(spec) >= len(prefix) + len(suffix):
            end = len(spec) - len(suffix) if suffix else len(spec)
            yield val, spec[len(prefix) : end]


def extract_export_targets(val):
    if isinstance(val, str):
        return [val]
    if isinstance(val, list):
        out = []
        for item in val:
            out.extend(extract_export_targets(item))
        return out
    if isinstance(val, dict):
        out = []
        for cond in EXPORT_CONDITIONS:
            if cond in val:
                out.extend(extract_export_targets(val[cond]))
        for k, v in val.items():
            if k not in EXPORT_CONDITIONS:
                out.extend(extract_export_targets(v))
        return out
    return []


def js_resolve_file(base):
    if not base or base.startswith(".."):
        return None
    if base in fileset:
        return base
    for suffix, alts in JS_RUNTIME_EXT.items():
        if base.endswith(suffix):
            stem = base[: -len(suffix)]
            for alt in alts:
                if stem + alt in fileset:
                    return stem + alt
    for e in JS_EXT:
        if base + e in fileset:
            return base + e
    for e in JS_EXT:
        if base + "/index" + e in fileset:
            return base + "/index" + e
    return None


def resolve_pkg_target(pkg_dir, target):
    if not isinstance(target, str):
        return None
    hit = js_resolve_file(norm_repo_path(pkg_dir, target))
    if hit:
        return hit
    clean = target.lstrip("./")
    for prefix in ("dist/", "build/", "out/", "lib/"):
        if clean.startswith(prefix):
            tail = clean[len(prefix) :]
            hit = js_resolve_file(norm_repo_path(pkg_dir, "src/" + tail)) or js_resolve_file(norm_repo_path(pkg_dir, tail))
            if hit:
                return hit
    return None


def resolve_pkg_entry(pkg_dir, pkg, sub):
    exp = pkg.get("exports")
    if exp is not None:
        if isinstance(exp, str):
            if not sub:
                hit = resolve_pkg_target(pkg_dir, exp)
                if hit:
                    return hit
        elif isinstance(exp, dict):
            key = "." if not sub else "./" + sub
            if any(isinstance(k, str) and k.startswith(".") for k in exp):
                for val, star in match_wild_map(key, exp):
                    for t in extract_export_targets(val):
                        hit = resolve_pkg_target(pkg_dir, t.replace("*", star))
                        if hit:
                            return hit
            elif not sub:
                for t in extract_export_targets(exp):
                    hit = resolve_pkg_target(pkg_dir, t)
                    if hit:
                        return hit
    if not sub:
        for field in ("source", "module", "main", "types"):
            hit = resolve_pkg_target(pkg_dir, pkg.get(field))
            if hit:
                return hit
        return js_resolve_file(norm_repo_path(pkg_dir, "src/index")) or js_resolve_file(norm_repo_path(pkg_dir, "index"))
    return js_resolve_file(norm_repo_path(pkg_dir, sub)) or js_resolve_file(norm_repo_path(pkg_dir, "src/" + sub))


def resolve_js(src, spec):
    if spec.startswith("."):
        return js_resolve_file(norm_repo_path(os.path.dirname(src), spec))
    if spec.startswith("#"):
        d = os.path.dirname(src)
        while True:
            if d in pkg_imports:
                for val, star in match_wild_map(spec, pkg_imports[d]):
                    for t in extract_export_targets(val):
                        if t.startswith("."):
                            hit = resolve_pkg_target(d, t.replace("*", star))
                            if hit:
                                return hit
                break
            if not d:
                break
            d = os.path.dirname(d)
        return None
    d = os.path.dirname(src)
    while True:
        if d in tsconfig_by_dir:
            base_dir, paths_map = load_tsconfig(tsconfig_by_dir[d])
            for targets, star in match_wild_map(spec, paths_map):
                for t in targets:
                    hit = js_resolve_file(t.replace("*", star))
                    if hit:
                        return hit
            if base_dir is not None:
                hit = js_resolve_file(norm_repo_path(base_dir, spec))
                if hit:
                    return hit
            break
        if not d:
            break
        d = os.path.dirname(d)
    parts = spec.split("/")
    pkg_name = "/".join(parts[:2]) if spec.startswith("@") and len(parts) >= 2 else parts[0]
    if pkg_name in js_packages:
        pkg_dir, pkg = js_packages[pkg_name]
        sub = spec[len(pkg_name) + 1 :] if len(spec) > len(pkg_name) else ""
        return resolve_pkg_entry(pkg_dir, pkg, sub)
    return None


def resolve_py(src, module, names):
    if module.startswith("."):
        dots = len(module) - len(module.lstrip("."))
        pkg = os.path.dirname(src)
        for _ in range(dots - 1):
            pkg = os.path.dirname(pkg)
        rest = module.lstrip(".")
        base = os.path.join(pkg, *rest.split(".")) if rest else pkg
    else:
        base = os.path.join(*module.split("."))
    tries = [base + ".py", base + "/__init__.py"]
    names = [n.strip(" ()").split(" as ")[0].strip() for n in names.split(",")]
    tries += [os.path.join(base, n) + ".py" for n in names if n not in ("", "*")]
    # Projects often keep packages under src/.
    tries += ["src/" + t for t in tries]
    hits = [os.path.normpath(t) for t in tries if os.path.normpath(t) in fileset]
    # "from pkg import mod" points at mod, not at the package's __init__.
    specific = [h for h in hits if not h.endswith("__init__.py")]
    return specific or hits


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


def go_pkg_files(pkg_dir):
    return [f for f in sources if os.path.dirname(f) == pkg_dir and f.endswith(".go") and not f.endswith("_test.go")]


edges = defaultdict(set)
external = Counter()
# TS/JS configs and workspace packages, indexed before scanning sources.
tsconfig_cache = {}
tsconfig_by_dir = {}
js_packages = {}
pkg_imports = {}
for f in files:
    base = os.path.basename(f)
    d = os.path.dirname(f)
    if base == "tsconfig.json" or (base == "jsconfig.json" and d not in tsconfig_by_dir):
        tsconfig_by_dir[d] = f
    elif base == "package.json" and not TEST.search(f):
        pkg = read_jsonc(f)
        if pkg:
            if isinstance(pkg.get("imports"), dict):
                pkg_imports[d] = pkg["imports"]
            name = pkg.get("name")
            if isinstance(name, str) and name and name not in js_packages:
                js_packages[name] = (d, pkg)


def load_tsconfig(cfg_path, seen=frozenset()):
    if cfg_path in tsconfig_cache:
        return tsconfig_cache[cfg_path]
    if cfg_path in seen or cfg_path not in fileset:
        return None, {}
    data = read_jsonc(cfg_path)
    if not data:
        tsconfig_cache[cfg_path] = (None, {})
        return tsconfig_cache[cfg_path]
    cfg_dir = os.path.dirname(cfg_path)
    next_seen = seen | {cfg_path}
    base_dir = None
    paths_map = {}
    extends = data.get("extends")
    if isinstance(extends, str):
        extends = [extends]
    if isinstance(extends, list):
        for ext_spec in extends:
            if not isinstance(ext_spec, str):
                continue
            ext_norm = norm_repo_path(cfg_dir, ext_spec.replace("${configDir}", cfg_dir or "."))
            ext_path = ext_norm if ext_norm in fileset else (ext_norm + ".json" if ext_norm + ".json" in fileset else None)
            if ext_path:
                p_base, p_paths = load_tsconfig(ext_path, next_seen)
                if p_base is not None:
                    base_dir = p_base
                paths_map.update(p_paths)
    opts = data.get("compilerOptions")
    if isinstance(opts, dict):
        raw_base = opts.get("baseUrl")
        if isinstance(raw_base, str):
            base_dir = norm_repo_path(cfg_dir, raw_base.replace("${configDir}", cfg_dir or "."))
        raw_paths = opts.get("paths")
        if isinstance(raw_paths, dict):
            anchor = base_dir if isinstance(raw_base, str) else cfg_dir
            anchors = [anchor]
            if not isinstance(raw_base, str) and base_dir is not None and base_dir != cfg_dir:
                anchors.append(base_dir)
            for pat, targets in raw_paths.items():
                if not isinstance(pat, str) or not isinstance(targets, list):
                    continue
                resolved = []
                for t in targets:
                    if isinstance(t, str):
                        t_sub = t.replace("${configDir}", cfg_dir or ".")
                        for a in anchors:
                            cand = norm_repo_path(a, t_sub)
                            if cand not in resolved:
                                resolved.append(cand)
                if resolved:
                    paths_map[pat] = resolved
    tsconfig_cache[cfg_path] = (base_dir, paths_map)
    return tsconfig_cache[cfg_path]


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

for src in sources:
    text = read(src)
    ext = os.path.splitext(src)[1]
    if ext in JS_EXT:
        for spec in JS_IMPORT.findall(text):
            target = resolve_js(src, spec)
            if target:
                edges[src].add(target)
            elif not spec.startswith("."):
                parts = spec.split("/")
                external[("/".join(parts[:2]) if spec.startswith("@") else parts[0])] += 1
    elif ext == ".py":
        for module, names in PY_FROM.findall(text):
            hits = resolve_py(src, module, names)
            edges[src].update(hits)
            if not hits and not module.startswith("."):
                external[module.split(".")[0]] += 1
        for group in PY_IMPORT.findall(text):
            for module in group.split(","):
                module = module.strip().split(" ")[0]
                if not module:
                    continue
                hits = resolve_py(src, module, "")
                edges[src].update(hits)
                if not hits:
                    external[module.split(".")[0]] += 1
    elif ext == ".go":
        specs = GO_IMPORT_ONE.findall(text)
        for block in GO_IMPORT_BLOCK.findall(text):
            specs += re.findall(r'"([^"]+)"', block)
        for spec in specs:
            if go_module and spec.startswith(go_module + "/"):
                for target in go_pkg_files(spec[len(go_module) + 1:]):
                    edges[src].add(target)
            elif go_module and spec == go_module:
                for target in go_pkg_files(""):
                    edges[src].add(target)
            else:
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

for src in list(edges):
    edges[src].discard(src)
    if TEST.search(src):
        del edges[src]

# Sorted, so files with equal counts come out in the same order on every run.
indegree = Counter(t for targets in edges.values() for t in sorted(targets))


def lines(path):
    return read(path).count("\n")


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
for f in sources:
    if os.path.splitext(f)[1] in C_HEADER_EXT:
        continue
    # main() is often at the end of a large C file, past the usual read limit.
    c_main = os.path.splitext(f)[1] in C_SOURCE_EXT and not TEST.search(f) and C_MAIN.search(read(f, None))
    if f.count("/") <= 3 and (ENTRY_NAMES.search(f) or "if __name__" in read(f)[-3000:] or c_main):
        if indegree[f] == 0 or ENTRY_NAMES.search(f) or c_main:
            entries.append(f"{f} ({lines(f)} lines, imported by {indegree[f]})")
for e in entries[:20]:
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
print("## External packages used most (top 15)")
print(", ".join(f"{p} ({n})" for p, n in external.most_common(15)) or "none found")
