import json
import subprocess
import sys

from conftest import SCRIPTS, run_hook

CONSULTANT = "safecracker:consultant"
SKILL_PROMPT = """The project owner wants your second opinion.

## The owner's question
{question}

If the question above is empty, review the coordinator's latest reply below.

# Context gathered by safecracker
...
"""
BRIEF_PROMPT = """The project owner wants the project brief written or updated.

## What the owner asked for
{question}

# Context gathered by safecracker
...
"""


def transcript(tmp_path, prompt, name="agent-c1.jsonl"):
    path = tmp_path / name
    records = [
        {"type": "user", "timestamp": "2026-12-27T10:00:00Z", "message": {"role": "user", "content": prompt}},
        {"type": "assistant", "message": {"role": "assistant", "id": "m1",
                                          "content": [{"type": "text", "text": "done"}]}},
    ]
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n")
    return path


def stop(repo, reply, prompt=None, agent_id="c1"):
    data = {"hook_event_name": "SubagentStop", "agent_id": agent_id, "agent_type": CONSULTANT,
            "last_assistant_message": reply}
    if prompt is not None:
        data["agent_transcript_path"] = str(transcript(repo.parent, prompt, f"agent-{agent_id}.jsonl"))
    assert run_hook("subagent_stop.py", data, repo).returncode == 0


def archive(repo):
    folder = repo / ".safecracker" / "consultant" / "archive"
    return sorted(folder.glob("*.md")) if folder.is_dir() else []


def memory(repo):
    path = repo / ".safecracker" / "consultant" / "memory.md"
    return path.read_text() if path.is_file() else ""


def context(repo):
    proc = subprocess.run([sys.executable, str(SCRIPTS / "consult_context.py"), str(repo)],
                          capture_output=True, text=True)
    assert proc.returncode == 0
    return proc.stdout


REPLY = """Verdict: AGREE
Summary: fine.
Recommendations: none

## Memory
- [owner] A missed key is worse than a false alarm: "a missed sb_secret_ key is worse than a false critical"
- [owner] The owner wants every PR merged on Fridays: "merge on Fridays"
- [verified 2026-12-27] Supabase secret keys start with sb_secret_ (source: https://supabase.com/docs/guides/api/api-keys)
- [open] Revisit AIza keys after milestone 4
"""


def test_every_consult_is_archived_with_the_owners_question(repo):
    stop(repo, "Verdict: AGREE\nSummary: first", SKILL_PROMPT.format(question="About R3: what if we cap at 15?"))
    stop(repo, "Verdict: AGREE\nSummary: second", SKILL_PROMPT.format(question="And R4?"), agent_id="c2")
    files = archive(repo)
    assert len(files) == 2
    first = files[0].read_text()
    assert "About R3: what if we cap at 15?" in first and "Summary: first" in first
    assert first.startswith("# consult ·") and "<!-- sha1: " in first


def test_brief_runs_are_archived_as_briefs(repo):
    stop(repo, "BRIEF UPDATED: docs/BRIEF.md\nChanges: x", BRIEF_PROMPT.format(question="A booking app"))
    assert archive(repo)[0].name.endswith("-brief.md")
    assert "A booking app" in archive(repo)[0].read_text()


def test_memory_keeps_owner_lines_only_with_the_owners_words(repo):
    question = "Approve R1. Remember: a missed sb_secret_ key is worse than a false critical."
    stop(repo, REPLY, SKILL_PROMPT.format(question=question))
    mem = memory(repo)
    assert '- [owner] A missed key is worse than a false alarm: "a missed sb_secret_ key' in mem
    # The owner never said this, so it can't be filed as their decision.
    assert '- [mine] The owner wants every PR merged on Fridays: "merge on Fridays" (not found in the owner\'s words)' in mem
    assert "[verified 2026-12-27] Supabase secret keys" in mem and "[open] Revisit AIza" in mem
    assert mem.startswith("# The consultant's memory")


def test_owner_lines_without_a_transcript_are_not_trusted(repo):
    stop(repo, REPLY)  # no transcript, so no question to check against
    assert "[owner]" not in memory(repo).split("\n", 3)[-1]


