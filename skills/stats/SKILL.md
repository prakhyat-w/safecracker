---
name: stats
description: Report how the SafeCracker team performed in this repo (review rounds, first-pass approval rate, reviewer findings by category, test-gate send-backs, lines changed, tokens per agent). Use when the user asks how the agents are doing or wants numbers for a write-up.
---

1. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" stats.py --project .`. Then copy the whole report into your reply, word for word and with its tables: the owner can't see a command's output unless they expand it, so a summary alone hides the numbers.
2. If the user wants to keep or share it, run it again with `--out docs/safecracker-stats.md`.
3. After the report, add at most three sentences on what stands out, such as the most common finding category or the task that took the most rounds. Don't restate the numbers, and don't speculate past what the log shows.
