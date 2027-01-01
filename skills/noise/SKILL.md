---
name: noise
description: Mark a review finding as noise, with the owner's reason, so stats show which findings are worth it and later reviews learn from it. Only the owner runs it.
argument-hint: "<branch> [round <r>] #<finding>: <why it's noise>"
disable-model-invocation: true
allowed-tools: Bash(sh *noise.py*)
---

!`sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" noise.py . --list`

## What the owner said
$ARGUMENTS

## What to do
If the owner's words above are empty, or don't name a branch, a finding number and a reason, show them the findings listed above and ask for all three, for example `/safecracker:noise feat/21-redaction round 2 #3: the caller already checks this`. Stop there.

Otherwise, record it. Use the branch and numbers exactly as they gave them, leave out `--round` if they gave no round (the latest review on the branch is used), and put their reason between the two `SAFECRACKER_NOTE` lines word for word (the quoted delimiter keeps the shell from changing it):

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" noise.py . --branch <branch> --finding <n> --round <r> <<'SAFECRACKER_NOTE'
<their reason>
SAFECRACKER_NOTE
```

Reply with the script's one-line answer. Don't argue with the mark: it's the owner's call. If you think the finding was right, you may say so in one sentence.
