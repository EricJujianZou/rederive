# Decision classes

Use this list when building the dossier, so that no kind of decision is skipped. For each class: what to look for in the repo, the alternatives an interviewer has in mind, and the objection they usually raise. Skip a class that does not apply. A project rarely has decisions in all of them.

A decision belongs in the dossier when three things hold: there was a realistic alternative, the difference matters to how the system behaves or costs, and an interviewer could ask about it within the first twenty minutes.

## Contents

1. Purpose and scope
2. Stack
3. Architecture and boundaries
4. Data
5. AI and LLM
6. Security and trust
7. Failure and reliability
8. Performance, scale and cost
9. Testing and quality
10. Delivery and operations
11. Compliance, privacy and locale
12. How it was built

## 1. Purpose and scope

- **Look for:** the README's opening, the first commits, the features that exist and the obvious ones that do not.
- **Decisions:** who the user is, the one job the product does, what was deliberately left out, build or buy.
- **Alternatives:** an existing product or library, a smaller first version, a different user.
- **Usual objection:** "Why does this need to exist? Why did you not just use X?" The scope cuts are often the best material in the whole interview, because they show judgment under limits.

## 2. Stack

- **Look for:** the scan's "Stack" section, manifests, Dockerfiles.
- **Decisions:** language, web framework, database, ORM or query layer, auth provider, hosting platform, each dependency that shapes the architecture.
- **Alternatives:** the two or three obvious rivals in each slot (Postgres, MySQL, MongoDB, SQLite; FastAPI, Django, Flask; Next.js, a plain SPA with an API; a managed auth service or your own).
- **Usual objection:** "Did you choose this, or was it what you knew, or what the assistant produced?" Familiarity is a legitimate reason when it is said plainly and paired with what the choice costs. Record what the code relies on that a rival would not give (transactions, a type system, server rendering), because that is the defensible part.

## 3. Architecture and boundaries

- **Look for:** the import graph (most imported files, orchestrators), the top-level layout, service boundaries in compose or Kubernetes files, how the frontend reaches the backend.
- **Decisions:** monolith or services, layering (routes, services, repositories), where business rules live, sync or async, request/response or events, API style (REST, GraphQL, RPC, WebSocket), where state lives, client or server rendering.
- **Alternatives:** the simpler shape and the more distributed shape of the same thing.
- **Usual objection:** "Why this many moving parts?" or its opposite, "Where does this fall over as one process?" Note any layer that exists in name only (a service class that just forwards calls), because an interviewer reading the code will find it.

## 4. Data

- **Look for:** schema files, migrations, models, indexes, how ids are made, what is stored as JSON blobs, caches.
- **Decisions:** relational or document, the shape of the main tables, normalised or duplicated, soft or hard delete, multi-tenancy (a column, a schema, a database), consistency between stores, what is cached and how it is invalidated, file storage.
- **Alternatives:** the other modelling of the same domain, a second store or one store.
- **Usual objection:** "What happens to this table at a hundred times the rows?" and "How do two writers not corrupt this?" Check for indexes on the columns that queries filter by, and for transactions around multi-step writes.

## 5. AI and LLM

Apply when the scan lists AI libraries or model settings.

- **Look for:** model names, prompts, temperature and token limits, chunk sizes and overlap, embedding model, vector store, retrieval code, tool or agent loops, output parsing, retries, evaluation files, logging of prompts and answers.
- **Decisions:** which model and why, hosted API or self-hosted, RAG or fine-tuning or long context, chunking strategy, embedding model (and whether it suits the language of the documents), top-k and reranking, a single prompt or a chain or agents, structured output, how hallucination is contained, how quality is measured, cost and latency per request, what data is sent to a third party.
- **Alternatives:** a cheaper or a stronger model, a different retrieval design, no LLM at all for parts of the task.
- **Usual objection:** "How do you know it works?" If there is no evaluation set, that is a weakness to record, and the honest answer names how they checked by hand and what a real evaluation would be. Also expect "What does one request cost?" and "What happens when the model is wrong?"

