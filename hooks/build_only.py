#!/usr/bin/env python3
"""PreToolUse hook for the build-checker subagent (and the /review-project skill).

Allows exactly one kind of Bash command, the build wrapper:
    ~/hermesEngine/scripts/build.sh <project> [build|test]
and denies every other Bash command. Non-Bash tools are left to normal permissions.
"""
import json
import os
import re
import sys

HOME = os.path.expanduser("~")
PATTERN = re.compile(
    r"^(bash\s+)?(~|\$HOME|" + re.escape(HOME) + r")/hermesEngine/scripts/build\.sh"
    r"\s+[A-Za-z0-9_-]+(\s+(build|test))?\s*$")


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
    if data.get("tool_name") != "Bash":
        sys.exit(0)
    cmd = ((data.get("tool_input") or {}).get("command") or "").strip()
    if PATTERN.match(cmd):
        decide("allow", "build wrapper is allow-listed")
    decide("deny", "Only `~/hermesEngine/scripts/build.sh <project> [build|test]` may run here.")


if __name__ == "__main__":
    main()
