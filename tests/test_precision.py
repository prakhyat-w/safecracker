"""0.9.0: findings labelled new or still open, owner noise marks, and precision in stats."""

import json
import subprocess
import sys

import stats
from conftest import ROOT, SCRIPTS, git, run_hook, runs


def review(repo, agent_id, message):
    return run_hook("subagent_stop.py", {"hook_event_name": "SubagentStop", "agent_id": agent_id,
                                         "agent_type": "safecracker:code-reviewer",
                                         "last_assistant_message": message}, repo)


ROUND1 = """VERDICT: CHANGES REQUIRED
Checks: tests pass, lint pass, types n.a.
Must fix:
1. [bug] (new) app.py:3 — timeout isn't caught — catch it
2. [slop] (new) app.py:9 — a wrapper that only passes the call through — call it directly
3. [tests] (new) tests/test_app.py:4 — the test never hits the timeout — add one that does
"""
ROUND2 = """VERDICT: CHANGES REQUIRED
Checks: tests pass, lint pass, types n.a.
Must fix:
1. [tests] (still open: #3) tests/test_app.py:4 — still no timeout case — add one
2. [consistency] (new) app.py:12 — logs with print, the rest uses logging — use logging
Fixed: #1, #2
"""


def noise(repo, *args, reason="the caller already retries"):
    return subprocess.run([sys.executable, str(SCRIPTS / "noise.py"), str(repo), *args], input=reason,
                          capture_output=True, text=True)


def two_rounds(repo):
    git(repo, "switch", "-q", "-c", "feat/4-timeouts")
    review(repo, "r1", ROUND1)
    review(repo, "r2", ROUND2)


def test_findings_keep_their_text_and_labels(repo):
    two_rounds(repo)
    first, second = [r for r in runs(repo) if r["role"] == "reviewer"]
    assert first["findings"] == ["bug", "slop", "tests"] and first["still_open"] == 0
    assert second["findings"] == ["tests", "consistency"] and second["still_open"] == 1
    assert second["items"][0].startswith("1. [tests] (still open: #3)")


def test_the_owner_lists_and_marks_a_finding(repo):
    two_rounds(repo)
    listed = noise(repo, "--list").stdout
    assert "`feat/4-timeouts`, round 1:" in listed and "2. [slop] (new) app.py:9" in listed
    out = noise(repo, "--branch", "feat/4-timeouts", "--round", "1", "--finding", "2",
                reason="that wrapper is our public API, keep it").stdout
    assert out.strip() == "Marked finding 2 of round 1 on `feat/4-timeouts` as noise."
    mark = runs(repo)[-1]
    assert mark == {**mark, "role": "owner", "kind": "noise", "round": 1, "finding": 2, "category": "slop",
                    "reason": "that wrapper is our public API, keep it"}
    journal = (repo / ".safecracker" / "journal.md").read_text()
    assert "Marked as noise: round 1, finding 2" in journal and "that wrapper is our public API" in journal
    # The next reviewer reads the owner's reasons from a file.
    seen = (repo / ".safecracker" / "state" / "noise.md").read_text()
    assert "[slop] that wrapper is our public API, keep it" in seen
    assert "(marked as noise)" in noise(repo, "--list").stdout


def test_without_a_round_the_latest_review_is_used(repo):
    two_rounds(repo)
    assert "of round 2" in noise(repo, "--branch", "feat/4-timeouts", "--finding", "2").stdout
    assert runs(repo)[-1]["category"] == "consistency"


def test_bad_marks_are_refused(repo):
    two_rounds(repo)
    assert "findings 1 to 2, not 7" in noise(repo, "--branch", "feat/4-timeouts", "--finding", "7").stdout
    assert "No review with findings on `feat/9`" in noise(repo, "--branch", "feat/9", "--finding", "1").stdout
    assert "isn't a branch name" in noise(repo, "--branch", "a;rm -rf /", "--finding", "1").stdout
    refused = noise(repo, "--branch", "feat/4-timeouts", "--finding", "1", reason="  ")
    assert refused.returncode == 1 and "Say why" in refused.stdout
    assert not any(r.get("role") == "owner" for r in runs(repo))


def test_an_owner_review_cant_be_marked_as_a_task_round(repo, tmp_path):
    git(repo, "switch", "-q", "-c", "feat/4-timeouts")
    assert "No review findings are logged yet" in noise(repo, "--list").stdout


def test_stats_show_what_was_useful(repo):
    two_rounds(repo)
    noise(repo, "--branch", "feat/4-timeouts", "--round", "1", "--finding", "2")
    report = stats.render(stats.summarize(runs(repo)))
    assert "| Category | Count | Marked as noise | Useful |" in report
    assert "| slop | 1 | 1 | 0% |" in report and "| tests | 2 | 0 | 100% |" in report
    assert "| **all** | 5 | 1 | 80% |" in report
    assert "1 of the 5 findings logged since 0.9.0 were raised again" in report
    # The owner's mark isn't a task run.
    assert [r["branch"] for r in stats.summarize(runs(repo))["rows"]] == ["feat/4-timeouts"]


def test_the_noise_skill_is_the_owners():
    head, body = (ROOT / "skills" / "noise" / "SKILL.md").read_text().split("---", 2)[1:]
    assert "disable-model-invocation: true" in head
    command = next(line for line in body.splitlines() if line.startswith("!`"))
    assert "$ARGUMENTS" not in command and "<<'SAFECRACKER_NOTE'" in body


def test_the_agents_know_the_new_rules():
    reviewer = (ROOT / "agents" / "code-reviewer.md").read_text()
    assert "(still open: #3)" in reviewer and ".safecracker/state/noise.md" in reviewer
    assert "don't report what they report" in reviewer and "frozen acceptance tests" in reviewer
    planner = (ROOT / "agents" / "coordinator.md").read_text()
    assert "Reviewer: <model> (<reason>)" in planner and "Stop when a finding comes back twice" in planner
    assert "${CLAUDE_PLUGIN_ROOT}" not in planner  # agents don't get it filled in; skills do
