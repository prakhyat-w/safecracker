---
name: import-history
description: Rebuild the consultant's archive from consults made before SafeCracker kept one, using Claude Code's saved transcripts and the journal. Only the owner runs it.
disable-model-invocation: true
allowed-tools: Bash(sh *import_consults.py*)
---

!`sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" import_consults.py .`

Show the owner the output above as it is, then add, in two or three lines:
- Claude Code deletes transcripts after `cleanupPeriodDays` (30 days by default), so older consults could only come from the journal, which keeps the recommendations but not the full reply or the question.
- Running it again is safe: consults already in the archive are skipped.
- The archive is in `.safecracker/consultant/`, which `/safecracker:init` keeps out of git. To keep it in git, they can delete that line from `.gitignore`.

Don't run anything else.
