"""Check best reel performance — run this tomorrow to compare against baseline.

Usage:
    .\.venv\Scripts\python.exe scripts\check_best_reel.py
"""

from __future__ import annotations
import json, os, sys, requests
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

IST = timezone(timedelta(hours=5, minutes=30))
CHECKPOINT = ROOT / "output" / "best_reel_checkpoint.json"

if not CHECKPOINT.exists():
    print("  No checkpoint found. Run publish_best_reel.py first.")
    sys.exit(1)

cp = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
slug = cp["slug"]
media_id = cp.get("media_id", "") or ""
published_at = cp["published_at"]
check_at = cp.get("check_at", "?")

# Try to find media_id from best reel log
best_log = ROOT / "output" / "best_reel_log.json"
if best_log.exists():
    data = json.loads(best_log.read_text(encoding="utf-8"))
    for entry in data if isinstance(data, list) else []:
        if entry.get("slug") == slug:
            media_id = entry.get("media_id", "")
            break

# Also scan post_history for it
if not media_id:
    post_hist = ROOT / "data" / "post_history.jsonl"
    if post_hist.exists():
        for line in post_hist.read_text(encoding="utf-8").splitlines():
            if not line.strip(): continue
            ph = json.loads(line)
            if slug in str(ph.get("title", "")).lower():
                media_id = ph.get("media_id", "") or ""
                if media_id:
                    break

token = os.environ.get("META_ACCESS_TOKEN", "")
ig = os.environ.get("IG_USER_ID", "")
ver = os.environ.get("GRAPH_API_VERSION", "v22.0")

print(f"\n{'='*60}")
print(f"  BEST REEL PERFORMANCE CHECK")
print(f"{'='*60}")
print(f"  Slug:       {slug}")
print(f"  Published:  {published_at}")
print(f"  Check at:   {check_at}")
print(f"  Now:        {datetime.now(IST).isoformat()}")
print()

if not media_id:
    print("  Media ID not found yet (may still be processing)")
    # Try to find by recent media — search deeper with pagination
    print("  Fetching recent media to find it...")
    seen = set()
    after = None
    for page in range(5):  # up to 5 pages × 50 = 250 posts
        params = {"fields": "id,caption,timestamp,like_count",
                   "limit": 50, "access_token": token}
        if after:
            params["after"] = after
        r = requests.get(f"https://graph.facebook.com/{ver}/{ig}/media",
            params=params, timeout=15)
        if not r.ok:
            break
        data = r.json().get("data", [])
        if not data:
            break
        for post in data:
            cap = (post.get("caption") or "")[:80].lower()
            pid = post["id"]
            if pid in seen:
                continue
            seen.add(pid)
            # Match by slug keywords from checkpoint
            slug_lower = slug.lower().replace("_", " ")
            keywords = slug_lower.split()
            if all(k in cap for k in keywords):
                media_id = pid
                print(f"  Found by caption: {media_id}")
                break
        if media_id:
            break
        paging = r.json().get("paging", {})
        after = (paging.get("cursors") or {}).get("after")
        if not after:
            break

if not media_id:
    print("  [ERROR] Could not find the best reel. Check manually.")
    sys.exit(1)

# Save found media_id back to best_reel_log.json so future checks find it faster
if media_id:
    try:
        best_log_data = json.loads(best_log.read_text(encoding="utf-8"))
        for entry in best_log_data if isinstance(best_log_data, list) else []:
            if entry.get("slug") == slug and not entry.get("media_id"):
                entry["media_id"] = media_id
                best_log.write_text(json.dumps(best_log_data, indent=2, ensure_ascii=False), encoding="utf-8")
                break
    except Exception:
        pass

# Fetch insights
r = requests.get(f"https://graph.facebook.com/{ver}/{media_id}/insights",
    params={"metric": "reach,likes,views,saved,shares",
            "access_token": token, "period": "lifetime"}, timeout=15)

results = {"media_id": media_id, "slug": slug}
baseline = cp.get("initial_metrics", {})
targets = {"views": 1000, "likes": 20, "reach": 500}

if r.ok:
    for item in r.json().get("data", []):
        name = item.get("name","")
        vals = item.get("values",[])
        if vals:
            results[name.lower()] = vals[0].get("value",0)
else:
    print(f"  Insights API error: {r.text[:100]}")
    results = {"reach": 0, "likes": 0, "views": 0, "saved": 0, "shares": 0}

print(f"  MEDIA ID:  {media_id}")
print(f"\n  {'Metric':<20} {'Result':>8} {'Target':>8} {'Status':>10}")
print(f"  {'-'*50}")
for metric, target in targets.items():
    val = results.get(metric, 0)
    status = "PASS" if val >= target else "FAIL"
    print(f"  {metric:<20} {val:>8} {target:>8} {status:>10}")

print(f"\n  Saved: {results.get('saved', 0)}  |  Shares: {results.get('shares', 0)}")
print()

# Overall verdict
passed = all(results.get(m, 0) >= t for m, t in targets.items())
if passed:
    print(f"  [PASS] Best reel is performing ABOVE baseline!")
    print(f"  The winning strategy is working. Keep running this pipeline.")
else:
    print(f"  [INFO] Best reel is below target (may need more time to settle)")
    print(f"  Baseline average: 100-150 views. Current: {results.get('views', 0)} views.")

# Save updated checkpoint
cp["results"] = results
cp["checked_at"] = datetime.now(IST).isoformat()
CHECKPOINT.write_text(json.dumps(cp, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\n  Checkpoint updated: {CHECKPOINT}")
