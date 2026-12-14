# hermesEngine: a personal "Jarvis" on Hermes Agent

Source of truth for a personal assistant built on [Hermes Agent](https://hermes-agent.nousresearch.com/docs) (Nous Research). Three agents, each a Hermes **profile** with its own Telegram bot:

| Profile | Telegram bot | Does |
|---|---|---|
| `default` (Jarvis) | Jarvis | General assistant, 07:00 daily brief, keeps your priorities list |
| `sales` | Jarvis Sales | Finds leads, drafts outreach (drafts only), keeps the lead log |
| `dev` | Jarvis Dev | On-demand read-only project reviews via Claude Code headless |

> This repo is **public**. Personal data (USER.md, MEMORY.md, `data/`, leads, reviews) is gitignored and stays on this Mac. Only templates are committed.

## Layout

```
souls/{jarvis,sales,dev}.md   Each profile's SOUL.md (identity + hard rules), symlinked into Hermes
skills/jarvis/daily-brief/    Morning brief skill
skills/sales/                 find-leads (stub), draft-outreach, log-lead
skills/dev/review-project/    Review skill + scripts/review.sh (claude -p wrapper)
scripts/install.sh            Links everything into Hermes (idempotent)
scripts/leads.py              Lead log helper (no delete command, by design)
scripts/brief_data.py         Collects the daily brief's inputs (cron pre-run script)
scripts/backup-memory.sh      Copies live USER.md/MEMORY.md into data/memory-backup/
USER.example.md               Template for USER.md (the real one is gitignored)
templates/                    Example data files
data/            (ignored)    leads.csv, priorities.md, projects.conf, memory backups
reviews/         (ignored)    Full review reports
```

## How it links into Hermes

Everything below follows the documented mechanisms. `scripts/install.sh` does all of it and is safe to re-run.

| Piece | Mechanism | Why |
|---|---|---|
| Skills | `skills.external_dirs` in each profile's `config.yaml` points at `skills/<profile>/` | Documented "external skill directories": edits here are live, no copying |
| SOUL.md | Symlink `~/.hermes[/profiles/<p>]/SOUL.md -> souls/<p>.md` | SOUL.md is loaded from HERMES_HOME only; symlinks are supported |
| USER.md | **Copied** into each profile's `memories/USER.md` once, never overwritten | Memory is agent-maintained and written atomically with `O_NOFOLLOW`, so a symlink would be refused. Use `scripts/backup-memory.sh` to pull the live copies back into `data/` |
| Profiles | `hermes profile create sales/dev` | Each gets its own config, memory, sessions, cron and bot |
| Paths | `data/projects.conf`, `data/leads.csv` | Local, gitignored |

## Setup on a new Mac

```bash
git clone https://github.com/joshcoble/hermesEngine.git ~/hermesEngine
cd ~/hermesEngine
cp USER.example.md USER.md                       # fill in (max 1,375 chars; entries separated by a line with §)
cp templates/projects.example.conf data/projects.conf   # set real repo paths
scripts/install.sh                               # profiles, links, safety config

# Telegram: one bot per profile (@BotFather -> /newbot), your numeric ID from @userinfobot
hermes setup gateway        # Jarvis bot  (allowed users: ONLY your numeric ID)
sales setup gateway         # Sales bot
dev setup gateway           # Dev bot
# In each bot's DM, send /sethome so cron and notifications have a home chat.

hermes gateway install && sales gateway install && dev gateway install   # launchd services
scripts/install.sh --cron   # creates the 07:00 daily-brief job if missing
```

## Using it from Telegram

**Jarvis bot**
- "brief me" or `/daily-brief`: today's brief now. It also arrives at 07:00 by itself.
- "add priority: finish Smith Plumbing homepage by Friday" / "I'm waiting on: quote for X": updates `data/priorities.md`.
- `/new` at natural breaks (new day, new topic) keeps memory working and costs down.

**Sales bot**
- "log lead: Smith Plumbing, Springfield, plumber, 0400 000 000, no website"
- "mark Smith Plumbing contacted, follow up Friday"
- "who should I contact?" / "list leads"
- "draft outreach for Smith Plumbing": email + call script + walk-in pitch, sent to **you** only.
- "find leads": not wired up yet (the lead-finder isn't on this Mac). Give it the tool's path and run command to finish `skills/sales/find-leads`.

**Dev bot**
- "review tripline" (optionally "review tripline, focus on the map screen"). Takes about 10-20 minutes; it messages you when done with a P1/P2/P3 fix list. Full report in `reviews/`.

## Safety model

1. **Rules in every SOUL.md**: drafts only, no spending/sign-ups/deletes without asking, approvals stay on, no secrets in output, nothing from the employer.
2. **Telegram allowlist**: each bot only answers your numeric user ID (`TELEGRAM_ALLOWED_USERS`).
3. **Dangerous-command approvals ON** (`approvals.mode: smart`, `cron_mode: deny`).
4. **Hard blocks** (`approvals.deny`, which hold even under `--yolo`): `rm`/`trash`/`unlink`/`shred`, mail and SMS senders, direct calls to the Telegram/Twilio/SendGrid/Resend APIs, and anything touching `approvals.mode` or YOLO. The dev profile also blocks git commit, push, reset, checkout, stash and similar. If you want a file deleted, Jarvis hands you the command to run yourself.
5. **Reviews are read-only by construction**: `claude -p` gets `--permission-mode dontAsk --permission-prompts none`, only Read/Grep/Glob/Agent plus allow-listed `xcodegen generate`, `xcodebuild build` and read-only git, and Edit/Write are removed. The script also compares `git status` before and after.
6. **Secrets**: keys and tokens live only in `~/.hermes/**/.env` and `auth.json`, never in this repo (`.gitignore` covers `.env*`, tokens, credentials).

## Models and cost

**Now:** Hermes runs on the **free Nous Portal tier** (the welcome model). It is not logged into any Claude subscription and has no Anthropic API key.
- Jarvis, Sales, daily brief: **$0**.
- Dev reviews: run on your **Claude Code plan** via `claude -p`, so they count against your plan's usage limits (no extra charge). That's why they're on-demand only.

**Later: switch to Sonnet (main) + Haiku (cron)** once you've added prepaid API credit:

1. In <https://console.anthropic.com>: add prepaid credit, then set a **monthly spend limit** (Settings -> Limits), e.g. US$20.
2. Create an API key there. Don't paste it anywhere but the next step.
3. For each profile, run the model picker and paste the key when it asks:
   ```bash
   hermes model         # Anthropic -> API key -> claude-sonnet-5-5
   sales model          # same
   dev model            # same (only Hermes' own chat; reviews still use Claude Code)
   ```
4. Pin the cron fleet to Haiku so the brief stays cheap:
   ```bash
   hermes config set cron.model claude-haiku-5-5
   hermes config set cron.model_provider anthropic
   hermes cron list     # check the daily-brief job isn't pinned to another model
   ```
5. Optional: run the background memory review on Haiku too:
   `hermes config set auxiliary.background_review.provider anthropic` and
   `hermes config set auxiliary.background_review.model claude-haiku-5-5`.

Rough cost after the switch (Anthropic list prices: Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50 per million input/output tokens). Each Hermes turn sends a large system prompt (tools + skills, roughly 20-30K tokens, mostly cache reads after the first turn):
- Daily brief on Haiku: well under 1 cent a day.
- Light chat (10-20 Sonnet turns a day across the bots): roughly **US$0.30-1.50/day**.
- Heavy days (long sessions, lots of tool calls): a few dollars. The console spend limit is your hard stop.

## Maintenance

- `scripts/install.sh`: re-run after pulling changes or adding a profile.
- `scripts/backup-memory.sh`: snapshot the agents' live memory into `data/memory-backup/`.
- `hermes doctor`, `hermes gateway list`, `hermes cron status`, `hermes cron runs`: health checks.
- **The Mac must be awake at 07:00** for the brief. Missed runs catch up once when it wakes (`cron.catch_up_missed: true`). To wake it automatically: `sudo pmset repeat wakeorpoweron MTWRFSU 06:55:00` (you run it; it needs your password).
- Commits made with Claude Code end their subject with "(Claude)" and carry no co-author trailer.
