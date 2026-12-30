<h1 align="center">SafeCracker Guard</h1>

<div align="center">

![A guard robot stands in front of a bank vault marked main, scanning five little robot bugs with red lasers from its eyes](assets/icon.svg)

</div>

<p align="center"><em>Nothing gets past the guard.</em></p>

<div align="center">

[![Version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fprakhyat-w%2Fsafecracker%2Fmain%2Fplugins%2Fsafecracker-guard%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=111827)](../../CHANGELOG.md)
[![CI](https://github.com/prakhyat-w/safecracker/actions/workflows/ci.yml/badge.svg)](https://github.com/prakhyat-w/safecracker/actions/workflows/ci.yml)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757)](https://code.claude.com/docs/en/plugins/overview)
[![License: MIT](https://img.shields.io/badge/license-MIT-111827)](../../LICENSE)

</div>

SafeCracker Guard is a [Claude Code](https://code.claude.com) plugin that checks every tool call before it runs. It stops your coding agent from pushing to `main`, force-pushing, merging pull requests, or reading your `.env` files, and lets everything else through. It works in every repo with plain Claude Code or alongside any workflow plugin, because it only adds a hook.

It's the guardrail from [SafeCracker](../../README.md), on its own, for anyone who wants the rules without the crew.

![Blocked: git push origin main, git push --force, gh pr merge 42, cat .env, and bash -c "git push origin HEAD:main". Let through: git push origin feat/login, a commit message that mentions .env, cat .env.example, gh pr create --fill and pytest -q.](assets/blocks.png)

## Install

In a terminal with Claude Code:

```bash
claude plugin marketplace add prakhyat-w/safecracker
claude plugin install safecracker-guard@safecracker
```

That's it: it's on in every project from your next session. There's nothing to set up per repo.

**Requirements:** Claude Code 2.1.328 or later, `git`, Python 3.10+ and `sh`. On Windows, use WSL or Git Bash, which comes with Git for Windows. The guard finds Python as `python3`, `python` or `py -3`; set `SAFECRACKER_PYTHON` to its full path if it's somewhere else.

> **On Windows, install Git for Windows first.** Without `sh`, Claude Code can't run the hook, and because the guard fails closed, it then blocks the tool calls it checks, in every project.

## How it works

![An agent wants to run a tool. The guard, a PreToolUse hook, checks the call. If it's allowed, it runs, and you merge the pull request. If it's blocked, the reason goes back to the agent, which finds a safe way. It fails closed: no Python, a crash or an unreadable settings file blocks the call too.](assets/how.png)

- **It reads what will actually run.** Commands are checked inside `bash -c`, `eval`, `$(...)`, backticks, `find -exec`, `xargs`, `sudo` and `env`, and in heredocs fed to an interpreter. It recognizes `git` and `gh` by any path, such as `/usr/bin/git` or `git.exe`.
- **It ignores text that doesn't run.** A commit message, PR title or comment that mentions `.env` or `main` is fine. So are `echo`, searches and URLs.
- **A block explains itself.** The agent sees why, such as "open a pull request instead", so it can take the safe route rather than retry.
- **It fails closed.** If Python is missing, the guard crashes, or your settings file can't be read, the call is blocked, not waved through.

## What it blocks

| | Blocked | Why |
|---|---|---|
| **Pushes** | to `main`, `master`, the repo's default branch, and any branch you list; `git push` while on one of them; `--all` and `--mirror` | The default branch only changes through a reviewed pull request |
| **Force pushes** | `--force`, `-f`, `+refspec`, and `--force-with-lease` unless you allow it | Rewriting history can lose other people's work |
| **Merges** | `gh pr merge`, and `gh api` or `curl` calls that merge a PR, move a branch or change branch protection | You decide what ships |
| **Secrets** | reading `.env` files with a command, Read or Grep, overwriting one, or staging one for a commit. `.env.example` and other templates are fine | Keys shouldn't end up in the conversation or in git |
| **Its own settings** | an agent changing `.safecracker/config.json` | Only you change the rules |

## Settings

None are needed. To change the rules for one repo, create `.safecracker/config.json` there:

```json
{
  "protected_branches": ["release", "production"],
  "allow_force_with_lease": true
}
```

| Setting | Default | What it does |
|---|---|---|
| `protected_branches` | `[]` | Branches protected on top of `main`, `master` and the default branch |
| `allow_force_with_lease` | `false` | Lets agents `--force-with-lease` feature branches. Protected branches stay protected |

If you also use the full SafeCracker plugin, this is the same file, with the same rules.

## What it doesn't do

It's a guardrail for an agent's mistakes, not a sandbox. An agent set on getting around it can write a script that does: the guard reads commands, it doesn't contain them. For untrusted code, run Claude Code in a container or a VM as well.

It doesn't review code, run your tests or log anything. Those are SafeCracker's other parts.

## Questions

**Does it work with Superpowers, or my own agents and skills?** Yes. It only adds a `PreToolUse` hook, so it checks their tool calls the same way.

**What if I install SafeCracker too?** That's a good pair. SafeCracker's own guard only acts in repos you've set up with `/safecracker:init`, so SafeCracker Guard keeps covering all your other repos. In a SafeCracker repo both guards check each call, read the same settings and make the same decision, so the only difference is that a block's reason can show up twice. If the two are on different versions, a call needs both to allow it.

**Can I turn it off?** Run `/plugin`, find SafeCracker Guard and disable it. Enable it the same way.

## Want the whole crew?

<img src="../../.claude-plugin/icon.png" width="96" align="left" alt="SafeCracker's icon: four robots and a boss in front of the vault">

[SafeCracker](../../README.md) adds a planner, a writer whose work has to pass your tests, a strict read-only reviewer for every change, and a consultant for second opinions. Every task becomes a reviewed pull request that only you merge, with a journal and stats that show what happened.

```bash
claude plugin install safecracker@safecracker
```

<br clear="left">

---

MIT licensed. Part of [SafeCracker](https://github.com/prakhyat-w/safecracker).
