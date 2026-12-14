# hermesEngine: my Claude Code agent system

The source of truth for my user-level Claude Code subagents, skills and safety hooks. Everything runs on my normal Claude Code login. There are no MCP servers, no API keys and no background services.

(The name comes from the old Hermes Agent setup, which is archived in [`legacy/hermes/`](legacy/hermes/) and switched off.)

## Layout

```
agents/       subagent definitions   -> symlinked into ~/.claude/agents/
skills/       skills (slash commands) -> symlinked into ~/.claude/skills/
hooks/        PreToolUse hook scripts (Python, stdlib only)
scripts/      install.sh, build.sh (build/test wrapper)
templates/    projects.example.conf
tests/        test_hooks.py, test_dashboard.py
dashboard/    live activity page (server.py + index.html)
data/         projects.conf, events.jsonl (gitignored: local paths, activity log)
reviews/      review reports and build logs (gitignored)
```

## Install (new Mac, or after pulling changes)

```bash
git clone https://github.com/joshcoble/hermesEngine.git ~/hermesEngine
~/hermesEngine/scripts/install.sh   # links agents + skills, merges the hook into ~/.claude/settings.json
$EDITOR ~/hermesEngine/data/projects.conf
python3 ~/hermesEngine/tests/test_hooks.py
```

`install.sh` is idempotent. Before it changes `~/.claude/settings.json` it writes a backup (`settings.json.bak-<time>`), and it keeps your existing keys such as `attribution`. It moves files aside and never deletes anything. Because agents and skills are symlinks, editing a file in this repo takes effect in the next Claude Code session.

## The agents

Each agent has a narrow description, so Claude only delegates matching work to it. Each also gets only the tools it needs and is told to grep before reading, which keeps tokens down.

| Agent | Model | Tools | Does |
|---|---|---|---|
| `dod-reviewer` | sonnet | Read, Grep, Glob | Checks a project against its own definition of done / must-have / PROGRESS docs. Reports items that are not met, can't be told, or have stale docs. |
| `build-checker` | haiku | Bash (one command only), Read | Runs `scripts/build.sh <project> build\|test` (xcodegen + xcodebuild for iOS) and reports pass/fail, errors, warnings and failing tests. It does nothing else, because a hook in its frontmatter denies every other Bash command. |
| `ui-reviewer` | sonnet | Read, Grep, Glob | UI, accessibility (Dynamic Type, labels, dark mode) and code quality (force unwraps, swallowed errors, missing empty/error states). |
| `security-reviewer` | sonnet | Read, Grep, Glob | Committed secrets (never prints the value), unsafe code (ATS, http, Keychain vs UserDefaults, logging PII) and risky or branch-pinned dependencies. |

You can call any agent on its own: *"use the security-reviewer agent on ~/code/myapp"*, or `@agent-ui-reviewer`.

## /review-project

```
/review-project tripline
/review-project tripline "focus on the map screens"
```

1. Looks the project up in `data/projects.conf` (`name|path|branch|build cmd|test cmd`).
2. Records the git status of the project.
3. Runs all four agents **in parallel**.
4. Checks that git status didn't change.
5. Merges the results into one prioritised report: max 15 items, P1 = fix now, P2 = before release, P3 = polish.
6. Saves it to `reviews/<project>-<YYYY-MM-DD>.md`.

It never edits code. The skill's own hook (`hooks/review_guard.py`) lets the session write only `reviews/*.md`, and limits its Bash to `date`, read-only git and the build wrapper. Three of the reviewers have no write or shell tools at all.

Headless, e.g. from a script:

```bash
cd ~/path/to/project && claude -p "/review-project tripline" --add-dir ~/hermesEngine --permission-prompts none
```

Run it on demand only. A full review uses a fair amount of plan usage (one Opus orchestrator plus three Sonnet agents and one Haiku agent).

**Add a project:** append a line to `data/projects.conf` (copy the format from `templates/projects.example.conf`). Put `DERIVED_DATA` in the build command so build output stays outside the repo.

## Live dashboard

```bash
~/hermesEngine/scripts/dashboard.sh        # serves http://127.0.0.1:7777 and opens it
```

The dashboard is a dark HUD page that updates live (Server-Sent Events) while Claude Code works. It shows:

- **Current run:** project, command, elapsed time, total tool calls, and a ring with one segment per agent coloured by status. It follows the newest active run. Click a run on the right to pin it, or link to one with `/#run=<session id>`.
- **Agents:** for the main session and each subagent: status (running / done / failed / idle), model, elapsed time, tool-call count and current action (e.g. `Bash build.sh`, `Grep ~/code/app`).
- **Timeline:** every tool call and lifecycle event of the run, oldest first. Failed calls are shown in red.
- **Runs and review reports:** past sessions with links to the reports they wrote, plus every report in `reviews/`, readable in the page.

