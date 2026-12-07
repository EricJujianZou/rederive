# File formats

Three files live in the state folder. Keep to these formats: `scripts/state.sh` reads the `built from:` field and counts the `## ` entries in the log, and a later session has to pick the files up without the conversation that made them.

## dossier.md

The evidence base. The user may read it, but it is written for you.

```
# Dossier
repo: <name> | built from: <short sha, or "no git"> | date: <YYYY-MM-DD>
interview: <role, level, company, or "general"> | their part: <solo, lead or contributor; what an assistant wrote> | when: <date or "unknown">
opening, their words: <the opening they gave in step 2, or "not given yet">
what it is: <one sentence of your own, from the code>

## Facts
- size: <source files, lines, test files, dependencies, commits, first and last commit date, authors>
- stack: <language, framework, database, hosting, the main libraries by role>
- runs as: <processes or services and how they talk>
- ask the user: <what the code cannot show: users, volume, latency, cost, team size, time to build>
- their account against the history: <where what they said they wrote matches the commits and where it does not, or "not given yet">
- their opening against the code: <each claim in the opening the code does not support, or "holds">

## Traces
### T1. <the flow, e.g. "A user uploads a document and asks a question about it">
1. <path:line (symbol)> - <what happens here and what it hands on>
2. ...
Can fail at: <step and what the user sees>
Does it work as read: yes | no, <why> [read, not run] and the check the user can run

## Decisions
### D1. <the decision as a choice: "Embeddings stored in Postgres with pgvector, not a separate vector database">
- Class: <from decision-classes.md>
- Exposure: high | medium | low - <why an interviewer goes here>
- What the code does: <one or two lines>
- Witness: <path:line (symbol)> (checked), commit <sha> "<message>"
- Alternatives: <A> - <its tradeoff>; <B> - <its tradeoff>
- Forces for: <force> [code: <path:line>] ; <force> [commit: <sha>] ; <force> [inferred]
- Case against: <the strongest objection, as a skeptical senior engineer would put it>
- Breaks when: <the condition, and roughly at what size or load>
- Verdict: holds | holds with caveat | hard to defend | depends on <a fact only the user has> - <one line why>
- Stated reason: not asked yet
- Reason origin: unknown

## Weaknesses
### W1. <what is wrong or missing>
- Evidence: <path:line>, or "searched for <what> in <where>, found none"
- Why it gets asked: <who notices it and how>
- Combines with: <another weakness it chains with, and what the two allow together; leave out if none>
- Severity: serious | awkward | minor
- Honest answer: <agree, how it came about [CONFIRM], the risk, the fix>
- Fix: <what to change and about how long>
```

Notes:

- Order decisions by exposure, highest first.
- The evidence tags are `[code: path:line]`, `[commit: sha]`, `[doc: file]`, `[user]`, `[external]`, `[read, not run]` and `[inferred]`. SKILL.md step 3 says what each means.
- `Stated reason` holds the user's own words once they have answered, in quotes. `Reason origin` is one of: deliberate, default kept, assistant proposed and kept, inherited from a teammate or template, unknown. You may fill `Reason origin` early from the history or from what they said in step 2, with a note of which: "assistant proposed and kept (commit carries the mark)".
- Never write a secret's value. Give its kind and location. A placeholder default is described ("a known default value"), not quoted.
- A trace step with no code behind it (something the user does by hand, a page that does not exist) is written as a step with "no code" in place of the location.
- A weakness is `serious` when denying it or not knowing about it would end the interview: a main flow that does not work, a committed credential, a missing authorization check, data sent to a third party without the user knowing, a claim in the README or in the user's opening that the code cannot support.

## brief.md

What the user studies. Written to be read by a person the night before.

```
# Interview brief: <project>
for: <role, or "general"> | built from <short sha> | <date>

[CONFIRM] marks an answer that rests on a guess about your reasons. Correct it or confirm it.
[YOUR INPUT] marks a fact only you have. Fill it in before the interview.
[VERIFY] marks something read from the code but not run, or a fact from outside the repo. Run the check given.

## Before the interview
<the serious weaknesses and the [VERIFY] checks, most urgent first. For each: what it is, where, the fix or the check, how long it takes, and the question it would otherwise cause (Q-number)>

## One page
- In 30 seconds: <the opening to use. Their words where they hold; where the code does not support a claim, say so here once and give the replacement>
- The architecture in five sentences: <...>
- Numbers to know: <from Facts; [YOUR INPUT] for the rest>
- Lead with these three decisions: <D-numbers, one line each on why they are strong>
- Three weak spots, and the first sentence of the answer to each: <...>
- If asked what you would do differently: <one specific thing, from a "holds with caveat" or "hard to defend" verdict>

## The ten most likely questions
### Q1. <the question, worded as the interviewer would say it>
- About: <D3, W2, T1 or "whole project"> | Asked by: <who> | Tests: <what they are checking>
- Answer: <three to six short lines in the order to say them: decision, reason, alternative rejected, cost, evidence, limit>
- Point at: <path:line (symbol)>
- Expect next: "<follow-up>" - <one-line answer>
- Don't say: <the answer that would hurt>
- Your answer: <empty until practised in the mock interview>

## By decision
### D1. <title> - <verdict>
#### Q11. ...

## Walk-throughs
<one question per trace, with the trace as the answer>

## The whole project
<"Tell me about this project" carries the two-minute version of the opening. Then the whole-project questions from the question bank that apply here>

## How you worked
<team, AI assistance, testing, review>

## Weak spots
<one question per weakness, blunt, with the four-part answer>

## For this role
<only when the user gave a role or job description: the questions that role adds, and the decisions to lead with>
```

Notes:

- Number questions once, Q1 upward, across the whole file, so the log can refer to them.
- A question is written once. Where it belongs in a second place (a top-ten question under its decision, a weakness already covered by a decision question), leave a pointer there ("see Q4").
- Forty to seventy questions in all. Past that the user will not read it.

## log.md

One entry per question practised in the mock interview. Append only.

```
## Q7. <the question> (D3, <YYYY-MM-DD>)
result: solid | shaky | missed
said wrongly: <what they stated that the code contradicts, with path:line, or "nothing">
missing: <what a full answer needed that theirs lacked, or "nothing">
their reason: <the reason they gave, in their words>
come back to it: yes | no
```
