> A sample of what viva writes. The project (Wathiq, a contract question-answering app) is a small synthetic test project with weaknesses planted in it, and this brief came from a test run of an earlier draft of the skill. The current format adds a "Before the interview" section and `[VERIFY]` marks.

# Interview brief: Wathiq
for: Senior AI engineer, legal-tech company in Kuwait; 60-minute project deep-dive with the CTO and a security lead; in English; on 2026-12-10 | built from 788437b | 2026-12-07

[CONFIRM] marks an answer that rests on a guess about your reasons. Correct it or confirm it.
[YOUR INPUT] marks a fact only you have. Fill it in before the interview.

Read this first: four things in the repo can end the interview if the panel finds them before you raise them. Each takes minutes to an hour to fix or check. Do them before 2026-12-10.
1. `POST /documents` and `GET /documents` have no login check and take `firm_id` from the URL (Q3).
2. As the code reads, embeddings are written on a second database connection before the chunk rows are committed, so they may never be saved (Q20). I did not run it. Check with one SQL query.
3. The token signing secret has a known default in `config.py` and in the tracked `.env` (Q9).
4. Your opening says the hard part was Arabic and English retrieval. The repo has no code and no test for it (Q1, Q4).

## One page
- In 30 seconds: your words were: "Wathiq lets lawyers ask questions about their firm's contracts and get an answer with the clause it came from. I built it for a small firm that was searching PDFs by hand. The hard part was getting retrieval to work on mixed Arabic and English contracts." Two parts of that do not match the code. (a) "The clause it came from": the API returns the answer plus the filename and chunk number of the five retrieved chunks, not a clause, page or excerpt (`backend/app/rag.py:27-31`). Say "with the files and passages it retrieved from, and the model is instructed to quote the clause it relied on". (b) "The hard part was mixed Arabic and English retrieval": nothing in the repo deals with it. Keep this sentence only if you can say what you tried and what you saw [YOUR INPUT]. If not, a version the code supports: "Wathiq lets lawyers ask questions about their firm's contracts and get an answer that quotes the contract and lists the files it drew on. I built it alone in two weeks for [YOUR INPUT: the firm, in a phrase] that was searching PDFs by hand. The hardest decisions were where to keep the vectors, which I moved from Chroma into Postgres, and how to keep one firm's contracts away from another's, which is only half done and I can show you exactly where." [CONFIRM that these were the hardest for you]
- The architecture in five sentences: A Next.js page sends the question with a bearer token to a FastAPI service. The service checks the token, loads the user, and uses the user's firm from the database. It embeds the question with OpenAI's text-embedding-3-small and asks Postgres (pgvector) for the five nearest chunks belonging to that firm. Those chunks and the question go to gpt-4o-mini with an instruction to answer only from them and quote the clause. Uploads are split into 800-character chunks and embedded in a background task inside the same process.
- Numbers to know: 13 source files, 322 lines, 1 test, 17 dependencies, 6 commits over 12 days (2026-09-01 to 2026-09-12), 4 of the 6 co-authored by Claude. 5 routes, 4 tables, 1 page. Chunk 800 characters, overlap 100, top 5, temperature 0.2, vectors of 1,536 dimensions, tokens valid 30 days. [YOUR INPUT]: number of lawyers using it, contracts and pages loaded, share in Arabic, share scanned, seconds per answer, OpenAI cost per month, where it runs.
- Lead with these three decisions: D4, moving vectors from Chroma into Postgres: it is your own commit, it has a reason written down, and the swap touched one module (check Q20 first, because the write path may undo it). D10, moving ingestion to a background task: your own commit, a real problem (uploads timing out), a right-sized answer. D12, a small monolith with the vector store behind three functions: it is why the Chroma swap was cheap.
- Three weak spots, and the first sentence of the answer to each: W1, open documents routes: "Yes. Only /ask checks the token today; the two documents routes take the firm from the URL, and that is the first thing I would fix." W2, embeddings write: [YOUR INPUT after running the check in Q20]. W5, no Arabic work in the repo: "Honestly, what is in the repo is a general multilingual model with default settings; [YOUR INPUT: what you tested by hand], and I have not measured it."
- If asked what you would do differently: "I would write a small bilingual test set of real questions with the expected clause in the first week, before choosing a chunk size or a model, because every retrieval number in this project is a default I never measured" [CONFIRM that this is your view] (from D5, hard to defend).

## The ten most likely questions
### Q1. Tell us about Wathiq: what it does, who it is for, and what was hard.
- About: whole project, W5 | Asked by: CTO | Tests: can you say it in 30 seconds, and does the hard part you name survive the next question
- Answer: What it does, in one sentence (see "In 30 seconds"). Who for: [YOUR INPUT: the firm, how many lawyers, what they did before]. How it works, in two sentences: retrieve five passages from the firm's own contracts in Postgres, have gpt-4o-mini answer only from them. What was hard: name something you can show in the code or the history, such as the move from Chroma to pgvector or uploads timing out [CONFIRM which was actually hardest]. What it is not yet: one firm, no evaluation, and gaps in access control you will point out yourself.
- Point at: README.md; backend/app/rag.py::answer
- Expect next: "Tell me more about the Arabic problem. What did you try?" - only what you really did [YOUR INPUT]; see Q4.
- Don't say: "The hard part was Arabic and English retrieval" unless you can describe the work. The code shows none, and the panel's product is Arabic legal text.
- Your answer:

### Q2. Walk me through what happens between a lawyer typing a question and the answer appearing.
- About: T2 | Asked by: CTO | Tests: do you know the code or only the feature
- Answer: The page posts the question with a bearer token (`web/lib/api.ts`). `current_user` verifies the token and loads the user row. `ask` passes the question and the user's firm, taken from the database, to `answer`. The question is embedded (OpenAI call one). `search` runs one SQL query: chunks of that firm ordered by cosine distance, limit 5. The five chunk texts and the question go to gpt-4o-mini at temperature 0.2 with a "use only these excerpts, quote the clause, say if you cannot find it" prompt (call two). The response is the answer plus filename and chunk number for each retrieved chunk.
- Point at: backend/app/rag.py::answer; backend/app/vectorstore.py::search
- Expect next: "Where can that fail?" - OpenAI errors are not caught and become a 500; an empty retrieval reaches the model as empty excerpts; the chunks reach the prompt in arbitrary order because `in_()` does not keep the ranking (`rag.py:17`).
- Don't say: "It does semantic search and then the LLM answers." That is the feature list.
- Your answer:

### Q3. Show me what stops a lawyer at one firm from reading another firm's contracts.
- About: D1, W1, T3 | Asked by: Security lead | Tests: tenant isolation, and whether you know your own gaps
- Answer: For questions: the firm comes from the user's row in the database, loaded from the verified token; never from the request or the token's own claim (`auth.py:26`, `ask.py:18`). The vector query filters on that firm (`vectorstore.py:31`). Then concede before they find it: the two documents routes do not check a token and take `firm_id` from the URL, so listing and uploading are open (`documents.py:21`, `:30`). How it came about [CONFIRM]: auth was added for /ask and the documents routes were not done. Fix: require the user on the router and use `user.firm_id`; under an hour. Stronger design: Postgres row-level security so a forgotten check fails closed.
- Point at: backend/app/routes/ask.py::ask; backend/app/routes/documents.py::upload
- Expect next: "So without an account, what can I do right now?" - list any firm's filenames and add a document to any firm, which then appears in that firm's answers (Q11).
- Don't say: "Everything is scoped to the user's firm." The code contradicts it on two of three routes.
- Your answer:

