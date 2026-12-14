#!/usr/bin/env bash
# Install this repo's Claude Code agents, skills and hooks at user level. Safe to re-run.
#   - agents/*.md        -> symlinked into ~/.claude/agents/
#   - skills/<name>/     -> symlinked into ~/.claude/skills/<name>
#   - hooks/guard.py     -> PreToolUse hook merged into ~/.claude/settings.json
#     (existing keys such as "attribution" are kept; a backup is written first)
# Existing real files are moved aside to *.bak-<timestamp>, never deleted.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
CLAUDE="$HOME/.claude"
STAMP="$(date +%Y%m%d-%H%M%S)"

link() { # link <source> <dest>
  local src="$1" dst="$2"
  if [[ -L "$dst" ]]; then
    [[ "$(readlink "$dst")" == "$src" ]] && return 0
    mv "$dst" "$dst.bak-$STAMP"
  elif [[ -e "$dst" ]]; then
    mv "$dst" "$dst.bak-$STAMP"; echo "  backed up $dst"
  fi
  ln -s "$src" "$dst"; echo "  linked $dst"
}

mkdir -p "$CLAUDE/agents" "$CLAUDE/skills"
echo "agents:"; for f in "$REPO"/agents/*.md; do link "$f" "$CLAUDE/agents/$(basename "$f")"; done
echo "skills:"; for d in "$REPO"/skills/*/; do d="${d%/}"; link "$d" "$CLAUDE/skills/$(basename "$d")"; done
chmod +x "$REPO"/hooks/*.py "$REPO"/scripts/*.sh

mkdir -p "$REPO/data" "$REPO/reviews"
[[ -f "$REPO/data/projects.conf" ]] || { cp "$REPO/templates/projects.example.conf" "$REPO/data/projects.conf"; echo "created data/projects.conf: edit the paths"; }

echo "settings:"
SETTINGS="$CLAUDE/settings.json"
[[ -f "$SETTINGS" ]] || echo '{}' > "$SETTINGS"
cp "$SETTINGS" "$SETTINGS.bak-$STAMP"
python3 - "$SETTINGS" "$REPO" <<'PY'
import json, sys
path, repo = sys.argv[1], sys.argv[2]
with open(path) as f:
    s = json.load(f)
cmd = f"python3 {repo}/hooks/guard.py"
entry = {"matcher": "^(Bash|mcp__.*)$",
         "hooks": [{"type": "command", "command": cmd, "timeout": 10}]}
pre = s.setdefault("hooks", {}).setdefault("PreToolUse", [])
# replace any earlier copy of our hook, keep everyone else's
pre[:] = [e for e in pre if not any("hooks/guard.py" in h.get("command", "") for h in e.get("hooks", []))]
pre.append(entry)
# Activity logger for the dashboard: one entry per event, after any existing hooks.
# Tool events run async (never slow a tool call); lifecycle events run sync with a short
# timeout so `claude -p` doesn't drop them at teardown. The `|| true` keeps every exit at 0.
log_cmd = f"python3 {repo}/hooks/log_event.py 2>/dev/null || true"
events = {"SessionStart": False, "UserPromptSubmit": False, "PreToolUse": True, "PostToolUse": True,
          "PostToolUseFailure": True, "SubagentStart": False, "SubagentStop": False, "Stop": False,
          "StopFailure": False, "SessionEnd": False}
hooks = s["hooks"]
for ev, is_async in events.items():
    lst = hooks.setdefault(ev, [])
    lst[:] = [e for e in lst if not any("hooks/log_event.py" in h.get("command", "") for h in e.get("hooks", []))]
    h = {"type": "command", "command": log_cmd, "timeout": 5}
    if is_async:
        h["async"] = True
    entry = {"hooks": [h]}
    if ev in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
        entry["matcher"] = "*"
    lst.append(entry)
# never attribute commits/PRs to Claude (keep any values already there)
s.setdefault("attribution", {"commit": "", "pr": "", "sessionUrl": False})
with open(path + ".tmp", "w") as f:
    json.dump(s, f, indent=2); f.write("\n")
import os; os.replace(path + ".tmp", path)
print("  guard + activity-logger hooks installed; keys kept:", ", ".join(k for k in s if k != "hooks"))
PY
echo "done. Backup: $SETTINGS.bak-$STAMP"
