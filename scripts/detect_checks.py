"""Find a project's test, lint and type-check commands, for the test gate in .safecracker/check.sh.

Only the project's own files are read: pyproject.toml, package.json, Cargo.toml, go.mod and the
config files next to them. Nothing is run. /safecracker:init writes the result as check.sh when
there's no check.sh yet, or when it's still the placeholder, and prints what it found either way.

Linters go in the gate on purpose: what a linter catches, the reviewer shouldn't have to.
"""

import json
import re
import sys
from pathlib import Path

PLACEHOLDER = "no checks configured yet"
NPM_DEFAULT_TEST = "no test specified"


def read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def toml_has(text, table):
    """True if a TOML file has [table] or a [table.sub] section (no TOML parser on Python 3.10)."""
    return re.search(rf"^\s*\[{re.escape(table)}(\.[^\]]+)?\]\s*$", text, re.M) is not None


def mentions_dependency(text, name):
    return re.search(rf"(^|[\s\"'\[,]){re.escape(name)}([\s\"'<>=~!\],;]|$)", text, re.M | re.I) is not None


def python_checks(project):
    pyproject = read(project / "pyproject.toml")
    setup_cfg = read(project / "setup.cfg")
    requirements = "\n".join(read(p) for p in sorted(project.glob("requirements*.txt")))
    markers = pyproject or setup_cfg or requirements or (project / "setup.py").is_file()
    tests = list(project.glob("test_*.py")) + list(project.glob("tests/**/test_*.py")) \
        + list(project.glob("tests/**/*_test.py")) + list(project.glob("conftest.py"))
    uses_pytest = (
        (project / "pytest.ini").is_file()
        or toml_has(pyproject, "tool.pytest.ini_options") or toml_has(pyproject, "tool.pytest")
        or "[tool:pytest]" in setup_cfg or "[pytest]" in read(project / "tox.ini")
        or mentions_dependency(pyproject + requirements, "pytest")
        or bool(tests)
    )
    if not (markers or tests):
        return [], []
    if (project / "uv.lock").is_file():
        run, runner = "uv run ", "uv"
    elif (project / "poetry.lock").is_file():
        run, runner = "poetry run ", "Poetry"
    else:
        run, runner = "python3 -m ", None
    found, notes = [], []
    if uses_pytest:
        found.append(f"{run}pytest -q")
    elif tests or (project / "tests").is_dir():
        found.append(f"{'uv run python' if runner == 'uv' else 'poetry run python' if runner else 'python3'} "
                     "-m unittest discover -q")
    tool = "" if run == "python3 -m " else run
    if toml_has(pyproject, "tool.ruff") or (project / "ruff.toml").is_file() or (project / ".ruff.toml").is_file() \
            or mentions_dependency(pyproject + requirements, "ruff"):
        found.append(f"{tool}ruff check ." if tool else "python3 -m ruff check .")
    if toml_has(pyproject, "tool.mypy") or (project / "mypy.ini").is_file() or "[mypy]" in setup_cfg:
        found.append(f"{tool}mypy ." if tool else "python3 -m mypy .")
    if runner:
        notes.append(f"Python commands run through {runner}, because the project has its lock file")
    return found, notes


def node_checks(project):
    text = read(project / "package.json")
    if not text:
        return [], []
    try:
        scripts = (json.loads(text).get("scripts") or {})
    except (ValueError, AttributeError):
        return [], ["package.json isn't valid JSON, so its scripts were skipped"]
    if not isinstance(scripts, dict):
        scripts = {}
    if (project / "pnpm-lock.yaml").is_file():
        pm = "pnpm"
    elif (project / "yarn.lock").is_file():
        pm = "yarn"
    elif (project / "bun.lockb").is_file() or (project / "bun.lock").is_file():
        pm = "bun"
    else:
        pm = "npm"
    found = []
    test = scripts.get("test")
    if isinstance(test, str) and NPM_DEFAULT_TEST not in test:
        found.append(f"{pm} test" if pm != "bun" else "bun run test")
    for name in ("lint", "typecheck", "type-check", "check-types", "tsc"):
        if isinstance(scripts.get(name), str):
            found.append(f"{pm} run {name}")
    if (project / "tsconfig.json").is_file() and not any(n in scripts for n in ("typecheck", "type-check",
                                                                                "check-types", "tsc")):
        found.append("npx --no-install tsc --noEmit")
    return found, []


def rust_checks(project):
    if not (project / "Cargo.toml").is_file():
        return [], []
    return ["cargo test --quiet",
            "if cargo clippy --version >/dev/null 2>&1; then cargo clippy --quiet --all-targets -- -D warnings; fi",
            "if cargo fmt --version >/dev/null 2>&1; then cargo fmt --check; fi"], []


def go_checks(project):
    if not (project / "go.mod").is_file():
        return [], []
    return ["go vet ./...", "go test ./...", 'test -z "$(gofmt -l .)" || { gofmt -l .; exit 1; }'], []


def detect(project):
    """Returns (commands, notes) for the project at `project`."""
    project = Path(project)
    commands, notes = [], []
    for finder in (python_checks, node_checks, rust_checks, go_checks):
        found, extra = finder(project)
        commands += found
        notes += extra
    return commands, notes


def script(commands):
    lines = ["#!/usr/bin/env sh",
             "# safecracker quality gate. Runs every time code-writer finishes a task.",
             "# A non-zero exit sends the writer back with this script's output (up to 3 times by",
             '# default; "gate_max_attempts" in .safecracker/config.json changes it).',
             "# /safecracker:init wrote these from the project's files. Edit them freely: init never",
             "# overwrites a check.sh that isn't its placeholder.",
             "set -e",
             ""]
    for command in commands:
        lines += [f"echo {shell_quote('safecracker: ' + command)}", command, ""]
    return "\n".join(lines)


def shell_quote(text):
    return "'" + text.replace("'", "'\\''") + "'"


def is_placeholder(text):
    return PLACEHOLDER in text


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    commands, notes = detect(Path(args[0] if args else "."))
    print("\n".join(commands) if commands else "(nothing detected)")
    for note in notes:
        print(f"# {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
