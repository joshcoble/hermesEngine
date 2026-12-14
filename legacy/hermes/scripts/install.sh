#!/usr/bin/env bash
# Link this repo into Hermes Agent. Safe to re-run (idempotent).
#
#   scripts/install.sh            # profiles, SOUL links, USER.md seeds, skills, safety config
#   scripts/install.sh --cron     # ...and create the 07:00 daily-brief cron job if missing
#
# What it does, per profile (default = Jarvis, sales, dev):
#   - creates the profile if missing (hermes profile create)
#   - SOUL.md      -> symlink to souls/<name>.md (an existing real file is backed up first)
#   - USER.md      -> copied into memories/ ONLY if the profile has none yet
#                     (memory files are agent-owned and written atomically, so no symlink;
#                      Hermes refuses to follow one)
#   - skills       -> skills.external_dirs points at skills/<name>/
#   - safety       -> timezone, approvals ON (smart), approvals.deny hard blocks
# It never prints or touches secrets (.env, auth.json).
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="${HERMES_ROOT:-$HOME/.hermes}"
WITH_CRON=0
[[ "${1:-}" == "--cron" ]] && WITH_CRON=1

command -v hermes >/dev/null || { echo "hermes not found on PATH" >&2; exit 1; }

# Hard blocks (fnmatch, case-insensitive). These hold even under --yolo.
# Deleting files and sending messages outside the Telegram gateway always need the user.
COMMON_DENY='[
  "rm *", "unlink *", "trash *", "srm *", "shred *", "*find * -delete*", "*xargs rm*", "git clean*",
  "*sendmail*", "mail *", "mailx *", "mutt *", "*osascript*Messages*", "*osascript*Mail*",
  "*api.telegram.org*", "*api.twilio.com*", "*api.sendgrid.com*", "*api.resend.com*",
  "*approvals.mode*", "*HERMES_YOLO_MODE*", "*--yolo*"
]'
DEV_EXTRA_DENY='[
  "git push*", "git commit*", "git reset*", "git checkout*", "git switch*", "git stash*",
  "git rebase*", "git merge*", "git restore*", "git apply*", "git am *", "git cherry-pick*"
]'

home_of() { [[ "$1" == default ]] && echo "$ROOT" || echo "$ROOT/profiles/$1"; }
hp() { if [[ "$1" == default ]]; then shift; hermes "$@"; else local p=$1; shift; hermes -p "$p" "$@"; fi; }

setup_profile() {
  local name=$1 soul=$2 desc=$3 deny=$4
  local home; home="$(home_of "$name")"
  echo "== profile: $name ($home)"

  if [[ "$name" != default && ! -f "$home/config.yaml" ]]; then
    hermes profile create "$name" --description "$desc"
  fi

  # SOUL.md -> repo
  local target="$REPO/souls/$soul.md"
  if [[ -e "$home/SOUL.md" && ! -L "$home/SOUL.md" ]]; then
    mv "$home/SOUL.md" "$home/SOUL.md.bak-$(date +%Y%m%d%H%M%S)"
    echo "   backed up existing SOUL.md"
  fi
  ln -sfn "$target" "$home/SOUL.md"
  echo "   SOUL.md -> $target"

  # USER.md seed (never overwrite live memory)
  mkdir -p "$home/memories"
  local src="$REPO/USER.md"; [[ -f "$src" ]] || src="$REPO/USER.example.md"
  if [[ ! -s "$home/memories/USER.md" ]]; then
    cp "$src" "$home/memories/USER.md"
    echo "   seeded memories/USER.md from $(basename "$src")"
  else
    echo "   memories/USER.md exists (left alone)"
  fi

  hp "$name" config set skills.external_dirs "[\"$REPO/skills/$soul\"]" >/dev/null
  hp "$name" config set timezone Australia/Sydney >/dev/null
  # Never borrow (and rotate) the Claude Code / Codex CLI logins: Hermes must not use the
  # Claude subscription, and sharing single-use refresh tokens can log Claude Code out.
  hp "$name" config set auth.adopt_external_logins false >/dev/null
  # Free tier unless JARVIS_KEEP_MODEL=1 (set it after switching to Anthropic per the README)
  if [[ "${JARVIS_KEEP_MODEL:-0}" != 1 ]]; then
    hp "$name" config set model.provider nous >/dev/null
    hp "$name" config set model.default nous/welcome >/dev/null
    hp "$name" config unset model.base_url >/dev/null 2>&1 || true
  fi
  hp "$name" config set approvals.mode smart >/dev/null
  hp "$name" config set approvals.cron_mode deny >/dev/null
  hp "$name" config set approvals.deny "$deny" >/dev/null
  echo "   skills dir, timezone, approvals (smart + deny rules) set"
}

merge_json_lists() { python3 -c 'import json,sys; print(json.dumps(json.loads(sys.argv[1])+json.loads(sys.argv[2])))' "$1" "$2"; }

setup_profile default jarvis "Jarvis: personal assistant" "$COMMON_DENY"
setup_profile sales   sales  "Sales: finds leads, drafts outreach (drafts only), keeps the lead log" "$COMMON_DENY"
setup_profile dev     dev    "Dev: on-demand read-only project reviews via Claude Code headless" "$(merge_json_lists "$COMMON_DENY" "$DEV_EXTRA_DENY")"

# Personal data dir (gitignored)
mkdir -p "$REPO/data"; chmod 700 "$REPO/data"
[[ -f "$REPO/data/leads.csv" ]] || python3 "$REPO/scripts/leads.py" init
[[ -f "$REPO/data/priorities.md" ]] || sed 's/^- Example: .*/- (add items here)/' "$REPO/templates/priorities.example.md" > "$REPO/data/priorities.md"

# Cron pre-run scripts must live under ~/.hermes/scripts/: install a thin wrapper
mkdir -p "$ROOT/scripts"
cat > "$ROOT/scripts/brief_data.py" <<EOF
# Wrapper installed by hermesEngine/scripts/install.sh. Edit the real script in the repo.
import runpy
runpy.run_path("$REPO/scripts/brief_data.py", run_name="__main__")
EOF

if [[ $WITH_CRON == 1 ]]; then
  if hermes cron list 2>/dev/null | grep -q "daily-brief"; then
    echo "== cron: daily-brief already exists"
  else
    hermes cron create "0 7 * * *" \
      "Write today's daily brief using the daily-brief skill and the data block above. Output only the brief." \
      --name daily-brief --skill daily-brief --script brief_data.py \
      --timezone Australia/Sydney --deliver telegram --no-wrap-response
    echo "== cron: daily-brief created (07:00 Australia/Sydney -> Telegram home channel)"
  fi
fi
echo "done."
