"""
dedupe.py — merges the curated seed + any newly extracted entries into
scholarships_master.json, collapsing near-duplicates by (name, provider) fuzzy match.

The master file is the single source of truth. The dashboard reads a
publish artifact derived from it.

Usage:
    python dedupe.py            # merges seed_scholarships.json into master
    python dedupe.py --dry-run  # shows what would merge, no write
"""

import json
from pathlib import Path
from datetime import datetime, timezone
from rapidfuzz import fuzz

ROOT = Path(__file__).parent
SEED = ROOT / "seed_scholarships.json"
MASTER = ROOT / "scholarships_master.json"

# Threshold above which two (name, provider) pairs are treated as the same scholarship
NAME_MATCH = 88
PROVIDER_MATCH = 82


def key(s):
    return (s.get("name", "").lower().strip(), s.get("provider", "").lower().strip())


def fuzzy_same(a, b):
    a_name, a_prov = a
    b_name, b_prov = b
    if fuzz.token_set_ratio(a_name, b_name) < NAME_MATCH:
        return False
    if a_prov and b_prov and fuzz.token_set_ratio(a_prov, b_prov) < PROVIDER_MATCH:
        return False
    return True


def merge_entry(existing, new):
    """Keep existing values, add missing ones, merge source_urls list."""
    merged = dict(existing)
    for k, v in new.items():
        if k in ("id", "source_urls", "first_seen"):
            continue
        if not merged.get(k) and v:
            merged[k] = v
    # Union source URLs
    existing_urls = set(existing.get("source_urls", []) or [])
    new_urls = set(new.get("source_urls", []) or [])
    if new.get("official_url"):
        new_urls.add(new["official_url"])
    if existing.get("official_url"):
        existing_urls.add(existing["official_url"])
    merged["source_urls"] = sorted(existing_urls | new_urls)
    merged["last_merged_at"] = datetime.now(timezone.utc).isoformat()
    return merged


def run(dry_run=False):
    if not SEED.exists():
        print(f"[dedupe] seed_scholarships.json not found — nothing to merge")
        return

    seed_data = json.loads(SEED.read_text())
    seed_entries = seed_data.get("scholarships", [])

    if MASTER.exists():
        master_data = json.loads(MASTER.read_text())
        master_entries = master_data.get("scholarships", [])
    else:
        master_data = {"generated_at": datetime.now(timezone.utc).isoformat(), "scholarships": []}
        master_entries = []

    added, merged_count = 0, 0
    for new in seed_entries:
        new_key = key(new)
        found_idx = None
        for i, existing in enumerate(master_entries):
            if fuzzy_same(new_key, key(existing)):
                found_idx = i
                break
        if found_idx is None:
            new.setdefault("first_seen", datetime.now(timezone.utc).isoformat())
            master_entries.append(new)
            added += 1
        else:
            master_entries[found_idx] = merge_entry(master_entries[found_idx], new)
            merged_count += 1

    print(f"[dedupe] added={added} merged={merged_count} total={len(master_entries)}")

    if dry_run:
        return

    master_data["scholarships"] = master_entries
    master_data["last_dedupe_at"] = datetime.now(timezone.utc).isoformat()
    MASTER.write_text(json.dumps(master_data, indent=2))
    print(f"[dedupe] wrote {MASTER.name}")


if __name__ == "__main__":
    import sys
    run(dry_run="--dry-run" in sys.argv)
