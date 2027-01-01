"""/safecracker:init writes a working test gate from the project's own files."""

import json
import subprocess

import detect_checks
import init_project


def make(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def test_a_python_project_with_ruff_and_mypy(tmp_path):
    make(tmp_path, {"pyproject.toml": "[project]\nname='x'\n\n[tool.ruff]\nline-length=100\n\n[tool.mypy]\nstrict=true\n",
                    "tests/test_app.py": "def test_ok():\n    assert True\n"})
    commands, _ = detect_checks.detect(tmp_path)
    assert commands == ["python3 -m pytest -q", "python3 -m ruff check .", "python3 -m mypy ."]


def test_uv_and_poetry_projects_run_through_their_tool(tmp_path):
    make(tmp_path, {"pyproject.toml": "[tool.pytest.ini_options]\naddopts='-q'\n[tool.ruff]\n", "uv.lock": ""})
    commands, notes = detect_checks.detect(tmp_path)
    assert commands == ["uv run pytest -q", "uv run ruff check ."]
    assert "uv" in notes[0]
    (tmp_path / "uv.lock").unlink()
    (tmp_path / "poetry.lock").write_text("")
    assert detect_checks.detect(tmp_path)[0] == ["poetry run pytest -q", "poetry run ruff check ."]


def test_unittest_when_there_is_no_pytest(tmp_path):
    make(tmp_path, {"setup.py": "", "tests/__init__.py": "", "tests/helpers.py": ""})
    assert detect_checks.detect(tmp_path)[0] == ["python3 -m unittest discover -q"]


def test_a_node_project_uses_its_package_manager_and_scripts(tmp_path):
    make(tmp_path, {"package.json": json.dumps({"scripts": {"test": "vitest run", "lint": "eslint .",
                                                            "build": "vite build"}}),
                    "pnpm-lock.yaml": "", "tsconfig.json": "{}"})
    assert detect_checks.detect(tmp_path)[0] == ["pnpm test", "pnpm run lint", "npx --no-install tsc --noEmit"]


def test_npms_placeholder_test_script_is_skipped(tmp_path):
    make(tmp_path, {"package.json": json.dumps({"scripts": {
        "test": 'echo "Error: no test specified" && exit 1', "typecheck": "tsc --noEmit"}}), "tsconfig.json": "{}"})
    assert detect_checks.detect(tmp_path)[0] == ["npm run typecheck"]


def test_rust_and_go(tmp_path):
    make(tmp_path, {"Cargo.toml": "[package]\nname='x'\n", "tools/go.mod": ""})
    rust = detect_checks.detect(tmp_path)[0]
    assert rust[0] == "cargo test --quiet" and "clippy" in rust[1] and "fmt --check" in rust[2]
    go = detect_checks.detect(tmp_path / "tools")[0]
    assert go[:2] == ["go vet ./...", "go test ./..."]


def test_nothing_to_detect(tmp_path):
    make(tmp_path, {"README.md": "# hi\n"})
    assert detect_checks.detect(tmp_path) == ([], [])


def test_init_writes_a_gate_that_really_runs(tmp_path):
    make(tmp_path, {"pyproject.toml": "[project]\nname='x'\n", "app.py": "def add(a, b):\n    return a + b\n",
                    "tests/test_app.py": "from app import add\n\ndef test_add():\n    assert add(2, 2) == 4\n",
                    "conftest.py": "import sys, os\nsys.path.insert(0, os.path.dirname(__file__))\n"})
    init_project.main([str(tmp_path)])
    check = tmp_path / ".safecracker" / "check.sh"
    assert "python3 -m pytest -q" in check.read_text()
    passing = subprocess.run(["sh", str(check)], cwd=tmp_path, capture_output=True, text=True)
    assert passing.returncode == 0, passing.stdout + passing.stderr
    assert "safecracker: python3 -m pytest -q" in passing.stdout
    (tmp_path / "app.py").write_text("def add(a, b):\n    return a - b - 0  # broken\n")
    assert subprocess.run(["sh", str(check)], cwd=tmp_path, capture_output=True).returncode != 0


def test_init_replaces_only_the_placeholder(tmp_path, capsys):
    make(tmp_path, {"pyproject.toml": "[tool.ruff]\n", "tests/test_x.py": ""})
    check = tmp_path / ".safecracker" / "check.sh"
    check.parent.mkdir()
    check.write_text((init_project.TEMPLATES / "check.sh").read_text())
    init_project.main([str(tmp_path)])
    assert "replaced the placeholder" in capsys.readouterr().out
    assert "ruff check ." in check.read_text()
    check.write_text("#!/usr/bin/env sh\nmake test\n")
    init_project.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert check.read_text() == "#!/usr/bin/env sh\nmake test\n"
    assert "kept existing check.sh" in out and "detected `python3 -m pytest -q`" in out


def test_init_keeps_the_placeholder_when_there_is_nothing_to_run(tmp_path, capsys):
    init_project.main([str(tmp_path)])
    check = tmp_path / ".safecracker" / "check.sh"
    assert detect_checks.is_placeholder(check.read_text())
    assert "no tests or linters found" in capsys.readouterr().out


def test_commands_with_quotes_are_echoed_safely(tmp_path):
    text = detect_checks.script(['test -z "$(gofmt -l .)" || { gofmt -l .; exit 1; }', 'echo "it\'s"'])
    assert "echo 'safecracker: echo \"it'\\''s\"'" in text
    assert subprocess.run(["sh", "-n", "-c", text]).returncode == 0  # it parses
