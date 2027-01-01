# How SafeCracker works

The [README](../README.md) covers what the crew does. This page covers what's in the plugin and how to change it.

## What's in the plugin

| Component | Crew role | What it does |
|---|---|---|
| `agents/coordinator.md` (Opus) | The Planner | Plans, creates branches, delegates, runs the review loop, opens pull requests and reports. Never writes application code. |
| `agents/code-writer.md` (Sonnet or Opus, per task) | The Hands | Implements one task with the smallest change that meets the acceptance check, plus tests. Never commits. |
| `agents/code-reviewer.md` (Opus, high effort) | The Inspector | Reviews the diff against the default branch and runs the checks, without editing anything. Returns `APPROVED` or a tagged must-fix list. |
| `agents/consultant.md` (Opus, high effort) | The Fixer | Your second opinion. Reads only inside the project, writes only the brief, can search the web, never talks to the Planner. Only you start it. |
| `hooks/` + `scripts/guard.py` | | Blocks force-pushes, pushes to protected branches, merging pull requests (with `gh pr merge` or the API), reading `.env` files, edits to `.safecracker/config.json` and any agent writing the Fixer's memory, and keeps the Fixer read-only and the Inspector off the branch. |
| `hooks/` + `scripts/subagent_stop.py` | | Runs the test gate when the Hands finish, and logs every writer, reviewer and consultant run. |
| `scripts/consult_memory.py` | | The Fixer's memory: archives each consult in full and adds its memory lines, checking that a decision filed as the owner's quotes the owner's words. |
| `scripts/import_consults.py` | | `/safecracker:import-history`: rebuilds the archive from Claude Code's transcripts and the journal. |
| `hooks/` + `scripts/session_usage.py` | | Logs the Planner's token usage and how large its session grew. |
| `hooks/` + `scripts/session_start.py` | | When a session starts, clears or compacts, tells the Planner the branch, the plan's progress and the latest journal entries. |
| `hooks/` + `scripts/compact_notes.py` | | Before compaction, tells Claude Code what the summary must keep. |
| `skills/review/` + `scripts/review_context.py` | The Inspector | `/safecracker:review`: the Inspector on the current branch or a PR, for the owner, with no task needed. |
| `hooks/` + `scripts/capture_message.py` | | Saves the Planner's last three replies for the Fixer. |
| `hooks/` + `scripts/pr_log.py` | | Adds each pull request to the journal, and flags one opened without an approved review. |
| `scripts/consult_context.py` | | Gathers what the Fixer sees: its memory, its recent consults and an index of the older ones, the Planner's replies, the repository's state and open pull requests. |
| `scripts/detect_checks.py` | | Finds the project's test, lint and type-check commands for `check.sh`, from its files. |
| `scripts/frozen_tests.py` | | Acceptance tests written first: freezes them after a tests-only run, and tells the guard and the gate which files the implementer can't change. |
| `skills/decisions/` + `scripts/decisions.py` | | `/safecracker:decisions`: the plan's open decisions, blocking first; the Planner records the owner's answers. |
| `skills/noise/` + `scripts/noise.py` | | `/safecracker:noise`: the owner marks a finding as noise; stats and the next review use it. |
| `scripts/run.sh` | | Finds Python for every hook and skill, on Linux, macOS and Windows. |
| `plugins/safecracker-guard/` | | SafeCracker Guard: `guard.py` on its own, run with `--standalone` so it works in every repo. `tools/build_guard.py` copies the scripts in. |

## What the guard checks

Before every Bash, Read, Grep, Glob, Write, Edit, WebFetch, WebSearch, Agent and SendMessage tool call, `scripts/guard.py` checks the command, file path, URL or agent model. It blocks:

- force-pushes and pushes to `main`, `master`, the default branch and any `protected_branches`
- merging pull requests, with `gh` or GitHub's API
- reading `.env` files, overwriting or staging one, and a recursive `grep` that would print one
- changing `.safecracker/config.json` or deleting `.safecracker/`
- writing to `.safecracker/consultant/`, the Fixer's memory and archive, which only the hooks do
- web search and fetch by the Planner, the Hands or the Inspector (only the Fixer uses the web)
- starting the Hands on a model that isn't in `models.writer` (by default Sonnet or Opus), or the Inspector on a model other than `models.reviewer`, or on any model the Planner picks itself when that's unset
- the Hands editing an acceptance test frozen for the branch, with Write or Edit, unless it's a tests-only run (shell edits are caught by the test gate's hash check)
- starting the Inspector on a model that isn't in `models.reviewer` (by default Sonnet or Opus)
- continuing the Inspector or the Fixer with SendMessage, so each review and consult starts from fresh context (continuing the Hands across fix rounds is allowed)

With `--standalone`, as SafeCracker Guard runs it, it does all of this in every project, using `.safecracker/config.json` if there is one and the defaults otherwise. It never creates `.safecracker/`, since SafeCracker's other hooks switch on when that folder exists.

It looks inside `bash -c`, `eval`, `$(...)`, `find -exec`, wrappers like `sudo` and `xargs`, and heredocs fed to a shell, and ignores text that doesn't run, such as comments, commit messages and PR bodies.

For the Fixer it also blocks every write except the brief, every command outside a short read-only list, shell variables, reads outside the project, fetching URLs with a query string or a long path, and search queries that are long or hold anything shaped like a key or token. For the Inspector it blocks git commands that change the branch, and deleting, moving or editing files in the project.

## The test gate

`.safecracker/check.sh` is a plain shell script. A non-zero exit fails the gate:

```sh
#!/usr/bin/env sh
set -e
pytest -q
ruff check .
mypy src
```

The Planner's first task in a new repository fills this in. Until then the gate passes with a reminder.

## Customize

- **Settings:** see [Settings](../README.md#settings) in the README.
- **Models:** set `models` in `.safecracker/config.json`; see [Picking the models](../README.md#picking-the-models).
- **Effort:** edit `effort` in the frontmatter of `agents/*.md` in a copy of the plugin. An update replaces the installed files.
- **Use the Planner only some of the time:** remove `"agent"` from `.claude/settings.json`, and mention `@agent-safecracker:coordinator` when you want it.
