#!/usr/bin/env bash
# Copy each profile's live memory (agent-maintained USER.md / MEMORY.md) into
# data/memory-backup/<profile>/ (gitignored). Memory can't be symlinked into the repo:
# Hermes writes it atomically and refuses to follow symlinks.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"; ROOT="${HERMES_ROOT:-$HOME/.hermes}"
for p in default sales dev; do
  h="$ROOT"; [[ $p == default ]] || h="$ROOT/profiles/$p"
  d="$REPO/data/memory-backup/$p"; mkdir -p "$d"
  for f in USER.md MEMORY.md; do [[ -f "$h/memories/$f" ]] && cp "$h/memories/$f" "$d/$f"; done
  echo "backed up $p -> $d"
done
