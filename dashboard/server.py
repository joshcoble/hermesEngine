#!/usr/bin/env python3
"""Read-only live dashboard for the Claude Code agent system.

Serves on 127.0.0.1 only. GET-only. No writes anywhere. Stdlib only.
    /                 the page (dashboard/index.html)
    /api/state        current state as JSON
    /api/stream       Server-Sent Events: state pushed whenever events.jsonl changes
    /reviews/<file>   a review report (*.md) from ~/hermesEngine/reviews, as plain text
"""
import argparse
import glob
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "data")
LOGS = [os.path.join(DATA, "events.1.jsonl"), os.path.join(DATA, "events.jsonl")]
REVIEWS = os.path.join(REPO, "reviews")
PAGE = os.path.join(REPO, "dashboard", "index.html")
AGENT_DIRS = [os.path.join(REPO, "agents"), os.path.expanduser("~/.claude/agents")]
REPORT_NAME = re.compile(r"^[A-Za-z0-9._-]+\.md$")
STALE_SECS = 15 * 60          # a session with no events for this long is shown as idle
MAX_SESSIONS = 30
TIMELINE = 250


# ---------------------------------------------------------------- state from the log
def read_events():
    events = []
    for path in LOGS:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        events.append(json.loads(line))
                    except ValueError:
                        continue
        except OSError:
            continue
    events.sort(key=lambda e: e.get("ts", 0))
    return events


def agent_models():
    models = {}
    for d in AGENT_DIRS:
        for p in glob.glob(os.path.join(d, "*.md")):
            try:
                head = open(p, encoding="utf-8").read(2000)
            except OSError:
                continue
            n = re.search(r"^name:\s*(\S+)", head, re.M)
            m = re.search(r"^model:\s*(\S+)", head, re.M)
            if n and m:
                models.setdefault(n.group(1), m.group(1))
    return models


def reports():
    out = []
    for p in sorted(glob.glob(os.path.join(REVIEWS, "*.md")), key=os.path.getmtime, reverse=True)[:40]:
        name = os.path.basename(p)
        summary = ""
        try:
            with open(p, encoding="utf-8") as f:
                for line in f.readlines()[:4]:
                    if line.startswith(("Build:", "Build ")) or "Findings" in line:
                        summary = line.strip()[:160]
                        break
        except OSError:
            pass
        out.append({"name": name, "mtime": os.path.getmtime(p), "summary": summary,
                    "project": name.split("-")[0]})
    return out


def new_agent(name, agent_id, ts):
    return {"name": name, "id": agent_id, "status": "running", "start": ts, "end": None,
            "last": ts, "tools": 0, "failures": 0, "action": "", "pending": {}}


