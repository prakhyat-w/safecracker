import json

import init_project
import stats


def tok(i, o):
    return {"input": i, "cache_write": 0, "cache_read": 0, "output": o}


RUNS = [
    {"ts": "1", "role": "writer", "agent_id": "w1", "branch": "feat/1-a", "sent_back": True, "tokens": tok(10, 1)},
    {"ts": "2", "role": "writer", "agent_id": "w1", "branch": "feat/1-a", "sent_back": False,
     "tokens": tok(30, 3), "diff": {"files": 2, "insertions": 40, "deletions": 5}},
    {"ts": "3", "role": "reviewer", "agent_id": "r1", "branch": "feat/1-a", "verdict": "CHANGES REQUIRED",
     "findings": ["bug", "slop"], "tokens": tok(20, 2)},
    {"ts": "4", "role": "reviewer", "agent_id": "r2", "branch": "feat/1-a", "verdict": "APPROVED",
     "findings": [], "tokens": tok(20, 2)},
    {"ts": "5", "role": "writer", "agent_id": "w2", "branch": "feat/2-b", "sent_back": False,
     "tokens": tok(5, 1), "diff": {"files": 1, "insertions": 10, "deletions": 0}},
    {"ts": "6", "role": "reviewer", "agent_id": "r3", "branch": "feat/2-b", "verdict": "APPROVED",
     "findings": [], "tokens": tok(5, 1)},
    {"ts": "7", "role": "coordinator", "session_id": "s1", "tokens": tok(100, 10)},
    {"ts": "8", "role": "coordinator", "session_id": "s1", "tokens": tok(200, 20)},
]


def test_summary_counts():
    s = stats.summarize(RUNS)
    assert (s["tasks"], s["reviewed"], s["approved"], s["first_pass_approved"]) == (2, 2, 2, 1)
    assert s["review_rounds"] == 3
    assert s["findings_by_category"] == {"bug": 1, "slop": 1}
    assert (s["gate_blocks"], s["tasks_caught_by_gate"]) == (1, 1)
    assert (s["insertions"], s["deletions"]) == (50, 5)
    # Cumulative totals: last record per agent and per session, not the sum of records.
    assert s["tokens_by_role"]["writer"]["input"] == 35
    assert s["tokens_by_role"]["coordinator"]["input"] == 200
    assert [r["branch"] for r in s["rows"]] == ["feat/1-a", "feat/2-b"]


def test_render_and_empty_log(tmp_path):
    text = stats.render(stats.summarize(RUNS))
    assert "Approved on the first review:** 1 of 2 (50%)" in text
    assert "| bug | 1 |" in text
    assert "No runs logged yet" in stats.render(stats.summarize([]))
    assert stats.load_runs(tmp_path / "missing.jsonl") == []


def test_init_is_idempotent_and_keeps_existing_settings(tmp_path):
    settings = tmp_path / ".claude" / "settings.json"
    settings.parent.mkdir()
    settings.write_text(json.dumps({"permissions": {"deny": ["Bash(rm *)"]}}))
    (tmp_path / ".gitignore").write_text("node_modules/")
    for _ in range(2):
        init_project.main([str(tmp_path)])
    saved = json.loads(settings.read_text())
    assert saved == {"permissions": {"deny": ["Bash(rm *)"]}, "agent": "safecracker:coordinator",
                     "autoCompactWindow": 200000}
    ignore = (tmp_path / ".gitignore").read_text()
    assert ignore.count(".safecracker/runs.jsonl") == 1 and ignore.startswith("node_modules/\n")
    assert (tmp_path / ".safecracker" / "check.sh").stat().st_mode & 0o111
    assert (tmp_path / "CLAUDE.md").is_file()


def test_init_leaves_a_different_agent_alone(tmp_path):
    settings = tmp_path / ".claude" / "settings.json"
    settings.parent.mkdir()
    settings.write_text(json.dumps({"agent": "my-agent"}))
    init_project.main([str(tmp_path)])
    assert json.loads(settings.read_text())["agent"] == "my-agent"


def test_init_leaves_non_object_settings_alone(tmp_path, capsys):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text("[]")
    init_project.main([str(tmp_path)])
    assert "not a JSON object" in capsys.readouterr().out
    assert (tmp_path / ".claude" / "settings.json").read_text() == "[]"


def test_stats_reports_consultant_only_runs(tmp_path, capsys):
    (tmp_path / ".safecracker").mkdir()
    (tmp_path / ".safecracker" / "runs.jsonl").write_text(
        json.dumps({"role": "consultant", "agent_id": "c1", "verdict": "AGREE", "tokens": {}}) + "\n")
    stats.main(["--project", str(tmp_path)])
    assert "Consultant runs:** 1 (agree: 1)" in capsys.readouterr().out


