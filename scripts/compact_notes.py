"""PreCompact hook: tell Claude Code what a SafeCracker session's summary must keep.

Claude Code uses a PreCompact hook's stdout as instructions for the compaction summary. With a
smaller compact window (compact_window in .safecracker/config.json) sessions compact more often,
so the summary has to carry the work in progress and can drop what's already written down.
"""

import sys

from safecracker_common import current_branch, project_dir, read_hook_input, safecracker_dir

NOTES = """SafeCracker: this summary is all the coordinator will have, so keep, in full:
- the task being worked on (its number in docs/PLAN.md), its branch{branch}, and its PR number and state
- the reviewer's must-fix items that aren't fixed yet, word for word, and how many review rounds the task has had
- every decision, approval or answer the owner gave in this session that isn't in docs/PLAN.md yet, in the owner's words
- the name or id of the writer working on the task, so fix rounds keep going to the same writer
- what you were about to do next, and anything you promised the owner

Drop, because it can be read again: finished tasks (they're in docs/PLAN.md and .safecracker/journal.md), full diffs,
file contents, test and command output, and the text of reviews already resolved."""


def main():
    data = read_hook_input()
    project = project_dir(data)
    if safecracker_dir(project) is None:
        return 0
    branch = current_branch(project)
    print(NOTES.format(branch=f" (now `{branch}`)" if branch else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
