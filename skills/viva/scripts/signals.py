#!/usr/bin/env python3
"""List what an interviewer would notice in a project: the stack it chose, how it is tested
and shipped, and the things that invite a hard question.

Usage: python3 -I signals.py <repo path>
Every line is a lead with a location, not a verdict. Open the file before you write it down:
a pattern match can be a test fixture, an example or a comment.
Secrets are reported by kind and location only. Their values are never printed.
Output is capped so it fits in context.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

repo = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")

NOISE = re.compile(
    r"(^|/)(node_modules|vendor|dist|build|\.next|\.nuxt|\.svelte-kit|\.dart_tool|target|third_party|__pycache__|\.venv|venv|site-packages|\.git)/"
    r"|\.min\.(js|css)$|\.map$|(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|Cargo\.lock|poetry\.lock|uv\.lock|go\.sum)$"
)
TEST = re.compile(r"(^|/)(tests?|__tests__|spec|e2e|cypress)/|(^|/)test_[^/]*$|[._](test|spec)\.[a-z]+$|_test\.(go|py|dart)$|Tests?\.(java|kt|cs)$")
CODE_EXT = {
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte", ".py", ".go", ".rs", ".java", ".kt", ".dart",
    ".c", ".cc", ".cpp", ".h", ".hpp", ".cs", ".rb", ".php", ".swift", ".sql", ".sh",
}
TEXT_EXT = CODE_EXT | {".json", ".yaml", ".yml", ".toml", ".env", ".ini", ".cfg", ".conf", ".tf", ".md", ".txt", ".html"}

# Dependency name -> the decision it stands for. A name ending in "*" is a prefix.
ROLES = {
    "web framework": "next react vue nuxt svelte @sveltejs/kit angular @angular/core express fastify @nestjs/core hono koa remix astro "
                     "fastapi django flask starlette litestar tornado aiohttp streamlit gradio gin echo fiber chi actix-web axum rocket "
                     "spring-boot* rails laravel flutter react-native expo electron tauri",
    "database or ORM": "prisma @prisma/client drizzle-orm typeorm sequelize mongoose knex pg mysql2 better-sqlite3 @supabase/supabase-js "
                       "firebase firebase-admin sqlalchemy sqlmodel alembic psycopg psycopg2 psycopg2-binary asyncpg pymongo motor "
                       "django-ninja peewee tortoise-orm gorm sqlx diesel sea-orm neo4j neo4j-driver redis ioredis convex",
    "auth": "next-auth @auth/core @clerk/* passport lucia better-auth jsonwebtoken jose bcrypt bcryptjs argon2 python-jose pyjwt "
            "passlib authlib django-allauth fastapi-users @supabase/auth-helpers-nextjs @supabase/ssr keycloak-js",
    "AI and LLM": "openai anthropic @anthropic-ai/sdk ai @ai-sdk/* langchain langchain-* @langchain/* langgraph llama-index llama_index* "
                  "transformers sentence-transformers torch tensorflow huggingface-hub ollama litellm instructor dspy crewai autogen "
                  "google-generativeai @google/generative-ai cohere mistralai groq tiktoken guardrails-ai ragas deepeval",
    "vector search": "chromadb pinecone pinecone-client @pinecone-database/pinecone qdrant-client weaviate-client faiss-cpu faiss-gpu "
                     "pgvector milvus pymilvus lancedb",
    "queue or background work": "celery rq dramatiq arq huey bullmq bull agenda temporalio @temporalio/* kafka-python confluent-kafka "
                                "kafkajs pika amqplib inngest @trigger.dev/sdk apscheduler",
    "validation and types": "zod yup joi valibot pydantic marshmallow typescript mypy pyright",
    "state and data fetching": "redux @reduxjs/toolkit zustand jotai recoil mobx @tanstack/react-query swr @trpc/* graphql @apollo/client",
    "testing": "jest vitest mocha @playwright/test playwright cypress @testing-library/* pytest pytest-* hypothesis unittest2 tox nox "
               "supertest httpx testcontainers",
    "payments": "stripe @stripe/* paddle lemonsqueezy braintree tap-payments",
    "observability": "sentry-sdk @sentry/* opentelemetry* @opentelemetry/* prometheus-client prom-client structlog loguru pino winston "
                     "langsmith langfuse datadog ddtrace posthog posthog-js",
    "API style": "grpcio @grpc/grpc-js graphene strawberry-graphql ariadne @nestjs/graphql socket.io websockets ws trpc",
}
ROLE_OF = {}
ROLE_PREFIX = []
for role, names in ROLES.items():
    for n in names.split():
        if n.endswith("*"):
            ROLE_PREFIX.append((n[:-1], role))
        else:
            ROLE_OF[n] = role

# (label, regex, extensions or None for all text). Kept narrow: a wrong flag wastes the reader's time.
FLAGS = [
    ("CORS open to every origin", re.compile(r"""allow_origins\s*=\s*\[\s*["']\*["']|origin\s*:\s*["']\*["']|Access-Control-Allow-Origin["']?\s*[:,]\s*["']\*"""), None),
    ("TLS verification turned off", re.compile(r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*[\"']?0"), None),
    ("debug mode on in code or config", re.compile(r"\bdebug\s*=\s*True\b|\bDEBUG\s*=\s*True\b|app\.run\([^)]*debug\s*=\s*True"), {".py", ".env", ".ini", ".cfg"}),
    ("shell command built at run time", re.compile(r"shell\s*=\s*True|os\.system\(|child_process\.exec\(|\bexecSync\("), CODE_EXT),
    ("eval or exec on data", re.compile(r"(?<![\w.])eval\(|(?<![\w.])exec\(|new Function\("), {".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs"}),
    ("SQL built by string formatting", re.compile(r"""(execute|query|raw)\w*\(\s*f["']|["'](SELECT|INSERT|UPDATE|DELETE)\b[^"'\n]*["']\s*(\+|%\s*\(|\.format\()|(SELECT|INSERT|UPDATE|DELETE)\b[^`\n]*\$\{|\bf["'](SELECT|INSERT|UPDATE|DELETE)\b[^"'\n]*\{""", re.I), CODE_EXT),
    ("raw HTML injected into the page", re.compile(r"dangerouslySetInnerHTML|\bv-html=|\{@html\s|\.innerHTML\s*="), CODE_EXT),
    ("errors caught and dropped", re.compile(r"except\s*(Exception)?\s*:\s*(pass|\.\.\.)\s*$|except\s*(Exception)?\s*:\s*\n\s*(pass|\.\.\.)\s*$|catch\s*(\(\s*\w*\s*\))?\s*\{\s*\}", re.M), CODE_EXT),
    ("type checks switched off", re.compile(r"@ts-ignore|@ts-nocheck|#\s*type:\s*ignore|:\s*any\b|\bas any\b|<any>"), {".ts", ".tsx", ".py"}),
    ("pickle or unsafe YAML load", re.compile(r"pickle\.loads?\(|yaml\.load\((?![^)]*Loader\s*=\s*yaml\.SafeLoader)"), {".py"}),
    ("hard-coded local or private address", re.compile(r"""["'](https?|wss?|postgres(ql)?|mongodb|redis)://([^/\s@"']+@)?(localhost|127\.0\.0\.1|0\.0\.0\.0|192\.168\.)"""), CODE_EXT),
    ("TODO, FIXME or HACK left in code", re.compile(r"\b(TODO|FIXME|HACK|XXX)\b"), CODE_EXT),
]
SECRETS = [
    ("private key block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("API key (sk-...)", re.compile(r"\bsk-(proj-|ant-)?[A-Za-z0-9_-]{24,}")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("JWT or Supabase service key in source", re.compile(r"""["']eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}["']""")),
    ("password or secret assigned a literal", re.compile(r"""(?i)\b\w*(password|passwd|secret|api_?key|token)\w*["']?\s*(?::\s*[A-Za-z][\w\[\], |]*)?\s*[:=]\s*["'][^"'\s$<{]{8,}["']""")),
    ("user name and password inside a connection URL", re.compile(r"""\b[a-z][a-z0-9+]*://[^/\s:@"'${<]+:[^/\s@"'${<]+@""")),
]
ENV_SECRET = re.compile(r"(?im)^\s*(?:export\s+)?(\w*(?:SECRET|PASSWORD|PASSWD|TOKEN|KEY)\w*)\s*=\s*[\"']?[^\s\"'#]{6,}")
PY_ROUTE = re.compile(
    r"""^@(\w+)\.(get|post|put|patch|delete)\(\s*["']([^"']*)["']([^\n]*)\n(?:@[^\n]*\n)*\s*(?:async\s+)?def\s+\w+\s*\((.*?)\)\s*(?:->[^:\n]+)?:""",
    re.M | re.S,
)
JS_ROUTE = re.compile(r"""\b(?:app|router|server|api)\.(get|post|put|patch|delete)\(\s*["'`](/[^"'`]*)["'`]""")
NEXT_ROUTE = re.compile(r"^export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE)\b", re.M)
AUTH_WORD = re.compile(r"(?i)auth|user|token|login|session|permission|principal|verify|require|guard|api_?key")
# Import name where it differs from the package name, and packages that are used without an import.
IMPORT_NAME = {
    "python-jose": "jose", "pyjwt": "jwt", "python-multipart": "multipart", "scikit-learn": "sklearn", "pillow": "PIL",
    "pyyaml": "yaml", "beautifulsoup4": "bs4", "opencv-python": "cv2", "faiss-cpu": "faiss", "faiss-gpu": "faiss",
    "psycopg2-binary": "psycopg2", "llama-index": "llama_index", "google-generativeai": "google", "pinecone-client": "pinecone",
    "sentry-sdk": "sentry_sdk", "huggingface-hub": "huggingface_hub", "prometheus-client": "prometheus_client",
}
NOT_IMPORTED = re.compile(
    r"^(typescript|mypy|pyright|tox|nox|uvicorn|gunicorn|hypercorn|psycopg|psycopg2|psycopg2-binary|asyncpg|pymysql|mysqlclient"
    r"|pg|mysql2|better-sqlite3|prisma|alembic|tailwindcss|postcss|autoprefixer|eslint.*|prettier|vite|webpack|turbo|pytest.*"
    r"|jest|vitest|mocha|cypress|playwright|@playwright/test|@testing-library/.*|@types/.*|react-dom|python-multipart|pgvector)$"
)
IMPORTED = re.compile(
    r"""(?:from\s+|import\s+|require\(\s*|import\(\s*)["']([^"'./][^"']*)["']|^\s*(?:from|import)\s+([A-Za-z_][\w.]*)""", re.M
)
MODEL_NAME = re.compile(r"""["'`]((?:gpt-[\w.-]+|o[134]-[\w.-]+|claude-[\w.-]+|gemini-[\w.-]+|text-embedding-[\w.-]+|mistral-[\w.-]+|llama[\w.:-]+|command-r[\w.-]*|deepseek-[\w.-]+|all-MiniLM[\w.-]+|bge-[\w.-]+|jais[\w.-]*))["'`]""")
LLM_KNOB = re.compile(r"\b(temperature|max_tokens|top_p|chunk_size|chunk_overlap|top_k|similarity_top_k)\b[\"']?\s*(?::\s*[A-Za-z]\w*\s*)?[=:]\s*([\d.]+)", re.I)


def list_files():
    try:
        out = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-C", repo, "ls-files"], capture_output=True, text=True, check=True
        ).stdout
        files = out.splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError):
        files = []
        for root, dirs, names in os.walk(repo):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", ".venv", "venv", "__pycache__")]
            for n in names:
                files.append(os.path.relpath(os.path.join(root, n), repo))
    # A symlink can point outside the repo or at a device file, so it is never read.
    files = [f.replace(os.sep, "/") for f in files if not os.path.islink(os.path.join(repo, f))]
    return files, [f for f in files if not NOISE.search(f)]


def read(path, limit=300_000):
    try:
        with open(os.path.join(repo, path), encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


def load_json(path):
    try:
        data = json.loads(read(path, 2_000_000))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def role_of(name):
    key = name.lower()
    if key in ROLE_OF:
        return ROLE_OF[key]
    return next((role for prefix, role in ROLE_PREFIX if key.startswith(prefix)), None)


def section(title):
    print()
    print(f"## {title}")


all_files, files = list_files()  # all_files keeps lockfiles, which are noise everywhere but in one check
fileset = set(files)
names = Counter(os.path.basename(f) for f in files)
code = [f for f in files if os.path.splitext(f)[1] in CODE_EXT]
tests = [f for f in code if TEST.search(f)]


def find(pattern, limit=8):
    rx = re.compile(pattern)
    return [f for f in files if rx.search(f)][:limit]


# ---- dependencies ---------------------------------------------------------------------------
deps = defaultdict(set)  # dependency name -> manifests that list it
for f in files:
    base = os.path.basename(f)
    if f.count("/") > 4:
        continue
    if base == "package.json":
        pkg = load_json(f)
        for key in ("dependencies", "devDependencies", "peerDependencies"):
            if isinstance(pkg.get(key), dict):
                for name in pkg[key]:
                    deps[name].add(f)
    elif re.fullmatch(r"requirements[\w.-]*\.(txt|in)", base) or (base.endswith(".txt") and "requirements" in f):
        for line in read(f).splitlines():
            m = re.match(r"\s*([A-Za-z0-9][\w.-]*)", line)
            if m and not line.lstrip().startswith(("#", "-")):
                deps[m.group(1)].add(f)
    elif base in ("pyproject.toml", "Pipfile"):
        text = read(f)
        try:
            import tomllib

            data = tomllib.loads(text)
        except Exception:  # an old Python or a broken file: fall back to a plain scan
            data = {}
        found = list((data.get("project") or {}).get("dependencies") or [])
        for group in ((data.get("project") or {}).get("optional-dependencies") or {}).values():
            found += group
        for group in (data.get("dependency-groups") or {}).values():
            found += [d for d in group if isinstance(d, str)]
        poetry = (data.get("tool") or {}).get("poetry") or {}
        found += list((poetry.get("dependencies") or {}).keys())
        for group in (poetry.get("group") or {}).values():
            found += list((group.get("dependencies") or {}).keys())
        found += list((data.get("packages") or {}).keys()) + list((data.get("dev-packages") or {}).keys())
        if not data:
            found = re.findall(r"""^\s*["']?([A-Za-z0-9][\w.-]*)["']?\s*(?:[=<>~!\[]|$)""", text, re.M)
        for d in found:
            m = re.match(r"\s*([A-Za-z0-9][\w.-]*)", str(d))
            if m and m.group(1).lower() != "python":
                deps[m.group(1)].add(f)
    elif base == "go.mod":
        for name in re.findall(r"^\s*([\w.-]+\.[\w.-]+/\S+)\s+v[\d.]", read(f), re.M):
            deps[name].add(f)
    elif base == "Cargo.toml":
        block = re.search(r"^\[(?:workspace\.)?dependencies\][ \t]*$(.*?)(?=^\[|\Z)", read(f), re.M | re.S)
        for name in re.findall(r"^([\w-]+)\s*=", block.group(1) if block else "", re.M):
            deps[name].add(f)
    elif base == "pubspec.yaml":
        block = re.search(r"^dependencies:\s*$(.*?)(?=^\S|\Z)", read(f), re.M | re.S)
        for name in re.findall(r"^  ([\w-]+):", block.group(1) if block else "", re.M):
            deps[name].add(f)
    elif base in ("pom.xml", "build.gradle", "build.gradle.kts"):
        for name in re.findall(r"<artifactId>([\w.-]+)</artifactId>|[\"']([\w.-]+:[\w.-]+):[\w.${}-]+[\"']", read(f)):
            deps[(name[0] or name[1]).split(":")[-1]].add(f)
    elif base == "Gemfile":
        for name in re.findall(r"""^\s*gem\s+["']([\w-]+)["']""", read(f), re.M):
            deps[name].add(f)
    elif base == "composer.json":
        for name in (load_json(f).get("require") or {}):
            deps[name.split("/")[-1]].add(f)

print("## Stack: each line is a choice someone made, so each one can be asked about")
by_role = defaultdict(list)
for name in sorted(deps):
    role = role_of(name)
    if role:
        by_role[role].append(name)
for role in ROLES:
    if by_role[role]:
        print(f"{role}: {', '.join(by_role[role][:12])}")
other = [n for n in sorted(deps) if not role_of(n)]
if other:
    print(f"other dependencies: {', '.join(other[:25])}{' ...' if len(other) > 25 else ''}")
manifests = sorted({m for ms in deps.values() for m in ms})
print(f"manifests read: {', '.join(manifests[:10]) or 'none found'} | dependencies listed: {len(deps)}")
langs = Counter(os.path.splitext(f)[1] for f in code if not TEST.search(f))
print("languages by file count: " + (", ".join(f"{e} {n}" for e, n in langs.most_common(6)) or "no source files found"))

# ---- how it runs and ships ------------------------------------------------------------------
section("How it runs and ships")
infra = [
    ("container image", r"(^|/)Dockerfile[^/]*$"),
    ("compose file", r"(^|/)(docker-)?compose[^/]*\.ya?ml$"),
    ("Kubernetes or Helm", r"(^|/)(k8s|kubernetes|helm|charts|manifests|deploy)/[^/]*\.ya?ml$|(^|/)Chart\.yaml$|(^|/)kustomization\.ya?ml$"),
    ("Terraform or Pulumi", r"\.tf$|(^|/)Pulumi\.ya?ml$"),
    ("platform config", r"(^|/)(vercel\.json|netlify\.toml|fly\.toml|render\.yaml|railway\.(json|toml)|app\.yaml|Procfile|serverless\.ya?ml|wrangler\.toml|firebase\.json|amplify\.yml)$"),
    ("CI workflow", r"^\.github/workflows/[^/]+\.ya?ml$|^\.gitlab-ci\.yml$|^\.circleci/config\.yml$|^Jenkinsfile$|^azure-pipelines\.yml$|^bitbucket-pipelines\.yml$"),
    ("database migrations", r"(^|/)(migrations|alembic|versions)/[^/]+\.(py|sql|ts|js)$|(^|/)prisma/migrations/"),
    ("schema file", r"(^|/)schema\.(prisma|sql|graphql)$|(^|/)models\.py$|\.proto$|(^|/)openapi\.(ya?ml|json)$"),
    ("env template", r"(^|/)\.env\.(example|sample|template)$|(^|/)env\.example$"),
    ("Makefile or task runner", r"^(Makefile|justfile|Taskfile\.ya?ml)$"),
]
have = {}
for label, pattern in infra:
    hits = find(pattern)
    have[label] = hits
    if hits:
        print(f"{label}: {', '.join(hits[:5])}{' ...' if len(hits) > 5 else ''}")
for f in have["compose file"][:2]:
    services = re.search(r"^services:\s*$(.*?)(?=^\S|\Z)", read(f), re.M | re.S)
    found = re.findall(r"^  ([\w.-]+):\s*$", services.group(1) if services else "", re.M)
    images = re.findall(r"^\s+image:\s*[\"']?([\w./:-]+)", read(f), re.M)
    if found:
        print(f"services in {f}: {', '.join(found[:12])} | images: {', '.join(sorted(set(images))[:8]) or 'built locally'}")
ci_text = " ".join(read(f) for f in have["CI workflow"][:6])
if have["CI workflow"]:
    runs_tests = bool(re.search(r"\b(pytest|jest|vitest|go test|cargo test|npm (run )?test|pnpm (run )?test|yarn test|flutter test|mvn (test|verify)|gradle\w* test|playwright)\b", ci_text))
    deploys = bool(re.search(r"\b(deploy|kubectl|helm upgrade|docker push|terraform apply|vercel|flyctl|gcloud run)\b", ci_text))
    print(f"CI runs tests: {'yes' if runs_tests else 'no sign of it'} | CI deploys: {'yes' if deploys else 'no sign of it'}")
missing = [label for label in ("container image", "CI workflow", "env template") if not have[label]]
if missing:
    print(f"not found: {', '.join(missing)}")

# ---- quality signals ------------------------------------------------------------------------
section("Tests and guard rails")
non_test = [f for f in code if not TEST.search(f)]
print(f"test files: {len(tests)} | other source files: {len(non_test)}")
if tests:
    top = Counter(f.split("/")[0] if "/" in f else "." for f in tests).most_common(4)
    print("where tests live: " + ", ".join(f"{d}/ {n}" for d, n in top))
guards = [
    ("lint or format config", r"(^|/)(\.eslintrc[^/]*|eslint\.config\.[cm]?[jt]s|\.prettierrc[^/]*|biome\.jsonc?|ruff\.toml|\.ruff\.toml|\.flake8|\.pylintrc|\.golangci\.ya?ml|rustfmt\.toml|analysis_options\.yaml)$"),
    ("pre-commit hooks", r"(^|/)(\.pre-commit-config\.yaml|\.husky/[^/]+|lefthook\.yml)$"),
    ("lockfile", r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|poetry\.lock|uv\.lock|Pipfile\.lock|Cargo\.lock|go\.sum|pubspec\.lock|Gemfile\.lock|composer\.lock)$"),
    ("LLM evaluation files", r"(^|/)(evals?|evaluation|benchmarks?)/[^/]+\.(py|ts|js|json|jsonl|ya?ml|csv)$|(^|/)[^/]*(eval|ragas|golden)[^/]*\.(py|jsonl|csv)$"),
    ("prompt files", r"(^|/)prompts?/[^/]+|(^|/)[^/]*prompt[^/]*\.(md|txt|py|ts|ya?ml|jinja2?)$"),
]
for label, pattern in guards:
    rx = re.compile(pattern)
    hits = sorted(f for f in all_files if rx.search(f))[:5]
    print(f"{label}: {', '.join(hits) if hits else 'not found'}")
if "pyproject.toml" in fileset:
    tools = sorted(set(re.findall(r"^\[tool\.(ruff|mypy|pyright|black|pytest|coverage|isort)", read("pyproject.toml"), re.M)))
    if tools:
        print(f"configured in pyproject.toml: {', '.join(tools)}")
for f in find(r"(^|/)tsconfig\.json$", 3):
    strict = re.search(r'"strict"\s*:\s*(true|false)', read(f))
    print(f"{f} strict mode: {strict.group(1) if strict else 'not set'}")

# ---- flags ----------------------------------------------------------------------------------
section("Things an interviewer would ask about (open each location before you rely on it)")
tracked_env = [f for f in files if re.search(r"(^|/)\.env(\.(local|prod|production|dev|development|staging))?$", f)]
if tracked_env:
    print(f"env files committed to the repo: {', '.join(tracked_env[:6])}")
big_data = [f for f in files if re.search(r"\.(sqlite3?|db|pem|key|p12|pfx|keystore|jks)$", f)]
if big_data:
    print(f"database or key files committed to the repo: {', '.join(big_data[:6])}")

flag_hits = defaultdict(list)
imported = set()
route_lines = []
secret_hits = []
model_hits = defaultdict(list)
knob_hits = defaultdict(list)
scanned = 0
for f in files:
    ext = os.path.splitext(f)[1]
    base = os.path.basename(f)
    if ext not in TEXT_EXT and not base.startswith(".env") and base not in ("Dockerfile",):
        continue
    if scanned >= 6000:
        break
    scanned += 1
    text = read(f)
    if not text:
        continue
    is_test = bool(TEST.search(f))
    is_doc = ext in (".md", ".txt")
    example = bool(re.search(r"\.(example|sample|template)$|(^|/)(examples?|fixtures?|docs?)/", f))

    def where(match):
        return f"{f}:{text.count(chr(10), 0, match.start()) + 1}"

    if not is_doc and not is_test:
        for label, rx in SECRETS:
            if example and label.startswith("password"):
                continue
            for m in list(rx.finditer(text))[:3]:
                secret_hits.append(f"{label} at {where(m)}")
        if base.startswith(".env") and not example:
            for m in list(ENV_SECRET.finditer(text))[:6]:
                secret_hits.append(f"value set for {m.group(1)} at {where(m)}")
    if ext in CODE_EXT:
        for m in IMPORTED.finditer(text):
            name = m.group(1) or m.group(2)
            imported.add(name.split("/")[0] if not name.startswith("@") else "/".join(name.split("/")[:2]))
            imported.add(name.split(".")[0])
    if ext == ".py" and not is_test:
        for m in PY_ROUTE.finditer(text):
            deps_seen = re.findall(r"Depends\(\s*([\w.]+)", m.group(4) + m.group(5))
            auth = any(AUTH_WORD.search(d) for d in deps_seen)
            route_lines.append(f"{m.group(2).upper()} {m.group(3) or '/'} at {where(m)}{'' if auth else ' - no auth dependency in its signature'}")
    elif ext in (".js", ".ts", ".mjs", ".cjs") and not is_test:
        for m in JS_ROUTE.finditer(text):
            route_lines.append(f"{m.group(1).upper()} {m.group(2)} at {where(m)}")
        if re.search(r"(^|/)route\.[jt]s$", f):
            for m in NEXT_ROUTE.finditer(text):
                route_lines.append(f"{m.group(1)} {os.path.dirname(f)} at {where(m)}")
    if is_test or is_doc or example:
        continue
    for label, rx, exts in FLAGS:
        if exts is not None and ext not in exts and not base.startswith(".env"):
            continue
        found = list(rx.finditer(text))
        if found:
            flag_hits[label].append((len(found), where(found[0])))
    if ext in CODE_EXT or ext in (".json", ".yaml", ".yml", ".toml", ".env") or base.startswith(".env"):
        for m in MODEL_NAME.finditer(text):
            model_hits[m.group(1)].append(where(m))
        for m in LLM_KNOB.finditer(text):
            knob_hits[f"{m.group(1)}={m.group(2)}"].append(where(m))

for line in list(dict.fromkeys(secret_hits))[:15]:
    print(f"possible secret in a tracked file: {line}")
for label, _, _ in FLAGS:
    hits = flag_hits.get(label)
    if hits:
        total = sum(n for n, _ in hits)
        spots = ", ".join(loc for _, loc in sorted(hits, key=lambda h: -h[0])[:4])
        print(f"{label}: {total} in {len(hits)} files, e.g. {spots}")


def is_imported(dep):
    key = dep.lower()
    names = {dep, key, key.replace("-", "_"), key.replace("-", ""), IMPORT_NAME.get(key, key)}
    return bool(names & imported) or any(i.lower().startswith(key.replace("-", "_")) for i in imported)


unused = [d for d in sorted(deps) if role_of(d) and not NOT_IMPORTED.match(d.lower()) and not is_imported(d)]
if unused and imported:
    print(f"declared in a manifest but no import found: {', '.join(unused[:12])} (do not claim to use these without checking)")

absent = []
if non_test and not tests:
    absent.append("no test files")
if non_test and not have["CI workflow"]:
    absent.append("no CI")
orm = [d for d in ("sqlalchemy", "sqlmodel", "prisma", "@prisma/client", "typeorm", "sequelize", "drizzle-orm", "django", "gorm") if d in {k.lower() for k in deps}]
if orm and not have["database migrations"]:
    absent.append(f"an ORM ({orm[0]}) but no migration files")
if by_role["web framework"] and not by_role["auth"]:
    absent.append("a web framework but no auth library in the manifests (check how requests are authenticated)")
if by_role["AI and LLM"] and not any(re.search(guards[3][1], f) for f in all_files):
    absent.append("LLM calls but no evaluation files (how do you know the answers are good?)")
if by_role["web framework"] and not by_role["observability"]:
    absent.append("no logging, tracing or error-reporting library in the manifests")
if not any(re.match(r"(?i)readme", f) for f in files):
    absent.append("no README")
for item in absent:
    print(f"missing: {item}")
if not (secret_hits or flag_hits or absent or tracked_env or big_data):
    print("nothing matched")

if model_hits or knob_hits:
    section("Model and retrieval settings found in code (each number is a choice to defend)")
    for name, spots in sorted(model_hits.items(), key=lambda kv: -len(kv[1]))[:10]:
        print(f"model {name}: {len(spots)} uses, e.g. {', '.join(spots[:3])}")
    for knob, spots in sorted(knob_hits.items(), key=lambda kv: -len(kv[1]))[:12]:
        print(f"{knob}: {', '.join(spots[:3])}")

section("Numbers to know by heart")
total_lines = 0
for f in non_test[:4000]:
    total_lines += read(f, 2_000_000).count("\n")
print(f"source files, tests left out: {len(non_test)} | lines in them: {total_lines} | test files: {len(tests)} | dependencies: {len(deps)}")
routes = 0
tables = 0
for f in non_test[:4000]:
    ext = os.path.splitext(f)[1]
    if ext not in (".py", ".js", ".ts", ".tsx", ".go", ".java", ".kt", ".rb", ".php", ".prisma", ".sql"):
        continue
    text = read(f)
    routes += len(re.findall(r"@(?:app|router|api|bp|blueprint)\.(?:get|post|put|patch|delete|route)\(|\b(?:app|router)\.(?:get|post|put|patch|delete)\(\s*[\"'`/]|@(?:Get|Post|Put|Patch|Delete|RequestMapping)Mapping?\(|export\s+(?:async\s+)?function\s+(?:GET|POST|PUT|PATCH|DELETE)\b", text))
    tables += len(re.findall(r"__tablename__\s*=|^\s*CREATE TABLE\b|class\s+\w+\(models\.Model\)|@Entity\b", text, re.M | re.I))
for f in find(r"schema\.prisma$", 3):
    tables += len(re.findall(r"^model\s+\w+\s*\{", read(f), re.M))
pages = len(find(r"(^|/)(app|pages)/.*(page|route)\.(tsx?|jsx?)$", 10_000))
print(f"HTTP route handlers found: {routes} | page or route files (Next.js style): {pages} | tables or models found: {tables}")
if route_lines:
    print("routes (first 40). 'no auth dependency' is a lead: check the router and middleware before you rely on it:")
    for line in route_lines[:40]:
        print(f"  {line}")
print("ask the owner for what the code cannot show: users, request volume, latency, cost per month, team size, time to build")
