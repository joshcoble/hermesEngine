#!/usr/bin/env python3
"""Collect the raw inputs for the daily brief (stdlib only, read-only).

Used as the daily-brief cron job's pre-run --script: its stdout is injected
into the agent's prompt, so the model doesn't have to fetch anything itself.
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path.home() / "hermesEngine"
PRIORITIES = REPO / "data" / "priorities.md"
LEADS = REPO / "scripts" / "leads.py"

now = datetime.now(ZoneInfo("Australia/Sydney"))
print(f"TODAY: {now:%a} {now.day} {now:%b %Y} ({now:%Y-%m-%d}), Australia/Sydney")
print()
print("PRIORITIES FILE (~/hermesEngine/data/priorities.md):")
print(PRIORITIES.read_text(encoding="utf-8").strip() if PRIORITIES.exists() else "(missing)")
print()
print("LEADS DUE (leads.py due --limit 3):")
r = subprocess.run([sys.executable, str(LEADS), "due", "--limit", "3"],
                   capture_output=True, text=True)
print((r.stdout or r.stderr).strip() or "(none)")
