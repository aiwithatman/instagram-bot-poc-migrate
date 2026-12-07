"""Manage Instagram posts: list, check duplicates, compare views, delete."""
from __future__ import annotations

import io
import json
import logging
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

import requests

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)


@dataclass
class PostInfo:
    media_id: str
    media_product_type: str
    caption: str = ""
    timestamp: str = ""
    permalink: str = ""
    like_count: int = 0
    comments_count: int = 0
    plays: int = 0
    reach: int = 0
    saved: int = 0


def get_token() -> str:
    tok = os.environ.get("META_ACCESS_TOKEN")
    if not tok:
        raise SystemExit("META_ACCESS_TOKEN not set")
    return tok


def get_posts(limit: int = 50) -> list[PostInfo]:
    tok = get_token()
    uid = os.environ["IG_USER_ID"]
    url = f"https://graph.facebook.com/v22.0/{uid}/media"
    posts = []
    params = {
        "fields": "id,media_product_type,caption,timestamp,permalink",
        "limit": limit,
        "access_token": tok,
    }
    while url:
        r = requests.get(url, params=params if url.startswith("https://graph.") else None)
        if r.status_code != 200:
            log.error("Failed to fetch media: %s", r.text[:300])
            break
        data = r.json()
        for m in data.get("data", []):
            cap = (m.get("caption") or "")[:120]
            posts.append(
                PostInfo(
                    media_id=m["id"],
                    media_product_type=m.get("media_product_type", ""),
                    caption=cap,
                    timestamp=m.get("timestamp", "")[:19],
                    permalink=m.get("permalink", ""),
                )
            )
        url = data.get("paging", {}).get("next", "")
        params = {"access_token": tok}
    return posts


def get_insights(post_id: str) -> dict[str, int]:
    """Fetch likes, comments, saved for media via EAG token.
    NOTE: v22.0 does not support plays/impressions/reach for REELS media type."""
    tok = get_token()
    uid = os.environ["IG_USER_ID"]
    metrics = "likes,comments,saved,views"
    r = requests.get(
        f"https://graph.facebook.com/v22.0/{post_id}/insights",
        params={
            "metric": metrics,
            "period": "lifetime",
            "access_token": tok,
        },
    )
    if r.status_code != 200:
        log.warning("Insights failed for %s: %s", post_id, r.text[:200])
        return {}
    data = r.json().get("data", [])
    result = {}
    for item in data:
        name = item.get("name", "").lower()
        vals = item.get("values", [])
        if vals:
            result[name] = vals[0].get("value", 0)
    return result


def delete_post(post_id: str) -> bool:
    """Delete a media post using EAG token."""
    tok = get_token()
    r = requests.delete(
        f"https://graph.facebook.com/v22.0/{post_id}",
        params={"access_token": tok},
    )
    if r.status_code == 200:
        log.info("Deleted %s", post_id)
        return True
    log.error("Delete failed for %s: %s", post_id, r.text[:200])
    return False


