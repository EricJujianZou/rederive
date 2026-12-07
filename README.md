<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png" />
    <img src="assets/banner-light.png" alt="rederive: learn any codebase by re-designing it yourself from first principles" width="100%" />
  </picture>
</p>

<p align="center"><b>An attempt by a frustrated developer to restore humanity's curiosity</b></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-24292f?style=flat" alt="MIT License" /></a>
  &nbsp;
  <a href="https://agentskills.io"><img src="https://img.shields.io/badge/Agent_Skills-compatible-24292f?style=flat" alt="Agent Skills compatible" /></a>
  &nbsp;
  <a href="#install"><img src="https://img.shields.io/badge/works_in-Claude_Code%2C_Codex%2C_Cursor_%2B_75_more-24292f?style=flat" alt="Works in Claude Code, Codex, Cursor and 75 more agents" /></a>
</p>

<p align="center">
  <a href="https://github.com/EricJujianZou/rederive/stargazers"><img src="https://img.shields.io/github/stars/EricJujianZou/rederive?style=flat&label=stars&color=24292f" alt="GitHub stars" /></a>
  &nbsp;
  <a href="https://x.com/SleppyEric"><img src="https://img.shields.io/badge/X-%40SleppyEric-24292f?style=flat" alt="Eric on X: @SleppyEric" /></a>
  &nbsp;
  <a href="https://www.instagram.com/sleppyeric/"><img src="https://img.shields.io/badge/Instagram-%40sleppyeric-24292f?style=flat" alt="Eric on Instagram: @sleppyeric" /></a>
  &nbsp;
  <a href="https://ericzou.dev"><img src="https://img.shields.io/badge/made_by-ericzou.dev-24292f?style=flat" alt="Made by Eric Zou, ericzou.dev" /></a>
</p>

<p align="center"><sub><a href="#install">Install</a> · <a href="#a-session">A session</a> · <a href="#how-it-works">How it works</a> · <a href="#license">License</a></sub></p>

**rederive** helps you explain code that AI wrote for you, in an interview or at work. It is a skill for coding agents that asks how you would build each part of your repo, so you re-derive its design decisions yourself from first principles. It also works on open source repos you want to learn.

It only asks you questions to guide you to the right answer, and it won't explain things. We made this on purpose to aim for understanding through derivation, instead of memorizing what the agent says.

## Install

```
npx skills add EricJujianZou/rederive
```

The same command installs it in Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, opencode, Windsurf, Amp, Goose and about 70 other agents. It puts the skill in every agent folder it finds in your project. Add `-g` to install it for every project instead. Then type `/rederive` in your agent.

It needs `git`, `bash` and `python3`.

<details>
<summary>Other ways to install</summary>

As a Claude Code plugin:

```
/plugin marketplace add EricJujianZou/rederive
/plugin install rederive@rederive
```

By hand, clone the repo and copy `skills/rederive` into your agent's skills folder, such as `~/.claude/skills/` or `~/.agents/skills/`:

```
git clone https://github.com/EricJujianZou/rederive
cp -r rederive/skills/rederive ~/.agents/skills/
```

</details>

## A session

The start of a session on Express (an example, shortened):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/session-dark.png" />
    <img src="assets/session-light.png" alt="rederive asks how you would handle every HTTP request through one function. You suggest one big handler, then a shared auth function. It adds constraints until you describe a list of functions per route, and it tells you that you rederived a middleware chain." width="100%" />
  </picture>
</p>

## Use

```
/rederive                                       # the repo you are in
/rederive ~/code/myapp                          # a local repo
/rederive https://github.com/expressjs/express  # clones it into the current folder by default
```

To clone URLs somewhere else, set `REDERIVE_CLONE_DIR` in your shell before you start your agent, for example `export REDERIVE_CLONE_DIR=~/src`.

Talk to it in plain words. Tell it you're stuck, ask to skip a problem, or say you want to start over.

## How it works

- **It starts from why the project exists.** On your own repo it asks you why you built it. On someone else's repo it works out the original problem and asks how you would solve it.
- **A background agent maps the repo while you answer.** It reads the code, the import links between files and the commits where the design changed. It doesn't trust commit messages, so repos built with AI in a few big commits work too.
- **The map holds 5 to 10 problems** in the order the system would be built, each with its constraints and the real design. It lives in `.rederive/map.md`. Don't open it until you're done, because it has the answers.
- **When you're stuck,** it narrows the problem to a few approaches to choose from. After two wrong answers in a row it offers to sketch the problem for you.
- **After each problem, it offers to show where the design lives in the code:** the files and functions to read, in order, and the commit that added them. No code is shown, so you read it yourself.
- **It keeps notes on how you did** in `.rederive/log.md`: where you struggled and what you worked out alone. Read it at the end to see what to practice.

Everything stays on your machine. `.rederive/` goes in the repo's local git exclude list, so it never shows up in your commits. rederive sends no telemetry.

## viva: defend the project in an interview

This fork adds a second skill, `viva`. rederive teaches you a design by making you invent it. viva prepares you for the people who will question it: it reads a project you built, finds every decision an interviewer could ask about, argues against each one, and writes the questions down before anyone asks them.

```
/viva                 # the repo you are in
/viva ~/code/myapp    # a local repo
```

What it does:

- **It maps the decisions, including the stack.** Why this database, this framework, this model, this chunk size. It also covers architecture, data, security, failure, scale, testing, deployment, data residency and how much an AI assistant wrote.
- **It challenges each decision** and gives a verdict: holds, holds with caveat, or hard to defend. Every claim is tagged with its evidence in the code, or marked as a guess for you to confirm.
- **It writes a brief** (`.viva/brief.md`): a one-page summary, the ten most likely questions, then questions per decision with an answer outline, the place in the code to point at, the follow-up to expect and the answer to avoid.
- **It runs a mock interview.** One question at a time with follow-ups. After each answer it checks what you said against the code, tells you what was missing, and rewrites your answer into a one-minute version that uses only your real reasons.
- **It never invents a reason, a number or a history for you.** If the honest reason is "the assistant suggested it and I kept it", it builds the strong version of that answer.

To install it by hand, copy `skills/viva` into your agent's skills folder. It needs `git`, `bash` and `python3`.

State lives in `.viva/` inside the repo and is kept out of your commits. Set `VIVA_HOME` to keep it somewhere else. A repo that arrives with its own `.viva/` folder is not trusted, and that folder is ignored.

A sample of the brief it writes, from a small test project: [docs/viva-sample-brief.md](docs/viva-sample-brief.md).

The scripts have tests:

```
python3 -m unittest discover tests
```

## License

MIT
