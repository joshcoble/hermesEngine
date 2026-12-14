#!/usr/bin/env python3
"""Global PreToolUse guard for Claude Code (installed in ~/.claude/settings.json).

Blocks, for the main session and every subagent:
  - deleting files: rm, rmdir, trash, unlink, shred, srm, find -delete / -exec rm, xargs rm
  - git push --force (any form) and any push to main/master
  - sending messages or emails: mail/sendmail/mutt/etc., osascript Mail/Messages,
    curl/wget to messaging APIs, smtplib one-liners, and MCP send/reply/forward/post tools
    on mail and chat services (drafts are allowed)

Denies with a JSON permissionDecision so Claude sees the reason; anything else exits 0
with no output, which leaves the normal permission flow unchanged.
"""
import json
import os
import re
import shlex
import subprocess
import sys

DELETE_CMDS = {"rm", "rmdir", "trash", "unlink", "shred", "srm", "gio-trash"}
MAIL_CMDS = {"mail", "mailx", "sendmail", "mutt", "msmtp", "swaks", "neomutt", "ssmtp"}
WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "time", "nice", "caffeinate",
            "timeout", "gtimeout", "stdbuf", "doas", "builtin"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
PROTECTED = {"main", "master"}
MESSAGING_URLS = re.compile(
    r"(api\.telegram\.org|api\.twilio\.com|api\.sendgrid\.com|api\.mailgun\.net|api\.resend\.com|"
    r"api\.postmarkapp\.com|hooks\.slack\.com|slack\.com/api/chat\.|discord(app)?\.com/api/webhooks|"
    r"graph\.microsoft\.com/\S*sendmail|gmail\.googleapis\.com/\S*/send|smtp\.)", re.I)
MCP_SERVICE = re.compile(r"(gmail|mail|outlook|slack|teams|discord|telegram|whatsapp|imessage|"
                         r"messages|sms|twilio|intercom|signal|sendgrid|resend)", re.I)
MCP_SEND = re.compile(r"__[a-z0-9_]*(send|reply|forward|post_?message|chat_post|create_message)", re.I)


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": f"Blocked by ~/hermesEngine/hooks/guard.py: {reason}. "
                                    "Ask the user to do this themselves if it is really needed."}}))
    sys.exit(0)


def segments(cmd: str):
    """Split a shell command line into simple-command word lists (best effort)."""
    parts = re.split(r"&&|\|\||[;|&\n]|\$\(|`|\)|\(", cmd)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        try:
            words = shlex.split(part, posix=True)
        except ValueError:
            words = part.split()
        if words:
            yield words


def strip_prefix(words):
    """Drop env assignments and wrapper commands (sudo, env, timeout 5, ...)."""
    i = 0
    while i < len(words):
        w = words[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w):
            i += 1
        elif os.path.basename(w) in WRAPPERS:
            i += 1
            while i < len(words) and (words[i].startswith("-") or re.match(r"^\d+[smhd]?$", words[i])):
                i += 1
        else:
            break
    return words[i:]


def current_branch(git_dir: str) -> str:
    try:
        return subprocess.run(["git", "-C", git_dir, "branch", "--show-current"],
                              capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def check_git_push(words, cwd):
    # git [-C dir] [-c k=v] push [opts] [remote] [refspec...]
    git_dir, i = cwd, 1
    while i < len(words) and words[i] != "push":
        if words[i] == "-C" and i + 1 < len(words):
            git_dir = os.path.join(cwd, os.path.expanduser(words[i + 1]))
            i += 2
        elif words[i] in ("-c", "--git-dir", "--work-tree") and i + 1 < len(words):
            i += 2
        else:
            i += 1
    if i >= len(words):
        return
    args = words[i + 1:]
    opts = [a for a in args if a.startswith("-")]
    pos = [a for a in args if not a.startswith("-")]
    for o in opts:
        if o in ("-f", "--force", "--force-with-lease", "--force-if-includes", "--mirror") \
                or o.startswith("--force-with-lease=") or (re.match(r"^-[a-zA-Z]*f", o) and not o.startswith("--")):
            deny("git push --force is not allowed")
    refspecs = pos[1:]  # pos[0] is the remote
    for r in refspecs:
        if r.startswith("+"):
            deny("force-pushing with a +refspec is not allowed")
        dst = r.split(":")[-1]
        if dst.replace("refs/heads/", "") in PROTECTED or (r == "HEAD" and current_branch(git_dir) in PROTECTED):
            deny("pushing to main/master is not allowed")
    if "--all" in opts:
        deny("git push --all would push main/master")
    if not refspecs and current_branch(git_dir) in PROTECTED:
        deny("pushing the main/master branch is not allowed")


def check_words(words, cwd, depth=0):
    words = strip_prefix(words)
    if not words:
        return
    prog = os.path.basename(words[0])
    if prog in DELETE_CMDS:
        deny(f"'{prog}' deletes files")
    if prog == "find" and ("-delete" in words or any(w in ("rm", "/bin/rm") for w in words)):
        deny("find -delete / -exec rm deletes files")
    if prog == "xargs" and any(os.path.basename(w) in DELETE_CMDS for w in words[1:]):
        deny("xargs rm deletes files")
    if prog == "git" and "push" in words:
        check_git_push(words, cwd)
    if prog == "git" and "clean" in words:
        deny("git clean deletes files")
    if prog in MAIL_CMDS:
        deny(f"'{prog}' sends email")
    if prog == "osascript":
        text = " ".join(words)
        if re.search(r"(Messages|Mail|send|keystroke)", text) or "-l" in words or len(words) == 2:
            deny("osascript can send messages/email")
    if prog in SHELLS and "-c" in words and depth < 3:
        idx = words.index("-c")
        if idx + 1 < len(words):
            check_command(words[idx + 1], cwd, depth + 1)
    if prog == "eval" and depth < 3:
        check_command(" ".join(words[1:]), cwd, depth + 1)


def check_command(cmd: str, cwd: str, depth=0):
    if MESSAGING_URLS.search(cmd):
        deny("calls a messaging/email API")
    if re.search(r"smtplib|\.sendmail\(", cmd):
        deny("sends email via smtplib")
    for words in segments(cmd):
        check_words(words, cwd, depth)


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    tool = data.get("tool_name") or ""
    tin = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()

    if tool.startswith("mcp__"):
        if MCP_SERVICE.search(tool) and MCP_SEND.search(tool) and "draft" not in tool.lower():
            deny(f"MCP tool {tool} sends a message or email (drafts are fine)")
        sys.exit(0)

    if tool == "Bash":
        check_command(tin.get("command") or "", cwd)
    sys.exit(0)


if __name__ == "__main__":
    main()