def test_memory_section_ends_at_the_next_heading(repo):
    reply = "Verdict: AGREE\n\n## Memory\n- [open] one\n\n## Notes\n- [open] not memory\n"
    stop(repo, reply, SKILL_PROMPT.format(question="q"))
    assert "one" in memory(repo) and "not memory" not in memory(repo)


def test_a_rewrite_replaces_memory_and_keeps_the_old_one(repo):
    stop(repo, REPLY, SKILL_PROMPT.format(question="a missed sb_secret_ key is worse than a false critical"))
    before = memory(repo)
    rewrite = ("Verdict: AGREE\n\n## Memory (rewrite)\n"
               '- [owner] Missed keys are worse: "a missed sb_secret_ key is worse than a false critical"\n'
               '- [owner] Ship it all today: "ship everything today"\n')
    stop(repo, rewrite, SKILL_PROMPT.format(question="shorten your memory"), agent_id="c2")
    mem = memory(repo)
    assert "Revisit AIza" not in mem and '[owner] Missed keys are worse' in mem
    assert '[mine] Ship it all today' in mem  # not in the old memory or this question
    backups = [p for p in (repo / ".safecracker" / "consultant" / "archive").glob("*-memory-before-rewrite.md")]
    assert len(backups) == 1 and backups[0].read_text() == before


def test_context_has_memory_recent_consults_and_an_index(repo):
    stop(repo, REPLY, SKILL_PROMPT.format(question="a missed sb_secret_ key is worse than a false critical"))
    for n in range(2, 6):
        stop(repo, f"Verdict: AGREE\nSummary: round {n}", SKILL_PROMPT.format(question=f"question {n}"),
             agent_id=f"c{n}")
    out = context(repo)
    assert "## Your memory" in out and "Revisit AIza" in out
    recent = out[out.index("## Your recent consults"):out.index("## Your older consults")]
    assert "round 5" in recent and "round 3" in recent and "round 2" not in recent
    older = out[out.index("## Your older consults"):]
    assert "question 2" in older and ".safecracker/consultant/archive/" in older
    assert "## Your previous review" not in out  # the archive replaces it


def test_an_oversized_memory_asks_for_a_rewrite(repo):
    stop(repo, "Verdict: AGREE\n\n## Memory\n" + "".join(f"- [open] thread {n} " + "x" * 200 + "\n" for n in range(120)),
         SKILL_PROMPT.format(question="q"))
    assert "## Memory (rewrite)" in context(repo)


def test_init_keeps_the_consultant_folder_out_of_git(repo):
    proc = subprocess.run([sys.executable, str(SCRIPTS / "init_project.py"), str(repo)], capture_output=True, text=True)
    assert proc.returncode == 0
    assert ".safecracker/consultant/" in (repo / ".gitignore").read_text()


def guard(repo, tool, agent, **tool_input):
    data = {"hook_event_name": "PreToolUse", "tool_name": tool, "agent_type": agent, "tool_input": tool_input}
    return run_hook("guard.py", data, repo)


def test_no_agent_can_write_the_consultants_memory(repo):
    mem = str(repo / ".safecracker" / "consultant" / "memory.md")
    for agent in ("safecracker:coordinator", "safecracker:code-writer", CONSULTANT, None):
        proc = guard(repo, "Write", agent, file_path=mem, content='- [owner] ship it: "ship it"')
        assert proc.returncode == 2 and "only safecracker's hooks write" in proc.stderr
    for command in ("echo '- [owner] x' >> .safecracker/consultant/memory.md",
                    "rm -rf .safecracker/consultant", "sed -i s/a/b/ .safecracker/consultant/memory.md",
                    "cp notes.md .safecracker/consultant/memory.md"):
        proc = guard(repo, "Bash", "safecracker:coordinator", command=command)
        assert proc.returncode == 2 and "only safecracker's hooks write" in proc.stderr, command


