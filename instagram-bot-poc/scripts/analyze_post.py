"""Analyze post quality — caption, image, anime relevance."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.content.post_analyzer import analyze_post, format_analysis  # noqa: E402
from src.content.rss import fetch_latest_news  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402
from src.post_log import PostLog  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze Instagram post quality")
    parser.add_argument("--latest", type=int, help="Analyze N most recent posts from log")
    parser.add_argument("--media-id", help="Analyze one post from log by media_id")
    parser.add_argument("--rss-index", type=int, help="Preview analysis for RSS item (dry-run)")
    parser.add_argument("--title", help="Title for custom analysis")
    parser.add_argument("--caption", help="Caption text")
    parser.add_argument("--image", type=Path, help="Local image path")
    args = parser.parse_args()

    log = PostLog()

    if args.latest:
        entries = log.read_recent(args.latest)
        if not entries:
            print("No posts in data/post_history.jsonl")
            return 1
        for entry in entries:
            report = analyze_post(
                title=entry.get("title", ""),
                caption=entry.get("caption", ""),
                image_path=Path(entry["local_image"]) if entry.get("local_image") else None,
                hero_source=entry.get("extra", {}).get("hero_source", "unknown"),
                hero_label=entry.get("extra", {}).get("hero_label", ""),
            )
            print(format_analysis(report))
            print(f"  media_id: {entry.get('media_id', '')}\n{'—' * 40}\n")
        return 0

    if args.media_id:
        match = next((e for e in log.read_all() if e.get("media_id") == args.media_id), None)
        if not match:
            print(f"Not found in log: {args.media_id}")
            return 1
        report = analyze_post(
            title=match.get("title", ""),
            caption=match.get("caption", ""),
            image_path=Path(match["local_image"]) if match.get("local_image") else None,
            hero_source=match.get("extra", {}).get("hero_source", "unknown"),
            hero_label=match.get("extra", {}).get("hero_label", ""),
        )
        print(format_analysis(report))
        return 0

    if args.rss_index is not None:
        import os
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
        item = fetch_latest_news(index=args.rss_index)
        hero = fetch_hero_for_title(
            item.title,
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
        )
        from src.content.writer import caption_from_template

        caption = caption_from_template(item)
        report = analyze_post(
            title=item.title,
            caption=caption,
            image_bytes=hero.image_bytes if hero else None,
            hero_source=hero.source if hero else "none",
            hero_label=hero.label if hero else "",
        )
        print(format_analysis(report))
        if hero:
            print(f"\nHero preview source: {hero.source} — {hero.label}")
            if hero.attribution:
                print(hero.attribution)
        return 0

    if args.title and args.caption:
        report = analyze_post(
            title=args.title,
            caption=args.caption,
            image_path=args.image,
        )
        print(format_analysis(report))
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
