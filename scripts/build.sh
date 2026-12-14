#!/usr/bin/env bash
# Build or test a registered project and print a SHORT summary (saves tokens).
#
#   build.sh <project> [build|test]
#
# Projects live in ~/hermesEngine/data/projects.conf (gitignored), one per line:
#   name|absolute repo path|expected branch|build command|test command (optional)
# DERIVED_DATA in a command is replaced with a per-project cache dir outside the repo.
# The full log goes to ~/hermesEngine/reviews/<project>-<stamp>-<mode>.log.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
CONF="$REPO/data/projects.conf"
NAME="${1:-}"; MODE="${2:-build}"
[[ -n "$NAME" ]] || { echo "usage: build.sh <project> [build|test]" >&2; exit 2; }
[[ "$MODE" == build || "$MODE" == test ]] || { echo "mode must be build or test" >&2; exit 2; }
[[ -f "$CONF" ]] || { echo "missing $CONF (copy templates/projects.example.conf)" >&2; exit 2; }

LINE="$(grep -v '^#' "$CONF" | grep -i "^${NAME}|" | head -1 || true)"
[[ -n "$LINE" ]] || { echo "unknown project '$NAME'; known: $(grep -v '^#' "$CONF" | cut -d'|' -f1 | tr '\n' ' ')" >&2; exit 2; }
IFS='|' read -r PNAME PDIR PBRANCH PBUILD PTEST <<<"$LINE"
CMD="$PBUILD"; [[ "$MODE" == test ]] && CMD="${PTEST:-}"
[[ -n "$CMD" ]] || { echo "no $MODE command configured for $PNAME" >&2; exit 2; }

# Use Xcode.app without changing xcode-select (which needs sudo)
[[ -d /Applications/Xcode.app ]] && export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
DD="$HOME/Library/Caches/hermesEngine-builds/$PNAME/DerivedData"
mkdir -p "$DD" "$REPO/reviews"
CMD="${CMD//DERIVED_DATA/$DD}"
LOG="$REPO/reviews/$PNAME-$(date +%Y%m%d-%H%M)-$MODE.log"

cd "$PDIR"
START=$(date +%s)
set +e
bash -c "$CMD" > "$LOG" 2>&1
RC=$?
set -e
SECS=$(( $(date +%s) - START ))

echo "PROJECT: $PNAME  BRANCH: $(git branch --show-current) (expected $PBRANCH)  MODE: $MODE"
echo "RESULT: $([[ $RC == 0 ]] && echo PASS || echo FAIL) (exit $RC, ${SECS}s)"
echo "ERRORS:";   grep -E "(^|: )error:" "$LOG" | sort -u | head -40 || true
echo "WARNINGS:"; grep -E "(^|: )warning:" "$LOG" | sort -u | head -40 || true
if [[ "$MODE" == test ]]; then
  echo "TESTS:"; grep -E "Executed [0-9]+ test|Test Suite .* (passed|failed)|\*\* TEST (SUCCEEDED|FAILED)|✘|failed \(" "$LOG" | tail -25 || true
fi
[[ $RC == 0 ]] || { echo "LAST LINES:"; tail -15 "$LOG"; }
echo "FULL LOG: $LOG"
