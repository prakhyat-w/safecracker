---
name: consult
description: Get an independent second opinion from SafeCracker's consultant on the coordinator's latest reply, a plan, a PR or a decision. Only the owner runs it.
argument-hint: "[your question, or text to review]"
disable-model-invocation: true
context: fork
agent: safecracker:consultant
background: false
allowed-tools: Bash(sh *consult_context.py*), WebSearch, WebFetch
---

The project owner wants your second opinion.

## The owner's question
$ARGUMENTS

If the question above is empty, review the coordinator's latest reply below: its decisions, its claims and its proposed next steps.

If the question is about your previous review (for example "about R3, what if…"), that review is in the context below under "Your recent consults" (or "Your previous review"). Number your new recommendations from R1 again, and call the earlier ones "previous R3", so the owner's approvals can't be confused between rounds.

!`sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" consult_context.py .`

## Your task
If the context above says this repository has no .safecracker/ folder, stop and tell the owner to run /safecracker:init first: SafeCracker's guardrails only apply where it's set up.

Read `docs/OWNER.md` and whatever else the question touches, check the claims, and reply in your review format, ending with your `## Memory` section. The owner will choose which recommendations to approve by number, and the coordinator applies only those. Don't write any files.