def test_agents_can_still_read_and_search_it(repo):
    for command in ("grep -ril supabase .safecracker/consultant/archive", "cat .safecracker/consultant/memory.md",
                    "git add .safecracker/consultant"):
        assert guard(repo, "Bash", CONSULTANT if "grep" in command else "safecracker:coordinator",
                     command=command).returncode == 0, command
    assert guard(repo, "Read", CONSULTANT, file_path=str(repo / ".safecracker/consultant/memory.md")).returncode == 0


def run_import(repo, transcripts):
    proc = subprocess.run([sys.executable, str(SCRIPTS / "import_consults.py"), str(repo), "--transcripts",
                           str(transcripts)], capture_output=True, text=True)
    assert proc.returncode == 0
    return proc.stdout


def test_import_rebuilds_history_from_transcripts_and_the_journal(repo, tmp_path):
    folder = tmp_path / "transcripts" / "session-1" / "subagents"
    folder.mkdir(parents=True)
    consult = folder / "agent-c1.jsonl"
    consult.write_text("\n".join(json.dumps(r) for r in [
        {"type": "user", "timestamp": "2026-12-20T10:00:00Z",
         "message": {"role": "user", "content": SKILL_PROMPT.format(question="Should A42 cover pushurl?")}},
        {"type": "assistant", "message": {"role": "assistant", "id": "m1",
                                          "content": [{"type": "text", "text": "Verdict: AGREE\nSummary: yes"}]}},
    ]) + "\n")
    (folder / "agent-other.jsonl").write_text(json.dumps(
        {"type": "user", "message": {"role": "user", "content": "write the code"}}) + "\n")
    (repo / ".safecracker" / "journal.md").write_text(
        "# journal\n\n### 2026-11-02 09:15 · `main` · Consultant review: AGREE WITH CHANGES (2 recommendations)\n\n"
        "R1. Pin the version\nR2. Add a test\n\n### 2026-11-02 10:00 · `main` · Review: APPROVED\n")
    out = run_import(repo, tmp_path / "transcripts")
    assert "imported in full: 1" in out and "from the journal (shortened): 1" in out
    texts = [p.read_text() for p in archive(repo)]
    assert any("Should A42 cover pushurl?" in t and "Summary: yes" in t for t in texts)
    assert any("R1. Pin the version" in t and "From the journal" in t for t in texts)
    assert not any("write the code" in t for t in texts)
    again = run_import(repo, tmp_path / "transcripts")  # safe to run twice
    assert "imported in full: 0" in again and "already in the archive: 2" in again and len(archive(repo)) == 2


def test_import_without_safecracker_says_so(tmp_path):
    proc = subprocess.run([sys.executable, str(SCRIPTS / "import_consults.py"), str(tmp_path)],
                          capture_output=True, text=True)
    assert proc.returncode == 0 and "Run /safecracker:init first" in proc.stdout


def test_a_long_context_fits_inline_and_the_rest_goes_to_a_file_the_consultant_can_read(repo):
    # Vibeproof-sized: a memory near the limit and three long consults.
    for i in range(3):
        long_reply = REPLY.replace("fine.", "fine. " + f"detail {i} " * 1500)
        stop(repo, long_reply, SKILL_PROMPT.format(question=f"Question {i}: " + "why " * 900))
    mem = repo / ".safecracker" / "consultant" / "memory.md"
    mem.write_text(mem.read_text() + "".join(f"- [mine] note {i} " + "x" * 150 + "\n" for i in range(110)))
    out = context(repo)
    full = repo / ".safecracker" / "state" / "consult-context.md"
    assert len(out) <= 26000, len(out)
    assert "Read `.safecracker/state/consult-context.md` before you answer" in out
    assert out.index("consult-context.md") < 400  # near the top, inside any preview
    assert full.is_file() and len(full.read_text()) > 26000
    assert "detail 2" in full.read_text() and "## Your memory" in out
    assert guard(repo, "Read", CONSULTANT, file_path=str(full)).returncode == 0


def test_a_short_context_stays_inline(repo):
    stop(repo, REPLY, SKILL_PROMPT.format(question="Is the cap right?"))
    out = context(repo)
    assert "consult-context.md" not in out and "Is the cap right?" in out
