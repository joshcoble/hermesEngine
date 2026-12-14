---
name: review-project
description: Read-only project review via Claude Code; prioritised fix list
version: 1.0.0
author: hermesEngine
license: MIT
metadata:
  hermes:
    tags: [Development, Code Review, iOS]
---

# Review Project

Runs an on-demand, read-only review of one of the user's projects. You do NOT review the code with your own model: the heavy work goes to Claude Code headless (`claude -p`) on the user's existing Claude Code login (no API key). Claude Code splits it across three subagents (definition-of-done check, build, UI/code quality) and returns one prioritised fix list, which you relay to the user on Telegram.

## When to Use
Only when the user asks: "review tripline", "review project X", "check tripline against done".
Never on a schedule, never in a loop. Each run uses his Claude Code plan limits.

## Quick Reference
```bash
bash ~/hermesEngine/skills/dev/review-project/scripts/review.sh <project> ["optional focus"]
```
Known projects are in `~/hermesEngine/data/projects.conf` (`name|path|branch|build commands`). Today: `tripline`.

## Procedure
1. Map the request to a project name (e.g. "tripline", "Tripline app" -> `tripline`). If it isn't in projects.conf, list the known ones and stop.
2. Tell the user in one line: "Starting the Tripline review in Claude Code (read-only). Takes ~10-20 min; I'll message you when it's done."
3. Run the script with the terminal tool using `background=true` and `notify_on_complete=true` (it can take 20+ minutes). Pass any extra focus the user gave as the second argument, quoted.
4. When it finishes, read its output. Send the user the fix list as-is (it is already short and prioritised). Add a final line with the full report path. If there is a `WARNING: git status changed` block, put it at the TOP of your message.
5. If the output starts with `REVIEW FAILED`, send that reason in one or two lines, plus the error file path. Do not retry more than once without asking.

## Pitfalls
- Never edit, commit, push, reset, stash or check out anything in the project. If the user asks you to fix something, say that this bot only reviews; he can fix it in Claude Code himself.
- Don't run `claude` any other way, or add flags that allow edits (no `--permission-mode acceptEdits/bypassPermissions`, no Edit/Write tools).
- Don't paste the raw JSON. Relay the fix list text.
- The report files under ~/hermesEngine/reviews/ are gitignored: never commit them.

## Verification
The user gets a message starting `REVIEW: <project>` with P1/P2/P3 items and a "Definition of done: x of y met" line.
