"""SessionStart hook: give a new, cleared or compacted SafeCracker session its bearings.

Plain stdout from a SessionStart hook is added to the conversation as context. A few lines of
where the work stands make /clear after each merge cheap and safe: the coordinator doesn't need
the old history to pick up the next task.
"""

import re
import sys

import decisions

from safecracker_common import (
    JOURNAL_FILE,
    current_branch,
    default_branch,
    project_dir,
    read_hook_input,
    safecracker_dir,
)

TASK = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+\[( |x|X)\]\s*(.+)$")
JOURNAL_ENTRIES = 3
LINE_CHARS = 200


def plan_progress(project):
    path = project / "docs" / "PLAN.md"
    if not path.is_file():
        return "docs/PLAN.md doesn't exist yet."
    done = total = 0
    upcoming = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = TASK.match(line)
        if not match:
            continue
        total += 1
        if match.group(1) != " ":
            done += 1
        elif upcoming is None:
            upcoming = match.group(2).strip()[:LINE_CHARS]
    if not total:
        return "docs/PLAN.md has no checkbox tasks to count; read it for the next task."
    text = f"docs/PLAN.md: {done} of {total} tasks checked off."
    return text + (f" The first unchecked: {upcoming}" if upcoming else "")


def recent_journal(dc_dir):
    path = dc_dir / JOURNAL_FILE
    if not path.is_file():
        return []
    heads = [line[4:].strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
             if line.startswith("### ")]
    return [h[:LINE_CHARS] for h in heads[-JOURNAL_ENTRIES:]]


def main():
    data = read_hook_input()
    project = project_dir(data)
    dc_dir = safecracker_dir(project)
    if dc_dir is None:
        return 0
    branch, default = current_branch(project), default_branch(project)
    lines = ["SafeCracker: where the work stands (from the files, not from memory; check before acting on it).",
             f"- Branch: {branch or 'unknown'}; default branch: {default or 'unknown'}.",
             f"- {plan_progress(project)}"]
    journal = recent_journal(dc_dir)
    if journal:
        lines.append("- Latest journal entries in .safecracker/journal.md, oldest first:")
        lines += [f"  - {h}" for h in journal]
    open_decisions, blocking = decisions.open_counts(project)
    if open_decisions:
        lines.append(f"- Open decisions in docs/PLAN.md: {open_decisions} ({blocking} blocking). "
                     "The owner can answer them with /safecracker:decisions.")
    lines.append("- Open PRs: run `gh pr list` before starting new work.")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
