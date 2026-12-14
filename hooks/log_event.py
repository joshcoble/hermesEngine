#!/usr/bin/env python3
"""Activity logger hook: appends ONE short JSON line per Claude Code hook event to
~/hermesEngine/data/events.jsonl, for the dashboard (scripts/dashboard.sh).

Privacy: logs metadata only (event, agent, tool name, a short summary such as a file
path or a command's program name). Never file contents, prompts, command arguments,
tool output, tokens or secrets.

Safety: never blocks or breaks a session. All errors are swallowed, there's no stdout
(so no hook decision), it always exits 0, and it makes no network calls.
Rotation: when the log passes MAX_BYTES it's renamed to events.1.jsonl (one old copy kept).
"""
import json
import os
import re
import sys
import time

HOME = os.path.expanduser("~")
DATA = os.path.join(HOME, "hermesEngine", "data")
LOG = os.path.join(DATA, "events.jsonl")
OLD = os.path.join(DATA, "events.1.jsonl")
MAX_BYTES = 4 * 1024 * 1024
WORD = re.compile(r"^[A-Za-z][A-Za-z0-9._-]{0,24}$")
# programs whose first argument is a subcommand worth showing ("git status", "gh pr")
SUBCMD = {"git", "gh", "xcodebuild", "xcodegen", "xcrun", "swift", "npm", "pnpm", "yarn",
          "pip", "pip3", "brew", "docker", "claude", "hermes", "make", "cargo", "go", "launchctl"}
WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "time", "timeout", "caffeinate", "bash", "sh", "zsh"}


def short_path(p):
    p = str(p or "")
    if p.startswith(HOME):
        p = "~" + p[len(HOME):]
    return p[-90:] if len(p) > 90 else p


def bash_summary(cmd):
    """Program name (+ subcommand) of each part of the command line, never the arguments."""
    progs = []
    for part in re.split(r"&&|\|\||[;|\n]", cmd or ""):
        words = [w for w in part.strip().split() if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w)]
        while words and os.path.basename(words[0]) in WRAPPERS and len(words) > 1:
            words = words[1:]
            while words and (words[0].startswith("-") or words[0].isdigit()):
                words = words[1:]
        if not words:
            continue
        prog = os.path.basename(words[0].strip("'\"()"))
        if not WORD.match(prog):
            prog = "script" if "/" in words[0] else "cmd"
        args, rest = words[1:], []
        while args:  # skip options, including "-C <dir>" / "-c <k=v>" pairs (git, make)
            w = args.pop(0)
            if w in ("-C", "-c", "--git-dir", "--work-tree"):
                args = args[1:]
            elif not w.startswith("-"):
                rest.append(w)
        if prog in SUBCMD and rest and WORD.match(rest[0]):
            prog += " " + rest[0]
        elif prog.endswith(".sh") or prog.endswith(".py"):
            prog = os.path.basename(words[0])  # e.g. build.sh: our own scripts, not args
        progs.append(prog)
        if len(progs) == 4:
            break
    return " · ".join(progs)[:80]


def tool_summary(tool, tin):
    if not isinstance(tin, dict):
        return ""
    if tool == "Bash":
        return bash_summary(tin.get("command"))
    if tool in ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit"):
        return short_path(tin.get("file_path") or tin.get("notebook_path"))
    if tool in ("Grep", "Glob"):
        # Glob patterns are file-name patterns; Grep patterns may hold anything, so log the path only
        where = short_path(tin.get("path") or "")
        return (str(tin.get("pattern", ""))[:50] + (" in " + where if where else "")) if tool == "Glob" else where
    if tool in ("Agent", "Task"):
        sub = str(tin.get("subagent_type") or "general")[:40]
        desc = str(tin.get("description") or "")[:50]
        return f"{sub}: {desc}" if desc else sub
    if tool == "Skill":
        return str(tin.get("skill") or tin.get("name") or "")[:50]
    if tool in ("WebFetch", "WebSearch"):
        url = str(tin.get("url") or "")
        m = re.match(r"^https?://([^/:?#]+)", url)
        return m.group(1) if m else ("search" if tool == "WebSearch" else "")
    return ""


def build(data):
    ev = data.get("hook_event_name") or ""
    out = {
        "ts": round(time.time(), 3),
        "session": str(data.get("session_id") or "")[:64],
        "event": ev,
        "agent": str(data.get("agent_type") or "main")[:40],
        "agent_id": str(data.get("agent_id") or "")[:64],
    }
    cwd = data.get("cwd")
    if ev in ("SessionStart", "UserPromptSubmit", "SubagentStart") and cwd:
        out["cwd"] = short_path(cwd)
    tool = data.get("tool_name")
    if tool:
        out["tool"] = str(tool)[:80]
        out["summary"] = tool_summary(tool, data.get("tool_input"))
        if data.get("tool_use_id"):
            out["tool_use_id"] = str(data["tool_use_id"])[:64]
    if ev == "UserPromptSubmit":
        # Never log the prompt; only the slash command name and its first argument (project)
        words = str(data.get("prompt") or "").strip().split()
        if words and words[0].startswith("/") and WORD.match(words[0][1:]):
            out["command"] = words[0] + (" " + words[1] if len(words) > 1 and WORD.match(words[1]) else "")
    if ev == "SessionStart":
        out["source"] = str(data.get("source") or "")[:20]
    if ev == "SessionEnd":
        out["reason"] = str(data.get("reason") or "")[:30]
    if ev == "PostToolUseFailure":
        out["failed"] = True
        if data.get("is_interrupt"):
            out["interrupted"] = True
    if ev == "SubagentStop":
        # No documented success flag: an empty final message is treated as a failure.
        out["empty_result"] = not str(data.get("last_assistant_message") or "").strip()
    if ev == "StopFailure":
        out["error"] = str(data.get("error") or "unknown")[:30]   # documented enum, e.g. rate_limit
    if ev == "PostToolUse" and tool in ("Agent", "Task"):
        resp = data.get("tool_response")
        status = resp.get("status") if isinstance(resp, dict) else None
        if status:
            out["status"] = str(status)[:20]
    return out


def append(line):
    os.makedirs(DATA, exist_ok=True)
    try:
        if os.path.getsize(LOG) > MAX_BYTES:
            os.replace(LOG, OLD)  # atomic; a racing writer just starts the new file
    except OSError:
        pass
    fd = os.open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, (line + "\n").encode())  # one write on O_APPEND: lines don't interleave
    finally:
        os.close(fd)


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
        if isinstance(data, dict):
            append(json.dumps(build(data), separators=(",", ":"), ensure_ascii=False))
    except BaseException:
        pass
    os._exit(0)


if __name__ == "__main__":
    main()