## 6. Security and trust

- **Look for:** auth and session code, authorization checks on each route, input validation, secrets handling, CORS, file uploads, SQL construction, the scan's flags. For LLM apps: prompt injection through user content or retrieved documents, and what a tool call is allowed to do.
- **Decisions:** how identity is established, where permissions are enforced (per route, per row, in the database), what is trusted from the client, how secrets reach the process, tenant isolation.
- **Alternatives:** a managed identity service or your own, checks in middleware or per handler, database row-level security.
- **Usual objection:** "Show me what stops user A from reading user B's data." Trace one protected request and write the path down. If nothing stops it, that is the most important weakness in the dossier.

## 7. Failure and reliability

- **Look for:** error handling, retries and timeouts on outside calls, idempotency, background jobs, queues, health checks, what a crash loses.
- **Decisions:** what happens when a dependency is slow or down, at-least-once or at-most-once work, where partial failure leaves the data, backups.
- **Alternatives:** fail fast, retry with backoff, queue and process later, a circuit breaker.
- **Usual objection:** "The payment went through and then your server crashed. What does the user see?" Find the project's own version of that sentence.

## 8. Performance, scale and cost

- **Look for:** N+1 query patterns, pagination, caching, async I/O, worker counts, anything loaded fully into memory, rate limits, the hosting plan.
- **Decisions:** what was optimised and what was left, where the first bottleneck is, vertical or horizontal scaling, cost drivers.
- **Alternatives:** do nothing yet (often correct), cache, queue, shard, a bigger machine.
- **Usual objection:** "What breaks first at ten times the load?" The good answer names one specific place in the code. "It would scale fine" is the answer that hurts.

## 9. Testing and quality

- **Look for:** the scan's test counts, what the tests cover, CI, linters, type checking, review process visible in the history.
- **Decisions:** what is tested and at what level (unit, integration, end to end), what is deliberately not tested, how regressions are caught, how AI-written code was verified.
- **Alternatives:** more or fewer tests, a different level, contract tests, manual checks.
- **Usual objection:** "How do you know this change did not break something?" With no tests, the honest answer says so, says how they checked instead, and names the first three tests they would write.

## 10. Delivery and operations

- **Look for:** Dockerfiles, deployment config, CI deploy steps, environment handling, migrations on deploy, logging, metrics, error reporting.
- **Decisions:** where it runs and why, how a change reaches production, how a bad release is rolled back, how they would know it is broken, configuration per environment.
- **Alternatives:** a platform service or containers on your own cluster, manual or automated deploys.
- **Usual objection:** "It is three in the morning and it is down. How do you find out, and what do you look at first?"

## 11. Compliance, privacy and locale

Apply when the project holds personal, financial, legal or health data, serves a regulated market, or works in more than one language.

- **Look for:** where data is stored and in which region, which third parties receive it (including LLM APIs), retention and deletion, audit logs, encryption, consent, right-to-left and Arabic handling, date, number and currency formats, the language the embedding and LLM models were built for.
- **Decisions:** data residency, what leaves the country or the customer's network, self-hosted or hosted models for sensitive text, how a deletion request is honoured, how the interface and the search handle Arabic.
- **Alternatives:** a regional cloud, on-premise, anonymising before sending, a multilingual or an Arabic-specific model.
- **Usual objection:** "A client's confidential document goes into your system. List every machine that sees it." Write that list from the code.

## 12. How it was built

- **Look for:** the scan's "Who wrote it" section, commit sizes and dates, AI assistant marks, CLAUDE.md or similar files, the first commit's size.
- **Decisions:** what was delegated to an AI assistant and what was not, how its output was reviewed, what the user wrote or rewrote by hand, how the work was divided in a team, what was done first and why.
- **Usual objection:** "Which parts of this did you write?" and "The assistant wrote this module. Explain line by line what it does." There is no way around this one except knowing the code. Record the parts of the repo the user must be able to explain at that depth: the central files and anything in a trace.