def build_state():
    events = read_events()
    now = time.time()
    sessions = {}
    order = []
    for e in events:
        sid = e.get("session") or "?"
        ts = e.get("ts", now)
        ev = e.get("event", "")
        s = sessions.get(sid)
        if s is None:
            s = sessions[sid] = {"id": sid, "start": ts, "last": ts, "end": None, "cwd": "",
                                 "command": "", "status": "running", "agents": {}, "timeline": [],
                                 "reports": []}
            s["agents"]["main"] = new_agent("main", "", ts)
            order.append(sid)
        s["last"] = ts
        if e.get("cwd") and not s["cwd"]:
            s["cwd"] = e["cwd"]
        key = e.get("agent_id") or "main"
        a = s["agents"].get(key)
        if a is None:
            a = s["agents"][key] = new_agent(e.get("agent", "subagent"), key, ts)
        a["last"] = ts

        line = {"ts": ts, "agent": a["name"], "event": ev}
        if ev == "SessionStart":
            s["status"] = "running"; s["end"] = None
            line["text"] = "session started" + (f" ({e['source']})" if e.get("source") else "")
        elif ev == "UserPromptSubmit":
            if e.get("command"):
                s["command"] = e["command"]
            a["status"] = "running"; a["end"] = None
            s["status"] = "running"; s["end"] = None
            line["text"] = e.get("command") or "prompt submitted"
        elif ev == "PreToolUse":
            a["tools"] += 1
            a["action"] = f"{e.get('tool', '')} {e.get('summary', '')}".strip()
            a["pending"][e.get("tool_use_id", "")] = a["action"]
            line["text"] = a["action"]
            if a["status"] in ("done", "idle"):   # resumed after a Stop (e.g. waiting on background agents)
                a["status"] = "running"; a["end"] = None
            if s["status"] in ("done", "idle"):
                s["status"] = "running"; s["end"] = None
        elif ev in ("PostToolUse", "PostToolUseFailure"):
            a["pending"].pop(e.get("tool_use_id", ""), None)
            if ev == "PostToolUseFailure":
                a["failures"] += 1
                line["text"] = f"✗ {e.get('tool', '')} {e.get('summary', '')}".strip()
                line["fail"] = True
            else:
                line = None  # keep the timeline readable: the Pre line already shows the call
            summ = e.get("summary", "")
            if e.get("tool") in ("Write", "Edit") and "/hermesEngine/reviews/" in summ and summ.endswith(".md"):
                name = os.path.basename(summ)
                if name not in s["reports"]:
                    s["reports"].append(name)
            if e.get("tool") in ("Agent", "Task") and (ev == "PostToolUseFailure" or e.get("status") in ("failed", "error")):
                for sub in s["agents"].values():
                    if sub["name"] == (e.get("summary", "").split(":")[0]) and sub["status"] == "running":
                        sub["status"] = "failed"
        elif ev == "SubagentStart":
            a["status"] = "running"; a["start"] = ts; a["end"] = None
            if s["status"] in ("done", "idle"):
                s["status"] = "running"; s["end"] = None
            line["text"] = f"▶ {a['name']} started"
        elif ev == "SubagentStop":
            bad = bool(e.get("empty_result")) or a["status"] == "failed"
            a["status"] = "failed" if bad else "done"
            a["end"] = ts; a["action"] = ""; a["pending"] = {}
            line["text"] = f"■ {a['name']} {'failed (no result)' if bad else 'finished'}"
            if bad:
                line["fail"] = True
        elif ev == "StopFailure":
            a["status"] = "failed"; a["end"] = ts; a["pending"] = {}
            s["status"] = "failed"; s["end"] = ts
            line["text"] = f"✗ turn failed: {e.get('error', 'unknown')}"
            line["fail"] = True
        elif ev == "Stop":
            a["status"] = "done"; a["end"] = ts; a["action"] = ""; a["pending"] = {}
            s["status"] = "done"; s["end"] = ts
            line["text"] = "turn finished"
        elif ev == "SessionEnd":
            s["status"] = "ended"; s["end"] = s["end"] or ts
            for ag in s["agents"].values():
                if ag["status"] == "running":
                    ag["status"] = "failed" if ag["name"] != "main" else "done"
                    ag["end"] = ts
            line["text"] = "session ended" + (f" ({e['reason']})" if e.get("reason") else "")
        else:
            line["text"] = ev
        if line:
            s["timeline"].append(line)

    models = agent_models()
    out = []
    for sid in reversed(order[-MAX_SESSIONS:]):
        s = sessions[sid]
        if s["status"] == "done" and any(ag["status"] == "running" for ag in s["agents"].values()):
            s["status"] = "running"   # main turn ended but subagents are still working
        if s["status"] == "running" and now - s["last"] > STALE_SECS:
            s["status"] = "idle"
            for ag in s["agents"].values():
                if ag["status"] == "running":
                    ag["status"] = "idle"
        agents = []
        for ag in s["agents"].values():
            ag = dict(ag)
            ag["current"] = next(iter(reversed(list(ag.pop("pending").values()))), "") if ag["status"] == "running" else ""
            ag["model"] = models.get(ag["name"], "")
            agents.append(ag)
        s = dict(s)
        s["agents"] = agents
        s["timeline"] = s["timeline"][-TIMELINE:]
        s["project"] = os.path.basename(s["cwd"].rstrip("/")) if s["cwd"] else ""
        out.append(s)
    return {"now": now, "sessions": out, "reports": reports()}


# ---------------------------------------------------------------- change detection
class Watcher:
    def __init__(self):
        self.version = 0
        self.sig = None
        self.cond = threading.Condition()
        threading.Thread(target=self.loop, daemon=True).start()

    def signature(self):
        sig = []
        for p in LOGS + [REVIEWS]:
            try:
                st = os.stat(p)
                sig.append((st.st_mtime_ns, st.st_size))
            except OSError:
                sig.append(None)
        return tuple(sig)

    def loop(self):
        while True:
            sig = self.signature()
            if sig != self.sig:
                self.sig = sig
                with self.cond:
                    self.version += 1
                    self.cond.notify_all()
            time.sleep(0.4)


WATCH = None


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "JarvisDashboard/1"

    def log_message(self, *args):
        pass

    def allowed_host(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")   # blocks DNS-rebinding pages

    def send(self, code, body, ctype="text/plain; charset=utf-8"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.allowed_host():
            return self.send(403, "forbidden host")
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            try:
                return self.send(200, open(PAGE, "rb").read(), "text/html; charset=utf-8")
            except OSError:
                return self.send(500, "index.html missing")
        if path == "/api/state":
            return self.send(200, json.dumps(build_state()), "application/json")
        if path == "/api/stream":
            return self.stream()
        if path.startswith("/reviews/"):
            name = path[len("/reviews/"):]
            full = os.path.join(REVIEWS, name)
            if not REPORT_NAME.match(name) or not os.path.isfile(full) \
                    or os.path.dirname(os.path.realpath(full)) != os.path.realpath(REVIEWS):
                return self.send(404, "not found")
            return self.send(200, open(full, "rb").read(), "text/plain; charset=utf-8")
        return self.send(404, "not found")

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        seen = -1
        try:
            while True:
                with WATCH.cond:
                    if WATCH.version == seen:
                        WATCH.cond.wait(timeout=15)
                    version = WATCH.version
                if version != seen:
                    seen = version
                    payload = json.dumps(build_state())
                    self.wfile.write(f"data: {payload}\n\n".encode())
                else:
                    self.wfile.write(b": keep-alive\n\n")   # also re-checks idle status client-side
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    def do_POST(self):
        self.send(405, "read-only")

    do_PUT = do_DELETE = do_PATCH = do_POST


def main():
    global WATCH
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("JARVIS_DASH_PORT", 7777)))
    args = ap.parse_args()
    WATCH = Watcher()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    srv.daemon_threads = True
    print(f"Jarvis dashboard: http://127.0.0.1:{args.port}  (read-only, localhost only; Ctrl-C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
