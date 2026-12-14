---
name: log-lead
description: Add, update and list leads in the local lead log CSV
version: 1.0.0
author: hermesEngine
license: MIT
metadata:
  hermes:
    tags: [Sales, CRM, Leads]
    related_skills: [find-leads, draft-outreach]
---

# Log Lead

Maintains the lead log at `~/hermesEngine/data/leads.csv` through one helper script. The log holds real business contacts: it is gitignored and must never be committed, pasted into a public place, or sent to anyone but the user.

Columns: business, suburb, trade, contact, status, last_contact (YYYY-MM-DD), next_step, notes.
Statuses: new, contacted, follow-up, meeting, proposal, won, lost, do-not-contact.

## When to Use
- "log <business>", "add lead ...", "mark <business> as contacted", "what leads do I have", "who should I follow up".
- After find-leads, when the user picks leads to keep.
- After the user says he called / emailed / visited a lead.

## Quick Reference
```bash
L="python3 $HOME/hermesEngine/scripts/leads.py"
$L list                       # all leads
$L list --status follow-up    # filter
$L due --limit 5              # who to contact next
$L add --business "Smith Plumbing" --suburb Springfield --trade plumber \
       --contact "0400 000 000" --next-step "Call Tue AM" --notes "No website, 4.8 on Google"
$L update --business "Smith Plumbing" --status contacted --contacted \
       --next-step "Follow up Fri" --append-notes "Spoke to Dave, send examples"
```
`--contacted` sets last_contact to today (Australia/Sydney). Use `--last-contact YYYY-MM-DD` for a past date. If two leads share a name, add `--suburb`.

## Procedure
1. Work out the action (add / update / list / due) and the fields from the user's message. Ask one short question only if the business name or suburb is missing.
2. Run the matching command. Quote every value.
3. Reply in one or two lines: what changed, plus the lead's next step.

## Pitfalls
- There is no delete command, on purpose. To remove a lead, ask the user first; if he says yes, tell him to delete the row himself (or set status `lost` / `do-not-contact`).
- Never contact a lead from here. This skill only edits the log.
- Don't paste the whole CSV into chat unless asked. Use `list` / `due`.
- A status outside the list is rejected: map words like "called" -> contacted, "keen" -> meeting, "not interested" -> lost.

## Verification
The script prints `added:` / `updated:`; `$L list` shows the new values.
