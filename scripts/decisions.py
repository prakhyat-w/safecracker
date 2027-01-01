"""/safecracker:decisions: the open decisions in docs/PLAN.md, blocking ones first.

The Planner numbers each decision in PLAN.md's Decisions section:

    - D12 · pending · 2026-12-30 · task 23: <what it assumed, and the safer option it took>
    - D13 · blocking · 2026-12-30 · task 24: <the question>. Options: A) ... B) ...
    - D9 · accepted · 2026-12-20: <the decision>
      Owner (2026-12-20): "<the owner's exact words>"
    - D5 · replaced by D9 · 2026-12-10: <the old decision>

Lines written before this format, such as "Assumption 59 (pending: no answer from the owner): ...",
are read too, so an older plan doesn't need rewriting.
"""

import re
import sys
from pathlib import Path

ENTRY = re.compile(r"^\s*(?:[-*]|\d+[.)])?\s*(?:\*\*)?(?:D|Decision\s+|Assumption\s+)(\d+)\b(?:\*\*)?(.*)$", re.I)
OPEN = ("blocking", "pending")
TEXT_CHARS = 700


def status_of(text):
    low = text.lower()
    replaced = re.search(r"replaced by\s+(?:d|decision\s+|assumption\s+)?(\d+)", low)
    if replaced:
        return f"replaced by D{replaced.group(1)}"
    for word, status in (("blocking", "blocking"), ("rejected", "rejected"), ("declined", "rejected"),
                         ("accepted", "accepted"), ("approved", "accepted"), ("decided", "accepted"),
                         ("pending", "pending")):
        if re.search(rf"\b{word}\b", low[:160]):
            return status
    return "unknown"


def parse(text):
    """Decisions in order: dicts with number, status, text (the entry and its indented lines)."""
    out, current = [], None
    for line in text.splitlines():
        match = ENTRY.match(line)
        if match:
            current = {"number": int(match.group(1)), "text": line.strip(), "status": status_of(match.group(2))}
            out.append(current)
        elif current and line.startswith(("  ", "\t")) and line.strip():
            current["text"] += "\n" + line.strip()
            if line.strip().lower().startswith("owner") and current["status"] in OPEN:
                current["status"] = "answered"  # an answer is there, the status line wasn't updated
        elif not line.strip() or line.startswith("#"):
            current = None
    # The last entry for a number wins, so a decision updated further down counts once.
    latest = {}
    for d in out:
        latest[d["number"]] = d
    return sorted(latest.values(), key=lambda d: d["number"])


def report(project):
    plan = Path(project) / "docs" / "PLAN.md"
    if not plan.is_file():
        return "There's no docs/PLAN.md yet, so there are no decisions to show."
    decisions = parse(plan.read_text(encoding="utf-8", errors="replace"))
    if not decisions:
        return ("docs/PLAN.md has no numbered decisions yet. The Planner numbers them D1, D2, ... in its "
                "Decisions section from now on.")
    open_ones = [d for d in decisions if d["status"] in OPEN]
    counts = {}
    for d in decisions:
        key = "replaced" if d["status"].startswith("replaced") else d["status"]
        counts[key] = counts.get(key, 0) + 1
    lines = [f"{len(open_ones)} open decision(s) in docs/PLAN.md, out of {len(decisions)}: "
             + ", ".join(f"{n} {k}" for k, n in sorted(counts.items())) + "."]
    for status in OPEN:
        group = [d for d in open_ones if d["status"] == status]
        if not group:
            continue
        lines += ["", "## Blocking: the work waits for these" if status == "blocking"
                  else "## Pending: the Planner went ahead on the safer option"]
        for d in group:
            text = d["text"] if len(d["text"]) <= TEXT_CHARS else d["text"][:TEXT_CHARS] + " …[cut]"
            lines += ["", f"### D{d['number']}", "", text]
    return "\n".join(lines)


def open_counts(project):
    plan = Path(project) / "docs" / "PLAN.md"
    if not plan.is_file():
        return 0, 0
    decisions = parse(plan.read_text(encoding="utf-8", errors="replace"))
    return (sum(d["status"] in OPEN for d in decisions), sum(d["status"] == "blocking" for d in decisions))


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    print(report(args[0] if args else "."))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # a failure here would abort the whole skill
        print(f"(safecracker couldn't read the decisions: {exc})")
        sys.exit(0)