def normalize_title(title: str) -> str:
    t = title.lower().replace("-", " ").replace("_", " ")
    import re
    t = re.sub(r"[^\w\s]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def find_duplicates(posts: list[PostInfo]) -> list[list[PostInfo]]:
    """Group posts that reference the same character/scene by caption similarity."""
    from difflib import SequenceMatcher

    groups: list[list[PostInfo]] = []
    used = set()
    for i, a in enumerate(posts):
        if i in used:
            continue
        group = [a]
        used.add(i)
        cap_a = (a.caption or "").lower()[:80]
        for j, b in enumerate(posts):
            if j in used:
                continue
            cap_b = (b.caption or "").lower()[:80]
            # Check if both mention the same character name
            names_a = {w for w in cap_a.split() if w in ("kumadori", "fukuro", "fukurou", "chapapa")}
            names_b = {w for w in cap_b.split() if w in ("kumadori", "fukuro", "fukurou", "chapapa")}
            if names_a & names_b:
                ratio = SequenceMatcher(None, cap_a[:40], cap_b[:40]).ratio()
                if ratio > 0.3:
                    group.append(b)
                    used.add(j)
        if len(group) > 1:
            groups.append(group)
    return groups


def cmd_list(args: list[str]) -> int:
    posts = get_posts()
    print(f"\n{'ID':<20} {'Type':<8} {'Likes':<6} {'Reach':<7} {'Timestamp':<20} Caption")
    print("-" * 120)
    for p in posts:
        ins = get_insights(p.media_id)
        likes = ins.get("likes", "?")
        reach = ins.get("reach", "?")
        ts = p.timestamp or "?"
        print(f"{p.media_id:<20} {p.media_product_type:<8} {str(likes):<6} {str(reach):<7} {ts:<20} {p.caption[:60]}")
    return 0


def cmd_check(args: list[str]) -> int:
    posts = get_posts()
    groups = find_duplicates(posts)
    if not groups:
        print("No duplicate groups found.")
        return 0
    print(f"\nFound {len(groups)} duplicate group(s):")
    print("=" * 80)
    for g in groups:
        print(f"\nGroup ({len(g)} posts):")
        for p in g:
            ins = get_insights(p.media_id)
            plays = ins.get("views", 0) or ins.get("likes", 0)
            likes = ins.get("like_count", 0)
            print(f"  {p.media_id} | plays={plays} likes={likes} | {p.timestamp} | {p.caption[:60]}")
    return 0


def cmd_cleanup(args: list[str]) -> int:
    """Find duplicates and flag lower-liked ones for manual deletion.
    NOTE: Instagram Graph API does NOT support deleting published media.
    You must delete from the Instagram app manually."""
    dry_run = "--dry-run" in args
    posts = get_posts()
    groups = find_duplicates(posts)
    if not groups:
        print("No duplicates found.")
        return 0

    total_to_delete = 0
    for g in groups:
        print(f"\nGroup ({len(g)} posts):")
        scored = []
        for p in g:
            ins = get_insights(p.media_id)
            likes = ins.get("likes", 0)
            reach = ins.get("reach", 0)
            scored.append((likes, reach, p))
            print(f"  {p.media_id} likes={likes} reach={reach} {p.caption[:60]}")

        scored.sort(key=lambda x: x[0], reverse=True)
        keep = scored[0][2]
        to_delete = [s[2] for s in scored[1:]]
        like_map = {s[2].media_id: s[0] for s in scored}
        print(f"  Keep: {keep.media_id} (likes={scored[0][0]})")
        for p in to_delete:
            print(f"  DELETE (manual): {p.media_id} (likes={like_map.get(p.media_id, '?')})")
            if not dry_run:
                try:
                    ok = delete_post(p.media_id)
                    if ok:
                        total_to_delete += 1
                except Exception:
                    print(f"    API delete failed — must delete from Instagram app")
                    total_to_delete += 0  # count as needing manual deletion

    if total_to_delete:
        print(f"\nDeleted {total_to_delete} via API (containers). Remaining published posts must be deleted manually from the Instagram app.")
    else:
        print(f"\n⚠️ Published Instagram media cannot be deleted via the Graph API.")
        print(f"   To remove duplicates, open Instagram → profile → find the post → ⋮ → Delete")
    return 0


def cmd_delete(args: list[str]) -> int:
    """Delete specific media IDs."""
    if not args:
        print("Usage: delete <media_id1> [media_id2 ...]")
        return 1
    dry_run = "--dry-run" in args
    ids = [a for a in args if not a.startswith("--")]
    for mid in ids:
        print(f"{'[DRY RUN] ' if dry_run else ''}Deleting {mid}...")
        if not dry_run:
            delete_post(mid)
            time.sleep(1)
    return 0


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    extra = sys.argv[2:]

    cmds = {
        "list": cmd_list,
        "check": cmd_check,
        "cleanup": cmd_cleanup,
        "delete": cmd_delete,
    }
    if cmd not in cmds:
        print(f"Usage: {sys.argv[0]} <{'|'.join(cmds)}> [args]")
        print("  list       - Show all posts with stats")
        print("  check      - Find duplicate groups")
        print("  cleanup    - Delete lower-viewed duplicates (--dry-run to preview)")
        print("  delete     - Delete specific media IDs")
        return 1
    return cmds[cmd](extra)


if __name__ == "__main__":
    raise SystemExit(main())
