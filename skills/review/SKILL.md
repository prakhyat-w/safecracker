---
name: review
description: Have SafeCracker's strict, read-only reviewer check the current branch or a pull request, with no plan or task needed. Only the owner runs it.
argument-hint: "[PR number, or what to focus on]"
disable-model-invocation: true
context: fork
agent: safecracker:code-reviewer
background: false
allowed-tools: Bash(sh *review_context.py*)
---

The project owner asked for a review.

## What the owner asked
$ARGUMENTS

!`sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" review_context.py .`

## Your task
If the context above says this repository has no .safecracker/ folder, stop and tell the owner to run /safecracker:init first: the read-only rules for you only apply where SafeCracker is set up.

**What to review.** If the owner's words above name a pull request (a number such as `42` or `#42`, or a PR link), review that PR:
- Read it with `gh pr view <number> --json title,body,headRefName,baseRefName,files` and `gh pr diff <number>`.
- To read a changed file in full, run `git fetch origin <headRefName>` and then `git show FETCH_HEAD:<path>`. Don't check out the branch: the owner may have work in progress.
- Don't run the project's checks, since the files on disk aren't that PR's code. Write `Checks: not run (PR not checked out)`.

Otherwise, review the current branch against the default branch, including uncommitted and untracked changes, and run the project's checks.

**What to judge it against.** There's no task from a plan here. Judge the change against:
- what it says it does: the PR description, or the commit messages;
- what the owner asked you to focus on, if anything;
- the codebase's own patterns and CLAUDE.md.

Use `[acceptance]` only for something the description or the commits promise and the change doesn't do. Everything else in your process and categories applies as usual. Reply in your output format exactly: the owner reads your verdict and decides what to do with it.
