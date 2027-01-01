"""Acceptance tests are written first, frozen, and then the writer has to make them pass unchanged."""

import json

import frozen_tests
import pytest
from conftest import git, run_hook, runs

MARKER = frozen_tests.TESTS_MARKER


@pytest.fixture
def task(repo):
    git(repo, "switch", "-q", "-c", "feat/1-add")
    (repo / ".safecracker" / "check.sh").write_text("#!/usr/bin/env sh\nexit 0\n")
    return repo


def transcript(tmp_path, name, prompt):
    path = tmp_path / f"{name}.jsonl"
    path.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": prompt}}) + "\n")
    return str(path)


def start_writer(repo, prompt, model="opus"):
    return run_hook("guard.py", {"tool_name": "Agent", "tool_input": {
        "subagent_type": "safecracker:code-writer", "model": model, "prompt": prompt}}, repo)


def writer_done(repo, agent_id, path):
    return run_hook("subagent_stop.py", {"hook_event_name": "SubagentStop", "agent_id": agent_id,
                                         "agent_type": "safecracker:code-writer",
                                         "agent_transcript_path": path}, repo)


def edit(repo, agent_id, name):
    return run_hook("guard.py", {"tool_name": "Edit", "agent_type": "safecracker:code-writer", "agent_id": agent_id,
                                 "tool_input": {"file_path": str(repo / name), "old_string": "a",
                                                "new_string": "b"}}, repo)


def tests_phase(repo, tmp_path):
    assert start_writer(repo, f"{MARKER}\nTask 1: add(a, b).").returncode == 0
    (repo / "tests").mkdir()
    (repo / "tests" / "test_add.py").write_text("from app import add\n\ndef test_add():\n    assert add(2, 3) == 5\n")
    done = writer_done(repo, "t1", transcript(tmp_path, "t1", f"{MARKER}\nTask 1: add(a, b)."))
    assert done.returncode == 0 and done.stdout == ""  # no gate: these tests are meant to fail


def test_a_tests_only_run_freezes_what_it_wrote(task, tmp_path):
    tests_phase(task, tmp_path)
    entry = runs(task)[-1]
    assert entry["kind"] == "tests" and entry["frozen"] == ["tests/test_add.py"]
    assert "Acceptance tests frozen (1 file(s))" in (task / ".safecracker" / "journal.md").read_text()
    assert "gate" not in entry


def test_the_implementer_cannot_edit_a_frozen_test(task, tmp_path):
    tests_phase(task, tmp_path)
    assert start_writer(task, "Task 1: implement add(a, b). Frozen: tests/test_add.py").returncode == 0
    blocked = edit(task, "w2", "tests/test_add.py")
    assert blocked.returncode == 2 and "test_add.py is a frozen acceptance test" in blocked.stderr
    assert edit(task, "w2", "app.py").returncode == 0
    assert edit(task, "w2", "tests/test_more.py").returncode == 0  # its own extra tests are fine


def test_the_gate_catches_a_frozen_test_changed_through_the_shell(task, tmp_path):
    tests_phase(task, tmp_path)
    start_writer(task, "Task 1: implement add(a, b).")
    (task / "tests" / "test_add.py").write_text("def test_add():\n    assert True\n")  # weakened
    done = writer_done(task, "w2", transcript(tmp_path, "w2", "Task 1: implement add(a, b)."))
    reply = json.loads(done.stdout)
    assert reply["decision"] == "block" and "tests/test_add.py" in reply["reason"]
    assert "check.sh" not in reply["reason"].split("\n\n", 1)[1]  # the check didn't run
    assert runs(task)[-1]["frozen_changed"] == ["tests/test_add.py"]


def test_a_deleted_frozen_test_counts_as_changed(task, tmp_path):
    tests_phase(task, tmp_path)
    (task / "tests" / "test_add.py").unlink()
    done = writer_done(task, "w2", transcript(tmp_path, "w2", "Task 1: implement."))
    assert "tests/test_add.py (deleted)" in json.loads(done.stdout)["reason"]


def test_unchanged_frozen_tests_let_the_gate_run(task, tmp_path):
    tests_phase(task, tmp_path)
    (task / "app.py").write_text("def add(a, b):\n    return a + b\n")
    done = writer_done(task, "w2", transcript(tmp_path, "w2", "Task 1: implement."))
    assert done.stdout == "" and runs(task)[-1]["gate"] == "pass"


def test_a_tests_run_can_fix_a_frozen_test(task, tmp_path):
    tests_phase(task, tmp_path)
    start_writer(task, "Task 1: implement.")
    git(task, "add", "tests")
    git(task, "commit", "-q", "-m", "test: acceptance tests for #1")
    # The Planner continues the tests writer to fix a test: the frozen file opens to it.
    assert run_hook("guard.py", {"tool_name": "SendMessage", "tool_input": {
        "to": "t1", "message": "test_add should also check negatives"}}, task).returncode == 0
    assert edit(task, "t1", "tests/test_add.py").returncode == 0
    (task / "tests" / "test_add.py").write_text("from app import add\n\ndef test_add():\n    assert add(-1, 1) == 0\n")
    writer_done(task, "t1", transcript(tmp_path, "t1b", f"{MARKER}\nTask 1."))
    # Refrozen with the new content, and closed again once the implementer is messaged.
    assert frozen_tests.problems(task / ".safecracker", task, "feat/1-add") == []
    run_hook("guard.py", {"tool_name": "SendMessage", "tool_input": {"to": "w2", "message": "fixed"}}, task)
    assert edit(task, "w2", "tests/test_add.py").returncode == 2


def test_a_tests_run_doesnt_freeze_code(task, tmp_path):
    start_writer(task, f"{MARKER}\nTask 1.")
    (task / "tests").mkdir()
    (task / "tests" / "test_add.py").write_text("def test_add():\n    assert False\n")
    (task / "app.py").write_text("def add(a, b):\n    return 0\n")
    writer_done(task, "t1", transcript(tmp_path, "t1", f"{MARKER}\nTask 1."))
    assert runs(task)[-1]["frozen"] == ["tests/test_add.py"]
    assert "not frozen because they don't look like tests: `app.py`" in (task / ".safecracker" / "journal.md").read_text()


def test_other_branches_arent_affected(task, tmp_path):
    tests_phase(task, tmp_path)
    git(task, "stash", "-u", "-q")
    git(task, "switch", "-q", "-c", "feat/2-other")
    (task / "tests").mkdir(exist_ok=True)
    (task / "tests" / "test_add.py").write_text("x = 1\n")
    assert edit(task, "w9", "tests/test_add.py").returncode == 0


@pytest.mark.parametrize("path,is_test", [
    ("tests/test_add.py", True), ("test_add.py", True), ("pkg/add_test.go", True), ("src/add.test.ts", True),
    ("src/__tests__/add.js", True), ("spec/add_spec.rb", True), ("src/add.spec.ts", True),
    ("app.py", False), ("src/testing.py", False), ("docs/tests.md", False), ("contest.py", False),
])
def test_what_counts_as_a_test_file(path, is_test):
    assert frozen_tests.is_test_path(path) is is_test
