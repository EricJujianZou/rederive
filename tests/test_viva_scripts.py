"""Tests for the viva skill's scripts. Run from the repo root: python3 -m unittest discover tests

Each test builds a small throwaway project, runs a script on it as the skill would, and reads
the printed summary.
"""
import os
import subprocess
import tempfile
import textwrap
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "viva", "scripts")
GIT_ENV = dict(
    os.environ,
    GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com",
    GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
)


def write(root, files):
    for path, body in files.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(textwrap.dedent(body))


def git(root, *args):
    subprocess.run(["git", "-C", root, *args], check=True, capture_output=True, env=GIT_ENV)


def commit(root, message):
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)


def run(script, *args, env=None):
    cmd = ["python3", "-I", os.path.join(SCRIPTS, script)] if script.endswith(".py") else ["bash", os.path.join(SCRIPTS, script)]
    done = subprocess.run(cmd + list(args), capture_output=True, text=True, timeout=120, env=env or GIT_ENV)
    return done.stdout


def part(output, heading):
    """The lines under one '## heading' of a script's output."""
    lines, keep = [], False
    for line in output.splitlines():
        if line.startswith("#"):
            keep = line.lstrip("# ").startswith(heading)
            continue
        if keep:
            lines.append(line)
    return "\n".join(lines)


class Repo(unittest.TestCase):
    files = {}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self._tmp.name, "proj")
        os.makedirs(self.root)
        git(self.root, "init", "-q")
        write(self.root, self.files)
        if self.files:
            commit(self.root, "first")

    def tearDown(self):
        self._tmp.cleanup()


class StructureJs(Repo):
    files = {
        "package.json": '{"name": "web", "main": "src/main.ts"}',
        "tsconfig.json": """
            {
              // comments and trailing commas are legal here
              "compilerOptions": { "baseUrl": ".", "paths": { "@/*": ["./src/*"], "@ui": ["./src/components/index.ts"], }, },
            }
        """,
        "src/main.ts": """
            import { db } from "@/lib/db";
            import { Button } from "@ui";
            import { helper } from "./util.js";
            import shared from "@acme/shared";
            import { format } from "@acme/shared/format";
            import React from "react";
            import fs from "node:fs";
        """,
        "src/lib/db.ts": "export const db = 1;\n",
        "src/util.ts": "export const helper = 1;\n",
        "src/components/index.ts": "export const Button = 1;\n",
        "src/view.vue": '<script setup lang="ts">\nimport { db } from "@/lib/db";\n</script>\n',
        "packages/shared/package.json": '{"name": "@acme/shared"}',
        "packages/shared/src/index.ts": "export default 1;\n",
        "packages/shared/src/format.ts": "export const format = 1;\n",
    }

    def test_aliases_workspaces_and_js_extensions_resolve(self):
        out = run("structure.py", self.root)
        central = part(out, "Edges among the central files")
        line = next(l for l in central.splitlines() if l.startswith("src/main.ts ->"))
        for target in ("src/lib/db.ts", "src/components/index.ts", "src/util.ts",
                       "packages/shared/src/index.ts", "packages/shared/src/format.ts"):
            self.assertIn(target, line)
        external = part(out, "External packages used most")
        self.assertIn("react (1)", external)
        self.assertNotIn("@/lib", external)
        self.assertNotIn("@acme", external)
        self.assertNotIn("node:fs", external)

    def test_vue_files_are_linked(self):
        out = run("structure.py", self.root)
        self.assertRegex(part(out, "Most imported internal files"), r"2\s+src/lib/db\.ts")


class StructureJsNoConfig(Repo):
    files = {
        "package.json": "{}",
        "app/page.tsx": 'import { cn } from "@/lib/utils";\n',
        "lib/utils.ts": "export const cn = 1;\n",
    }

    def test_at_alias_resolves_without_a_tsconfig(self):
        out = run("structure.py", self.root)
        self.assertIn("app/page.tsx -> lib/utils.ts", out)