def test_unread_reviews_are_reported_apart_not_as_rejections():
    runs = [
        # An old task whose reviews safecracker couldn't read.
        {"ts": "1", "role": "writer", "agent_id": "w1", "branch": "feat/1-old", "sent_back": False, "tokens": tok(1, 1)},
        {"ts": "2", "role": "reviewer", "agent_id": "r1", "branch": "feat/1-old", "verdict": "UNKNOWN", "findings": []},
        {"ts": "3", "role": "reviewer", "agent_id": "r2", "branch": "feat/1-old", "verdict": "UNKNOWN", "findings": []},
        # One review logged twice by the hook: the second record is the real one.
        {"ts": "4", "role": "reviewer", "agent_id": "r3", "branch": "feat/2-new", "verdict": "UNKNOWN", "findings": []},
        {"ts": "5", "role": "reviewer", "agent_id": "r3", "branch": "feat/2-new", "verdict": "CHANGES REQUIRED",
         "findings": ["bug", "tests"]},
        {"ts": "6", "role": "reviewer", "agent_id": "r4", "branch": "feat/2-new", "verdict": "APPROVED", "findings": []},
    ]
    s = stats.summarize(runs)
    assert (s["tasks"], s["reviewed"], s["reviews_not_recorded"], s["approved"]) == (2, 1, 1, 1)
    assert (s["first_pass_approved"], s["review_rounds"], s["findings_total"]) == (0, 2, 2)
    old, new = s["rows"]
    assert (old["recorded"], new["recorded"], new["rounds"], new["first_verdict"]) == (False, True, 2, "CHANGES REQUIRED")
    text = stats.render(s)
    assert "Tasks:** 2 (1 reviewed, 1 approved)" in text
    assert "Reviews not recorded:** 1 task had" in text
    assert "Approved on the first review:** 0 of 1 (0%)" in text
    assert "Reviews not recorded" not in stats.render(stats.summarize(RUNS))


def test_prs_without_an_approved_review_are_listed():
    runs = RUNS + [
        {"role": "pr", "branch": "feat/1-a", "url": "https://x/pull/1", "review": "approved"},
        {"role": "pr", "branch": "feat/2-b", "url": "https://x/pull/2", "review": "none"},
        {"role": "pr", "branch": "feat/3-c", "url": "https://x/pull/3", "review": "changed-after-review"},
    ]
    s = stats.summarize(runs)
    assert s["prs_logged"] == 3 and [p["branch"] for p in s["prs_without_approved_review"]] == ["feat/2-b", "feat/3-c"]
    assert ("PRs opened without an approved review:** 2 of 3 (`feat/2-b`: no review, "
            "`feat/3-c`: changed after review)") in stats.render(s)
    assert "without an approved review" not in stats.render(stats.summarize(RUNS))
    assert stats.summarize(runs)["tasks"] == stats.summarize(RUNS)["tasks"]  # PRs aren't tasks


def test_models_used_are_listed_per_agent():
    runs = [
        {"role": "writer", "agent_id": "w1", "branch": "feat/1", "model": "claude-sonnet-5-5", "tokens": {}},
        {"role": "writer", "agent_id": "w1", "branch": "feat/1", "model": "claude-sonnet-5-5", "tokens": {}},
        {"role": "writer", "agent_id": "w2", "branch": "feat/2", "model": "claude-opus-5-5", "tokens": {}},
        {"role": "reviewer", "agent_id": "r1", "branch": "feat/1", "model": "claude-opus-5-5",
         "verdict": "APPROVED", "findings": {}, "tokens": {}},
    ]
    s = stats.summarize(runs)
    assert s["models_by_role"] == {"writer": {"claude-sonnet-5-5": 1, "claude-opus-5-5": 1},
                                   "reviewer": {"claude-opus-5-5": 1}}
    assert ("- **Models:** writer claude-sonnet-5-5 (1 run), claude-opus-5-5 (1 run); "
            "reviewer claude-opus-5-5 (1 run)") in stats.render(s)


def test_stats_split_by_writer_model_and_show_escalations():
    def w(agent, branch, model):
        return {"role": "writer", "agent_id": agent, "branch": branch, "model": model,
                "tokens": {"input": 100, "output": 10}}

    def r(agent, branch, verdict):
        return {"role": "reviewer", "agent_id": agent, "branch": branch, "model": "claude-opus-5-5",
                "verdict": verdict, "findings": [] if verdict == "APPROVED" else ["bug"], "tokens": {"input": 50}}

    runs = [
        w("w1", "feat/1", "claude-opus-5-5"), r("r1", "feat/1", "APPROVED"),
        w("w2", "feat/2", "claude-sonnet-5-5"), r("r2", "feat/2", "CHANGES REQUIRED"),
        w("w2", "feat/2", "claude-sonnet-5-5"),  # the same writer, continued
        r("r3", "feat/2", "CHANGES REQUIRED"),
        w("w3", "feat/2", "claude-opus-5-5"), r("r4", "feat/2", "APPROVED"),  # escalated
        {"role": "coordinator", "session_id": "s1", "tokens": {"input": 1000, "cache_read": 9000, "output": 5}},
    ]
    s = stats.summarize(runs)
    assert s["by_writer_model"]["opus"]["tasks"] == 1 and s["by_writer_model"]["opus"]["first_pass"] == 1
    sonnet = s["by_writer_model"]["sonnet"]
    assert sonnet["tasks"] == 1 and sonnet["rounds"] == 3 and sonnet["escalated"] == 1
    out = stats.render(s)
    assert "## By writer model" in out
    assert "| sonnet | 1 | 0 (0%) | 3.0 | 1 |" in out and "| opus | 1 | 1 (100%) | 1.0 | 0 |" in out
    assert "| `feat/2` | sonnet ↑ |" in out
    assert "The coordinator used 5.0k input tokens per task across 1 session(s)" in out
