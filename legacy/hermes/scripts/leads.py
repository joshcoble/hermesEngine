#!/usr/bin/env python3
"""Lead log helper for Jarvis (stdlib only).

The log is a CSV at ~/hermesEngine/data/leads.csv (override with LEADS_CSV).
It holds real business contacts, so it is gitignored and never committed.

There is deliberately NO delete command: removing leads needs the user's OK
and is done by hand.

Usage:
  leads.py init
  leads.py list [--status STATUS] [--json]
  leads.py due [--limit N] [--days D] [--json]
  leads.py add --business B --suburb S --trade T [--contact C] [--status new]
               [--next-step X] [--notes X] [--contacted]
  leads.py update --business B [--suburb S] [--trade T] [--contact C]
               [--status X] [--next-step X] [--notes X] [--append-notes X]
               [--contacted] [--last-contact YYYY-MM-DD]
"""
import argparse
import csv
import json
import os
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

FIELDS = ["business", "suburb", "trade", "contact", "status",
          "last_contact", "next_step", "notes"]
STATUSES = ["new", "contacted", "follow-up", "meeting", "proposal",
            "won", "lost", "do-not-contact"]
ACTIVE = {"new", "contacted", "follow-up", "meeting", "proposal"}
TZ = ZoneInfo("Australia/Sydney")
CSV_PATH = Path(os.environ.get(
    "LEADS_CSV", Path.home() / "hermesEngine" / "data" / "leads.csv")).expanduser()


def today() -> date:
    return datetime.now(TZ).date()


def load() -> list[dict]:
    if not CSV_PATH.exists():
        return []
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [{k: (r.get(k) or "").strip() for k in FIELDS} for r in rows]


def save(rows: list[dict]) -> None:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=CSV_PATH.parent, prefix=".leads_", suffix=".csv")
    with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, CSV_PATH)
    os.chmod(CSV_PATH, 0o600)


def find(rows, business, suburb=None):
    b = business.strip().lower()
    hits = [r for r in rows if r["business"].lower() == b
            and (suburb is None or r["suburb"].lower() == suburb.strip().lower())]
    return hits


def days_since(d: str):
    try:
        return (today() - date.fromisoformat(d)).days
    except ValueError:
        return None


def check_status(s):
    if s and s not in STATUSES:
        sys.exit(f"error: status must be one of {', '.join(STATUSES)}")


def out(rows, as_json):
    if as_json:
        print(json.dumps(rows, indent=2))
        return
    if not rows:
        print("(no leads)")
        return
    for r in rows:
        last = r["last_contact"] or "never"
        print(f"- {r['business']} ({r['trade']}, {r['suburb']}) | {r['status']} | "
              f"last: {last} | next: {r['next_step'] or '-'} | {r['contact'] or 'no contact'}")


def cmd_init(a):
    if CSV_PATH.exists():
        print(f"exists: {CSV_PATH}")
    else:
        save([])
        print(f"created: {CSV_PATH}")


def cmd_list(a):
    rows = load()
    if a.status:
        rows = [r for r in rows if r["status"] == a.status]
    out(rows, a.json)


def cmd_due(a):
    """Leads worth contacting today: active, and never contacted or quiet for >= days."""
    due = []
    for r in load():
        if r["status"] not in ACTIVE:
            continue
        ds = days_since(r["last_contact"]) if r["last_contact"] else None
        if r["last_contact"] and ds is not None and ds < a.days:
            continue
        # follow-ups first (oldest contact first), then never-contacted leads
        due.append((0 if ds is not None else 1, -(ds or 0), r))
    due.sort(key=lambda t: (t[0], t[1]))
    out([t[2] for t in due[: a.limit]], a.json)


def cmd_add(a):
    check_status(a.status)
    rows = load()
    if find(rows, a.business, a.suburb):
        sys.exit(f"error: '{a.business}' in {a.suburb} is already logged; use update")
    rows.append({
        "business": a.business.strip(), "suburb": a.suburb.strip(),
        "trade": a.trade.strip(), "contact": (a.contact or "").strip(),
        "status": a.status, "last_contact": today().isoformat() if a.contacted else "",
        "next_step": (a.next_step or "").strip(), "notes": (a.notes or "").strip(),
    })
    save(rows)
    print(f"added: {a.business} ({a.suburb})")


def cmd_update(a):
    check_status(a.status)
    rows = load()
    hits = find(rows, a.business, a.suburb)
    if not hits:
        sys.exit(f"error: no lead named '{a.business}'" + (f" in {a.suburb}" if a.suburb else ""))
    if len(hits) > 1:
        sys.exit(f"error: several leads named '{a.business}'; pass --suburb")
    r = hits[0]
    for field, val in (("trade", a.trade), ("contact", a.contact), ("status", a.status),
                       ("next_step", a.next_step), ("notes", a.notes)):
        if val is not None:
            r[field] = val.strip()
    if a.append_notes:
        r["notes"] = (r["notes"] + "; " if r["notes"] else "") + a.append_notes.strip()
    if a.last_contact:
        date.fromisoformat(a.last_contact)  # validate
        r["last_contact"] = a.last_contact
    elif a.contacted:
        r["last_contact"] = today().isoformat()
    save(rows)
    print(f"updated: {r['business']} ({r['suburb']}) -> {r['status']}")


def main():
    p = argparse.ArgumentParser(description="Jarvis lead log")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)

    s = sub.add_parser("list"); s.set_defaults(fn=cmd_list)
    s.add_argument("--status"); s.add_argument("--json", action="store_true")

    s = sub.add_parser("due"); s.set_defaults(fn=cmd_due)
    s.add_argument("--limit", type=int, default=5)
    s.add_argument("--days", type=int, default=3, help="follow up after this many quiet days")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("add"); s.set_defaults(fn=cmd_add)
    for f in ("--business", "--suburb", "--trade"):
        s.add_argument(f, required=True)
    s.add_argument("--contact"); s.add_argument("--status", default="new")
    s.add_argument("--next-step"); s.add_argument("--notes")
    s.add_argument("--contacted", action="store_true", help="set last contact to today")

    s = sub.add_parser("update"); s.set_defaults(fn=cmd_update)
    s.add_argument("--business", required=True)
    for f in ("--suburb", "--trade", "--contact", "--status", "--next-step",
              "--notes", "--append-notes", "--last-contact"):
        s.add_argument(f)
    s.add_argument("--contacted", action="store_true", help="set last contact to today")

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
