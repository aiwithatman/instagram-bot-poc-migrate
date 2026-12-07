"""Delete Instagram media via EAG (Facebook Login) token.

Usage:
    python scripts/delete_post.py <media_id> [media_id...]
    python scripts/delete_post.py --slug yamamoto_bankai_tybw
    python scripts/delete_post.py --slug yamamoto_bankai_tybw --republish
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher
from src.config import Settings


def find_media_ids_by_slug(slug: str) -> list[dict]:
    """Search post_history.jsonl for entries with matching batch_key."""
    path = ROOT / "data" / "post_history.jsonl"
    if not path.exists():
        return []
    results = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            post = json.loads(line)
            bk = post.get("extra", {}).get("batch_key", "")
            if slug in bk or slug in post.get("title", "").lower():
                results.append({
                    "media_id": post.get("media_id", ""),
                    "title": post.get("title", ""),
                    "published_at": post.get("published_at", ""),
                })
        except json.JSONDecodeError:
            continue
    return results


def delete_media(publisher: InstagramPublisher, media_id: str) -> bool:
    """Delete a single media post. Uses EAG token (graph.facebook.com)."""
    try:
        publisher.delete_media(media_id)
        print(f"  [DEL] {media_id} — deleted")
        return True
    except InstagramAPIError as exc:
        print(f"  [DEL] {media_id} — FAILED: {exc}")
        return False


def main() -> int:
    load_dotenv(ROOT / ".env")
    settings = Settings.from_env()

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    media_ids: list[str] = []
    republish = False

    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--slug":
            i += 1
            if i >= len(args):
                print("ERROR: --slug requires a value")
                return 1
            slug = args[i].lower()
            found = find_media_ids_by_slug(slug)
            if not found:
                print(f"No posts found matching slug '{slug}'")
                return 1
            print(f"Found {len(found)} post(s) for '{slug}':")
            for f in found:
                print(f"  {f['media_id']} — {f['title']} ({f['published_at'][:10]})")
                media_ids.append(f["media_id"])
        elif args[i] == "--republish":
            republish = True
        else:
            media_ids.append(args[i])
        i += 1

    if not media_ids:
        print("Usage: python scripts/delete_post.py <media_id> [media_id...]")
        print("       python scripts/delete_post.py --slug <slug> [--republish]")
        return 1

    deleted = 0
    failed = 0
    for mid in media_ids:
        if not mid:
            continue
        if delete_media(publisher, mid):
            deleted += 1
        else:
            failed += 1

    if republish and failed == 0 and deleted > 0:
        print(f"\nRepublishing slug...")
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "publish_scene_reel.py"), slug, "--force-duplicate"],
            cwd=ROOT,
        )

    print(f"\nDone: {deleted} deleted, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
