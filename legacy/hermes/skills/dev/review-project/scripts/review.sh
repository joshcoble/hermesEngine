#!/usr/bin/env bash
# Read-only project review via Claude Code headless (`claude -p`), on the user's
# existing Claude Code login (no API key). Hermes runs this and relays the result.
#
#   review.sh <project-name> [focus text]
#
# Projects are listed in ~/hermesEngine/data/projects.conf (gitignored), one per line:
#   name|absolute path|branch|build commands (run in the repo, separated by " && ")
#
# Safety: the build runs in this script (deterministic). Claude Code gets ONLY Read/Grep/Glob/Agent plus
# read-only git commands.
# --permission-mode dontAsk + --permission-prompts none deny everything else; Edit,
# Write and NotebookEdit are removed outright, for subagents too.
set -euo pipefail

REPO="$HOME/hermesEngine"
CONF="$REPO/data/projects.conf"
OUT_DIR="$REPO/reviews"            # gitignored
NAME="${1:-}"; FOCUS="${2:-}"
[[ -n "$NAME" ]] || { echo "usage: review.sh <project-name> [focus]" >&2; exit 2; }
[[ -f "$CONF" ]] || { echo "No $CONF yet (copy templates/projects.example.conf)." >&2; exit 2; }

LINE="$(grep -i "^${NAME}|" "$CONF" | head -1 || true)"
[[ -n "$LINE" ]] || { echo "Unknown project '$NAME'. Known: $(cut -d'|' -f1 "$CONF" | grep -v '^#' | tr '\n' ' ')" >&2; exit 2; }
IFS='|' read -r PNAME PDIR PBRANCH PBUILD <<<"$LINE"
[[ -d "$PDIR/.git" ]] || { echo "Not a git repo: $PDIR" >&2; exit 2; }
command -v claude >/dev/null || { echo "claude (Claude Code) not on PATH" >&2; exit 2; }

# Xcode, without touching xcode-select (which needs sudo)
if [[ -d /Applications/Xcode.app ]]; then
  export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
fi
# Persistent DerivedData outside the repo, so builds stay incremental and the repo stays clean
DD="$HOME/Library/Caches/hermesEngine-review/$PNAME/DerivedData"
mkdir -p "$DD" "$OUT_DIR"; chmod 700 "$OUT_DIR"

cd "$PDIR"
BRANCH_NOW="$(git branch --show-current)"
DIRTY_BEFORE="$(git status --porcelain)"
STAMP="$(date +%Y%m%d-%H%M)"
REPORT="$OUT_DIR/$PNAME-$STAMP.md"
RAW="$OUT_DIR/$PNAME-$STAMP.json"

BUILD_CMD="${PBUILD//DERIVED_DATA/$DD}"
BUILD_LOG="$OUT_DIR/$PNAME-$STAMP-build.log"

# Run the build here, deterministically, instead of inside a Claude subagent
# (subagent Bash permissions proved unreliable). Claude's build subagent reads the log.
echo "Building: $BUILD_CMD" > "$BUILD_LOG"
set +e
bash -c "$BUILD_CMD" >> "$BUILD_LOG" 2>&1
BUILD_RC=$?
set -e
echo "BUILD EXIT CODE: $BUILD_RC" >> "$BUILD_LOG"
# Keep only the useful lines for the prompt-side summary
BUILD_SUMMARY="$(grep -E "error:|warning:|BUILD (SUCCEEDED|FAILED)|\*\* BUILD|EXIT CODE" "$BUILD_LOG" | sort -u | head -60)"
[[ $BUILD_RC == 0 ]] && BUILD_STATUS=PASS || BUILD_STATUS=FAIL

read -r -d '' PROMPT <<EOF || true
You are reviewing the project in the current directory ($PNAME, branch $BRANCH_NOW; expected branch: $PBRANCH).
This is a READ-ONLY review. Do not edit, create, move or delete any file, and do not run git commands that change state. You don't have edit tools; don't try to work around that.
${FOCUS:+Extra focus from the user: $FOCUS}

Use the Agent tool to run THREE subagents in parallel, each with a self-contained brief (they know nothing else):
1. DEFINITION OF DONE: find the project's own definition of done and must-have lists (CLAUDE.md, README, docs/, PROGRESS.md and similar). Check the current code against each item. For each: met / not met / can't tell, with file:line evidence.
2. BUILD: the build has already been run for you ($BUILD_CMD); it exited $BUILD_RC ($BUILD_STATUS). Read the full log at $BUILD_LOG (Read/Grep only; do not re-run the build). Report the result, every error, and the warnings in the project's own code (ignore third-party/SDK warnings), each with file:line and the likely fix. Error/warning lines from the log:
$BUILD_SUMMARY
3. UI AND CODE QUALITY: review UI (SwiftUI views: layout, accessibility labels, dynamic type, dark mode, empty/error states) and code quality (architecture consistency, force unwraps, error handling, concurrency/Swift 6 issues, dead code, duplication). Cite file:line.

Then merge their findings into ONE prioritised fix list. Output ONLY this, plain text, no markdown headings or tables:
REVIEW: $PNAME ($BRANCH_NOW) - build: $BUILD_STATUS, warnings in our code: <n>
P1 (blocking: build errors, crashes, data loss, unmet must-haves)
1. <problem> - <file:line> - <one-line fix>
P2 (should fix: definition-of-done gaps, warnings, UX bugs)
...
P3 (nice to have)
...
Definition of done: <x of y met>
Keep it to the 15 most important items. No praise, no preamble.
EOF

set +e
claude -p "$PROMPT" \
  --permission-mode dontAsk \
  --permission-prompts none \
  --tools "Read,Grep,Glob,Bash,Agent" \
  --disallowedTools "Edit" "Write" "NotebookEdit" \
  --allowedTools "Read" "Grep" "Glob" "Agent" \
    "Bash(git status*)" "Bash(git log *)" "Bash(git diff *)" \
    "Bash(git show *)" "Bash(git branch --show-current)" \
  --max-turns 80 \
  --no-session-persistence \
  --output-format json > "$RAW" 2> "$RAW.err"
RC=$?
set -e

python3 - "$RAW" "$REPORT" <<'PY'
import json, sys
raw, report = sys.argv[1], sys.argv[2]
try:
    d = json.load(open(raw))
except Exception as e:
    print(f"REVIEW FAILED: could not parse Claude Code output ({e}). See {raw}.err"); sys.exit(0)
text = (d.get("result") or "").strip()
if d.get("is_error") or not text:
    text = f"REVIEW FAILED: {d.get('subtype') or 'no result'}. {text}".strip()
open(report, "w").write(text + "\n")
print(text)
PY

# Prove the review didn't change tracked files (generated, gitignored files are fine)
DIRTY_AFTER="$(git status --porcelain)"
if [[ "$DIRTY_AFTER" != "$DIRTY_BEFORE" ]]; then
  echo
  echo "WARNING: git status changed during the review:"
  diff <(echo "$DIRTY_BEFORE") <(echo "$DIRTY_AFTER") || true
fi
echo
echo "(full report: $REPORT; claude exit code $RC)"
