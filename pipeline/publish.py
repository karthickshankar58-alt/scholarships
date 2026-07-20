"""
publish.py — reads scholarships_master.json, projects to the shape
the dashboard.html expects, and writes it back to the folder root as
scholarships.json (the file the dashboard's embedded DATA block mirrors).

Also (optionally) rewrites dashboard.html's DATA block inline so the
dashboard is truly self-updating after each pipeline run.
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
FOLDER_ROOT = ROOT.parent  # this is the public-repo root once deployed
MASTER = ROOT / "scholarships_master.json"
PUBLIC = FOLDER_ROOT / "scholarships.json"
# In the online version the file is index.html at repo root (renamed from dashboard.html)
DASHBOARD = FOLDER_ROOT / "index.html"
if not DASHBOARD.exists():
    # local dev fallback
    DASHBOARD = FOLDER_ROOT / "dashboard.html"


PUBLIC_FIELDS = [
    "id", "name", "provider", "country", "level", "amount", "deadline",
    "target_intake_year", "urgency", "fit", "type", "how_to_apply",
    "eligibility", "docs", "notes", "requires_admit", "official_url",
    "verified", "status",
]


def project(entry: dict) -> dict:
    out = {}
    for f in PUBLIC_FIELDS:
        if f in entry:
            out[f] = entry[f]
    # ensure defaults for shape stability
    out.setdefault("urgency", "WATCHLIST")
    out.setdefault("fit", 5)
    out.setdefault("verified", False)
    out.setdefault("requires_admit", True)
    out.setdefault("status", "watchlist")
    out.setdefault("docs", [])
    return out


def build():
    if not MASTER.exists():
        print(f"[publish] {MASTER.name} not found — nothing to publish")
        return None
    master = json.loads(MASTER.read_text())
    entries = [project(s) for s in master.get("scholarships", [])]
    # Sort: URGENT first, then MEDIUM, WATCHLIST, closed last; then fit desc
    urgency_ord = {"URGENT": 0, "MEDIUM": 1, "WATCHLIST": 2}
    entries.sort(key=lambda s: (
        1 if s.get("status") == "closed" else 0,
        urgency_ord.get(s.get("urgency", "WATCHLIST"), 3),
        -(s.get("fit") or 0),
    ))
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scholarships": entries,
    }
    PUBLIC.write_text(json.dumps(payload, indent=2))
    print(f"[publish] Wrote {PUBLIC} ({len(entries)} scholarships)")
    return payload


def rewrite_dashboard_data(payload):
    if not DASHBOARD.exists():
        print("[publish] dashboard.html not present, skipping inline update")
        return
    html = DASHBOARD.read_text()
    pattern = re.compile(r"/\*__DATA_START__\*/[\s\S]*?/\*__DATA_END__\*/")
    if not pattern.search(html):
        print("[publish] DATA markers not found in dashboard.html, skipping inline update")
        return
    data_json = json.dumps(payload, separators=(",", ":"))
    replacement = f"/*__DATA_START__*/{data_json}/*__DATA_END__*/"
    # Use a lambda so re.sub does NOT interpret backslash-escape sequences
    # inside the JSON (e.g. …) as re replacement templates.
    replaced = pattern.sub(lambda m: replacement, html)
    DASHBOARD.write_text(replaced)
    print(f"[publish] Refreshed dashboard.html DATA block ({len(data_json)} chars)")


if __name__ == "__main__":
    p = build()
    if p:
        rewrite_dashboard_data(p)
