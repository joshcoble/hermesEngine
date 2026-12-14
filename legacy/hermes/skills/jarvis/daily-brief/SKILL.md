---
name: daily-brief
description: Morning brief: top 3 priorities, leads due, waiting on me
version: 1.0.0
author: hermesEngine
license: MIT
metadata:
  hermes:
    tags: [Productivity, Briefing, Personal]
    related_skills: [log-lead]
---

# Daily Brief

Builds the user's short morning brief for Telegram. Runs every day at 07:00 Australia/Sydney as a cron job, and on demand ("brief me", "/daily-brief").

## When to Use
- The 07:00 cron job.
- The user asks for his brief, his day, or what's on today.

## Sources (read-only)
1. Today's date: `TZ=Australia/Sydney date "+%a %-d %b"`
2. Priorities and things waiting on the user: `~/hermesEngine/data/priorities.md`
   (sections `## Priorities` and `## Waiting on me`, one `- ` bullet per item; items may carry a `(due YYYY-MM-DD)` tag).
3. Leads to contact: `python3 ~/hermesEngine/scripts/leads.py due --limit 3`
   (active leads never contacted, or quiet for 3+ days; follow-ups first).

## Procedure
1. If your prompt already contains a block starting `TODAY:` (the cron job injects it from `~/hermesEngine/scripts/brief_data.py`), use that and skip the reads. Otherwise run the three reads above, or just `python3 ~/hermesEngine/scripts/brief_data.py`. Do not change any file. Ignore placeholder bullets like `(add items here)`.
2. Pick the **top 3 priorities for today**: items due today or overdue first, then items due soon, then the order they appear in the file. If there are fewer than 3, list what exists.
3. **Leads to contact**: up to 3 from the `due` output, as `Business (trade, suburb): next step`.
4. **Waiting on me**: every item under `## Waiting on me`, max 3; add "+N more" if there are more.
5. Write the brief in exactly this shape. Max ~10 lines, plain text, no headings, tables or markdown bold:

```
Morning. Tue 9 Dec
Top 3 today:
1. ...
2. ...
3. ...
Leads to contact: Biz A (plumber, Springfield): call; Biz B (sparky, Hillview): follow up
Waiting on you: ...
```

6. Your final response IS the brief (cron delivers it to Telegram automatically). Do not call send_message from a cron run. Do not add commentary before or after it.

## Pitfalls
- A missing file is not an error: say "No priorities set: tell me some" or "No leads due" on that line and carry on.
- Never invent priorities, leads or deadlines. Only use what the files and script return.
- Never contact a lead. This brief only goes to the user.
- Keep it under ~10 lines even when there is a lot: trim and add "+N more".

## Verification
The output has a date line, up to 3 numbered priorities, one leads line and one waiting line, and nothing else.
