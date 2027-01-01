"""Copy the guard's scripts into plugins/safecracker-guard.

A plugin is copied into Claude Code's cache on its own, so the guard plugin can't use the
full plugin's scripts at runtime. Its copies are made here from scripts/, the only place
the guard is edited. tests/test_guard_plugin.py fails if they drift.

Usage: python tools/build_guard.py
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ("guard.py", "safecracker_common.py", "consult_memory.py", "frozen_tests.py", "run.sh")
TARGET = ROOT / "plugins" / "safecracker-guard" / "scripts"


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(ROOT / "scripts" / name, TARGET / name)
    for extra in TARGET.iterdir():
        if extra.is_file() and extra.name not in FILES:
            extra.unlink()
    print(f"copied {len(FILES)} files to {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
