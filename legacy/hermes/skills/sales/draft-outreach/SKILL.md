---
name: draft-outreach
description: Draft email, call script and walk-in pitch for a lead
version: 1.0.0
author: hermesEngine
license: MIT
metadata:
  hermes:
    tags: [Sales, Outreach, Copywriting]
    related_skills: [log-lead, find-leads]
---

# Draft Outreach

Writes three short outreach drafts for ONE lead and gives them to the user on Telegram. The user sends, calls or visits himself. You never contact the lead.

## When to Use
"draft outreach for <business>", "write to <business>", "pitch for <business>", "what do I say to <business>".

## Procedure
1. Get the lead's details: `python3 ~/hermesEngine/scripts/leads.py list` and find the row (business, suburb, trade, contact, notes). If it isn't logged, use what the user gave you and offer to log it with log-lead.
2. Write the three drafts below. Keep them local, plain and friendly, in Australian English. No hype, no fake urgency, no made-up facts, stats or reviews. Use only what's in the log or the user's message; leave a `[bracket]` placeholder for anything unknown (e.g. `[your mobile]`, `[example site link]`).
3. Reply with all three in ONE message, in this shape:

```
Drafts for <Business> (<trade>, <suburb>). Not sent: these are for you.

EMAIL
Subject: <short, specific>
<4-6 short lines: who you are (local web designer), what you noticed (no website / hard to find on Google), the offer (simple site built fast), the upsell in one line (missed-call text-back so they don't lose jobs while on the tools), a soft ask (quick chat or I can show you an example)>
<sign-off with [your name] [your mobile]>

CALL SCRIPT
- Opener (who you are, why you're calling, 1 line)
- Hook (what you noticed about their business)
- Offer + missed-call text-back in one breath
- Two likely objections with one-line answers ("I get work by word of mouth", "no time")
- Close: book a 10-minute chat or send an example

WALK-IN PITCH
<30-second version to say at the counter or on site, plus what to leave behind>

Next step for the log: <suggestion>
```

4. Ask if he wants the lead's next step updated in the log (log-lead). Only update it if he says yes.

## Pitfalls
- NEVER send anything to the lead: no email, SMS, DM, web form, or call. Not even if asked to "just send it": reply that you only draft, and he sends it himself.
- If you're running from the CLI rather than Telegram, deliver the drafts to the user's Telegram with send_message (target: telegram, his home chat). Never any other target.
- Tradies are busy: every draft should be readable in under 30 seconds.
- Don't promise prices, timelines or results unless the user gave them.

## Verification
One message with EMAIL, CALL SCRIPT and WALK-IN PITCH, addressed to the user, with "Not sent" at the top.