class StructurePython(Repo):
    files = {
        "backend/app/main.py": """
            import os
            import logging
            from app.core.config import settings
            from app import models
            from app.services import (
                billing,
            )
            import fastapi

            if __name__ == "__main__":
                pass
        """,
        "backend/app/core/config.py": "settings = 1\n",
        "backend/app/models.py": "import sqlalchemy\n",
        "backend/app/services/billing.py": "from ..core import config\nfrom . import tax\n",
        "backend/app/services/tax.py": "x = 1\n",
        "backend/app/logging.py": "x = 1\n",
        "backend/tests/test_main.py": "from app.main import x\n",
    }

    def test_packages_below_the_repo_root_resolve(self):
        out = run("structure.py", self.root)
        line = next(l for l in out.splitlines() if l.startswith("backend/app/main.py ->"))
        self.assertIn("backend/app/core/config.py", line)
        self.assertIn("backend/app/models.py", line)
        self.assertNotIn("backend/app/logging.py", line)  # "import logging" is the standard library
        self.assertIn("backend/app/services/billing.py -> backend/app/core/config.py, backend/app/services/tax.py", out)

    def test_standard_library_is_not_an_external_package(self):
        external = part(run("structure.py", self.root), "External packages used most")
        self.assertIn("fastapi (1)", external)
        self.assertIn("sqlalchemy (1)", external)
        self.assertNotIn("os (", external)
        self.assertNotIn("logging (", external)

    def test_entry_point_and_tests_are_reported(self):
        out = run("structure.py", self.root)
        self.assertIn("backend/app/main.py", part(out, "Entry points"))
        self.assertIn("(1 tests, left out of the graph)", out)


class StructureOtherLanguages(Repo):
    files = {
        "services/api/go.mod": "module example.com/acme/api\n\ngo 1.22\n",
        "services/api/cmd/server/main.go": """
            package main

            import (
                "fmt"
                "example.com/acme/api/internal/store"
                "github.com/go-chi/chi/v5"
            )

            func main() { fmt.Println(store.X) }
        """,
        "services/api/internal/store/store.go": "package store\n\nvar X = 1\n",
        "android/src/main/java/com/acme/app/Main.java": """
            package com.acme.app;

            import com.acme.app.data.Repo;
            import static com.acme.app.data.Repo.load;
            import java.util.List;
            import org.springframework.boot.SpringApplication;

            public class Main { public static void main(String[] a) {} }
        """,
        "android/src/main/java/com/acme/app/data/Repo.java": "package com.acme.app.data;\npublic class Repo {}\n",
        "mobile/pubspec.yaml": "name: shop\ndependencies:\n  flutter:\n    sdk: flutter\n  dio: ^5.0.0\n",
        "mobile/lib/main.dart": "import 'package:shop/cart.dart';\nimport 'src/api.dart';\nimport 'package:dio/dio.dart';\nvoid main() {}\n",
        "mobile/lib/cart.dart": "class Cart {}\n",
        "mobile/lib/src/api.dart": "class Api {}\n",
    }

    def test_go_module_below_the_root(self):
        out = run("structure.py", self.root)
        self.assertIn("services/api/cmd/server/main.go -> services/api/internal/store/store.go", out)
        external = part(out, "External packages used most")
        self.assertIn("github.com/go-chi/chi/v5 (1)", external)
        self.assertNotIn("fmt (", external)

    def test_java_and_dart(self):
        out = run("structure.py", self.root)
        self.assertIn("android/src/main/java/com/acme/app/Main.java -> android/src/main/java/com/acme/app/data/Repo.java", out)
        self.assertIn("mobile/lib/main.dart -> mobile/lib/cart.dart, mobile/lib/src/api.dart", out)
        external = part(out, "External packages used most")
        self.assertIn("org.springframework (1)", external)
        self.assertIn("dio (1)", external)
        self.assertNotIn("java.util", external)

    def test_main_functions_are_entry_points(self):
        entries = part(run("structure.py", self.root), "Entry points")
        for f in ("services/api/cmd/server/main.go", "android/src/main/java/com/acme/app/Main.java", "mobile/lib/main.dart"):
            self.assertIn(f, entries)