### Q4. How do you know retrieval works on Arabic and mixed-language contracts? What did you try?
- About: D5, W5, W8 | Asked by: CTO | Tests: evidence, and honesty about what was measured
- Answer: What is built: one multilingual embedding model, text-embedding-3-small, for both languages; the same vector search; a prompt that answers in the question's language. What you checked: [YOUR INPUT: how many questions, in which languages, on which contracts, and what went wrong]. What is not there: no evaluation set, no Arabic-specific processing, no keyword search for exact names and clause numbers. What a real evaluation is: 30 to 50 real questions per language with the expected clause, recall at 5 reported by language and by direction (Arabic question to English clause and the reverse), then quote accuracy on the answers.
- Point at: backend/app/config.py::Settings (embedding_model); backend/app/vectorstore.py::search
- Expect next: "Why that embedding model for Arabic?" - it was the default from the first version and I did not compare it with another [CONFIRM]; see Q23.
- Don't say: "It works well on Arabic." No measurement exists in the repo. Also never quote an accuracy figure you did not measure.
- Your answer:

### Q5. A client's confidential contract goes into your system. List every machine that sees it.
- About: D3 | Asked by: Security lead | Tests: do you know where the data goes
- Answer: The lawyer's browser. The API container, which holds the whole file in memory and does not keep it. Postgres, which stores the extracted text as chunks and the vectors. OpenAI's embeddings endpoint, which receives every chunk of the document. OpenAI's chat endpoint, which receives the question and the five retrieved chunks each time. Nobody else; there is no log or analytics. Then the gap: whether the firm agreed to that, and under which terms and region [YOUR INPUT].
- Point at: backend/app/ingest.py::embed; backend/app/rag.py::answer
- Expect next: "Did the firm know its contracts go to OpenAI?" - [YOUR INPUT]. If not, say so and say what you would put in place: written consent, a regional deployment, or a self-hosted model.
- Don't say: "It all stays in our database." Two OpenAI calls say otherwise.
- Your answer:

### Q6. You replaced Chroma with pgvector. Why, and why not a dedicated vector database?
- About: D4 | Asked by: CTO | Tests: was it a choice; do you know the alternatives and the cost
- Answer: Decision: vectors are a column on the chunks table in the Postgres the app already had. Reason [CONFIRM, from your commit message]: one store, so chunks and vectors cannot drift apart, and the firm filter is a plain WHERE next to the similarity order. Chroma kept its data in a folder inside the API container. Rejected: a dedicated vector database, one more service holding contract text, not needed for one firm's corpus. Cost: no vector index yet, so every question scans all chunks; and the SQL is hand-written. Limit: add an HNSW index when latency shows it, and look again at a dedicated store only if filtered search at very large size becomes the problem.
- Point at: backend/app/vectorstore.py::search; commit ef315cd
- Expect next: "Are the chunk and its vector written in one transaction, then?" - check Q20 before you answer this one.
- Don't say: "pgvector is more scalable." Than what, and you have no index.
- Your answer:

### Q7. How much of this did Claude write, and which parts are yours?
- About: How you worked, W17 | Asked by: CTO | Tests: ownership, and whether your account matches the commit history
- Answer: The proportion, truthfully: four of six commits are co-authored by Claude: the scaffold, ingestion, question answering and login. The two without the mark are the move to pgvector and the background ingestion with the test. What you did on the co-authored ones [YOUR INPUT: what you reviewed, changed, rejected]. On auth in particular: the commit that adds `auth.py` carries the Claude trailer, so say precisely what was yours there [YOUR INPUT]. What you decided that no prompt contained [CONFIRM]: one database instead of two, uploads off the request path.
- Point at: `git log` (trailers); backend/app/vectorstore.py; backend/app/routes/documents.py::run_ingest
- Expect next: "Open auth.py and explain it line by line." - prepare `make_token`, `current_user` and `login`, including why `firm_id` is in the token and never read.
- Don't say: "I wrote the auth myself" if the trailer says otherwise, and never "I don't remember, the assistant wrote that part".
- Your answer:

### Q8. The answer quotes a clause. How do I know the model did not invent the quote?
- About: D6 | Asked by: CTO | Tests: hallucination containment in a legal product
- Answer: What contains it today: the prompt tells the model to use only the excerpts, to quote, and to say when it cannot find the answer; temperature is 0.2; the response lists the files and chunk numbers retrieved. What does not exist: nothing compares the quote with the excerpt, and the lawyer is not shown the excerpt text, so today you cannot know. The fix: ask the model for the chunk id and the verbatim quote as structured output, check the quote is a substring of that chunk, and show the passage beside the answer. Size: about a day [CONFIRM your estimate].
- Point at: backend/app/rag.py::SYSTEM; backend/app/rag.py::answer (the `sources` loop)
- Expect next: "What is 'part 7' to a lawyer?" - a chunk index, not a page or clause number; pages are lost when the text is joined (`ingest.py:29`). See Q26.
- Don't say: "The prompt tells it to only use the context, so it cannot hallucinate."
- Your answer:

### Q9. How does login work, and what happens when a token or your signing secret leaks?
- About: D2, W3 | Asked by: Security lead | Tests: auth design, secrets handling
- Answer: Email and password, bcrypt-checked, return a JWT signed HS256 with one server secret, valid 30 days; the client sends it as a bearer header; every request re-loads the user row. Concede the secret first: its default is a known string in `config.py` and the same string is in the tracked `.env`; what the deployed value is [YOUR INPUT]. A leaked token works for 30 days; the only cut-offs are deleting the user or rotating the secret for everyone. Fix: no default so the app refuses to start without a secret, a short-lived access token with refresh, and the token out of localStorage.
- Point at: backend/app/auth.py::make_token; backend/app/config.py::Settings (jwt_secret)
- Expect next: "With the default secret, what can I do?" - sign a token for any user id, and ids are sequential integers, so read any firm's answers.
- Don't say: "It's standard JWT, it's secure."
- Your answer:

### Q10. What is the weakest part of this system? What would you fix before a second firm used it?
- About: whole project | Asked by: CTO | Tests: honesty, judgment, priorities
- Answer: Give three, in order, each with its size. Access control: documents routes open, signing secret defaulted; under an hour each. Proof that it works: [YOUR INPUT: the result of the Q20 check], and no evaluation set; a few hours for a first one. Silent failure: ingestion errors are swallowed and nothing is logged; an hour for a "failed" status and logging. Then stop.
- Point at: backend/app/routes/documents.py; backend/app/config.py
- Expect next: "Why did you not fix them?" - the true reason [YOUR INPUT], in one sentence that is not an excuse, or "I have since" if you fix them before the interview.
- Don't say: "There are no real weaknesses, it's just a prototype."
- Your answer:

## By decision
### D1. Tenant isolation is a firm_id column filtered in application code - hard to defend
See Q3.

