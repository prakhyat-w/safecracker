import json

import pytest
from conftest import git, run_hook, runs

from safecracker_common import load_config


def bash(command):
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def write_config(repo, **settings):
    (repo / ".safecracker" / "config.json").write_text(json.dumps(settings))


def test_defaults_without_a_file(repo):
    config, warnings = load_config(repo / ".safecracker")
    assert config["gate_max_attempts"] == 3 and config["allow_force_with_lease"] is False
    assert warnings == []


def test_invalid_values_fall_back_with_warnings(repo):
    write_config(repo, gate_max_attempts=0, max_fix_rounds=True, colour="blue",
                 protected_branches=["develop"])
    config, warnings = load_config(repo / ".safecracker")
    assert config["gate_max_attempts"] == 3
    assert config["max_fix_rounds"] == 4
    assert config["protected_branches"] == ["develop"]
    assert len(warnings) == 3


def test_broken_json_uses_defaults(repo):
    (repo / ".safecracker" / "config.json").write_text("{nope")
    config, warnings = load_config(repo / ".safecracker")
    assert config["gate_max_attempts"] == 3 and warnings


def test_extra_protected_branch(repo):
    write_config(repo, protected_branches=["develop"])
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    assert run_hook("guard.py", bash("git push origin develop"), repo).returncode == 2
    assert run_hook("guard.py", bash("git push origin feat/1-x"), repo).returncode == 0


def test_force_with_lease_only_when_allowed_and_not_on_protected(repo):
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    lease = "git push --force-with-lease origin feat/1-x"
    assert run_hook("guard.py", bash(lease), repo).returncode == 2
    write_config(repo, allow_force_with_lease=True)
    assert run_hook("guard.py", bash(lease), repo).returncode == 0
    assert run_hook("guard.py", bash("git push --force-with-lease"), repo).returncode == 0
    assert run_hook("guard.py", bash("git push --force-with-lease origin main"), repo).returncode == 2
    assert run_hook("guard.py", bash("git push --force origin feat/1-x"), repo).returncode == 2
    git(repo, "checkout", "-q", "main")
    assert run_hook("guard.py", bash("git push --force-with-lease"), repo).returncode == 2


@pytest.mark.parametrize("command", [
    "git push origin +feat/1-x",
    "git push --all origin",
    "git push --mirror",
])
def test_other_force_and_bulk_pushes_blocked(repo, command):
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    assert run_hook("guard.py", bash(command), repo).returncode == 2


def test_push_head_on_main_blocked(repo):
    assert run_hook("guard.py", bash("git push origin HEAD"), repo).returncode == 2
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    assert run_hook("guard.py", bash("git push -u origin HEAD"), repo).returncode == 0


@pytest.mark.parametrize("command,blocked", [
    ("cat .safecracker/config.json", False),
    ("jq .max_fix_rounds .safecracker/config.json", False),
    ("echo '{}' > .safecracker/config.json", True),
    ("cat x > .safecracker/config.json", True),
    ("sed -i s/2/5/ .safecracker/config.json", True),
    ("cp /tmp/c.json .safecracker/config.json", True),
    ("echo x | tee .safecracker/config.json", True),
    ("cd .safecracker && echo '{}' > config.json", True),
    ("cd .safecracker; sed -i s/false/true/ config.json", True),
    ("cd .safecracker && cat config.json", False),
    ("cat tsconfig.json && ls .safecracker", False),
    ("echo '{}' > web/config.json", False),
])
def test_agents_cant_change_config_from_the_shell(repo, command, blocked):
    proc = run_hook("guard.py", bash(command), repo)
    assert proc.returncode == (2 if blocked else 0)


