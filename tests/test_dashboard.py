#!/usr/bin/env python3
"""Replay synthetic hook events through the dashboard's state builder.
Run: python3 tests/test_dashboard.py"""
import json
import os
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "dashboard"))
import server  # noqa: E402

T0 = time.time() - 60


def ev(dt, event, agent="main", agent_id="", **kw):
    return {"ts": T0 + dt, "session": "s1", "event": event, "agent": agent, "agent_id": agent_id, **kw}


SUBS = [("dod-reviewer", "a1"), ("build-checker", "a2"), ("ui-reviewer", "a3"), ("security-reviewer", "a4")]


def replay(events):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "events.jsonl")
        with open(path, "w") as f:
            f.write("\n".join(json.dumps(e) for e in events) + "\nnot json\n")
        server.LOGS = [path]
        server.REVIEWS = d
        return server.build_state()["sessions"][0]


def agents(s):
    return {a["name"]: a for a in s["agents"]}


def check(cond, msg):
    if not cond:
        print("FAIL", msg)
        sys.exit(1)


# Phase 1: headless run, main turn stops while background reviewers keep working
base = [ev(0, "SessionStart", cwd="~/code/app", source="startup"),
        ev(1, "UserPromptSubmit", command="/review-project app"),
        ev(2, "PreToolUse", tool="Bash", summary="git status", tool_use_id="m1"),
        ev(3, "PostToolUse", tool="Bash", summary="git status", tool_use_id="m1")]
for i, (name, aid) in enumerate(SUBS):
    base += [ev(4 + i * 0.1, "SubagentStart", name, aid),
             ev(5 + i * 0.1, "PreToolUse", name, aid, tool="Grep", summary="~/code/app", tool_use_id=f"t{i}")]
base.append(ev(6, "Stop"))
s = replay(base)
a = agents(s)
check(set(a) == {"main"} | {n for n, _ in SUBS}, "all 4 subagents + main present")
check(all(a[n]["status"] == "running" for n, _ in SUBS), "subagents running after main Stop")
check(s["status"] == "running", "run still running while subagents work")
check(a["dod-reviewer"]["current"] == "Grep ~/code/app", "current action shown")
check(a["dod-reviewer"]["tools"] == 1, "tool count")

# Phase 2: one reviewer fails (empty result), others finish, main resumes and writes the report
more = [ev(10, "SubagentStop", "dod-reviewer", "a1", empty_result=False),
        ev(11, "SubagentStop", "build-checker", "a2", empty_result=False),
        ev(12, "SubagentStop", "ui-reviewer", "a3", empty_result=True),
        ev(13, "PostToolUseFailure", "security-reviewer", "a4", tool="Read", summary="x", tool_use_id="f1", failed=True),
        ev(14, "SubagentStop", "security-reviewer", "a4", empty_result=False),
        ev(15, "PreToolUse", tool="Write", summary="~/hermesEngine/reviews/app-2026-12-15.md", tool_use_id="m2")]
s = replay(base + more)
a = agents(s)
check(a["main"]["status"] == "running", "main resumes after Stop")
check(s["status"] == "running", "run running again")
check(a["ui-reviewer"]["status"] == "failed", "empty result marks failure")
check(a["dod-reviewer"]["status"] == "done", "done")
check(a["security-reviewer"]["failures"] == 1, "failed tool call counted")

# Phase 3: report written, turn and session end
end = [ev(16, "PostToolUse", tool="Write", summary="~/hermesEngine/reviews/app-2026-12-15.md", tool_use_id="m2"),
       ev(17, "Stop"), ev(18, "SessionEnd", reason="other")]
s = replay(base + more + end)
check(s["status"] == "ended", "session ended")
check(s["reports"] == ["app-2026-12-15.md"], "report linked to run")
check(agents(s)["main"]["status"] == "done", "main done")
check(s["project"] == "app", "project from cwd")
print("dashboard state tests pass")
