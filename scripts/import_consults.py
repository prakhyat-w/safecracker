"""Rebuild the consultant's archive from before safecracker kept one. Safe to run more than once.

Two sources, best first:
1. Claude Code's own transcripts of each consult, which hold the owner's question and the
   consultant's whole reply. Claude Code deletes transcripts after `cleanupPeriodDays`
   (30 days by default), so only recent consults are still there.
2. The journal, which has every consult's recommendations, shortened, from the start. Used
   for consults whose transcript is gone.

Usage: import_consults.py [project] [--transcripts DIR]
Always exits 0 and prints what it did.
"""

import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from consult_memory import (
    archive_text,
    archive_times,
    consultant_dir,
    kind_of,
    known_hashes,
    owner_question,
    stamp,
    write_archive,
)
from safecracker_common import JOURNAL_FILE, RUNS_FILE, safecracker_dir, first_user_text, last_assistant_text

# Sentences from the consult and brief skills' prompts, in every safecracker version so far.
SKILL_MARKERS = ("The project owner wants your second opinion",
                 "The project owner wants the project brief written")
JOURNAL_ENTRY = re.compile(r"^### (\d{4}-\d{2}-\d{2} \d{2}:\d{2})(?: · `([^`]*)`)? · Consultant (review: (\S+)[^\n]*|wrote [^\n]*)\n",
                           re.M)
SAME_CONSULT_SECONDS = 15 * 60


def transcript_dirs(project, override=None):
    if override:
        return [Path(override).expanduser()]
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser() / "projects"
    if not base.is_dir():
        return []
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(project))
    exact = base / slug
    if exact.is_dir():
        return [exact]
    tail = re.sub(r"[^A-Za-z0-9]", "-", project.name)
    return [d for d in base.iterdir() if d.is_dir() and d.name.endswith("-" + tail)]


def consultant_ids(dc_dir):
    ids = set()
    try:
        lines = (dc_dir / RUNS_FILE).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ids
    for line in lines:
        try:
            run = json.loads(line)
        except ValueError:
            continue
        if isinstance(run, dict) and run.get("role") == "consultant" and run.get("agent_id"):
            ids.add(str(run["agent_id"]))
    return ids


def first_timestamp(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    ts = json.loads(line).get("timestamp")
                except (ValueError, AttributeError):
                    continue
                if ts:
                    return ts
    except OSError:
        pass
    return None


def epoch(ts):
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def from_transcripts(dirs, ids):
    """Consults found in transcripts: (epoch, ts, kind, question, reply)."""
    found = []
    for folder in dirs:
        for path in folder.rglob("*.jsonl"):
            prompt = first_user_text(path)
            named = any(path.stem == f"agent-{i}" or path.stem == i for i in ids)
            if not named and not any(m in prompt for m in SKILL_MARKERS):
                continue
            reply = last_assistant_text(path)
            if not reply.strip():
                continue
            ts = first_timestamp(path)
            found.append((epoch(ts) or path.stat().st_mtime, ts, kind_of(prompt, reply), owner_question(prompt), reply))
    return sorted(found)


def from_journal(dc_dir):
    """Consults in the journal: (epoch, ts, kind, branch, verdict, body)."""
    try:
        text = (dc_dir / JOURNAL_FILE).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out = []
    matches = list(JOURNAL_ENTRY.finditer(text))
    for m in matches:
        end = text.find("\n### ", m.end())
        body = text[m.end():end if end != -1 else len(text)].strip()
        when = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M"))  # the journal uses local time
        kind = "brief" if m.group(3).startswith("wrote") else "consult"
        out.append((when, m.group(1), kind, m.group(2), m.group(4), body))
    return out


def main(argv=None):
    args = list(argv if argv is not None else sys.argv[1:])
    override = None
    if "--transcripts" in args:
        i = args.index("--transcripts")
        override = args[i + 1] if i + 1 < len(args) else None
        del args[i:i + 2]
    project = Path(args[0] if args else ".").resolve()
    dc_dir = safecracker_dir(project)
    if dc_dir is None:
        print("safecracker import-history: this repository has no .safecracker/ folder. Run /safecracker:init first.")
        return 0
    cdir = consultant_dir(dc_dir)
    seen = known_hashes(cdir)
    dirs = transcript_dirs(project, override)
    full, dupes = [], 0
    for when, ts, kind, question, reply in from_transcripts(dirs, consultant_ids(dc_dir)):
        sha = hashlib.sha1(reply.encode("utf-8")).hexdigest()
        if sha in seen:
            dupes += 1
            continue
        seen.add(sha)
        write_archive(cdir, f"{stamp(when)}-{kind}.md",
                      archive_text(ts, kind, None, None, question, reply,
                                   source="Imported from Claude Code's transcript of this consult."))
        full.append(when)

    have = archive_times(cdir)
    shortened = 0
    for when, ts, kind, branch, verdict, body in from_journal(dc_dir):
        sha_text = f"journal {ts} {body}"
        sha = hashlib.sha1(sha_text.encode("utf-8")).hexdigest()
        if sha in seen:
            dupes += 1
            continue
        if any(abs(when - t) < SAME_CONSULT_SECONDS for t in have):
            continue  # the full reply is already archived
        seen.add(sha)
        write_archive(cdir, f"{stamp(when)}-{kind}.md",
                      archive_text(ts, kind, branch, verdict, "", body or "(no recommendations recorded)",
                                   source="From the journal: the recommendations, shortened. The full reply "
                                          "and the owner's question are gone.", sha_of=sha_text))
        shortened += 1

    where = ", ".join(str(d) for d in dirs) or "none found"
    print("safecracker import-history:\n"
          f"- transcripts searched: {where}\n"
          f"- consults imported in full: {len(full)}\n"
          f"- consults imported from the journal (shortened): {shortened}\n"
          f"- already in the archive: {dupes}\n"
          f"- archive: {cdir / 'archive'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # report, don't abort the skill
        print(f"(safecracker couldn't import the history: {exc})")
        sys.exit(0)
