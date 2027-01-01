"""Set up the current repository for safecracker. Safe to run more than once.

- .safecracker/check.sh       quality gate (from the template, if missing)
- .safecracker/config.json    safecracker's settings, with the defaults (if missing)
- CLAUDE.md              project notes (from the template, if missing)
- docs/OWNER.md          your goals and constraints, for the consultant (if missing)
- .claude/settings.json  "agent": "safecracker:coordinator", so new sessions start as the coordinator
- .gitignore             ignores safecracker's local run log, journal, state and consultant memory

A project set up when this plugin was called devcrew has a .devcrew/ folder. init moves it to
.safecracker/, with its journal, run log, settings and the consultant's memory, and updates the
agent in .claude/settings.json and the lines in .gitignore.
"""

import json
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import detect_checks
from safecracker_common import load_config, read_config_file

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
AGENT = "safecracker:coordinator"
LEGACY_DIR = ".devcrew"
LEGACY_AGENT = "devcrew:coordinator"
IGNORE_LINES = [".safecracker/state/", ".safecracker/runs.jsonl", ".safecracker/journal.md", ".safecracker/consultant/"]


def copy_if_missing(src, dest, done):
    if dest.exists():
        done.append(f"kept existing {dest.name}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    done.append(f"created {dest}")


def write_check(project, check, done):
    """Write .safecracker/check.sh from the project's own test and lint commands.

    A missing check.sh, or one that's still the placeholder, gets the detected commands (or the
    placeholder when nothing is found). One the owner has written is never touched; init only says
    what it would use.
    """
    commands, notes = detect_checks.detect(project)
    existing = check.read_text(encoding="utf-8", errors="replace") if check.is_file() else None
    if existing is not None and not detect_checks.is_placeholder(existing):
        done.append("kept existing check.sh")
        if commands:
            done.append("detected " + "; ".join(f"`{c}`" for c in commands)
                        + ". Your check.sh wasn't changed: add any of these it's missing")
        return
    check.parent.mkdir(parents=True, exist_ok=True)
    if not commands:
        if existing is None:
            shutil.copyfile(TEMPLATES / "check.sh", check)
            done.append(f"created {check}: no tests or linters found, so it's a placeholder. "
                        "Put your checks in it: the test gate runs it after every change")
        else:
            done.append("check.sh is still the placeholder, and no tests or linters were found to put in it")
        return
    check.write_text(detect_checks.script(commands), encoding="utf-8")
    done.append(f"{'created' if existing is None else 'replaced the placeholder in'} {check} with: "
                + "; ".join(f"`{c}`" for c in commands)
                + ". Run `sh .safecracker/check.sh` once to confirm it passes, and edit it if something's off")
    done += [f"note: {n}" for n in notes]


def set_default_agent(project, done):
    path = project / ".claude" / "settings.json"
    settings = {}
    if path.is_file():
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            settings = None
        if not isinstance(settings, dict):
            done.append(f"skipped {path}: not a JSON object. Add \"agent\": \"{AGENT}\" yourself")
            return
    if settings.get("agent") == LEGACY_AGENT:
        settings["agent"] = AGENT
        path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        done.append(f"changed \"agent\" in {path} from {LEGACY_AGENT} to {AGENT}")
        return
    if settings.get("agent") == AGENT:
        done.append(f"{path} already starts sessions as {AGENT}")
        return
    if settings.get("agent"):
        done.append(f"left {path} alone: it already sets agent to {settings['agent']!r}")
        return
    settings["agent"] = AGENT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    done.append(f"set \"agent\": \"{AGENT}\" in {path}")


def set_compact_window(project, done):
    """Write the compact_window setting into .claude/settings.json as Claude Code's autoCompactWindow.

    A window the owner set in settings.json themselves is kept, unless config.json sets compact_window.
    """
    dc_dir = project / ".safecracker"
    config, _ = load_config(dc_dir)
    data, _ = read_config_file(dc_dir)
    chosen = isinstance(data, dict) and "compact_window" in data
    path = project / ".claude" / "settings.json"
    try:
        settings = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except json.JSONDecodeError:
        settings = None
    if not isinstance(settings, dict):
        done.append(f"skipped the compact window: {path} isn't a JSON object")
        return
    window = config["compact_window"]
    current = settings.get("autoCompactWindow")
    if current == window:
        return
    if current is not None and not chosen:
        done.append(f"left \"autoCompactWindow\": {current} in {path} alone. Set compact_window in "
                    ".safecracker/config.json to have SafeCracker manage it")
        return
    settings["autoCompactWindow"] = window
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    done.append(f"set \"autoCompactWindow\": {window} in {path}, so sessions compact at {window // 1000}K tokens "
                "instead of about 367K")


def migrate_legacy(project, done):
    """Move a devcrew-era .devcrew/ folder to .safecracker/, keeping everything in it."""
    old, new = project / LEGACY_DIR, project / ".safecracker"
    if not old.is_dir():
        return
    if new.exists():
        done.append(f"warning: both {LEGACY_DIR}/ and .safecracker/ exist; left {LEGACY_DIR}/ alone. "
                    "Move anything you need from it, then delete it")
        return
    old.rename(new)
    done.append(f"moved {LEGACY_DIR}/ to .safecracker/ (journal, run log, settings and consultant memory kept). "
                "Commit the move")
    check = new / "check.sh"
    if check.is_file() and LEGACY_DIR in check.read_text(encoding="utf-8", errors="replace"):
        done.append(f"warning: .safecracker/check.sh still mentions {LEGACY_DIR}/; update those paths")
    path = project / ".gitignore"
    if path.is_file():
        lines = path.read_text(encoding="utf-8").splitlines()
        renamed = ["# safecracker" if line.strip() == "# devcrew"
                   else ".safecracker/" + line[len(LEGACY_DIR) + 1:] if line.startswith(LEGACY_DIR + "/")
                   else line for line in lines]
        if renamed != lines:
            path.write_text("\n".join(renamed) + "\n", encoding="utf-8")
            done.append(f"updated the {LEGACY_DIR}/ lines in .gitignore")


def update_gitignore(project, done):
    path = project / ".gitignore"
    existing = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    missing = [line for line in IGNORE_LINES if line not in existing]
    if missing:
        with open(path, "a", encoding="utf-8") as f:
            if existing and existing[-1].strip():
                f.write("\n")
            f.write("# safecracker\n" + "\n".join(missing) + "\n")
        done.append(f"added {', '.join(missing)} to .gitignore")


def warn_if_tracked(project, done):
    """Ignoring a path doesn't untrack it. A tracked memory gets swapped or deleted on branch switches."""
    try:
        out = subprocess.run(["git", "ls-files", "--", *IGNORE_LINES], cwd=project, capture_output=True,
                             text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return
    tracked = sorted({line.split("/")[0] + "/" + line.split("/")[1] if line.count("/") > 1 else line
                      for line in out.stdout.splitlines() if line.strip()}) if out.returncode == 0 else []
    if tracked:
        done.append("warning: git tracks " + ", ".join(tracked) + ", which should stay local. Back it up, then "
                    "run `git rm -r --cached " + " ".join(tracked) + "` and commit, on main and on each open "
                    "branch. The files stay on disk.")


def main(argv=None):
    project = Path((argv or sys.argv[1:] or ["."])[0]).resolve()
    done = []
    migrate_legacy(project, done)
    check = project / ".safecracker" / "check.sh"
    write_check(project, check, done)
    check.chmod(check.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    copy_if_missing(TEMPLATES / "config.json", project / ".safecracker" / "config.json", done)
    copy_if_missing(TEMPLATES / "CLAUDE.md", project / "CLAUDE.md", done)
    copy_if_missing(TEMPLATES / "OWNER.md", project / "docs" / "OWNER.md", done)
    set_default_agent(project, done)
    set_compact_window(project, done)
    update_gitignore(project, done)
    warn_if_tracked(project, done)
    _, warnings = load_config(project / ".safecracker")
    done += [f"warning: {w}" for w in warnings]
    print("safecracker init:\n" + "\n".join(f"- {line}" for line in done))
    return 0


if __name__ == "__main__":
    sys.exit(main())
