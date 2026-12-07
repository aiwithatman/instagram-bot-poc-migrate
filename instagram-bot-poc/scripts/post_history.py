"""View published post history."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.post_log import PostLog  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="View Instagram post publish log")
    parser.add_argument("--limit", type=int, default=15, help="How many recent posts to show")
    parser.add_argument("--all", action="store_true", help="Show all logged posts")
    args = parser.parse_args()

    log = PostLog()
    entries = log.read_all() if args.all else log.read_recent(args.limit)

    if not entries:
        print("No posts logged yet. Publish with any script — logging is automatic.")
        print(f"Log file: {log.path}")
        return 0

    print(f"Post history ({len(entries)} shown) — {log.path}\n")
    for i, entry in enumerate(entries, 1):
        title = entry.get("title") or entry.get("post_type", "post")
        print(f"{i}. [{entry.get('published_at', '?')[:19]}] {title}")
        print(f"   type: {entry.get('post_type')}  media_id: {entry.get('media_id')}")
        extra = entry.get("extra") or {}
        if extra.get("hero_source"):
            print(f"   hero: {extra['hero_source']} — {extra.get('hero_label', '')}")
        spoiler = entry.get("spoiler_level", "none")
        if spoiler != "none":
            print(f"   spoiler: {spoiler} (score {entry.get('spoiler_score', 0)})")
        caption = entry.get("caption", "")
        preview = caption.replace("\n", " ")[:90]
        print(f"   caption: {preview}{'...' if len(caption) > 90 else ''}")
        if entry.get("source_link"):
            print(f"   source: {entry['source_link']}")
        print()

    print(f"Total logged: {log.count()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
