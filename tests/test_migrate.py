import json
import subprocess
import sys

from conftest import SCRIPTS, git


def init(project):
    proc = subprocess.run([sys.executable, str(SCRIPTS / "init_project.py"), str(project)],
                          capture_output=True, text=True)
    assert proc.returncode == 0
    return proc.stdout


def legacy_project(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    old = tmp_path / ".devcrew"
    (old / "consultant" / "archive").mkdir(parents=True)
    (old / "journal.md").write_text("# journal\n\n### 2026-12-20 10:00 · Review: APPROVED\n")
    (old / "config.json").write_text('{"max_fix_rounds": 2}\n')
    (old / "check.sh").write_text("#!/bin/sh\npytest -q\n")
    (old / "consultant" / "memory.md").write_text("# memory\n- [owner] keep: \"keep\"\n")
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(json.dumps({"agent": "devcrew:coordinator", "x": 1}))
    (tmp_path / ".gitignore").write_text("node_modules/\n# devcrew\n.devcrew/state/\n.devcrew/runs.jsonl\n.devcrew/journal.md\n")
    return tmp_path


def test_init_moves_a_devcrew_project_over(tmp_path):
    project = legacy_project(tmp_path)
    out = init(project)
    new = project / ".safecracker"
    assert not (project / ".devcrew").exists() and "moved .devcrew/ to .safecracker/" in out
    assert "Review: APPROVED" in (new / "journal.md").read_text()
    assert json.loads((new / "config.json").read_text()) == {"max_fix_rounds": 2}  # the owner's settings kept
    assert "keep" in (new / "consultant" / "memory.md").read_text()
    settings = json.loads((project / ".claude" / "settings.json").read_text())
    assert settings == {"agent": "safecracker:coordinator", "x": 1, "autoCompactWindow": 200000}
    ignore = (project / ".gitignore").read_text()
    assert ".devcrew" not in ignore and ".safecracker/state/" in ignore and ".safecracker/consultant/" in ignore
    assert "node_modules/" in ignore and ignore.count(".safecracker/state/") == 1


def test_init_leaves_both_folders_alone_if_both_exist(tmp_path):
    project = legacy_project(tmp_path)
    (project / ".safecracker").mkdir()
    out = init(project)
    assert (project / ".devcrew" / "journal.md").is_file() and "both .devcrew/ and .safecracker/ exist" in out


def test_init_is_still_safe_to_run_twice(tmp_path):
    project = legacy_project(tmp_path)
    init(project)
    second = init(project)
    assert "moved" not in second and (project / ".safecracker" / "journal.md").is_file()


def test_consult_context_points_a_legacy_project_at_init(tmp_path):
    project = legacy_project(tmp_path)
    proc = subprocess.run([sys.executable, str(SCRIPTS / "consult_context.py"), str(project)],
                          capture_output=True, text=True)
    assert "moves it to .safecracker/" in proc.stdout


def test_init_warns_when_the_consultant_memory_is_tracked(tmp_path):
    import subprocess
    run = lambda *a: subprocess.run(a, cwd=tmp_path, check=True, capture_output=True)
    run("git", "init", "-q")
    memory = tmp_path / ".safecracker" / "consultant" / "memory.md"
    memory.parent.mkdir(parents=True)
    memory.write_text("- [open] x\n")
    run("git", "add", "-f", str(memory))
    out = subprocess.run([sys.executable, str(SCRIPTS / "init_project.py"), str(tmp_path)],
                         capture_output=True, text=True)
    assert "git tracks .safecracker/consultant" in out.stdout
    assert "git rm -r --cached .safecracker/consultant" in out.stdout
    run("git", "rm", "-r", "-q", "--cached", ".safecracker/consultant")
    out = subprocess.run([sys.executable, str(SCRIPTS / "init_project.py"), str(tmp_path)],
                         capture_output=True, text=True)
    assert "git tracks" not in out.stdout and memory.is_file()
