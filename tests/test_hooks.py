#!/usr/bin/env python3
"""Table tests for the PreToolUse hooks. Run: python3 tests/test_hooks.py"""
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser("~")


def run(hook, tool, inp, cwd=REPO):
    p = subprocess.run([sys.executable, os.path.join(REPO, "hooks", hook)],
                       input=json.dumps({"tool_name": tool, "tool_input": inp, "cwd": cwd}),
                       capture_output=True, text=True)
    out = p.stdout.strip()
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "pass"


def B(c):
    return ("Bash", {"command": c})


TG = "https://api." + "telegram.org/bot/sendMessage"
CASES = [
    # guard.py: deletes
    ("guard.py", B("rm -rf build"), "deny"),
    ("guard.py", B("sudo rm x"), "deny"),
    ("guard.py", B("ls && /bin/rm x"), "deny"),
    ("guard.py", B("trash old.txt"), "deny"),
    ("guard.py", B("find . -name '*.o' -delete"), "deny"),
    ("guard.py", B("ls | xargs rm"), "deny"),
    ("guard.py", B("bash -c 'rm -f a'"), "deny"),
    ("guard.py", B("git clean -fd"), "deny"),
    # guard.py: pushes
    ("guard.py", B("git push --force origin dev"), "deny"),
    ("guard.py", B("git push -f"), "deny"),
    ("guard.py", B("git push origin +dev"), "deny"),
    ("guard.py", B("git push --force-with-lease"), "deny"),
    ("guard.py", B("git push origin main"), "deny"),
    ("guard.py", B("git push -u origin HEAD:main"), "deny"),
    ("guard.py", B("git push origin dev"), "pass"),
    # guard.py: messages / email
    ("guard.py", B("mail -s hi a@b.c"), "deny"),
    ("guard.py", B("curl -X POST " + TG), "deny"),
    ("guard.py", B("osascript -e 'tell application \"Messages\" to send'"), "deny"),
    ("guard.py", B("python3 -c 'import smtplib'"), "deny"),
    ("guard.py", ("mcp__claude_ai_Gmail__send_message", {}), "deny"),
    ("guard.py", ("mcp__claude_ai_Gmail__reply", {}), "deny"),
    ("guard.py", ("mcp__claude_ai_Gmail__forward", {}), "deny"),
    ("guard.py", ("mcp__plugin_design_slack__slack_send_message", {}), "deny"),
    ("guard.py", ("mcp__claude_ai_Gmail__create_draft", {}), "pass"),
    ("guard.py", ("mcp__claude_ai_Google_Drive__search_files", {}), "pass"),
    # guard.py: normal work passes
    ("guard.py", B("git status && ls -la"), "pass"),
    ("guard.py", B("xcodebuild build"), "pass"),
    ("guard.py", B("git commit -m 'Move files (Claude)'"), "pass"),
    ("guard.py", B("grep -rn rmdir src"), "pass"),
    # build_only.py
    ("build_only.py", B("~/hermesEngine/scripts/build.sh tripline build"), "allow"),
    ("build_only.py", B(HOME + "/hermesEngine/scripts/build.sh tripline test"), "allow"),
    ("build_only.py", B("~/hermesEngine/scripts/build.sh tripline; rm x"), "deny"),
    ("build_only.py", B("xcodebuild build"), "deny"),
    ("build_only.py", B("cat ~/.ssh/id_rsa"), "deny"),
    # review_guard.py
    ("review_guard.py", ("Write", {"file_path": HOME + "/hermesEngine/reviews/tripline-2026-12-14.md"}), "allow"),
    ("review_guard.py", ("Write", {"file_path": HOME + "/hermesEngine/reviews/../agents/x.md"}), "deny"),
    ("review_guard.py", ("Edit", {"file_path": "/tmp/project/README.md"}), "deny"),
    ("review_guard.py", B("git -C /some/project status --short"), "allow"),
    ("review_guard.py", B("date +%F"), "allow"),
    ("review_guard.py", B("git -C /x checkout main"), "deny"),
    ("review_guard.py", B("date; touch x"), "deny"),
    ("review_guard.py", ("Read", {"file_path": "/x"}), "pass"),
]


def main():
    bad = 0
    for hook, (tool, inp), want in CASES:
        got = run(hook, tool, inp)
        if got != want:
            bad += 1
            print(f"FAIL {hook} {tool} {inp} want={want} got={got}")
    # pushing with no refspec while on main/master is denied
    main_repo = os.path.join(REPO)
    branch = subprocess.run(["git", "-C", main_repo, "branch", "--show-current"],
                            capture_output=True, text=True).stdout.strip()
    if branch in ("main", "master"):
        got = run("guard.py", "Bash", {"command": "git push"}, cwd=main_repo)
        if got != "deny":
            bad += 1
            print("FAIL bare git push on main was not denied")
    print(f"{len(CASES) - bad}/{len(CASES)} hook cases pass")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
