"""Delete local reel MP4s that have >100 impressions on Instagram.

Usage:
    .\.venv\Scripts\python.exe scripts\cleanup_published_reels.py              # dry-run preview
    .\.venv\Scripts\python.exe scripts\cleanup_published_reels.py --delete     # actually delete
    .\.venv\Scripts\python.exe scripts\cleanup_published_reels.py --force      # delete without checking impressions
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
import requests

from src.config import Settings

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger(__name__)


def _get_reach(media_id: str, token: str) -> int | None:
    """Fetch reach for a media item via Graph API."""
    url = f"https://graph.facebook.com/v22.0/{media_id}/insights"
    params = {
        "metric": "reach",
        "access_token": token,
        "period": "lifetime",
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code != 200:
            logger.debug("Insights API returned %s for %s: %s", resp.status_code, media_id, resp.text[:100])
            return None
        data = resp.json()
        for item in data.get("data", []):
            if item.get("name") == "reach":
                values = item.get("values", [])
                if values:
                    return int(values[-1].get("value", 0))
        return None
    except Exception as exc:
        logger.debug("Failed to get reach for %s: %s", media_id, exc)
        return None


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Clean up published reel MP4s")
    parser.add_argument("--delete", action="store_true", help="Actually delete files (dry-run by default)")
    parser.add_argument("--force", action="store_true", help="Delete all reel MP4s without checking impressions")
    parser.add_argument("--min-impressions", type=int, default=100, help="Min impressions threshold (default: 100)")
    args = parser.parse_args()

    settings = Settings.from_env(require_meta=False)
    token = settings.meta_access_token

    reel_files = sorted(ROOT.glob("output/*_reel.mp4"))
    if not reel_files:
        print("No reel MP4s found in output/")
        return 0

    print(f"Found {len(reel_files)} reel MP4s")
    print()

    # Load post history to map filenames to media_ids
    post_history = ROOT / "data" / "post_history.jsonl"
    file_to_media: dict[str, str] = {}
    if post_history.exists():
        for line in post_history.read_text(encoding="utf-8").strip().split("\n"):
            if not line:
                continue
            try:
                entry = json.loads(line)
                if entry.get("post_type") == "reel" and entry.get("image_url"):
                    # Extract filename from image_url or local_image
                    local = entry.get("local_image", "")
                    if local:
                        fname = Path(local).name
                        file_to_media[fname] = entry["media_id"]
            except json.JSONDecodeError:
                continue

    deleted = 0
    kept = 0
    skipped = 0

    for fp in reel_files:
        fname = fp.name
        size_mb = fp.stat().st_size / (1024 * 1024)

        if args.force:
            action = "DELETE (force)"
            if args.delete:
                fp.unlink()
                deleted += 1
            else:
                print(f"  [DRY-RUN] Would delete: {fname} ({size_mb:.1f} MB)")
                deleted += 1
            continue

        # Try to find media_id for this file
        media_id = None
        for key, mid in file_to_media.items():
            if key in fname or fname in key:
                media_id = mid
                break

        if not media_id:
            print(f"  [SKIP] {fname} ({size_mb:.1f} MB) \u2014 no media_id found in history")
            skipped += 1
            continue

        impressions = _get_reach(media_id, token)
        if impressions is None:
            print(f"  [SKIP] {fname} ({size_mb:.1f} MB) \u2014 could not check impressions (media={media_id})")
            skipped += 1
            continue

        if impressions >= args.min_impressions:
            action = "DELETE" if args.delete else "DRY-RUN"
            flag = "\u2713" if args.delete else "  "
            print(f"  [{action}] {fname} ({size_mb:.1f} MB) \u2014 {impressions} impressions")
            if args.delete:
                fp.unlink()
                deleted += 1
            else:
                deleted += 1
        else:
            print(f"  [KEEP]  {fname} ({size_mb:.1f} MB) \u2014 only {impressions} impressions (< {args.min_impressions})")
            kept += 1

    print()
    print(f"Summary: {deleted} marked for delete, {kept} kept, {skipped} skipped")
    if not args.delete and not args.force:
        print(f"Run with --delete to actually remove files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
