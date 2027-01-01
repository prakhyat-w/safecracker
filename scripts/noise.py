"""/safecracker:noise: the owner marks a review finding as noise, in their own words.

    noise.py . --list                             recent findings, numbered as the reviews numbered them
    noise.py . --branch B --finding N [--round R] < reason   mark one, the reason on stdin
    noise.py . --summary                          the owner's recent reasons, as the reviewer reads them

A mark goes in .safecracker/runs.jsonl (role "owner", kind "noise"), so /safecracker:stats can
show how many findings in each category were worth it, and in the journal.
"""

import argparse
import re
import sys
from pathlib import Path

from safecracker_common import STATE_DIR, append_journal, append_run, read_runs, safecracker_dir

NOISE_FILE = "noise.md"  # in STATE_DIR: what the reviewer reads before every review

BRANCH = re.compile(r"^[A-Za-z0-9._/-]{1,200}$")
LIST_REVIEWS = 6
SUMMARY_MARKS = 10


def task_reviews(runs, branch=None):
    """The crew's reviews with findings, oldest first, with each one's round on its branch."""
    rounds, out = {}, []
    for r in runs:
        if r.get("role") != "reviewer" or r.get("kind") == "owner-review":
            continue
        b = r.get("branch") or ""
        rounds[b] = rounds.get(b, 0) + 1
        if r.get("items") and (branch is None or b == branch):
            out.append((b, rounds[b], r))
    return out


def noise_marks(runs):
    return [r for r in runs if r.get("role") == "owner" and r.get("kind") == "noise"]


def list_findings(dc_dir):
    reviews = task_reviews(read_runs(dc_dir))[-LIST_REVIEWS:]
    if not reviews:
        return ("No review findings are logged yet. Reviews from before 0.9.0 didn't keep each finding's "
                "text, so only newer ones can be marked.")
    marked = {(m.get("branch"), m.get("round"), m.get("finding")) for m in noise_marks(read_runs(dc_dir))}
    lines = ["Recent review findings, newest last. Mark one with its branch, round and number:"]
    for branch, round_, r in reviews:
        lines += ["", f"`{branch}`, round {round_}:"]
        for n, item in enumerate(r["items"], 1):
            flag = " (marked as noise)" if (branch, round_, n) in marked else ""
            lines.append(f"  {item}{flag}")
    return "\n".join(lines)


def mark(dc_dir, branch, finding, round_, reason):
    if not BRANCH.match(branch or ""):
        return f"'{branch}' isn't a branch name."
    reviews = task_reviews(read_runs(dc_dir), branch)
    if round_ is not None:
        reviews = [x for x in reviews if x[1] == round_]
    if not reviews:
        return f"No review with findings on `{branch}`{f' in round {round_}' if round_ else ''}."
    _, round_, review = reviews[-1]
    items = review["items"]
    if not 1 <= finding <= len(items):
        return f"Round {round_} on `{branch}` has findings 1 to {len(items)}, not {finding}."
    categories = review.get("findings") or []
    category = categories[finding - 1] if finding <= len(categories) else None
    append_run(dc_dir, {"role": "owner", "kind": "noise", "branch": branch, "round": round_, "finding": finding,
                        "category": category, "reason": reason})
    append_journal(dc_dir, branch, f"Marked as noise: round {round_}, finding {finding}",
                   f"{items[finding - 1]}\n\nWhy, in the owner's words: {reason}")
    try:
        (dc_dir / STATE_DIR).mkdir(exist_ok=True)
        (dc_dir / STATE_DIR / NOISE_FILE).write_text(summary(dc_dir) + "\n", encoding="utf-8")
    except OSError:
        pass  # the mark is in the run log; the reviewer just won't see it
    return f"Marked finding {finding} of round {round_} on `{branch}` as noise."


def summary(dc_dir):
    marks = [m for m in noise_marks(read_runs(dc_dir)) if m.get("reason")][-SUMMARY_MARKS:]
    if not marks:
        return "The owner hasn't marked any findings as noise."
    lines = ["Findings the owner marked as noise, with their reasons. Don't raise the same kind again unless "
             "the code is different in a way that matters:"]
    lines += [f"- [{m.get('category') or '?'}] {m['reason']}" for m in marks]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--branch")
    parser.add_argument("--finding", type=int)
    parser.add_argument("--round", type=int)
    args = parser.parse_args(argv)
    dc_dir = safecracker_dir(Path(args.project).resolve())
    if dc_dir is None:
        print("safecracker: no .safecracker/ folder here. Run /safecracker:init first.")
        return 1
    if args.list:
        print(list_findings(dc_dir))
        return 0
    if args.summary:
        print(summary(dc_dir))
        return 0
    if not args.branch or not args.finding:
        print("Give --branch and --finding, with the reason on stdin.")
        return 1
    reason = sys.stdin.read().strip()
    if not reason:
        print("Say why it's noise: the reason is what teaches the next reviewer.")
        return 1
    print(mark(dc_dir, args.branch, args.finding, args.round, reason))
    return 0


if __name__ == "__main__":
    sys.exit(main())
