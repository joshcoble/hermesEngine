---
name: find-leads
description: Run the user's lead-finder tool for businesses with no website
version: 0.1.0
author: hermesEngine
license: MIT
metadata:
  hermes:
    tags: [Sales, Leads, Prospecting]
    related_skills: [log-lead, draft-outreach]
---

# Find Leads

Wraps the user's own Python lead-finder, which finds local businesses with no website.

## Status: NOT CONFIGURED YET
The lead-finder tool is not on this Mac yet. Until it is:
- Tell the user: "The lead-finder isn't set up on this Mac yet. Once it's here, give me its path and how you run it, and I'll wire it in."
- Do NOT search the drive for it, write a replacement scraper, sign up for any API, or install anything.
- Offer instead to log leads he found himself (log-lead).

## When to Use
"find leads", "find plumbers in Springfield", "any tradies without websites in Riverside".

## Procedure (once configured)
<!-- Fill in when the tool's path and usage are known:
1. Run: cd <TOOL_DIR> && python3 <ENTRYPOINT> <ARGS for trade/suburb>
2. Parse its output into: business, suburb, trade, contact.
3. Drop anything already in the log (python3 ~/hermesEngine/scripts/leads.py list).
4. Reply with a short numbered list (max 10) and ask which ones to log.
5. Log only the ones he picks, with log-lead (status new).
-->

## Pitfalls
- Read-only on the outside world: running the tool must not contact any business.
- Never spend money (paid API calls, credits) or sign up for anything without asking first.
- Results are real business contacts: they go only to the user and the gitignored lead log.
