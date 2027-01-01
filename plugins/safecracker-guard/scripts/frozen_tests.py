"""Acceptance tests that are written first and then frozen, so the writer can't weaken them.

The flow, per task branch:
1. The Planner starts a writer whose prompt begins with TESTS_MARKER. That run writes only the
   acceptance tests. The guard opens the branch's frozen files to it.
2. When it finishes, the stop hook freezes the test files it changed: their paths and hashes go
   in .safecracker/state/frozen-tests.json. The Planner confirms they fail and commits them.
3. A new writer implements the task. The guard blocks its Write and Edit calls on frozen files,
   and the test gate compares their hashes before running check.sh, which also catches changes
   made through the shell.
A frozen test only changes through another tests-only run, which the journal records.
"""

import hashlib
import json
import re
import subprocess
from pathlib import Path

from safecracker_common import STATE_DIR

TESTS_MARKER = "Acceptance tests only."
STATE_FILE = "frozen-tests.json"
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|specs)/|(^|/)test_[^/]+$|_test\.[^/]+$|[._](test|spec)\.[^/]+$")


def is_test_path(path):
    return TEST_PATH.search(path.replace("\\", "/")) is not None


def _path(dc_dir):
    return Path(dc_dir) / STATE_DIR / STATE_FILE


def load(dc_dir):
    try:
        data = json.loads(_path(dc_dir).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(dc_dir, data):
    path = _path(dc_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


def record(dc_dir, branch):
    entry = load(dc_dir).get(branch or "")
    return entry if isinstance(entry, dict) else {}


def sha(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def changed_files(project):
    """Files changed since HEAD, and new files git doesn't ignore, relative to the project."""
    names = []
    for args in (["diff", "--name-only", "HEAD"], ["ls-files", "--others", "--exclude-standard"]):
        try:
            out = subprocess.run(["git", *args], cwd=project, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            continue
        if out.returncode == 0:
            names += [n.strip() for n in out.stdout.splitlines() if n.strip()]
    return sorted({n for n in names if not n.startswith(".safecracker/")})


def set_open(dc_dir, branch, is_open):
    """Open a branch's frozen files to a tests-only run, or close them when implementation starts."""
    if not branch:
        return
    data = load(dc_dir)
    entry = data.get(branch) if isinstance(data.get(branch), dict) else {}
    if entry.get("open") == is_open or (not entry and not is_open):
        return
    entry["open"] = is_open
    data[branch] = entry
    save(dc_dir, data)


def freeze(dc_dir, project, branch, agent_id):
    """After a tests-only run: freeze the test files it changed. Returns (frozen, not_tests)."""
    changed = [p for p in changed_files(project) if (Path(project) / p).is_file()]
    tests = [p for p in changed if is_test_path(p)]
    data = load(dc_dir)
    entry = data.get(branch) if isinstance(data.get(branch), dict) else {}
    files = entry.get("files") if isinstance(entry.get("files"), dict) else {}
    for p in tests:
        files[p] = sha(Path(project) / p)
    writers = [w for w in entry.get("tests_writers", []) if isinstance(w, str)]
    if agent_id and agent_id not in writers:
        writers.append(agent_id)
    data[branch] = {"files": files, "tests_writers": writers, "open": False}
    save(dc_dir, data)
    return tests, [p for p in changed if p not in tests]


def problems(dc_dir, project, branch):
    """Frozen files on this branch that were changed or deleted since they were frozen."""
    files = record(dc_dir, branch).get("files") or {}
    out = []
    for p, digest in sorted(files.items()):
        now = sha(Path(project) / p)
        if now is None:
            out.append(f"{p} (deleted)")
        elif now != digest:
            out.append(p)
    return out


def blocks_edit(dc_dir, project, branch, path, agent_id):
    """The guard's check: is this a frozen file the current writer may not edit?"""
    entry = record(dc_dir, branch)
    files = entry.get("files") or {}
    if not files or entry.get("open") or (agent_id and agent_id in entry.get("tests_writers", [])):
        return False
    try:
        rel = Path(path).resolve().relative_to(Path(project).resolve()).as_posix()
    except (ValueError, OSError):
        return False
    return rel in files
