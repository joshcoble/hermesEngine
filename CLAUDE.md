# hermesEngine

Source for my user-level Claude Code agents (`agents/`), skills (`skills/`) and hooks (`hooks/`), installed by `scripts/install.sh` as symlinks into `~/.claude/`.

- Public repo: never commit anything personal, `data/`, `reviews/` or secrets (see `.gitignore`).
- After changing a hook, run `python3 tests/test_hooks.py`.
- Keep agent descriptions narrow and outputs short. Reviewers stay read-only.
- Commits: noreply email, subject ends with "(Claude)", no co-author lines.