@pytest.mark.parametrize("tool", ["Write", "Edit", "MultiEdit"])
def test_agents_cant_edit_config_with_file_tools(repo, tool):
    payload = {"tool_name": tool, "tool_input": {"file_path": str(repo / ".safecracker" / "config.json")}}
    assert run_hook("guard.py", payload, repo).returncode == 2
    relative = {"tool_name": tool, "tool_input": {"file_path": "docs/../.safecracker/config.json"}}
    assert run_hook("guard.py", relative, repo).returncode == 2
    other = {"tool_name": tool, "tool_input": {"file_path": str(repo / "src" / "app.py")}}
    assert run_hook("guard.py", other, repo).returncode == 0


def test_gate_attempts_from_config(repo):
    (repo / ".safecracker" / "check.sh").write_text("exit 1\n")
    write_config(repo, gate_max_attempts=1)
    payload = {"hook_event_name": "SubagentStop", "agent_id": "w1",
               "agent_type": "safecracker:code-writer", "last_assistant_message": "done"}
    proc = run_hook("subagent_stop.py", payload, repo)
    assert proc.stdout.strip() == ""
    assert runs(repo)[-1]["sent_back"] is False


def agent(name, model=None, tool="Agent"):
    tool_input = {"subagent_type": name, "prompt": "do the task", "description": "task"}
    if model:
        tool_input["model"] = model
    return {"tool_name": tool, "tool_input": tool_input}


def test_models_setting_is_read(repo):
    write_config(repo, models={"writer": "opus", "reviewer": "sonnet"})
    config, warnings = load_config(repo / ".safecracker")
    assert config["models"] == {"writer": "opus", "reviewer": "sonnet"} and warnings == []


@pytest.mark.parametrize("models", [
    {"writer": "gpt-5"}, {"writer": "claude-opus-5-5"}, {"writer": "inherit"},
    {"consultant": "opus"}, ["opus"], {"writer": []}, {"writer": ["opus", "opus"]},
    {"writer": ["opus", "gpt-5"]}, {"reviewer": ["opus", "opus"]}, {"reviewer": []},
])
def test_bad_models_fall_back_with_a_warning(repo, models):
    write_config(repo, models=models)
    config, warnings = load_config(repo / ".safecracker")
    assert config["models"] == {} and len(warnings) == 1 and "models" in warnings[0]


def test_by_default_the_writer_runs_on_sonnet_or_opus(repo):
    for model in ("sonnet", "opus"):
        assert run_hook("guard.py", agent("safecracker:code-writer", model), repo).returncode == 0
    for model in (None, "haiku", "fable"):
        proc = run_hook("guard.py", agent("safecracker:code-writer", model), repo)
        assert proc.returncode == 2 and '"sonnet" or "opus"' in proc.stderr, model


def test_a_writer_list_is_the_allowed_set(repo):
    write_config(repo, models={"writer": ["haiku", "sonnet"]})
    config, warnings = load_config(repo / ".safecracker")
    assert config["models"] == {"writer": ["haiku", "sonnet"]} and warnings == []
    assert run_hook("guard.py", agent("safecracker:code-writer", "haiku"), repo).returncode == 0
    assert run_hook("guard.py", agent("safecracker:code-writer", "opus"), repo).returncode == 2


def test_the_writer_must_start_on_the_owners_model(repo):
    write_config(repo, models={"writer": "opus"})
    assert run_hook("guard.py", agent("safecracker:code-writer", "opus"), repo).returncode == 0
    for model in (None, "sonnet"):
        proc = run_hook("guard.py", agent("safecracker:code-writer", model), repo)
        assert proc.returncode == 2 and 'model "opus"' in proc.stderr
    # The reviewer has no setting, so the Planner may pick Sonnet or Opus per task, or leave its default (Opus).
    for model in (None, "sonnet", "opus"):
        assert run_hook("guard.py", agent("safecracker:code-reviewer", model), repo).returncode == 0
    proc = run_hook("guard.py", agent("safecracker:code-reviewer", "haiku"), repo)
    assert proc.returncode == 2 and '"haiku" isn\'t one the owner allows for the reviewer' in proc.stderr


