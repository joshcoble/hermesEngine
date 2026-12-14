# Setup decisions

- Hermes Agent v0.23.6 (stable, git install). Formats checked against the docs shipped with the install (`~/.hermes/hermes-agent/website/docs`), which match hermes-agent.nousresearch.com/docs.
- Model: Nous Portal free tier for now. No Anthropic key, no Claude subscription login in Hermes.
- One Telegram bot per profile (the documented multi-agent pattern) instead of multiplexing one bot with profile_routes.
- Skills linked via `skills.external_dirs`; SOUL.md via symlink; USER.md copied (memory writes refuse symlinks).
- Skill frontmatter: don't use `platforms: [macos]`. This Hermes parser reads flow lists there as a string and hides the skill.
- Approvals: `smart` mode kept (ON). Plain `rm file` isn't in Hermes' dangerous-pattern list, so deletes are hard-blocked via `approvals.deny` instead.
- Heavy reviews go to Claude Code headless (`claude -p`, existing login, read-only flags) to keep Hermes free and the review high quality. `--bare` can't be used: it ignores the OAuth login.
- xcodebuild is pointed at Xcode.app per run via `DEVELOPER_DIR` (the system default is Command Line Tools; changing it needs sudo).
- The daily brief cron uses a pre-run `--script` so the free model gets the data handed to it instead of having to fetch it.
- Review build step: the first test run's build subagent had its Bash call denied under dontAsk (subagent permission inheritance isn't something to rely on). review.sh now runs `xcodegen generate` + `xcodebuild build` itself and the build subagent only reads the log; Claude no longer gets any build commands at all.
