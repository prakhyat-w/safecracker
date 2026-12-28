"""Append the user's own note (read from stdin) to .safecracker/journal.md."""

import sys
from pathlib import Path

from safecracker_common import append_journal, current_branch, safecracker_dir


def main(argv=None):
    project = Path((argv or sys.argv[1:] or ["."])[0]).resolve()
    dc_dir = safecracker_dir(project)
    if dc_dir is None:
        print("safecracker: no .safecracker/ folder here. Run /safecracker:init first.", file=sys.stderr)
        return 1
    text = sys.stdin.read().strip()
    if not text:
        print("safecracker: empty note, nothing written.", file=sys.stderr)
        return 1
    append_journal(dc_dir, current_branch(project), "Your note", text)
    print("Added to .safecracker/journal.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
