<h1 align="center">SafeCracker</h1>

<div align="center">

![Four little robots and a smirking boss in goggles stand in front of a bank vault marked main](assets/icon.svg)

</div>

<p align="center"><em>A four-agent crew for your code heists.</em></p>

<div align="center">

[![Version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fprakhyat-w%2Fsafecracker%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=111827)](CHANGELOG.md)
[![CI](https://github.com/prakhyat-w/safecracker/actions/workflows/ci.yml/badge.svg)](https://github.com/prakhyat-w/safecracker/actions/workflows/ci.yml)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757)](https://code.claude.com/docs/en/plugins/overview)
[![License: MIT](https://img.shields.io/badge/license-MIT-111827)](LICENSE)

</div>

SafeCracker is a [Claude Code](https://code.claude.com) plugin that turns your brief into reviewed pull requests. The **Planner** cases the job, the **Hands** do the work, the **Inspector** checks every change before it leaves the building, and the **Fixer** gives you a second opinion when you want one. You're the Boss: nothing reaches `main` unless you merge it.

![Green tests didn't mean done: 8 of 8 first drafts passed every test, 8 of 8 were still sent back by the Inspector, 38 must-fix findings, 11 of them bugs](assets/stats.png)

## The crew

![The Planner (safecracker:coordinator), the Hands (safecracker:code-writer), the Inspector (safecracker:code-reviewer), the Fixer (safecracker:consultant), and you, the Boss](assets/crew.png)

The Inspector is the one that matters. It runs on Opus at high effort for anything with code in it, can't edit anything, and only sees the task and the diff, never the writer's opinion of its own work. Every finding has to name a file and a line, and a category: `bug`, `security`, `acceptance`, `tests`, `slop`, `scope`, `deps` or `consistency`.

## How the job goes

![You write the brief, the Planner plans the task, the Hands write the change, the test gate must pass, the Inspector reviews, and a pull request goes to you to merge. Failing tests and CHANGES REQUIRED both send the work back to the Hands.](assets/job.png)

- **The acceptance tests come first, and they're frozen.** For every task that changes behavior, one run of the Hands writes only the tests the plan names, and they must fail. A hook freezes them, and a new run of the Hands has to make them pass without touching them: the guard blocks edits, and the test gate checks each file is unchanged. So "done" is decided before the code exists, by tests the code's author can't weaken.
- **The tests are enforced, not requested.** When the Hands finish, a hook runs your checks. `/safecracker:init` writes them from your project: `pytest`, `ruff`, `mypy`, your `npm` scripts, `cargo`, `go test`. If they fail, the work goes straight back with the failing output, up to 3 times. An instruction can't skip it.
- **The Inspector sends back what tests miss.** Its must-fix list goes to the Hands, for up to 4 fix rounds before you're asked to decide. The same Hands fix it, so they keep what they learned; the Inspector starts fresh every round, marks each finding new or still open, and lists what got fixed. A finding still open after two fix rounds comes to you instead of another round.
- **Each task gets the models it needs.** The plan names a writer and a reviewer model for every task: Sonnet for simple, mechanical changes, Opus for the rest, and always Opus to review code. A task that keeps failing moves up to Opus.
- **Decisions wait for you only when they should.** The Planner numbers every decision in the plan. Security, data, money, public interfaces and scope wait for your answer; everything else goes ahead on the safer option, and you answer a batch at once with `/safecracker:decisions`.
- **Every pull request ends with you.** The crew opens it. Only you merge it.

## Caught in the wild

![Three findings that passed their tests: an environment variable that could make the scanner trust an attacker's CA, a ///evil.com redirect treated as staying on the same site, and tests that could never fail](assets/caught.png)

These come from the journal of a real project: a security scanner built with SafeCracker, with Sonnet writing and Opus reviewing. In 8 tasks, every first draft passed its tests, and the Inspector sent back all 8 with 38 must-fix findings. Not all of them were bugs: 14 were about not doing everything the task asked, 10 were weak or missing tests, and 11 were bugs.

## House rules

Nobody touches `main`. The first five are enforced by hooks, not by asking nicely:

- No pushing to `main`, `master` or your default branch, and no force-pushing.
- No merging pull requests, with `gh pr merge` or GitHub's API.
- No reading, staging or overwriting `.env` files.
- No changing SafeCracker's own settings in `.safecracker/config.json`.
- The Inspector can't change the branch. The Fixer can only read, apart from writing your brief.
- Every pull request needs an approved review of its latest change. That one is in the Planner's orders, and a hook flags any pull request opened without it, in the journal and in `/safecracker:stats`.

If Python is missing, the guard blocks the action rather than skipping its check. It's a guardrail, not a sandbox: it stops the direct ways an agent could break these rules, which is what goes wrong in practice, but not an agent that writes and runs a script to get around it. Every hook does nothing in a repository without a `.safecracker/` folder.

### Just want the guard?

<img src="plugins/safecracker-guard/assets/icon.svg" width="96" align="left" alt="SafeCracker Guard's icon: a guard robot scanning five robot bugs with red lasers, in front of the vault">

**[SafeCracker Guard](plugins/safecracker-guard/README.md)** is these house rules on their own: no pushes to `main`, no force-pushes, no merges, no reading `.env`. It works in every repo, with plain Claude Code or any other workflow, and needs no setup: `claude plugin install safecracker-guard@safecracker`.

<br clear="left">

## Install

```bash
claude plugin marketplace add prakhyat-w/safecracker
claude plugin install safecracker@safecracker
```

Or inside a session: `/plugin install safecracker --marketplace prakhyat-w/safecracker`. In the VS Code extension, type `/plugins`, add the `prakhyat-w/safecracker` marketplace and install **SafeCracker**.

SafeCracker works in Claude Code only: the terminal, the IDE extensions and the desktop app's Code tab. claude.ai chat doesn't run a plugin's agents or hooks, so installing it there does nothing useful.

**Requirements:** Claude Code 2.1.328 or later on a paid Claude plan, `git`, the [GitHub CLI](https://cli.github.com) signed in with `gh auth login`, Python 3.10+ and `sh`. On Windows, use WSL or Git Bash (it comes with Git for Windows). SafeCracker finds Python as `python3`, `python` or `py -3`; set `SAFECRACKER_PYTHON` to its full path if it's somewhere else. On Windows without Git Bash, Claude Code can't run SafeCracker's hooks, and because the guard fails closed it then blocks tool calls in every project, so install Git for Windows first.

**Upgrading from devcrew:** SafeCracker was called devcrew before 0.6.0. Remove the old plugin and add the new one:

```bash
claude plugin uninstall devcrew@devcrew
claude plugin marketplace remove devcrew
claude plugin marketplace add prakhyat-w/safecracker
claude plugin install safecracker@safecracker
```

Then run `/safecracker:init` in each project. It moves `.devcrew/` to `.safecracker/`, keeping your journal, run log, settings and the Fixer's memory, and updates `.claude/settings.json` and `.gitignore`. Commit the move, and start a new session.

## Pull your first job

SafeCracker runs the whole job, from an idea to merged pull requests, not only the review.

![Once per project: /safecracker:init sets up the repo, you fill in OWNER.md and commit, the Fixer's /safecracker:brief writes BRIEF.md and you answer its open questions until none are left, the Planner writes PLAN.md, and you approve it, optionally after checking it with /safecracker:consult. For every task: the Hands write the change, the test gate runs check.sh, the Inspector reviews it read-only, and you merge the pull request, then say "merged, continue" for the next task.](assets/flow.png)

For a new project:

1. **Case the joint.** In a session opened in your repository, run `/safecracker:init`. It creates `.safecracker/check.sh` (the test gate), `.safecracker/config.json` (settings), a `CLAUDE.md` template, `docs/OWNER.md` and `.gitignore` entries, and sets `"agent": "safecracker:coordinator"` in `.claude/settings.json` so new sessions start with the Planner.
2. **Tell the crew who's boss.** Write the one-line description in `CLAUDE.md`, and your goals, constraints and settled decisions in `docs/OWNER.md`. The Fixer reads OWNER.md every time, so its advice is only as specific as that file. Change [settings](#settings) such as the models now if you want to. Then commit to `main` yourself, since the crew can't push there:
   ```bash
   git add . && git commit -m "chore: set up SafeCracker" && git push
   ```
3. **Draw up the plans with the Fixer.** Run `/safecracker:brief` with your idea in as much detail as you have:
   > /safecracker:brief A web app that lets small clinics book appointments by text message. Patients don't need an account. Clinics pay monthly.

   The Fixer researches similar products, the libraries and services it would use (current versions and licenses), and the risks, then writes `docs/BRIEF.md`: the goal, scope, security requirements, stack, milestones with acceptance checks, and a definition of done. What it needs from you goes under "Open questions for the owner" at the top, each with its recommended answer.
4. **Settle the open questions.** Read the brief, commit it, and answer with `/safecracker:brief here are my answers: …`. Repeat until none are left. Committing between rounds means each round's changes show up as a diff. To think something through without changing the brief, ask `/safecracker:consult` instead.
5. **Hand the brief to the Planner.** Start a new session, which opens as the Planner:
   > Plan from docs/BRIEF.md. Write docs/PLAN.md and stop so I can review it.

   Before you approve it, you can have the Fixer check the plan with `/safecracker:consult`.
6. **Approve the plan.** The crew works through the tasks and reports after each pull request:
   ```text
   Done:     #2 Loan endpoints — https://github.com/you/app/pull/3 (review rounds: 2)
   Next:     #3 Overdue notifications
   ```
7. **Review and merge each pull request**, then say `merged, continue`. Not sure about a call it made? Ask the Fixer. Start a new session at each milestone to keep token use down, and run `/safecracker:brief` again when the plan needs to change direction.

**Already have a project?** Skip steps 3 and 4, and give the Planner a brief in your own words:
> Add CSV export to the reports page. Task 1: make .safecracker/check.sh run pytest and ruff. Write docs/PLAN.md, then stop so I can review it.

## Commands

| Command | What it does |
|---|---|
| `/safecracker:init` | Sets up a repository. Safe to run again. |
| `/safecracker:decisions [answers]` | Lists the plan's open decisions, blocking ones first. Answer several at once: `approve D12 D13, reject D14: too slow`. |
| `/safecracker:noise <branch> [round <r>] #<n>: <why>` | Marks one of the Inspector's findings as noise. Stats show how many in each category were worth it, and the next review reads your reasons. |
| `/safecracker:review [PR or focus]` | The Inspector reviews the current branch, or a pull request by number, with no plan or task needed. |
| `/safecracker:consult [question]` | The Fixer's second opinion on the Planner's latest reply, or on whatever you ask. |
| `/safecracker:brief [idea or change]` | Has the Fixer draft `docs/BRIEF.md`, or update the brief you have. |
| `/safecracker:stats` | Turns the run log into a report. `--out docs/safecracker-stats.md` saves it. |
| `/safecracker:note <text>` | Adds your own note to the journal, word for word. |
| `/safecracker:import-history` | Fills the Fixer's archive with consults from before it kept one, from Claude Code's transcripts and the journal. Safe to run again. |

## A second opinion from the Fixer

```text
/safecracker:consult
/safecracker:consult Is a background job queue overkill for task 4, or do we need it now?
```

The Fixer can't see your conversation, so it gets the Planner's exact words rather than a summary: the last three replies, the repository's state and open pull requests. It reads your brief, plan, journal and code itself, checks facts against primary sources, and says what it couldn't verify. Its advice comes as numbered recommendations, and nothing is applied until you approve it:

```text
Consultant review:
Verdict: AGREE WITH CHANGES
R1. Index loans.due_date before adding the overdue job — the query scans the whole table — src/loans/queries.py:41
R2. ...
Which should I apply: all, R1 R2, or none?
```

Answer `R1`, and the Planner applies R1 only and records `owner approved R1; declined R2` in `docs/PLAN.md`.

### It remembers

The Fixer keeps every consult, and you can follow up on any of them: `/safecracker:consult About R3 from your last review: what if I keep the branch?`

- **Every consult and brief is archived in full,** your question and its whole reply, one Markdown file each in `.safecracker/consultant/archive/`.
- **It keeps a memory file,** `.safecracker/consultant/memory.md`. Each reply ends with a short `## Memory` section: your decisions and why, facts it verified with their source and date, and open threads. Every consult loads the whole file, so it doesn't ask you again what you already settled.
- **Each consult also gets the last three consults in full,** and a one-line index of the older ones, which it opens or searches when it needs them.
- **Your decisions can't be faked.** A memory line that says you decided something has to quote your own words from the question. A hook checks the quote and relabels the line as the Fixer's own note if it isn't there, because a web page or a PR title could otherwise plant one. No agent can write to the folder; only the hooks do.
- **It stays small.** When the memory file gets long, the Fixer rewrites it shorter and the old version is archived. You can read or edit it yourself any time.
- **Started before 0.6.0?** Run `/safecracker:import-history` once. It rebuilds the archive from Claude Code's transcripts, which Claude Code deletes after 30 days by default, and from the journal's shortened records for anything older.

The folder is kept out of git by default, since your reasoning may be private. To keep it in git, so it survives a new machine, delete the `.safecracker/consultant/` line from `.gitignore`.

`docs/OWNER.md` is still where your goals, constraints and risk tolerance live. The Fixer reads it every time, and its advice is only as specific as that file.

## The journal and the stats

`.safecracker/journal.md` fills in by itself: every review with its full must-fix list, every time the test gate sent the work back (with the failing output), and every pull request as it's opened. Add your own notes with `/safecracker:note`. It's the record you'll want when you write the project up.

```markdown
### 2026-12-19 14:06 · `feat/2-settings` · Review: CHANGES REQUIRED

1. [security] src/app/settings.py:41 — logs the full DATABASE_URL, password included — log the host only
### 2026-12-19 14:15 · `feat/2-settings` · Review: APPROVED
```

`/safecracker:stats` reports review rounds, the first-pass approval rate, findings by category, how often the gate caught failing code, lines changed and tokens per agent. These are the real project's:

```text
Tasks: 27 (8 reviewed, 8 approved)
Reviews not recorded: 19 tasks had a review whose verdict SafeCracker couldn't read,
  so they're left out of the approval and review-round figures
Approved on the first review: 0 of 8 (0%)
Review rounds per reviewed task: 3.0
Must-fix findings from the reviewer: 38
```

The 19 unrecorded tasks come from an earlier version that couldn't always read the Inspector's verdict. That's fixed, and the stats keep those tasks out of the figures rather than counting them as failures.

## Settings

`.safecracker/config.json` holds SafeCracker's settings. Only you edit it: a hook blocks the crew from changing it.

| Setting | Default | What it does |
|---|---|---|
| `max_fix_rounds` | `4` | Review-and-fix rounds per task before the Planner stops and asks you (0 to 5). |
| `gate_max_attempts` | `3` | Times the test gate runs before the Hands are let go with failing checks (1 to 5). |
| `gate_timeout_seconds` | `540` | How long `.safecracker/check.sh` may run (30 to 570). |
| `protected_branches` | `[]` | Branches the crew can't push to, besides `main`, `master` and the default branch. |
| `allow_force_with_lease` | `false` | Lets the crew run `git push --force-with-lease` on feature branches, for example after a rebase. `--force` stays blocked. |
| `compact_window` | `200000` | How many tokens the Planner's session may reach before Claude Code compacts it (100,000 to 1,000,000). `/safecracker:init` writes it to `.claude/settings.json` as `autoCompactWindow`. |
| `models` | `{"writer": ["sonnet", "opus"], "reviewer": ["sonnet", "opus"]}` | The models the Hands and the Inspector may run on. Each takes one model or a list. The choices are `sonnet`, `opus`, `haiku` and `fable`. |

### Picking the models

By default the Planner picks the writer's and the reviewer's model per task, from Sonnet and Opus. Each task in `docs/PLAN.md` gets lines such as `Writer: sonnet (one file, the test is given)` and `Reviewer: opus (changes the parser)`. For the writer:

- **Sonnet** only for simple, mechanical changes: docs, config, a rename, a version bump, a small change that copies an existing pattern, or tests that follow existing ones.
- **Opus** for everything else: new logic, more than a couple of files, and anything touching security, auth, secrets, parsing untrusted input, concurrency or data migrations. Another review round costs more than the stronger model, so when in doubt, it's Opus.

The reviewer is picked more strictly, because the review is what catches mistakes: Sonnet only reviews changes to docs, comments, config values or version numbers, with no code that runs. Everything else gets Opus, and a task that turns out to change code is reviewed again on Opus before its pull request.

A task moves up a model, with new Hands, when the test gate sends it back twice or the Inspector finds a `bug` or `security` problem. It never moves down. Between those, the same Hands fix each round, continued with their context. The Inspector and the Fixer always start fresh: the guard blocks continuing them.

To change the choices, list the ones you allow, weakest first or not:

```json
{ "models": { "writer": ["haiku", "sonnet", "opus"] } }
```

One model, such as `{"writer": "opus"}` or `{"reviewer": "opus"}`, turns the choice off. Haiku isn't in the default list because a send-back costs more than it saves, but it can take docs and one-line fixes if you add it. The rules don't adapt on their own: `/safecracker:stats` shows how each model's tasks did, first-review approvals, rounds and escalations, so you can tune the list.

The Planner passes the model each time it starts the Hands or the Inspector, and the guard blocks a start on a model you didn't allow, so the setting holds and updates don't touch it. Effort stays as each agent's file sets it, and the Fixer keeps its own model, because you start it with `/safecracker:consult`, not the Planner.

A stronger writer doesn't make the Inspector less useful. The review catches what the writer was sure about because it starts from fresh context and can't edit anything, not because it runs on a bigger model.

Without the file, the defaults apply. A value out of range or an unknown key falls back to the default, with a warning in `/safecracker:init` and `/safecracker:consult`. The test gate is `.safecracker/check.sh`, a plain shell script you control; a non-zero exit fails it. `/safecracker:init` writes it from your project's own files: tests (`pytest`, `npm test`, `cargo test`, `go test`), linters (`ruff`, your `lint` script, `clippy`, `go vet`) and type checks (`mypy`, `tsc`). It only reads your files, and never overwrites a `check.sh` you've changed. Linters belong there so the Inspector doesn't spend findings on what they catch. In a new repository with nothing to detect, the Planner's first task fills it in.

### Keeping the Planner's costs down

The biggest token cost isn't writing or reviewing. It's the Planner re-reading its own conversation, because every turn sends the whole history again. On one real project, 190M of the Planner's 193.5M input tokens were cache reads: the conversation, sent again. Three things keep that down:

- **A smaller compact window.** Opus sessions compact at about 367K tokens by default. SafeCracker sets 200K, so each request stays smaller. Change it with `compact_window`, then run `/safecracker:init` again. A window you saved yourself with `/autocompact` can take precedence.
- **Summaries that keep the work.** Before Claude Code compacts, a hook tells it what the summary must keep: the task, the branch and PR, open must-fix items, your decisions from this session, and which writer is working. Finished tasks are dropped, since they're in `docs/PLAN.md` and the journal.
- **`/clear` after each merge.** The Planner suggests it once PLAN.md is up to date. When a session starts, clears or compacts, a hook hands it the branch, the plan's progress and the latest journal entries, so it picks up the next task without the old history.

`/safecracker:stats` shows the Planner's input tokens per task and how large its sessions grew, so you can see whether it's working.

## Your decisions, in a batch

The Planner numbers every decision in `docs/PLAN.md`: `D12 · pending · 2026-12-30 · task 23: …`. Only a few kinds wait for you, marked `blocking`: security or privacy, losing or migrating data, spending money, changing a public interface or the scope, and anything hard to undo. The rest are `pending`: the Planner takes the safer option, says which, and keeps working.

`/safecracker:decisions` lists the open ones, blocking first. Answer as many as you like in one message:

```text
/safecracker:decisions approve D12 D13, reject D14: the cap stays at 100, D15: option B
```

The Planner records each answer under its decision, in your exact words and dated, marks older decisions `replaced by` newer ones, and tells you what has to change. Plans written before 0.9.0, with lines like `Assumption 59 (pending: …)`, are read too. A new or cleared session is told how many decisions are open.

## Was the finding worth it?

When an Inspector finding was wrong, or not worth a round, mark it:

```text
/safecracker:noise feat/21-redaction round 2 #3: the caller already checks this
```

The mark goes in the journal and the run log. `/safecracker:stats` then shows, per category, how many findings you marked, so "is blocking on `slop` worth it?" has a number behind it. Your reasons are saved in `.safecracker/state/noise.md`, and the Inspector reads them before every review, so the same kind of finding doesn't come back. Findings from before 0.9.0 didn't keep their text, so only newer ones can be marked.

## Ask the Inspector yourself

`/safecracker:review` runs the Inspector on any work, not just the crew's: your own branch, a teammate's pull request, or a change from another tool. It's the same read-only reviewer with the same categories, judging the change against what its PR description or commits say it does.

```text
/safecracker:review
/safecracker:review 42
/safecracker:review 42 focus on the token refresh
```

With a PR number, it reads the PR without checking it out, so your work in progress stays put, and it doesn't run your tests on code that isn't on disk. Its verdict goes in the journal as an owner review, and `/safecracker:stats` counts it separately from the crew's review rounds.

## FAQ

**Does the Inspector ever approve on the first try?** When the first draft is right, yes, and it gets out of the way. On the real project above: 0 of 8.

**Doesn't a second Opus run cost more?** Yes. Every review is another run, and every fix round is two more. On that project the Planner used the most tokens, because a long session re-reads its whole history on every turn. Starting a new session for each milestone keeps that down.

**Can the crew push to `main` if I tell it to?** No. The hook doesn't take orders. Push to `main` yourself.

**Is an approved pull request safe to merge without looking?** No. The Inspector reads the code and runs your checks, so it's only as good as your tests and your brief. Read the pull request, then merge.

## Limitations

- The Hands and the Inspector share one working tree, so tasks run one at a time.
- The crew uses subagents rather than Claude Code's experimental agent teams, because they cost fewer tokens and the work is sequential anyway.
- The Planner lists the web tools only so the Fixer, which runs as a fork of the Planner's conversation, inherits them. The guard blocks the Planner, the Hands and the Inspector from using them, and blocks Fixer searches that are long or hold anything shaped like a key or token.
- The Fixer can search the web and fetch short URLs, so a prompt injection in something it reads, such as a stranger's PR title or a web page, could in theory leak a little through a URL. Its context marks that material as data, and the guard keeps its file access inside the project and away from `.env` files. Keep this in mind on public repositories.
- The Fixer reads the files in your current checkout. For a pull request on another branch it reads the diff with `gh pr diff`.

## What SafeCracker runs and stores

SafeCracker runs on your machine, and its hooks only act in repositories with a `.safecracker/` folder.

- **Before every Bash, Read, Grep, Glob, Write, Edit, WebFetch, WebSearch and Agent tool call:** `scripts/guard.py` checks the command, path, URL or agent model against the house rules and settings above. It also checks commands inside `bash -c`, `eval`, `$(...)`, `find -exec`, wrappers like `sudo` and `xargs`, and heredocs fed to a shell, and ignores text that doesn't run, such as comments, commit messages and PR bodies.
- **After every Bash tool call:** `scripts/pr_log.py` notes each `gh pr create` in the journal, and flags a pull request opened without an approved review.
- **When the Hands finish:** `scripts/subagent_stop.py` runs your `.safecracker/check.sh` and records the result.
- **When the Inspector or the Fixer finishes:** the same script records the verdict and findings. For the Fixer it also archives your question and its whole reply in `.safecracker/consultant/archive/`, and adds the reply's memory lines to `.safecracker/consultant/memory.md`, after checking that any decision filed as yours quotes your words.
- **At the end of each turn:** `scripts/session_usage.py` reads Claude Code's local transcript to count tokens, and `scripts/capture_message.py` saves the Planner's last three replies to `.safecracker/state/`.
- **When a session starts, clears or compacts:** `scripts/session_start.py` reads `docs/PLAN.md`, `.safecracker/journal.md` and the current branch, and adds a few lines on where the work stands.
- **Before Claude Code compacts a session:** `scripts/compact_notes.py` tells it what the summary must keep.
- **When you run `/safecracker:init`:** `scripts/detect_checks.py` reads `pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod` and their config files to write `check.sh`. It runs nothing.
- **When a tests-only run of the Hands finishes:** `scripts/subagent_stop.py` records the test files it changed, with their hashes, in `.safecracker/state/frozen-tests.json`. The guard and the test gate check the implementer against it.
- **When you run `/safecracker:decisions`:** `scripts/decisions.py` reads `docs/PLAN.md`. The Planner writes your answers into it.
- **When you run `/safecracker:noise`:** `scripts/noise.py` reads the run log, and adds your mark to it, to the journal and to `.safecracker/state/noise.md`.
- **When you run `/safecracker:review`:** `scripts/review_context.py` reads the branch, its commits and changed files, `git status`, and the open pull requests with `gh pr list`.
- **When you run `/safecracker:consult` or `/safecracker:brief`:** `scripts/consult_context.py` reads those saved replies, the Fixer's memory and archive, `git status` and `git log`, and lists open pull requests with `gh pr list`.
- **When you run `/safecracker:import-history`:** `scripts/import_consults.py` reads Claude Code's local transcripts for this project (in `~/.claude/projects/`) and `.safecracker/journal.md`, and writes what it finds to the archive.
- **What it writes:** `.safecracker/runs.jsonl` (token counts, models, branch names, verdicts, diff sizes), `.safecracker/journal.md`, `.safecracker/state/` and `.safecracker/consultant/`. `/safecracker:init` also creates `.safecracker/check.sh`, `.safecracker/config.json`, `CLAUDE.md` and `docs/OWNER.md`, sets `"agent"` and `"autoCompactWindow"` in `.claude/settings.json`, and adds lines to `.gitignore`.
- **Network:** the scripts make no requests of their own apart from `gh pr list`. The manifest declares the hosts this reaches, `github.com` and `api.github.com`. The crew pushes branches and opens pull requests with your own `git` and `gh` credentials, and the Fixer uses Claude Code's web search and fetch tools to check facts.

Every agent, hook and script is described in [How SafeCracker works](docs/HOW-IT-WORKS.md).

## Development

```bash
python3 -m pytest -q                                   # hook script tests
claude plugin validate . --profile directory --strict  # the plugin directory's checks
claude --plugin-dir .                                  # try the plugin from this checkout
python3 tools/build_guard.py                           # copy the guard into plugins/safecracker-guard
```

The guard is edited only in `scripts/`. `tools/build_guard.py` copies it into the SafeCracker Guard plugin, and a test fails if the copies differ.

The graphics in `assets/` come from the SVG files in `assets/src/`.

## License

MIT
