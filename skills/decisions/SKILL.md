---
name: decisions
description: List the open decisions in docs/PLAN.md, blocking ones first, and record the owner's answers to several at once in their own words. Only the owner runs it.
argument-hint: "[answers, e.g. approve D12 D13, reject D14: too slow]"
disable-model-invocation: true
allowed-tools: Bash(sh *decisions.py*)
---

!`sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" decisions.py .`

## The owner's answers
$ARGUMENTS

## What to do
If there are no answers above, show the owner the open decisions exactly as listed, blocking ones first, and ask them to answer any number in one message, for example: `approve D12 D13, reject D14: the cap stays at 100, D15: option B`. Don't answer for them, and don't add your own recommendations unless they ask.

If there are answers, record each one in the Decisions section of `docs/PLAN.md`:
1. Change the decision's status to `accepted` or `rejected`, or to `accepted` with the option they chose, and keep its number and the rest of the line.
2. Under it, add `  Owner (<today's date>): "<their words about this decision, copied exactly>"`. Copy the words, never paraphrase them: this is the record of what the owner decided. A bare "approve D12" is quoted as `"approve"`.
3. If an answer changes an earlier decision, mark the earlier one `replaced by D<n>`.
4. If an answer is unclear for one decision, leave that one open and ask about it alone. Record the rest.
5. Then say in a few lines what changes: tasks or acceptance tests to update, work to redo, or "nothing, the work already matches". For a pending decision the owner rejected, the safer option you took may need undoing: say which task.

The PLAN.md change goes in the current task's PR, or a small docs PR, reviewed like any other change. Don't start new work from here; carry on with the task you were on.