How it works:

- `hooks/log_event.py` is installed by `install.sh` on SessionStart, UserPromptSubmit, Pre/PostToolUse(+Failure), SubagentStart/Stop, Stop, StopFailure and SessionEnd. It appends one JSON line per event to `data/events.jsonl` (gitignored).
- **What it logs:** time, session id, agent, event, tool and a short summary: a file path, a command's program names (`git status · xcodebuild`), a subagent type, or a slash command name.
- **What it never logs:** file contents, prompts, command arguments, tool output or secrets.
- **Speed and safety:** tool events run `async`, so they never slow a call, and every exit is 0. Logging can't block or break a session.
- **Rotation:** the log rolls over to `events.1.jsonl` at 4 MB, keeping one old copy.

The server (`dashboard/server.py`, stdlib only) binds to 127.0.0.1 only and answers GET only. It rejects other Host headers (DNS rebinding), and serves nothing outside `dashboard/index.html` and `reviews/*.md`. Stop it with Ctrl-C. Use a different port with `JARVIS_DASH_PORT=8899 scripts/dashboard.sh`.

A subagent is marked **failed** when its Agent call fails, it ends with no result, or the session ends while it's still running. Claude Code doesn't report subagent success or failure directly.

## Safety hooks (all sessions, all subagents)

`hooks/guard.py` is a global `PreToolUse` hook on `Bash` and all `mcp__*` tools. It denies:

- **Deleting:** `rm`, `rmdir`, `trash`, `unlink`, `shred`, `find -delete`, `xargs rm`, `git clean`, including inside `sudo …` or `bash -c '…'`.
- **Force pushes:** `git push --force`, `-f`, `--force-with-lease`, `+refspec`, `--mirror`.
- **Pushes to main/master:** an explicit `main`, `HEAD:main`, `--all`, or a bare `git push` while on main.
- **Sending messages or email:** `mail`/`sendmail`/`mutt`, `osascript` to Mail/Messages, curl to Telegram/Twilio/SendGrid/Slack/Discord/Resend/Gmail APIs, `smtplib`, and MCP tools named like send/reply/forward/post on mail or chat services. Creating drafts is still allowed.

When Claude needs one of these, it tells you and you run it yourself. You can also type `! <command>` at the prompt, which hooks don't intercept. The hook errs on the side of blocking. For example, a commit message containing `; rm ` is blocked; reword it.

**Known limits:** these hooks are guard rails against mistakes, not a sandbox. Claude can still write a script file that deletes files and then run it. Keep permission prompts on.

## Add a new agent

1. Create `agents/<name>.md`:
   ```markdown
   ---
   name: perf-reviewer
   description: Read-only. Finds slow code paths and main-thread work in a project. Use for performance reviews. Not for UI or security.
   tools: Read, Grep, Glob        # bare tool names; omit = inherits everything
   model: sonnet                  # sonnet | haiku | opus | inherit
   maxTurns: 40
   ---
   You review ONE project for ... Grep first, read only matching lines.
   ## Output (plain text, nothing else)
   PERF: <project> <n> findings
   - [P1|P2|P3] <problem> - <file:line> - <fix>
   ```
   Keep the description narrow (what it does, when to use it, what it is *not* for) and the output format short, so the parent's context stays small. To restrict Bash to certain commands, add a frontmatter `hooks: PreToolUse` entry, as in `build-checker.md`.
2. Run `scripts/install.sh` to link it, then start a new Claude Code session.
3. To include it in reviews, add it to step 2 of `skills/review-project/SKILL.md` and give it a tag in step 4.

## Uninstall Hermes (optional)

Hermes is already off: its gateway LaunchAgent is disabled and unloaded, and the daily-brief cron is paused. To remove it completely, run this yourself:

```bash
hermes uninstall --dry-run  # shows what would be removed
hermes uninstall            # removes the program, keeps ~/.hermes configs/data
hermes uninstall --full     # also removes configs, memories and sessions
launchctl enable gui/$(id -u)/ai.hermes.gateway   # clears the disabled flag left behind
```

Afterwards, check that `~/Library/LaunchAgents/ai.hermes.gateway.plist` and the `sales` and `dev` links in `~/.local/bin` are gone. If they aren't, move them to the Trash.

## Git rules for this repo

- Commits use the GitHub noreply email. Subjects end with `(Claude)` when Claude wrote them. There are never co-author or "Generated with" lines (`attribution` in `~/.claude/settings.json`).
- The repo is public: `.gitignore` keeps out `.env`, tokens, `USER.md`/`MEMORY.md`, `data/`, CSVs and `reviews/`.
