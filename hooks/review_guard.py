#!/usr/bin/env python3
"""PreToolUse hook for the /review-project skill: the review must not edit code.

- Edit/Write/MultiEdit/NotebookEdit: allowed (no prompt) only for ~/hermesEngine/reviews/*.md,
  denied everywhere else.
- Bash: allowed only for the build wrapper, `date`, and read-only git (status/log/branch/
  rev-parse/diff --stat/show --stat); everything else is denied.
"""
import json
import os
import re
import sys

HOME = os.path.expanduser("~")
REVIEWS = os.path.realpath(os.path.join(HOME, "hermesEngine", "reviews"))
BUILD = re.compile(r"^(bash\s+)?(~|\$HOME|" + re.escape(HOME) +
                   r")/hermesEngine/scripts/build\.sh\s+[A-Za-z0-9_-]+(\s+(build|test))?\s*$")
SAFE_BASH = re.compile(
    r"^(date( [+\"'%A-Za-z0-9:_-]+)?|git( -C \S+)? (status( --short| -s)?|log( --oneline)?( -n ?\d+| -\d+)?|"
    r"branch --show-current|rev-parse( --short)? HEAD|diff --stat|show --stat( HEAD)?))\s*$")


def decide(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason}}))
    sys.exit(0)


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    tool = data.get("tool_name") or ""
    tin = data.get("tool_input") or {}

    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = tin.get("file_path") or tin.get("notebook_path") or ""
        real = os.path.realpath(os.path.expanduser(path))
        if real.startswith(REVIEWS + os.sep) and real.endswith(".md"):
            decide("allow", "review report")
        decide("deny", "/review-project is read-only: it may only write reports to ~/hermesEngine/reviews/.")

    if tool == "Bash":
        cmd = (tin.get("command") or "").strip()
        if BUILD.match(cmd) or SAFE_BASH.match(cmd):
            decide("allow", "allow-listed read-only command")
        decide("deny", "/review-project is read-only: only the build wrapper, date and read-only git may run.")

    sys.exit(0)


if __name__ == "__main__":
    main()
