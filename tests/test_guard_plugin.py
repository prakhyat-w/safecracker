"""The safecracker-guard plugin: the full plugin's guard, on its own, in any project."""

import json
import subprocess
import sys

import pytest

from conftest import ROOT, git

PLUGIN = ROOT / "plugins" / "safecracker-guard"
COPIED = ("guard.py", "safecracker_common.py", "consult_memory.py", "frozen_tests.py", "run.sh")


def guard(project, tool, standalone=True, **tool_input):
    command = ["sh", str(PLUGIN / "scripts" / "run.sh"), "--fail-closed", "guard.py"]
    if standalone:
        command.append("--standalone")
    payload = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input}
    return subprocess.run(command, input=json.dumps(payload), capture_output=True, text=True,
                          env={"CLAUDE_PROJECT_DIR": str(project), "PATH": "/usr/bin:/bin:/usr/local/bin",
                               "SAFECRACKER_PYTHON": sys.executable})


@pytest.fixture
def plain(tmp_path):
    """A git repo on main with no .safecracker folder, like most repos the guard is installed in."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "app.py").write_text("print('hi')\n")
    (tmp_path / ".env").write_text("STRIPE_KEY=not-a-real-key\n")
    git(tmp_path, "add", "app.py")
    git(tmp_path, "commit", "-q", "-m", "init")
    return tmp_path


def test_the_copies_match_the_full_plugins_scripts():
    for name in COPIED:
        assert (PLUGIN / "scripts" / name).read_bytes() == (ROOT / "scripts" / name).read_bytes(), (
            f"plugins/safecracker-guard/scripts/{name} is out of date: run python tools/build_guard.py")
    extra = {p.name for p in (PLUGIN / "scripts").iterdir() if p.is_file()} - set(COPIED)
    assert not extra, f"unexpected files in the guard plugin: {sorted(extra)}"


@pytest.mark.parametrize("command", [
    "git push origin main",
    "git push --force origin feat/x",
    "git push",  # while on main
    "gh pr merge 12 --squash",
    "gh pr merge 42 --squash",
    'bash -c "git push origin HEAD:main"',  # the README graphic shows these exact commands
    "cat .env",
    "git add .env",
])
def test_it_blocks_the_dangerous_things_in_a_repo_without_safecracker(plain, command):
    proc = guard(plain, "Bash", command=command)
    assert proc.returncode == 2, command
    assert proc.stderr.startswith("safecracker-guard: ")


@pytest.mark.parametrize("command", [
    "git status", "git commit -m 'Fix the .env loader'", 'git commit -m "Fix the .env loader"',
    "git push origin feat/x", "git push origin feat/login", "pytest -q",
    "gh pr create --fill", "cat .env.example", "ls -a",
])
def test_it_lets_everyday_work_through(plain, command):
    git(plain, "switch", "-q", "-c", "feat/x")
    assert guard(plain, "Bash", command=command).returncode == 0, command


def test_it_blocks_reading_env_files_with_the_file_tools(plain):
    assert guard(plain, "Read", file_path=str(plain / ".env")).returncode == 2
    assert guard(plain, "Read", file_path=str(plain / "app.py")).returncode == 0


def test_it_never_creates_the_safecracker_folder(plain):
    # The full plugin's hooks switch on when .safecracker/ exists, so the guard must never make it.
    for tool, data in (("Agent", {"subagent_type": "safecracker:code-reviewer", "name": "r", "prompt": "x"}),
                       ("Bash", {"command": "git status"}), ("SendMessage", {"to": "w", "message": "hi"})):
        guard(plain, tool, **data)
    assert not (plain / ".safecracker").exists()


def test_without_standalone_it_stays_off_outside_safecracker_projects(plain):
    # That's the full plugin's behavior: its hooks do nothing until /safecracker:init.
    assert guard(plain, "Bash", standalone=False, command="git push origin main").returncode == 0


def test_it_reads_the_settings_when_there_are_some(plain):
    git(plain, "switch", "-q", "-c", "release")
    git(plain, "switch", "-q", "-c", "feat/x")
    assert guard(plain, "Bash", command="git push origin release").returncode == 0
    (plain / ".safecracker").mkdir()
    (plain / ".safecracker" / "config.json").write_text(json.dumps({"protected_branches": ["release"]}))
    assert guard(plain, "Bash", command="git push origin release").returncode == 2
    (plain / ".safecracker" / "config.json").write_text("{not json")
    proc = guard(plain, "Bash", command="git push origin feat/x")
    assert proc.returncode == 2 and "may protect more branches" in proc.stderr


def test_the_plugin_files_agree_with_the_full_plugin():
    full = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]["PreToolUse"][0]
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
    assert set(hooks) == {"PreToolUse"}, "the guard plugin only guards: no logging, stats or gates"
    entry = hooks["PreToolUse"][0]
    assert entry["matcher"] == full["matcher"]
    assert entry["hooks"][0]["command"].endswith("--fail-closed guard.py --standalone")
    assert entry["hooks"][0]["onFailure"] == "block"
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["version"] == json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"]
    assert (PLUGIN / manifest["icon"]).is_file()
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    assert {"name": "safecracker-guard", "source": "./plugins/safecracker-guard"} in market["plugins"]
