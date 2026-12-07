# Question bank

How interviewers question a project, and how to turn a dossier into the questions for this one. These are patterns. Every question in the brief is written for the project in front of you, with its real technologies and names.

## Contents

1. The ladder: six kinds of question for any decision
2. Who is asking
3. Follow-ups
4. Whole-project questions
5. Questions about AI-assisted work
6. Questions about weaknesses
7. The shape of a good answer
8. Answers that hurt

## 1. The ladder

Interviewers move up these steps on any decision that interests them. Most candidates prepare the first two and are caught on the third or fourth.

| Step | What it sounds like | What it tests |
|---|---|---|
| Explain | "Walk me through how X works." "What happens when a user does Y?" | Do you know the code, or only the feature list |
| Justify | "Why X and not Z?" "What else did you consider?" | Was it a choice, and do you know the alternatives |
| Stress | "What happens at 100 times the data?" "Two requests arrive at once." "The provider is down." "The input is hostile." | Do you know the limits of your own design |
| Counterfactual | "The requirement changes to W. What do you change?" "You have to remove X. What replaces it?" | Can you reason from the design, not recite it |
| Weakness | "What is the worst part of this?" "What would you do differently?" | Honesty and judgment |
| Ownership | "Which part did you write?" "How did you verify it?" "What was the hardest bug?" | Was it really you, and how you work |

For each decision pick two to four questions, with at least one from Stress or Counterfactual. Match the stress to the decision: concurrency for shared state, volume for data, outage for outside calls, hostile input for trust boundaries, cost for anything billed per request.

Turning a decision into questions, with a FastAPI service that stores embeddings in Postgres with pgvector:

- Explain: "Walk me through what happens between a user asking a question and the answer coming back."
- Justify: "Why pgvector in the Postgres you already had, and not a dedicated vector database?"
- Stress: "You have 40 thousand chunks now. What happens to that query at 40 million?"
- Counterfactual: "A client wants their documents kept apart from every other client's. What changes?"
- Weakness: "Where does retrieval give a wrong answer today, and how would you know?"
- Ownership: "How did you settle on a chunk size of 800?"

## 2. Who is asking

The same project gets different questions from different people. Tag each question in the brief with who would ask it. When the user names the interviewer or the round, lead with that set.

- **Hiring manager.** Outcome, scope, tradeoffs under limits, how the work was divided, what they learned. "What problem were you solving and for whom?" "What did you cut to ship?" "How long did it take, with how many people?"
- **Senior engineer, deep dive.** Depth in the code: traces, data model, error paths, why not the alternative. Will pick one thread and pull until it ends. Usually asks to see the code.
- **System design interviewer.** Takes the project and scales or breaks it. Bottlenecks, consistency, failure, cost. "Draw it. Now it has a million users."
- **Security reviewer.** Trust boundaries, authorization, secrets, injection, tenant isolation, what leaves the system. "How would you attack this?"
- **Product or domain person.** Users, requirements, regulation, what was measured. "How do you know users wanted this?"
- **The skeptic of AI-built code.** Wants to know whether the candidate understands what they shipped. Asks for line-level explanation, asks what the assistant got wrong, asks how the output was checked.
- **Client or due-diligence reviewer.** Risk, maintenance, lock-in, data handling, what happens if the builder leaves. "Who else can maintain this?" "What do we depend on that could change price or terms?"

## 3. Follow-ups

A first answer is rarely where an interview is decided. Prepare the second question for every first one. Common chains:

- After any "we chose X because it is faster / simpler / more scalable": "Than what? Did you measure?"
- After a named alternative: "What would have made you choose the other one?"
- After "it handles that": "Show me where."
- After "it would scale": "What breaks first?"
- After an admitted weakness: "Why did you not fix it?" then "How long would the fix take?"
- After "the assistant wrote it": "And how did you check it was right?"
- After a number: "How did you get that number?"
- After a confident, complete answer: silence, or "anything else?" Rehearse stopping when the answer is done.

