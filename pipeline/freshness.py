"""
freshness.py — parses deadlines from cached content and updates scholarship status.

For each scholarship in scholarships_master.json:
  - Parse its deadline into a date if possible
  - Compute days_left
  - Classify urgency: URGENT (<=30), MEDIUM (<=90), WATCHLIST (>90 or no fixed date)
  - Mark status="closed" if the parsed deadline is in the past
  - Bump last_verified_at

The idea is: this runs daily. Nothing here talks to the network. It just
re-computes flags on the local master file based on the current date.
Actual URL health checks live in fetch.py.
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from dateutil import parser as dateparser

ROOT = Path(__file__).parent
MASTER = ROOT / "scholarships_master.json"


MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|" \
         "January|February|March|April|May|June|July|August|September|October|November|December"

DATE_PATTERNS = [
    re.compile(rf"\b(\d{{1,2}})\s+({MONTHS})[a-z]*\s+(20\d{{2}})\b", re.IGNORECASE),
    re.compile(rf"\b({MONTHS})[a-z]*\s+(\d{{1,2}}),?\s+(20\d{{2}})\b", re.IGNORECASE),
    re.compile(r"\b(20\d{2})[-/](\d{1,2})[-/](\d{1,2})\b"),
]


def try_parse_deadline(text: str):
    if not text or not isinstance(text, str):
        return None
    for pat in DATE_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        try:
            return dateparser.parse(m.group(0), dayfirst=True, fuzzy=True).date()
        except Exception:
            continue
    return None


def classify_urgency(days_left, deadline_text):
    if days_left is None:
        return "WATCHLIST"
    if days_left < 0:
        return "CLOSED"
    if days_left <= 30:
        return "URGENT"
    if days_left <= 90:
        return "MEDIUM"
    return "WATCHLIST"


def refresh(now=None):
    if not MASTER.exists():
        print(f"[freshness] {MASTER.name} does not exist yet — skipping")
        return
    data = json.loads(MASTER.read_text())
    today = (now or datetime.now(timezone.utc).date())
    changed = 0
    for s in data.get("scholarships", []):
        deadline_text = s.get("deadline", "")
        parsed = try_parse_deadline(deadline_text)
        prev_urgency = s.get("urgency")
        prev_status = s.get("status")

        if parsed:
            days_left = (parsed - today).days
            s["parsed_deadline"] = parsed.isoformat()
            s["days_left"] = days_left
        else:
            s["parsed_deadline"] = None
            s["days_left"] = None
            days_left = None

        urgency = classify_urgency(days_left, deadline_text)
        if urgency == "CLOSED":
            s["status"] = "closed"
            s["urgency"] = "WATCHLIST"
        else:
            s["urgency"] = urgency

        s["last_freshness_check"] = today.isoformat()
        if prev_urgency != s.get("urgency") or prev_status != s.get("status"):
            changed += 1

    data["last_refreshed_at"] = datetime.now(timezone.utc).isoformat()
    MASTER.write_text(json.dumps(data, indent=2))
    print(f"[freshness] Updated {len(data.get('scholarships', []))} rows, {changed} changed classification")


if __name__ == "__main__":
    refresh()
