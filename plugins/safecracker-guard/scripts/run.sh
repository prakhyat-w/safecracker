#!/bin/sh
# Runs one of safecracker's Python scripts with the first Python 3.10+ it finds:
# $SAFECRACKER_PYTHON, then python3, python, and the Windows launcher `py -3`.
# Each candidate is actually run, so the Microsoft Store's python3 stub doesn't count.
#
# Usage: sh run.sh [--fail-closed] SCRIPT.py [ARGS...]
# --fail-closed exits 2 when no Python is found, which blocks the tool call. Guards
# use it so a missing Python stops the action instead of silently skipping the check.

missing=1
if [ "$1" = "--fail-closed" ]; then
  missing=2
  shift
fi
# The script's folder. On Windows the path can use \ as well as /, so cut at whichever
# separator comes last.
a=${0%/*}; [ "$a" = "$0" ] && a=
b=${0%\\*}; [ "$b" = "$0" ] && b=
if [ ${#a} -ge ${#b} ]; then dir=$a; else dir=$b; fi
[ -n "$dir" ] || dir=.
script="$dir/$1"
shift

ok() {
  "$@" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1
}

if [ -n "${SAFECRACKER_PYTHON:-}" ] && ok "$SAFECRACKER_PYTHON"; then
  exec "$SAFECRACKER_PYTHON" "$script" "$@"
fi
if [ -n "${DEVCREW_PYTHON:-}" ] && ok "$DEVCREW_PYTHON"; then  # the name before the rename
  exec "$DEVCREW_PYTHON" "$script" "$@"
fi
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1 && ok "$py"; then
    exec "$py" "$script" "$@"
  fi
done
if command -v py >/dev/null 2>&1 && ok py -3; then
  exec py -3 "$script" "$@"
fi

echo "safecracker: needs Python 3.10 or newer and couldn't find it (tried \$SAFECRACKER_PYTHON, python3, python, py -3). Install Python, or set SAFECRACKER_PYTHON to its full path." >&2
exit "$missing"
