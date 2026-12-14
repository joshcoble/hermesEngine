---
name: review-project
description: Review a registered project with four parallel read-only reviewers (definition of done, build, UI/quality, security) and save one P1/P2/P3 report to ~/hermesEngine/reviews/. Never edits code.
argument-hint: <project> [focus]
disable-model-invocation: true
allowed-tools: Read Grep Glob Agent Read(~/hermesEngine/**) Edit(~/hermesEngine/reviews/**) Bash(date *) Bash(git -C * status *) Bash(git -C * rev-parse *) Bash(git -C * branch --show-current) Bash(~/hermesEngine/scripts/build.sh *)
hooks:
  PreToolUse:
    - matcher: "Edit|Write|MultiEdit|NotebookEdit|Bash"
      hooks:
        - type: command
          command: "python3 ~/hermesEngine/hooks/review_guard.py"
          timeout: 10
---

Review project **$0**. Extra focus from the user (may be empty): $ARGUMENTS

This is a READ-ONLY review. Never edit, create, move or delete anything in the project. The only file you write is the report in `~/hermesEngine/reviews/`.

## 1. Resolve the project
Read `~/hermesEngine/data/projects.conf` (format `name|path|branch|build cmd|test cmd`). Match `$0` case-insensitively on the name. If no line matches, list the known names, say how to add one (copy a line from `~/hermesEngine/templates/projects.example.conf`) and stop.

Record before reviewing (one Bash call each):
- `git -C <path> branch --show-current`, `git -C <path> rev-parse --short HEAD`
- `git -C <path> status --short`, which is the baseline used to prove nothing changed
- `date +%F`

## 2. Run the four reviewers in parallel
In ONE message, launch all four subagents with the Agent tool so they run at the same time. Give each the same short brief and nothing else. They find their own files, so don't paste code or file lists:

> Project: <name> at <path> (branch <branch>, commit <sha>). Focus: <focus or "none">. Review only your area and reply in your output format.

- `dod-reviewer`: definition of done / PROGRESS docs
- `build-checker`: add "Run: ~/hermesEngine/scripts/build.sh <name> build"
- `ui-reviewer`: UI, accessibility and code quality
- `security-reviewer`: secrets, unsafe code and dependencies

Don't repeat their work yourself. If one fails or times out, note it in the report and continue with the others.

## 3. Check nothing changed
Run `git -C <path> status --short` again. If it differs from the baseline, put a **WARNING: working tree changed during review** block at the top of the report with both outputs.

## 4. Merge into one prioritised report
- Merge duplicates (same file and problem from two reviewers = one item, both tags).
- P1 = broken build, crash/data loss, committed live secret, or a definition-of-done blocker. P2 = should fix before release. P3 = polish/hardening.
- A failing build is always P1 #1.
- Max 15 items in total. Each item is one line: `- [P1] <problem> - <file:line> - <fix> (dod|build|ui|security)`.
- Never include a secret's value.

Write the report with the Write tool to `~/hermesEngine/reviews/<name>-<YYYY-MM-DD>.md`. If that file already exists, add `-<HHMM>` from `date +%H%M`. Format:

```markdown
# Review: <name> (<branch> @ <sha>) - <YYYY-MM-DD>
Build: PASS|FAIL (<s>s) · Definition of done: <met>/<total> · Findings: <p1> P1, <p2> P2, <p3> P3

## P1 - fix now
## P2 - before release
## P3 - polish
## Definition of done: not met / can't tell
## Reviewer notes   (failed reviewers, can't-tell items, build log path; at most 5 lines)
```

## 5. Reply
Reply with the report path, the summary line, and the P1 items only. Keep it under 12 lines.