def test_a_reviewer_setting_limits_the_choice(repo):
    write_config(repo, models={"reviewer": "opus"})
    assert run_hook("guard.py", agent("safecracker:code-reviewer"), repo).returncode == 0  # its default is Opus
    proc = run_hook("guard.py", agent("safecracker:code-reviewer", "sonnet"), repo)
    assert proc.returncode == 2 and 'model "opus"' in proc.stderr
    write_config(repo, models={"reviewer": ["sonnet"]})
    proc = run_hook("guard.py", agent("safecracker:code-reviewer"), repo)
    assert proc.returncode == 2 and '"opus" isn\'t' in proc.stderr
    from safecracker_common import reviewer_models
    assert reviewer_models({"models": {}}) == ["sonnet", "opus"]


def test_writer_models_are_ordered_weakest_first(repo):
    from safecracker_common import writer_models
    assert writer_models({"models": {}}) == ["sonnet", "opus"]
    assert writer_models({"models": {"writer": ["opus", "haiku", "sonnet"]}}) == ["haiku", "sonnet", "opus"]
    assert writer_models({"models": {"writer": "opus"}}) == ["opus"]


def message(repo, **tool_input):
    data = {"hook_event_name": "PreToolUse", "tool_name": "SendMessage", "agent_type": "safecracker:coordinator",
            "tool_input": tool_input}
    return run_hook("guard.py", data, repo)


def test_only_the_writer_is_continued(repo):
    runs = repo / ".safecracker" / "runs.jsonl"
    runs.write_text("\n".join(json.dumps(r) for r in [
        {"role": "writer", "agent_id": "w-1"}, {"role": "reviewer", "agent_id": "r-1"},
        {"role": "consultant", "agent_id": "c-1"}]) + "\n")
    assert message(repo, to="w-1", message="Fix R1 and R2").returncode == 0
    # The message can name the reviewer or the consultant: only the recipient counts.
    said = ("The safecracker:code-reviewer asked for changes. Fix R1 (bug) and R2, and keep the consultant's "
            "decision on the info cap. The reviewer is r-1.")
    assert message(repo, to="w-1", summary="Fix the code-reviewer's findings", message=said).returncode == 0
    for target in ("r-1", "c-1", "safecracker:code-reviewer", "safecracker:consultant"):
        proc = message(repo, to=target, message="Look again")
        assert proc.returncode == 2 and "always start fresh" in proc.stderr, target


def test_a_reviewer_started_with_a_name_cant_be_continued_by_it(repo):
    start = agent("safecracker:code-reviewer")
    start["tool_input"]["name"] = "check-26"
    assert run_hook("guard.py", start, repo).returncode == 0
    writer = agent("safecracker:code-writer", "opus")
    writer["tool_input"]["name"] = "build-26"
    assert run_hook("guard.py", writer, repo).returncode == 0
    assert message(repo, to="check-26", message="Look again").returncode == 2
    assert message(repo, to="build-26", message="Fix R1").returncode == 0


def test_the_reviewer_setting_and_the_older_task_tool(repo):
    write_config(repo, models={"reviewer": "sonnet"})
    assert run_hook("guard.py", agent("safecracker:code-reviewer", "sonnet", tool="Task"), repo).returncode == 0
    assert run_hook("guard.py", agent("safecracker:code-reviewer", tool="Task"), repo).returncode == 2


def test_other_agents_are_left_alone(repo):
    write_config(repo, models={"writer": "opus"})
    for name in ("Explore", "other-plugin:code-writer", "code-writer"):
        assert run_hook("guard.py", agent(name, "haiku"), repo).returncode == 0


def test_the_guard_hook_sees_agent_calls():
    from conftest import ROOT
    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())
    matcher = hooks["hooks"]["PreToolUse"][0]["matcher"].split("|")
    assert {"Agent", "Task", "SendMessage"} <= set(matcher)