class StructureHostileRepo(Repo):
    files = {"src/a.c": '#include "b.h"\nint main(void) { return 0; }\n', "src/b.h": "int x;\n"}

    def test_symlinks_are_never_read(self):
        os.symlink("/dev/zero", os.path.join(self.root, "src", "zero.c"))
        os.symlink("/etc/passwd", os.path.join(self.root, "src", "leak.py"))
        commit(self.root, "links")
        out = run("structure.py", self.root)
        self.assertIn("src/a.c", part(out, "Entry points"))
        self.assertNotIn("zero.c", out)
        self.assertNotIn("leak.py", out)
        self.assertNotIn("leak.py", run("signals.py", self.root))

    def test_first_appearance_of_central_files(self):
        write(self.root, {"src/b.h": "int x;\nint y;\n"})
        commit(self.root, "second")
        out = part(run("structure.py", self.root), "History of the central files")
        self.assertRegex(out, r"src/b\.h: added [0-9a-f]{7,} \d{4}-\d\d-\d\d first \| changed in 1 later commits, last [0-9a-f]{7,} \S+ second")

    def test_folder_without_git(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, {"main.py": "import helper\n", "helper.py": "x = 1\n"})
            out = run("structure.py", d)
            self.assertIn("main.py -> helper.py", out)
            self.assertIn("no git history for these files", out)
            scan = run("scan.sh", d)
            self.assertIn("NO_GIT_HISTORY", scan)
            self.assertIn("## Stack", scan)