In the mock interview, choose the follow-up from what the user actually said, not from this list.

## 4. Whole-project questions

Nearly always asked. Put the ones that apply to this project in the brief, each with a prepared answer. The first one carries the two-minute version of the opening.

- "Tell me about this project." (30 seconds and 2 minutes, both)
- "What was the hardest technical problem, and how did you solve it?" Find candidates in the history: reverts, rewrites, the files changed most often.
- "What would you do differently if you started again?"
- "What is the part you are proudest of?" Point to a decision with a `holds` verdict and real evidence.
- "What was a mistake you made, and how did you find it?"
- "How did you decide what to build first?"
- "How do you know it works?"
- "Who uses it? What happened when they did?"
- "What would it take to hand this to another engineer tomorrow?"
- "What is next for it?"

For behavioural questions ("a time you disagreed", "a deadline you missed"), help the user pick a real moment from this project and tell it as situation, what they did, what happened, what they would repeat. The moment must be theirs. Offer candidates from the history; do not write the story.

## 5. Questions about AI-assisted work

Ask these when the scan shows AI assistant marks in the commits, when a large first commit suggests generated scaffolding, or when the user says an assistant wrote much of it. Interviewers now ask them directly, and a candidate who has prepared honest, specific answers stands out.

- "How much of this did an AI write?" Answer with the true proportion and then with what the user did: chose the design, reviewed, tested, rewrote, rejected.
- "Pick a file the assistant wrote and explain it to me." Prepare the central files and every file in a trace.
- "What did the assistant get wrong, and how did you catch it?" Look for fix-up commits that follow generated ones.
- "What did you decide that the assistant would not have?" The scope cuts and the constraints nobody typed into a prompt.
- "How do you review code you did not write?"
- "If the assistant disappeared tomorrow, could you maintain this?"
- "Why did you accept its choice of X?" This is the Justify step again, and the honest-framing pattern in SKILL.md is the answer.

## 6. Questions about weaknesses

Write one question for every item in the weakness list, in the bluntest form a reviewer would use: "I see no tests. Why?" "Your API key is in the repo history." "This endpoint has no auth check."

The answer has four parts, in this order, and takes under 40 seconds:

1. Agree, without softening. "Yes, there are no automated tests."
2. Say how it came about, in one sentence that is not an excuse. "I built it in three weeks for a demo and tested by hand against a checklist."
3. Say what it risks, so they hear that you understand it. "So any change to the parser can break ingestion without my knowing."
4. Say the fix and its size. "The first tests I would write are for the parser and the permission check. That is about a day."

A weakness the candidate raises first, with its fix, counts for them. The same weakness denied, or discovered by the interviewer, counts heavily against.

## 7. The shape of a good answer

For a "why" question, say these in order and stop:

1. **The decision**, in one sentence.
2. **The reason**: the force in this project that made it right. A fact about this project, not a general virtue of the technology.
3. **The alternative** you rejected and why, in one sentence.
4. **The cost**: what the choice gives up. An answer with no cost sounds like a brochure.
5. **The evidence**: where in the code, or what number.
6. **The limit**: when you would change it.

About one minute. Thirty seconds is fine for a small decision. Past two minutes the interviewer has stopped listening.

For a "walk me through" question: follow one request from the outside in, name each component once and what it hands to the next, and say where it can fail. Use the trace in the dossier.

## 8. Answers that hurt

Put the relevant one under "Don't say" for each question.

- "It is best practice." It names no reason.
- "It is more scalable / faster / cleaner", with no comparison and no number.
- "I do not remember, the assistant wrote that part."
- "It would scale fine." Nothing scales fine; say what breaks first.
- "There are no real weaknesses."
- A claim about the code that the code contradicts. The interviewer may have the repo open.
- A measurement that was never taken.
- Blaming a teammate, the deadline or the tool, with no account of what you would do.
- An answer to a different, easier question than the one asked.
