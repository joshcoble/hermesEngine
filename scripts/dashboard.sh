#!/usr/bin/env bash
# Start the read-only agent-activity dashboard on http://127.0.0.1:7777 (localhost only).
#   scripts/dashboard.sh            # start and open the browser
#   scripts/dashboard.sh --no-open  # start only
#   JARVIS_DASH_PORT=8899 scripts/dashboard.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${JARVIS_DASH_PORT:-7777}"
URL="http://127.0.0.1:$PORT"

if curl -fsS -o /dev/null --max-time 1 "$URL/api/state" 2>/dev/null; then
  echo "Dashboard already running: $URL"
  [[ "${1:-}" == "--no-open" ]] || open "$URL"
  exit 0
fi
[[ "${1:-}" == "--no-open" ]] || (sleep 1 && open "$URL") &
exec python3 "$REPO/dashboard/server.py" --port "$PORT"