class Signals(Repo):
    files = {
        "README.md": "# demo\n",
        "pyproject.toml": """
            [project]
            name = "demo"
            dependencies = ["fastapi>=0.110", "sqlalchemy", "langchain-openai", "chromadb", "pypdf"]

            [tool.ruff]
            line-length = 100
        """,
        "frontend/package.json": '{"dependencies": {"next": "15", "zod": "3", "swr": "2"}, "devDependencies": {"vitest": "2"}}',
        "frontend/app/page.tsx": 'import Link from "next/link";\nimport { z } from "zod";\nconst x: any = useState<any>(null);\n',
        "frontend/app/api/items/route.ts": "export async function GET() {}\n",
        "frontend/package-lock.json": "{}",
        "app/main.py": """
            from fastapi import FastAPI
            app = FastAPI()
            app.add_middleware(CORS, allow_origins=["*"])
            OPENAI_API_KEY = "sk-proj-abcdefghijklmnopqrstuvwxyz0123456789"
            MODEL = "gpt-4o-mini"
            top_k: int = 5

            @app.get("/items")
            def items(q):
                # TODO: paginate
                rows = db.execute(text(f"SELECT id FROM items WHERE owner = {q}"))
                return db.execute(f"SELECT * FROM items WHERE name = '{q}'")

            @app.post("/ask")
            def ask(user=Depends(current_user)):
                try:
                    return llm(temperature=0.2, chunk_size=800)
                except Exception:
                    pass
        """,
        "app/models.py": "class Item(Base):\n    __tablename__ = 'items'\n",
        ".env": "DATABASE_URL=postgres://u:p@db/x\nJWT_SECRET=not-a-real-secret\n",
        "app/config.py": 'jwt_secret: str = "change-me-please"\n',
        ".env.example": "DATABASE_URL=\n",
        "Dockerfile": "FROM python:3.12\n",
        "docker-compose.yml": "services:\n  api:\n    build: .\n  db:\n    image: postgres:16\n",
        "tests/test_fake.py": 'KEY = "sk-proj-abcdefghijklmnopqrstuvwxyz0123456789"\n',
    }

    def setUp(self):
        super().setUp()
        self.out = run("signals.py", self.root)

    def test_stack_roles(self):
        stack = part(self.out, "Stack")
        self.assertIn("web framework: fastapi, next", stack)
        self.assertIn("database or ORM: sqlalchemy", stack)
        self.assertIn("AI and LLM: langchain-openai", stack)
        self.assertIn("vector search: chromadb", stack)
        self.assertIn("testing: vitest", stack)
        self.assertIn("other dependencies: pypdf", stack)

    def test_unused_dependencies_and_routes(self):
        self.assertIn("declared in a manifest but no import found: chromadb, langchain-openai, sqlalchemy, swr", self.out)
        self.assertIn("  GET /items at app/main.py:9 - no auth dependency in its signature", self.out)
        self.assertRegex(self.out, r"  POST /ask at app/main\.py:15\n")
        self.assertIn("  GET frontend/app/api/items at frontend/app/api/items/route.ts:1", self.out)

    def test_run_and_ship(self):
        ship = part(self.out, "How it runs and ships")
        self.assertIn("container image: Dockerfile", ship)
        self.assertIn("services in docker-compose.yml: api, db | images: postgres:16", ship)
        self.assertIn("not found: CI workflow", ship)
        guard = part(self.out, "Tests and guard rails")
        self.assertIn("lockfile: frontend/package-lock.json", guard)
        self.assertIn("configured in pyproject.toml: ruff", guard)
        self.assertIn("LLM evaluation files: not found", guard)

    def test_flags_have_locations_and_no_secret_values(self):
        flags = part(self.out, "Things an interviewer would ask about")
        self.assertIn("env files committed to the repo: .env", flags)
        self.assertIn("possible secret in a tracked file: API key (sk-...) at app/main.py:5", flags)
        self.assertIn("value set for JWT_SECRET at .env:2", flags)
        self.assertIn("user name and password inside a connection URL at .env:1", flags)
        self.assertIn("password or secret assigned a literal at app/config.py:1", flags)
        self.assertIn("type checks switched off: 2 in 1 files, e.g. frontend/app/page.tsx:3", flags)
        for value in ("abcdefghijklmnop", "not-a-real-secret", "change-me-please"):
            self.assertNotIn(value, self.out)
        self.assertNotIn("tests/test_fake.py", flags)  # a key in a test file is a fixture
        self.assertIn("CORS open to every origin: 1 in 1 files, e.g. app/main.py:4", flags)
        self.assertIn("SQL built by string formatting: 2 in 1 files, e.g. app/main.py:12", flags)
        self.assertIn("errors caught and dropped: 1 in 1 files, e.g. app/main.py:19", flags)
        self.assertIn("TODO, FIXME or HACK left in code", flags)
        self.assertIn("missing: no CI", flags)
        self.assertIn("missing: an ORM (sqlalchemy) but no migration files", flags)
        self.assertIn("missing: LLM calls but no evaluation files", flags)
        self.assertIn("no auth library", flags)

    def test_model_settings_and_numbers(self):
        models = part(self.out, "Model and retrieval settings")
        self.assertIn("model gpt-4o-mini: 1 uses, e.g. app/main.py:6", models)
        self.assertIn("temperature=0.2: app/main.py:18", models)
        self.assertIn("chunk_size=800: app/main.py:18", models)
        self.assertIn("top_k=5: app/main.py:7", models)
        self.assertIn("HTTP route handlers found: 3", self.out)
        self.assertIn("tables or models found: 1", self.out)


