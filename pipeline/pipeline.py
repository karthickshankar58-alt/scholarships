"""
pipeline.py — end-to-end orchestrator.

Order of operations:
  1. dedupe.py: merges seed_scholarships.json into scholarships_master.json
  2. freshness.py: recomputes urgency/status based on today's date and parsed deadlines
  3. (optional) fetch.py: pings source URLs, updates fetch_report.json (network calls)
  4. publish.py: projects master → scholarships.json + inline updates dashboard.html

Extractor (LLM-based automatic scholarship extraction from newly fetched
pages) is a Milestone-2 step and is not wired into this MVP orchestrator.
When ready, add `extract.py` between fetch and dedupe.

Usage:
    python pipeline.py                 # merge + freshness + publish (no network)
    python pipeline.py --fetch         # also fetch source URLs (network)
    python pipeline.py --fetch --pw    # fetch with Playwright fallback
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def run_step(name, cmd):
    print(f"\n=== [{name}] ===")
    r = subprocess.run(cmd, cwd=ROOT, capture_output=False)
    if r.returncode != 0:
        print(f"[pipeline] step '{name}' exited with {r.returncode}")
        sys.exit(r.returncode)


def main():
    args = sys.argv[1:]
    do_fetch = "--fetch" in args
    use_pw = "--pw" in args
    limit = None
    for a in args:
        if a.startswith("--limit="):
            limit = int(a.split("=", 1)[1])

    run_step("dedupe", [sys.executable, "dedupe.py"])
    run_step("freshness", [sys.executable, "freshness.py"])

    if do_fetch:
        cmd = [sys.executable, "fetch.py"]
        if use_pw:
            cmd.append("--playwright")
        if limit:
            cmd.append(f"--limit={limit}")
        run_step("fetch", cmd)

    run_step("publish", [sys.executable, "publish.py"])
    print("\n[pipeline] done.")


if __name__ == "__main__":
    main()