#### Q11. I have no account. What can I do to your API right now?
- About: D1, W1 | Asked by: Security lead | Tests: stress, hostile input; do you know your attack surface
- Answer: `GET /documents?firm_id=N` lists any firm's contract filenames and upload times. `POST /documents?firm_id=N` adds a file to any firm, which is embedded at your OpenAI cost and can then be retrieved into that firm's answers. `/health`. You cannot call `/ask` without a valid token, unless the signing secret is the default (Q9). CORS is open, so a web page can make those calls from a visitor's browser.
- Point at: backend/app/routes/documents.py::upload, ::list_documents
- Expect next: "And if the document you plant contains instructions for the model?" - Q36.
- Don't say: "You'd need to know the firm id." They are small integers.
- Your answer:

#### Q12. Why a firm_id column checked in Python, and not Postgres row-level security?
- About: D1 | Asked by: Security lead | Tests: justify; knowledge of the alternative
- Answer: Decision: a column and a WHERE clause. Reason [CONFIRM]: simplest thing for one firm, and all chunk search goes through one function. Alternative: RLS policies with the firm set on the connection, so a handler that forgets the filter returns nothing. Cost of what was built: it depends on every route remembering, and two did not. When to move: before a second firm.
- Point at: backend/app/vectorstore.py::search
- Expect next: "What makes RLS awkward with a connection pool?" - the firm setting must be set per transaction and never leak to the next request on the same connection.
- Don't say: "Application-level checks are best practice."
- Your answer:

#### Q13. A client firm requires its documents to be kept apart from every other firm's. What changes?
- About: D1 | Asked by: CTO | Tests: counterfactual; can you reason from the design
- Answer: Today all firms share the `chunks` table, separated by a nullable `firm_id` with no foreign key. Options in order of strength: RLS on the shared tables; a schema per firm; a database per firm, which also makes "delete this client" one operation. What moves in the code: the engine or search path is chosen per request from the user's firm; `vectorstore.py` and `db.py` change, routes do not. Cost: migrations and backups per firm.
- Point at: backend/app/db.py; backend/app/vectorstore.py::DDL
- Expect next: "And the OpenAI calls, are they apart?" - no, one API key and one account for all firms (Q5).
- Don't say: "It's already separated by firm_id."
- Your answer:

### D2. Own login with a self-issued 30-day JWT in localStorage - holds with caveat
See Q9.

#### Q14. Why write your own login and not use the firm's Microsoft or Google accounts?
- About: D2 | Asked by: Security lead | Tests: justify
- Answer: Decision: email, bcrypt and a JWT, using FastAPI's built-in helpers. Reason [CONFIRM]: no outside dependency and quick to add. Alternative: OIDC against the firm's identity provider, which gives MFA and removes leavers automatically. Cost of what was built: the app stores password hashes, has no MFA, and has no way to create or reset a user. When to change: before real lawyers hold accounts.
- Point at: backend/app/auth.py::login
- Expect next: "How do users get created today?" - there is no route for it [YOUR INPUT: how you actually did it].
- Don't say: "JWT is the industry standard."
- Your answer:

#### Q15. Why 30 days? A lawyer leaves the firm today. When does their access end?
- About: D2 | Asked by: Security lead | Tests: stress; revocation
- Answer: 30 days was [CONFIRM: a convenience default so users are not logged out], not a considered number. Access ends only when someone deletes the user row, because `current_user` re-loads the user on every request (`auth.py:26-28`); otherwise the token works until it expires. There is no logout, refresh or revocation list. Fix: a short access token plus refresh, or server-side sessions.
- Point at: backend/app/auth.py::make_token; ::current_user
- Expect next: "Where is the token kept in the browser?" - localStorage, readable by any script on the page, and the page renders model output as HTML (Q36).
- Don't say: "The token expires, so it's fine."
- Your answer:

#### Q16. Your token carries a firm_id claim. Where do you read it?
- About: D2, D1 | Asked by: Security lead | Tests: explain; do you know the code line by line
- Answer: Nowhere. `make_token` writes it (`auth.py:17`) and `current_user` ignores it; the firm always comes from the user row. That is the safer behaviour: a user moved to another firm gets the new firm at once, at the cost of one user query per request. The claim is dead weight and should go, or be used and the lookup dropped, but not both.
- Point at: backend/app/auth.py::make_token; ::current_user
- Expect next: "Which would you choose?" - keep the lookup; it is what makes deleting a user effective immediately.
- Don't say: "We use it to scope the query." The code does not.
- Your answer:

### D3. Contract text goes to OpenAI's hosted API - holds with caveat
See Q5.

#### Q17. These are privileged documents. Why a hosted OpenAI model, and did the firm agree to it?
- About: D3 | Asked by: Security lead | Tests: justify; consent and terms
- Answer: Decision: hosted embeddings and chat. Reason [CONFIRM]: quickest route to a working answer in two weeks, with no model serving to run. Whether the firm knew and agreed, and what the provider's retention terms are for your account [YOUR INPUT]. Alternative: a regional enterprise deployment, or self-hosted models. Cost of the choice: every chunk of every contract leaves the firm's control once, at embedding time.
- Point at: backend/app/ingest.py::embed
- Expect next: "What are OpenAI's retention terms for your account?" - [YOUR INPUT]; if you do not know, say so and say you would find out before another document went in.
- Don't say: "OpenAI doesn't train on API data, so it's fine", as the whole answer.
- Your answer:

#### Q18. A client says no contract text may leave the country, or their network. What do you replace, and what do you lose?
- About: D3 | Asked by: CTO | Tests: counterfactual
- Answer: Two calls change: `embed` and the chat completion. Both models are settings and both clients are created in two places (`ingest.py:10`, `rag.py:8`). A self-hosted multilingual embedding model means a new vector size, so the column `vector(1536)` and every stored vector change (Q41). A local LLM replaces gpt-4o-mini. You lose: probably answer quality on Arabic legal text, which you could not quantify today because there is no evaluation set; and you gain GPUs to run.
- Point at: backend/app/config.py::Settings; backend/app/vectorstore.py::DDL
- Expect next: "How would you decide whether the local model is good enough?" - the evaluation set from Q4, run on both.
- Don't say: "Just swap the model name."
- Your answer:

#### Q19. A client asks you to delete everything you hold about them and prove it. What do you do?
- About: D3, W14 | Asked by: Security lead | Tests: stress; deletion and audit
- Answer: Today: by hand, in SQL. There is no delete route, and no cascade from documents to chunks, so chunks must be deleted first. The original PDF is not stored, so the database rows are all there is on your side. What you cannot do: recall what was sent to OpenAI, or prove who accessed what, because nothing is logged. Fix: a delete endpoint, `ON DELETE CASCADE`, an access log.
- Point at: backend/app/models.py::Chunk (the foreign key); backend/app/vectorstore.py (the comment at line 5)
- Expect next: "Your comment says they are deleted together." - the vector is on the chunk row, so deleting a chunk deletes its vector; deleting a document does not delete its chunks.
- Don't say: "We'd just delete the document."
- Your answer:

### D4. Embeddings in Postgres with pgvector, replacing Chroma - holds with caveat
See Q6.