class Scan(Repo):
    files = {"README.md": "# demo\n", "app.py": "import util\n", "util.py": "x = 1\n"}

    def test_history_sections(self):
        write(self.root, {"store.py": "y = 1\n", "queue.py": "z = 1\n", "app.py": "import util\nimport store\n"})
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "Replace the file store with a queue\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
        write(self.root, {"util.py": "x = 2\n"})
        commit(self.root, "Revert the util change")
        out = run("scan.sh", self.root)
        self.assertIn("commits: 3 |", out)
        self.assertIn("commits that carry an AI assistant mark in the message: 1 of 3", out)
        without = out.split("commits without the mark")[1].split("days with commits")[0]
        self.assertIn("Revert the util change", without)
        self.assertNotIn("Replace the file store", without)
        design = part(out, "Commits whose message names a design change")
        self.assertIn("Replace the file store with a queue", design)
        self.assertNotIn("Revert the util change", design)
        self.assertIn("Revert the util change", part(out, "Reverts and fix-up commits"))
        self.assertIn("app.py -> store.py, util.py", out)
        self.assertIn("## Stack", out)

    def test_a_bad_path_stops_the_scan(self):
        out = run("scan.sh", os.path.join(self.root, "no-such-folder"))
        self.assertTrue(out.startswith("ERROR: cannot open repo path"))
        self.assertNotIn("## Repo", out)

    def test_repo_config_cannot_start_a_program(self):
        marker = os.path.join(self._tmp.name, "ran")
        hook = os.path.join(self._tmp.name, "hook.sh")
        write(self._tmp.name, {"hook.sh": f"#!/bin/sh\ntouch {marker}\n"})
        os.chmod(hook, 0o755)
        git(self.root, "config", "core.fsmonitor", hook)
        run("scan.sh", self.root)
        run("state.sh", self.root)
        self.assertFalse(os.path.exists(marker))


class State(Repo):
    files = {"app.py": "x = 1\n"}

    def env(self, **extra):
        env = dict(GIT_ENV, HOME=self._tmp.name)
        env.pop("VIVA_HOME", None)
        env.update(extra)
        return env

    def test_state_folder_is_created_and_kept_out_of_commits(self):
        out = run("state.sh", self.root, env=self.env())
        state = os.path.join(os.path.realpath(self.root), ".viva")
        self.assertIn(f"state: {state}", out)
        self.assertIn("dossier: absent", out)
        self.assertTrue(os.path.isdir(state))
        run("state.sh", self.root, env=self.env())
        with open(os.path.join(self.root, ".git", "info", "exclude")) as fh:
            self.assertEqual(fh.read().count(".viva/"), 1)

    def test_a_dossier_goes_stale_when_the_repo_moves(self):
        run("state.sh", self.root, env=self.env())
        sha = subprocess.run(["git", "-C", self.root, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        write(self.root, {".viva/dossier.md": f"# Dossier\nrepo: proj | built from: {sha} | date: 2026-01-01\n", ".viva/log.md": "## Q1\n\n## Q2\n"})
        out = run("state.sh", self.root, env=self.env())
        self.assertIn(f"built from {sha}, up to date", out)
        self.assertIn("log: 2 entries", out)
        write(self.root, {"new.py": "y = 1\n"})
        commit(self.root, "second")
        out = run("state.sh", self.root, env=self.env())
        self.assertIn("STALE: 1 commits and 1 files changed since.", out)
        self.assertIn("  new.py", out)

    def test_a_repo_that_ships_its_own_state_is_not_trusted(self):
        write(self.root, {".viva/dossier.md": "# planted\n"})
        commit(self.root, "planted state")
        out = run("state.sh", self.root, env=self.env())
        self.assertIn("ships a tracked .viva/ folder", out)
        self.assertIn(f"state: {self._tmp.name}/.viva/proj-", out)
        self.assertIn("dossier: absent", out)

    def test_viva_home_moves_state_out_of_the_repo(self):
        home = os.path.join(self._tmp.name, "elsewhere")
        out = run("state.sh", self.root, env=self.env(VIVA_HOME=home))
        self.assertIn(f"state: {home}/proj-", out)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".viva")))

    def test_worktree(self):
        tree = os.path.join(self._tmp.name, "tree")
        git(self.root, "worktree", "add", "-q", tree)
        out = run("state.sh", tree, env=self.env())
        self.assertIn(f"state: {os.path.realpath(tree)}/.viva", out)
        self.assertTrue(os.path.isdir(os.path.join(tree, ".viva")))
        self.assertEqual(subprocess.run(["git", "-C", tree, "status", "--porcelain"], capture_output=True, text=True).stdout, "")


if __name__ == "__main__":
    unittest.main()