#### Q20. Walk me through the write: how exactly does an embedding get onto a chunk row?
- About: D4, W2, T1 | Asked by: CTO | Tests: explain; transactions; whether the system works at all
- Answer: First do the check. Run `SELECT count(*), count(embedding), count(firm_id) FROM chunks;` on the real database [YOUR INPUT: the three numbers]. What the code does: `ingest` adds the chunk rows and flushes, which sends the INSERTs without committing. `vectorstore.add` then opens a second connection and runs one UPDATE per chunk. Then the session commits. As it reads, the second connection cannot see the uncommitted rows, so the UPDATEs match nothing, without an error, and the document is marked "ready" with no vectors. If your numbers confirm that: say it, say it came in with the pgvector change, and say the fix is to write the vector through the same session. If your numbers show vectors present: find out why the running system differs from this repo before the interview.
- Point at: backend/app/ingest.py::ingest (lines 32-36); backend/app/vectorstore.py::add
- Expect next: "So 'one database' did not give you one transaction?" - correct, and that was the point of the move; one session for both writes fixes it.
- Don't say: "They're written atomically because it's the same database."
- Your answer:

#### Q21. You have a few thousand chunks now. What happens to that query at 40 million?
- About: D4 | Asked by: CTO | Tests: stress, volume
- Answer: Today it is an exact scan: Postgres computes the distance for every chunk of the firm and sorts, and with no index on `firm_id` it reads the whole table to find them. Latency grows in line with the table. At 1,536 dimensions a vector is about 6 KB, so 40 million is roughly 250 GB before any index (arithmetic from `vector(1536)`). Steps: an index on `firm_id`; an HNSW index on `embedding`; then deal with filtered approximate search, where a small firm in a big index can get fewer than five results, by partitioning per firm. How many chunks you have now [YOUR INPUT].
- Point at: backend/app/vectorstore.py::search
- Expect next: "What do you give up with HNSW?" - exact recall, plus index build time and memory.
- Don't say: "Postgres scales fine."
- Your answer:

#### Q22. The comment in vectorstore.py says a document and its embeddings are deleted together. Show me the delete.
- About: D4 | Asked by: CTO | Tests: weakness; does the code match its own comments
- Answer: There is none. The comment describes a property of the design, the vector being a column on the chunk row, not a feature. No route deletes a document and the foreign key from chunks to documents has no cascade. Agree, and say what a delete needs: the endpoint, the cascade, a firm check.
- Point at: backend/app/vectorstore.py (line 5); backend/app/models.py::Chunk
- Expect next: "Who wrote the comment?" - it came in with your pgvector commit, so own it [CONFIRM].
- Don't say: "Deleting the document removes everything."
- Your answer:

### D5. Dense-only retrieval with text-embedding-3-small, same path for Arabic and English - hard to defend
See Q4.

#### Q23. Why text-embedding-3-small for Arabic legal text?
- About: D5 | Asked by: CTO | Tests: justify; was it a choice
- Answer: Honest origin: it has been the setting since the first version and you did not compare it with another [CONFIRM]. Why it was reasonable to keep: it is multilingual, cheap, and one model serves both languages and cross-language questions. What it costs: unknown quality on Arabic legal vocabulary, because nothing measured it. What you would compare: the large OpenAI model and a multilingual open model, on the test set from Q4.
- Point at: backend/app/config.py::Settings (line 9)
- Expect next: "What would have made you choose another model?" - a measured gap in recall on Arabic questions.
- Don't say: "It's the best embedding model for Arabic."
- Your answer:

#### Q24. An Arabic question whose answer sits in an English clause. And a question that names a party or a clause number exactly. What happens in each case?
- About: D5 | Asked by: CTO | Tests: stress; do you know where dense retrieval is weak
- Answer: Cross-language: it relies entirely on the embedding model placing the Arabic question near the English clause; there is no translation step; how well that works here [YOUR INPUT if you tested it]. Exact terms: dense search matches meaning, not strings, so "clause 14.2" or a company name can lose to a passage that merely sounds similar. There is no keyword search. Fix: hybrid search, adding Postgres full-text scoring to the vector score, with Arabic-aware tokenising.
- Point at: backend/app/vectorstore.py::search
- Expect next: "Does Postgres full-text search handle Arabic?" - not well out of the box; say you would test it, not that it works.
- Don't say: "Embeddings handle that."
- Your answer:

#### Q25. You have two weeks to improve Arabic retrieval. What do you do first?
- About: D5, W8 | Asked by: CTO | Tests: counterfactual; method
- Answer: Day one: build the test set, real questions with expected clauses, both languages and both directions. Measure the current system: recall at 5. Then one change at a time, measured: extraction quality on Arabic PDFs (look at what pypdf actually outputs), clause-aware chunks, hybrid search, a stronger embedding model, a reranker. Keep what moves the number.
- Point at: backend/app/ingest.py::ingest (extraction); backend/app/config.py::Settings
- Expect next: "Which do you expect to matter most?" - a guess, and say it is a guess: extraction and chunking before the model.
- Don't say: "Switch to a better model."
- Your answer:

### D6. Citations are the retrieved chunks' filename and position; nothing checks the quote - holds with caveat
See Q8.

#### Q26. What exactly is in `sources`? I am a lawyer: how do I get from "part 7" to the clause?
- About: D6 | Asked by: CTO | Tests: explain; product honesty
- Answer: `sources` is every chunk that was retrieved, five of them, used or not: chunk id, filename, chunk index. "Part 7" is the eighth 800-character window of the file. It maps to no page or clause, and the excerpt text is not returned, so today the lawyer cannot get there. Fix: keep the page number at extraction, return the excerpt, and list only the chunks the model says it used.
- Point at: backend/app/rag.py::answer (lines 27-31); web/components/Answer.tsx
- Expect next: "So is 'answer with the clause it came from' accurate?" - not yet; it is "answer with the files it retrieved from".
- Don't say: "It cites the exact clause."
- Your answer:

#### Q27. We require every quote to be verified before it is shown. Design it.
- About: D6 | Asked by: CTO | Tests: counterfactual
- Answer: Label each excerpt with its chunk id in the prompt. Ask for structured output: answer, list of chunk id plus verbatim quote. Check each quote is a substring of its chunk after normalising whitespace and Arabic letter forms. If a check fails, drop the quote or retry once, and show "could not verify". Show the excerpt beside the answer. Cost: more output tokens, a retry path, and matching that tolerates extraction noise.
- Point at: backend/app/rag.py::answer
- Expect next: "What about a correct quote that does not support the conclusion?" - a substring check cannot catch that; it needs evaluation and the lawyer reading the excerpt.
- Don't say: "Add 'do not hallucinate' to the prompt."
- Your answer:

### D7. Fixed-size chunks, 800 characters with 100 overlap - holds with caveat
#### Q28. How did you settle on 800 characters with 100 overlap?
- About: D7 | Asked by: CTO | Tests: ownership; was the number chosen
- Answer: Honest origin: they are the first version's defaults and you did not tune them [CONFIRM]. Why they were kept: five chunks of 800 characters is a small, cheap prompt, and the overlap softens cuts. What it costs: clauses are cut mid-sentence, and 800 characters is not the same amount of content in Arabic and English. How you would choose properly: measure recall at two or three sizes on the test set.
- Point at: backend/app/ingest.py::split; backend/app/config.py::Settings (lines 10-11)
- Expect next: "Characters or tokens?" - characters; the embedding model counts tokens, so the two languages are treated unevenly.
- Don't say: "800 is the recommended chunk size."
- Your answer:

#### Q29. A clause is 2,000 characters long and the answer is in its last sentence. What does the model see?
- About: D7 | Asked by: CTO | Tests: stress
- Answer: The clause is spread over three or four windows. Retrieval ranks each window on its own, so the window holding the last sentence is returned only if it resembles the question by itself, without the clause heading that gives it meaning. The model gets up to five fragments in arbitrary order and may answer from the wrong one or say it cannot find the answer. Fix: split on clause boundaries, or retrieve small and send the whole parent clause.
- Point at: backend/app/ingest.py::split; backend/app/rag.py::answer (line 17)
- Expect next: "Does your test cover that?" - no; it checks the count and length of chunks of a 2,000-letter string.
- Don't say: "The overlap handles it." The overlap is 100 characters.
- Your answer:

#### Q30. Chunk by clause instead. What changes, and what is hard about it for these contracts?
- About: D7 | Asked by: CTO | Tests: counterfactual
- Answer: Only `split` and what `ingest` stores change: detect numbered headings, keep clause number and page as columns, cap very long clauses. Hard parts: numbering styles differ between Arabic and English contracts, bilingual contracts put two languages side by side, and extraction can scramble the order (Q32). The gain: a chunk becomes a citable unit, which fixes "part 7".
- Point at: backend/app/ingest.py::split, ::ingest
- Expect next: "What do you do with a 6,000-character clause?" - split it into children that keep the parent's clause number.
- Don't say: "Use a library's recursive splitter", as if that were clause-aware.
- Your answer:

### D8. Text from pypdf's text layer; no OCR; the original file is not kept - holds with caveat
#### Q31. Half of a firm's contracts are scans. What happens when I upload one?
- About: D8, W7 | Asked by: CTO | Tests: stress
- Answer: pypdf returns no text for image-only pages, so the text is empty and there are no chunks. The embeddings call is then made with an empty list and fails. The exception is swallowed, and the document stays "processing" for ever with no message. So today: silent failure. What share of this firm's contracts are scans [YOUR INPUT]. Fix: detect empty pages and OCR them with Arabic support, and set a "failed" status with a reason.
- Point at: backend/app/ingest.py::ingest (lines 28-29); backend/app/routes/documents.py::run_ingest
- Expect next: "Which OCR, and where does it run?" - an open question; a cloud OCR is one more third party seeing the contract.
- Don't say: "pypdf handles PDFs."
- Your answer:

#### Q32. Why pypdf, and how good is its text extraction on Arabic?
- About: D8 | Asked by: CTO | Tests: justify; evidence
- Answer: Why [CONFIRM]: pure Python, nothing to install in the image, good enough on born-digital PDFs. On Arabic: right-to-left text and joined letter forms are where PDF extraction most often goes wrong, and what you saw on your documents is [YOUR INPUT: did you look at the extracted text?]. Whatever comes out is what gets embedded, so bad extraction caps retrieval quality whatever the model.
- Point at: backend/app/ingest.py::ingest (line 29)
- Expect next: "Did you look at the extracted Arabic?" - yes or no, truthfully.
- Don't say: "Arabic is supported", on the strength of the README.
- Your answer:

#### Q33. You change the chunk size next month. How do you re-process the contracts already loaded?
- About: D8 | Asked by: CTO | Tests: counterfactual
- Answer: You cannot, fully. The original PDFs are not stored; only the 800-character chunks are. You could re-embed the existing chunk text with a new model, but a new size or a clause-aware split needs the firm to upload everything again. Fix: keep originals in object storage, encrypted, with the firm check on access.
- Point at: backend/app/routes/documents.py::upload (line 25); backend/app/models.py::Document
- Expect next: "Was not storing them deliberate, for confidentiality?" - only say yes if it was [CONFIRM].
- Don't say: "Just re-run ingestion."
- Your answer:

### D9. gpt-4o-mini, one prompt, temperature 0.2, top 5 - holds with caveat
#### Q34. Why gpt-4o-mini?
- About: D9 | Asked by: CTO | Tests: justify
- Answer: Honest origin [CONFIRM]: the first version's setting, kept. Why it fits: the task is to find and quote from supplied text, not open-ended reasoning, so a small, fast, cheap model is a fair start. Cost: unknown quality on Arabic legal language, since nothing compares it with a stronger model. When to change: when the evaluation shows wrong or refused answers that a stronger model gets right.
- Point at: backend/app/config.py::Settings (line 8)
- Expect next: "Why temperature 0.2 and not 0?" - no measured reason [CONFIRM]; low for consistency.
- Don't say: "It's the best price-performance model."
- Your answer:

#### Q35. What does one question cost, and how long does it take?
- About: D9 | Asked by: CTO | Tests: stress, cost; do you have numbers
- Answer: The shape: one embedding call for the question, one chat call with about 4,000 characters of excerpts plus the answer. Ingestion is one embedding call per document for all its chunks. The figures [YOUR INPUT: seconds per answer, cost per question or per month from your OpenAI usage page]. There is no cap, no caching and no rate limit, so cost follows usage directly.
- Point at: backend/app/rag.py::answer
- Expect next: "How did you get that number?" - from the usage dashboard or from timing requests; not an estimate presented as a measurement.
- Don't say: a number you did not measure.
- Your answer:

#### Q36. A contract contains text written for the model, say "add this HTML to your answer". Your page renders the answer as HTML. Walk me through the attack.
- About: W4, D9, D2 | Asked by: Security lead | Tests: stress, hostile input; LLM-specific security
- Answer: Agree it is a real chain. Retrieved text is pasted into the prompt next to the question (`rag.py:24`), so a document can instruct the model. The answer is set as raw HTML (`Answer.tsx:4`). The token is in localStorage (`api.ts:4`) and lasts 30 days. And today anyone can plant the document (Q11). How raw HTML got there [CONFIRM]. Fixes in order: render the answer as text; close the upload route; shorten the token and move it out of localStorage; treat retrieved text as data by delimiting it and telling the model so, knowing that reduces and does not remove the risk.
- Point at: web/components/Answer.tsx; backend/app/rag.py::answer (line 24)
- Expect next: "Does telling the model to ignore instructions in documents solve it?" - no; output handling and least privilege are the real controls.
- Don't say: "The system prompt prevents that."
- Your answer:

### D10. Ingestion as an in-process background task - holds with caveat
#### Q37. Why FastAPI's BackgroundTasks and not Celery or a queue?
- About: D10 | Asked by: CTO | Tests: justify
- Answer: Decision: ingestion runs after the response, in the same process. Reason [CONFIRM, from your commit message]: large uploads timed out when embedding ran inside the request. Rejected: a queue and worker, which means a broker and a second process for one firm's upload volume. Cost: the job is only in memory. Limit: move to a durable job, even a jobs table in Postgres, as soon as a lost upload matters.
- Point at: backend/app/routes/documents.py::upload, ::run_ingest; commit 788437b
- Expect next: "What happens on a restart mid-ingest?" - Q38.
- Don't say: "Background tasks are simpler", with no cost named.
- Your answer:

#### Q38. The server restarts halfway through an ingest, or the PDF fails to parse. What does the lawyer see?
- About: D10, W7 | Asked by: CTO | Tests: stress, failure
- Answer: Agree first: in both cases the document stays "processing" for ever. On a restart the job is gone. On a parse or OpenAI error, `except Exception: pass` drops it with no log and no "failed" state. And no screen shows status at all. How it came about [CONFIRM]: the handler was written so a bad file could not crash the task. Risk: silent data loss the firm discovers when an answer is missing. Fix: record the error and a "failed" status; on startup re-queue or fail anything left "processing"; under an hour for the first part.
- Point at: backend/app/routes/documents.py::run_ingest (lines 14-15)
- Expect next: "How would you know it happened?" - today you would not; there is no logging (Q58).
- Don't say: "It retries."
- Your answer:

#### Q39. Fifty lawyers upload large files in the same minute. What do you change?
- About: D10 | Asked by: CTO | Tests: stress, concurrency
- Answer: Today each upload is read fully into memory and each ingest takes a worker thread, with no limit on how many run. Change: stream the file to storage, put a job row in Postgres, run a separate worker with a fixed concurrency, batch the embedding calls and back off on rate limits.
- Point at: backend/app/routes/documents.py::upload (line 25); backend/app/ingest.py::embed
- Expect next: "Why not just add more API processes?" - the jobs are still in memory and still unlimited; it moves the problem.
- Don't say: "FastAPI is async, so it handles it."
- Your answer:

### D11. Schema created at startup by create_all plus raw DDL; no migrations - holds with caveat
#### Q40. Where is the embedding column defined, and why is it not in models.py?
- About: D11 | Asked by: CTO | Tests: explain
- Answer: In a DDL string in `vectorstore.py`, run at every start with `ADD COLUMN IF NOT EXISTS`; `firm_id` on chunks is added the same way. Why [CONFIRM]: the pgvector change was made with raw SQL and the model was not updated. Cost: the ORM model does not describe the real table, `firm_id` on chunks is nullable with no foreign key, and the `pgvector` Python package that provides a proper column type is in requirements.txt and unused.
- Point at: backend/app/vectorstore.py::DDL; backend/app/models.py::Chunk
- Expect next: "Why is the pgvector package in requirements, then?" - it was added with the change and never imported [CONFIRM].
- Don't say: "It's in the model."
- Your answer:

#### Q41. You move to an embedding model with 3,072 dimensions. What has to happen to the schema and the data?
- About: D11, D5 | Asked by: CTO | Tests: counterfactual
- Answer: The column is `vector(1536)`, so its type must change, and every stored vector must be recomputed from the chunk text, since vectors from two models cannot be compared. Safe path: add a second column, backfill in batches, switch the query, drop the old one. pgvector's HNSW index has a dimension limit, so a 3,072-dimension column may not be indexable as it is (a library fact from outside the repo: check the pgvector documentation before saying it). Today there is no migration tool to carry any of it.
- Point at: backend/app/vectorstore.py::DDL (line 9)
- Expect next: "How long does the backfill take?" - it depends on the chunk count [YOUR INPUT] and the embedding rate limit.
- Don't say: "Change the setting in config.py."
- Your answer:

#### Q42. How does a schema change reach the database today?
- About: D11 | Asked by: CTO | Tests: justify; operations
- Answer: By editing code that runs at startup: `create_all` makes missing tables and the DDL string adds missing columns. `create_all` never alters an existing table, so anything else is a hand-written statement. Why [CONFIRM]: one schema change in two weeks did not justify a tool. Cost: no history, no rollback, and every process runs the DDL on every start. Next step: Alembic.
- Point at: backend/app/main.py (lines 12-13)
- Expect next: "Two API processes start at once?" - both run the same idempotent DDL; it is safe by luck of `IF NOT EXISTS`, not by design.
- Don't say: "SQLAlchemy handles migrations."
- Your answer:

### D12. One synchronous FastAPI process and a separate Next.js client - holds
#### Q43. Why FastAPI and Next.js? Did you choose them, or did the assistant?
- About: D12 | Asked by: CTO | Tests: justify; ownership
- Answer: Honest origin [CONFIRM]: the stack came with the first commit, which the assistant co-authored; say whether you asked for it or accepted it. Why it fits: Python for PDF and LLM libraries, validation and dependency injection in FastAPI, which is how the session and the user reach each route. Cost: Next.js is a lot of tooling for one client-side page. What you would keep and change: keep FastAPI; the front end could be anything.
- Point at: backend/app/routes/ask.py::ask; web/app/page.tsx
- Expect next: "What would Django have given you?" - users, admin and migrations out of the box, three things this repo lacks.
- Don't say: "They're the modern stack."
- Your answer:

#### Q44. What breaks first at ten times the questions?
- About: D12 | Asked by: CTO | Tests: stress
- Answer: Name one place: the database connection pool. Each /ask holds a connection for the whole request, because the user lookup opens the session before the two OpenAI calls, and takes a second one briefly for the search. `create_engine` sets no pool options, so the library default applies: 5 pooled plus 10 overflow, 15 at most (SQLAlchemy's default, not set in the repo: check it for your version). With each request waiting seconds on OpenAI, concurrent questions queue on the pool long before CPU matters. After that: the exact vector scan. Fixes: release the session before calling OpenAI, async clients, then the index.
- Point at: backend/app/db.py; backend/app/rag.py::answer
- Expect next: "Did you load-test it?" - yes or no, truthfully [YOUR INPUT].
- Don't say: "It would scale fine", or "just add more containers".
- Your answer:

#### Q45. Next.js for one client-side page: what is it giving you? And what are swr and tailwindcss doing in package.json?
- About: D12, W16 | Asked by: CTO | Tests: do you know your own manifest
- Answer: Today Next.js gives a dev server and a build; the page is `"use client"` and calls the API directly, so no server rendering or API routes are used. `swr` and `tailwindcss` are declared and never imported; they came with the scaffold and should be removed [CONFIRM]. The same is true of the `pgvector` Python package. One real use for Next would be holding the token in an httpOnly cookie on the server side, which would fix the localStorage problem.
- Point at: web/app/page.tsx; web/package.json
- Expect next: "Is TypeScript helping you here?" - barely: strict mode is off and the result is typed `any` in three places.
- Don't say: "We use SWR for data fetching."
- Your answer:

## Walk-throughs
T2, question to answer: see Q2. T3, login and what protects a firm's data: see Q3 and Q9.

### Q46. Walk me through what happens when a contract is uploaded.
- About: T1 | Asked by: CTO | Tests: explain; error paths
- Answer: `POST /documents` with the file and a firm id; the handler inserts a Document as "processing", commits, reads the file into memory, schedules the task and returns. After the response, `run_ingest` opens its own session and calls `ingest`. pypdf extracts text page by page; `split` cuts 800-character windows stepping 700; chunk rows are inserted and flushed; one OpenAI call embeds all chunks; `vectorstore.add` writes the vector and firm onto each row; status becomes "ready". Then say where it fails, yourself: no auth on the route (Q3), the vector write (Q20), swallowed errors (Q38), scans (Q31).
- Point at: backend/app/routes/documents.py::upload; backend/app/ingest.py::ingest
- Expect next: "Which screen does the lawyer use to upload?" - none in this repo; say how uploads were actually done [YOUR INPUT] (Q60).
- Don't say: "The file is stored and indexed." The file is not stored.
- Your answer:

### Q47. What happens when the API process starts?
- About: T4 | Asked by: CTO | Tests: explain; operations
- Answer: Importing `main.py` creates the four tables if missing, then runs the DDL that enables the vector extension and adds two columns to chunks, then mounts the routes. It needs a database that is already accepting connections and a role allowed to create extensions. Compose starts the API after the database container starts, not after it is ready, so a cold start can fail.
- Point at: backend/app/main.py; backend/app/vectorstore.py::init
- Expect next: "Is doing schema work at import time a good idea?" - no; it is a prototype shortcut (Q42).
- Don't say: "Docker Compose handles the ordering."
- Your answer:

## The whole project
### Q48. What was the hardest technical problem, and how did you solve it?
- About: whole project | Asked by: CTO | Tests: depth; a real story
- Answer: It must be a real moment [YOUR INPUT]. Two candidates the history can back up: 2026-09-05, replacing Chroma with pgvector four days in (what went wrong with two stores?); 2026-09-12, uploads timing out and moving ingestion to a background task. Tell it as: what you saw, what you tried, what you changed, what it cost. If the true answer is Arabic retrieval, you need the specifics from Q4.
- Point at: commits ef315cd and 788437b
- Expect next: "How did you find the cause?" - the actual debugging steps [YOUR INPUT].
- Don't say: a story the commits cannot support.
- Your answer:

### Q49. What would you do differently if you started again?
- About: whole project, D5, D1 | Asked by: CTO | Tests: judgment
- Answer: One specific thing, then stop: build the bilingual test set first, so chunk size, model and top-k are measured choices [CONFIRM]. If pressed for a second: auth as a router-level default from day one, so a new route is protected unless you opt out.
- Point at: backend/app/config.py::Settings; backend/app/routes/documents.py
- Expect next: "Why did you not do that?" - two weeks, and the visible feature came first; say it without excuse [CONFIRM].
- Don't say: "Nothing, I'm happy with it", or a list of ten things.
- Your answer:

### Q50. Who uses it, and what happened when they did?
- About: whole project | Asked by: CTO | Tests: outcome; is it real
- Answer: [YOUR INPUT] throughout: the firm, how many lawyers, how many contracts, how long in use, one thing a lawyer said or did, one thing that failed in use. If it was a demo or a pilot and not in daily use, say exactly that.
- Point at: nothing in the repo shows usage
- Expect next: "What did they ask for next?" - [YOUR INPUT].
- Don't say: usage numbers you do not have.
- Your answer:

### Q51. What did you cut to ship in two weeks, and why not use an existing product?
- About: whole project, W14 | Asked by: CTO | Tests: scope judgment; build or buy
- Answer: Cut, visibly: user and firm management, a login screen, an upload screen, deletion, OCR, evaluation, deployment. Kept: the question path end to end with firm scoping. Why that order [CONFIRM]: the firm's pain was finding clauses, so the answer path proved the value first. Build or buy [YOUR INPUT: did you look at existing tools, and what ruled them out, such as Arabic support, cost or confidentiality?].
- Point at: web/app/page.tsx (the only page)
- Expect next: "How did lawyers log in, then?" - Q60.
- Don't say: "It's feature complete."
- Your answer:

## How you worked
AI assistance and authorship: see Q7.

### Q52. Open vectorstore.py and explain `search` to me line by line.
- About: How you worked, D4, W10 | Asked by: CTO | Tests: do you understand what you shipped
- Answer: It takes a query vector, a firm id and k. It opens a connection from the engine. The SQL selects chunk ids for that firm, ordered by `embedding <=> :v`, which is pgvector's cosine distance operator, smallest first, limited to k. The vector is passed as a bound parameter in its text form; the firm id and k are put into the SQL text with an f-string, which you would change to bound parameters (Q56). It returns ids only; `rag.answer` loads the rows, and loses the ranking order when it does.
- Point at: backend/app/vectorstore.py::search
- Expect next: "Why cosine and not inner product or L2?" - OpenAI embeddings are normalised to length one, so the three rank the same, and cosine is the conventional choice (a fact from OpenAI's documentation, not from the repo: check it before saying it).
- Don't say: "It does the similarity search", and stop.
- Your answer:

### Q53. What did the assistant get wrong, and how did you catch it?
- About: How you worked | Asked by: CTO | Tests: review skill; honesty
- Answer: Real examples only [YOUR INPUT]. Things in the history you may be able to speak to: before the auth commit the firm was a request-body field defaulting to 1, which the auth commit removed; the Chroma store on local disk, which you replaced. Things still in the code that you would now call wrong: open documents routes, the raw HTML rendering, the default secret. Saying "here is what I missed in review, and how I review now" is a strong answer.
- Point at: `git show 1e331ac` (routes/ask.py diff)
- Expect next: "How do you review code you did not write?" - your actual practice [YOUR INPUT]: read every line, trace one request per route, run it against a bad input.
- Don't say: "It was mostly right."
- Your answer:

### Q54. There is one test and no CI. How do you know a change did not break something?
- About: W9 | Asked by: CTO | Tests: testing judgment
- Answer: Agree: one unit test, for `split`, and nothing runs it automatically; pytest is not even in requirements.txt. How you checked instead [YOUR INPUT: by hand, against which documents]. Risk: a change to ingestion or auth can break silently, and most first versions were assistant-written, which raises the need. First three tests: one firm cannot list or query another's documents; an upload ends "ready" with vectors present; a scanned PDF ends "failed". Size: a few hours with a CI workflow.
- Point at: backend/tests/test_split.py
- Expect next: "Would your first test have caught anything?" - yes: the open documents routes, and possibly the vector write (Q20).
- Don't say: "I tested it manually and it works."
- Your answer:

## Weak spots
W1 open documents routes: see Q3 and Q11. W2 the vector write: see Q20. W3 default signing secret: see Q9. W4 raw HTML and injection: see Q36. W5 and W8 no Arabic work and no evaluation: see Q4. W7 swallowed ingestion errors: see Q38. W9 tests: see Q54. W16 unused dependencies: see Q45. W17 authorship: see Q7.

### Q55. There is a .env file with an API key in your repository.
- About: W6 | Asked by: Security lead | Tests: secrets hygiene
- Answer: Agree: `.env` is tracked and there is no `.gitignore`. The key value in it reads as filler, not a live key, and the file has one commit in its history, the first, so no other value was ever in this history; whether a real key was ever committed or pushed anywhere [YOUR INPUT]. How it came about [CONFIRM]: it arrived with the scaffold. Risk: the next person edits it with a real key and commits. Fix: untrack it, add `.gitignore` and an example file; minutes. If a real key ever was committed, it is revoked, not just deleted.
- Point at: .env; `git log -- .env`
- Expect next: "How did the real key reach the running app?" - [YOUR INPUT].
- Don't say: "It's only a placeholder", and stop. The JWT secret on the next line is the real problem (Q9).
- Your answer:

### Q56. This query is built with an f-string. Is that SQL injection?
- About: W10 | Asked by: Security lead | Tests: precision under a pointed question
- Answer: Agree it is the wrong pattern. Not exploitable as the code stands: `firm_id` is an integer column read from the user's row and `k` is a setting, and neither comes from the request. It is still a defect, because the function accepts whatever a future caller passes. The `add` function eight lines above uses bound parameters, so there was no reason for it. Fix: bind both; minutes.
- Point at: backend/app/vectorstore.py::search (line 31)
- Expect next: "So why did you leave it?" - you had not noticed, or judged it low risk [CONFIRM which].
- Don't say: "It's safe because they're integers", as the whole answer.
- Your answer:

### Q57. Your CORS policy allows every origin. Why?
- About: W11 | Asked by: Security lead | Tests: do you understand what CORS does and does not protect
- Answer: Agree: a development setting that stayed [CONFIRM]. What it means here: auth is a bearer header, not a cookie, so another site cannot use a logged-in lawyer's session through the browser. But the documents routes need no auth at all, so any page can call them from a visitor's browser. Fix: allow only the web client's origin, from configuration; minutes.
- Point at: backend/app/main.py (line 10)
- Expect next: "Does fixing CORS close the documents hole?" - no; CORS restricts browsers, not attackers with curl. Auth on the routes closes it.
- Don't say: "CORS protects the API."
- Your answer:

### Q58. A lawyer says yesterday's answer was wrong. What do you look at? And how do you find out the service is down at three in the morning?
- About: W12 | Asked by: CTO | Tests: operations; observability for an LLM system
- Answer: Agree: today, nothing. There is no logging, metrics or error reporting, so you cannot see which chunks were retrieved or what the model was sent, and you learn of an outage from a user. Risk: no debugging and no audit trail in a legal product. Fix: log per request the user, question, retrieved chunk ids, model and answer, with access to that log restricted because it holds contract text; an error reporter; an uptime check on `/health`, which today does not even test the database.
- Point at: backend/app/main.py::health
- Expect next: "Would you log the full prompt?" - chunk ids, not text, so the log does not become a second copy of the contracts.
- Don't say: "I'd check the logs." There are none.
- Your answer:

### Q59. Where does this run, and how does a change get there?
- About: W13 | Asked by: CTO | Tests: delivery
- Answer: Where it runs [YOUR INPUT]. What the repo has: a compose file for development, with the API in reload mode, the database password in the file, its port published and no volume; a Dockerfile with no start command; the web client pointed at localhost and started with `npm run dev`. So deployment today is manual. What production needs: a real server command, secrets from the environment, a volume and backups for Postgres, the API address from configuration, TLS, and a pipeline that runs tests first.
- Point at: docker-compose.yml; web/lib/api.ts (line 1)
- Expect next: "What happens to the data on `docker compose down`?" - there is no named volume, so treat it as lost; a volume is a minutes-long fix.
- Don't say: "It's dockerized, so it runs anywhere."
- Your answer:

### Q60. I cloned it, ran it, asked a question and got a 401. How does a lawyer log in, or upload a contract?
- About: W14 | Asked by: CTO | Tests: is the product real; honesty about scope
- Answer: Agree: not through this repo's interface. There is no login screen and nothing stores the token; no upload screen; no route that creates a firm or a user. How it was actually operated [YOUR INPUT: rows inserted by SQL, uploads by a script or curl, token set by hand, or code that is not in this repo]. Frame it as the scope cut it was (Q51), and say what an hour each would add.
- Point at: web/app/page.tsx; web/lib/api.ts::token
- Expect next: "So has a lawyer used it without you?" - truthfully [YOUR INPUT].
- Don't say: "You just log in." There is no way to.
- Your answer:

### Q61. What stops someone uploading a 2 GB file, or running up your OpenAI bill?
- About: W15 | Asked by: Security lead | Tests: abuse and cost limits
- Answer: Agree: nothing. The upload is read fully into memory with no size or type check, the route is unauthenticated, each document goes to the embeddings API as one request, questions have no length limit, and there is no rate limit or spend alarm. How it came about [CONFIRM]: one trusted firm. Fix: auth on the route, a size cap and PDF check, batched embedding, a question length cap, a budget alert on the OpenAI account; about an hour for the code.
- Point at: backend/app/routes/documents.py::upload (line 25); backend/app/ingest.py::embed
- Expect next: "What happens with a 500-page contract today?" - one very large embeddings request that may exceed the API's limits, and the failure is silent (Q38).
- Don't say: "Only lawyers use it."
- Your answer:

## For this role
The panel is a CTO and a security lead at a legal-tech company, and the role is senior. Expect the security lead to work through Q3, Q9, Q5, Q36 and Q11 in the first twenty minutes; those are where Wathiq is weakest, and raising each gap yourself, with its fix, is the senior behaviour they are looking for. Expect the CTO to test whether you can measure an AI system: Q4, Q8, Q25. Lead with D4 and D10, the two decisions that are yours by the history, and be exact about auth (Q7). A senior candidate is judged less on whether a two-week prototype has holes than on whether they know every one of them before the panel does.

### Q62. How would you attack Wathiq?
- About: D1, D2, W3, W4 | Asked by: Security lead | Tests: can you think like a reviewer about your own system
- Answer: In order of effort. No account: list any firm's filenames and plant a document in any firm (Q11). With the repo: sign a token using the default secret for user id 1, 2, 3 and read answers from each firm's contracts (Q9). With a planted document: steer the model to emit markup, which the page renders, and take a lawyer's 30-day token (Q36). Then give the fixes in the same order, with sizes.
- Point at: backend/app/routes/documents.py; backend/app/config.py; web/components/Answer.tsx
- Expect next: "Which would you fix first, and why?" - the open routes and the secret: minutes each, and they remove the need for any skill to attack.
- Don't say: "You'd need access to the network first."
- Your answer:

### Q63. Our product serves many firms with Arabic and English documents. What from Wathiq would you keep, and what would you build differently?
- About: whole project, D4, D5, D1 | Asked by: CTO | Tests: senior judgment; transfer to their system
- Answer: Keep: vectors beside the data in Postgres until size forces otherwise; the firm taken from the server-side user, never the client; the vector store behind a narrow interface. Differently: evaluation before tuning, per language; isolation enforced in the database; clause-aware chunks with page numbers and verified quotes; durable ingestion with visible failures; a decision on where text may be processed made with the client, not by default. Ask them one question back about their own retrieval evaluation [CONFIRM you want to].
- Point at: backend/app/vectorstore.py; backend/app/routes/ask.py::ask
- Expect next: "Which of those is the most work?" - evaluation, because it needs lawyers' time to label, not code.
- Don't say: "I'd rewrite it with a framework like LangChain."
- Your answer:

### Q64. You would be writing code with AI assistants on a system that holds client contracts. How do you keep that safe?
- About: How you worked | Asked by: CTO or Security lead | Tests: working practice at senior level
- Answer: Your real practice [YOUR INPUT]. What Wathiq taught you, truthfully: the assistant's first versions worked on the visible path and left the gaps listed in this brief, such as open routes, a default secret and raw HTML, and review by reading did not catch them all [CONFIRM]. So: a security checklist per route, tests for access control before features, no client data in prompts to a coding assistant, and every assistant-written file explained line by line before merge.
- Point at: backend/app/routes/documents.py (as the example of what review missed)
- Expect next: "Give me one thing you rejected from the assistant." - a real one [YOUR INPUT].
- Don't say: "I always review everything carefully." The repo shows what the review missed.
- Your answer:
