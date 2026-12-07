"""Preview the pro news card template without publishing."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.content.image_gen import anime_news_card_pro  # noqa: E402
from src.content.rss import fetch_latest_news  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402


def main() -> int:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="Preview pro template image")
    parser.add_argument("--rss-index", type=int, default=0)
    parser.add_argument("--no-photo", action="store_true", help="Skip stock hero image")
    parser.add_argument("--hero-image", type=Path, help="Local photo for hero slot")
    args = parser.parse_args()

    item = fetch_latest_news(index=args.rss_index)
    featured = None
    if args.hero_image and args.hero_image.exists():
        featured = args.hero_image.read_bytes()
        print(f"Using local hero: {args.hero_image}")
    elif not args.no_photo:
        hero = fetch_hero_for_title(
            item.title,
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
        )
        if hero:
            featured = hero.image_bytes
            print(f"Hero: {hero.source} — {hero.label}")
        else:
            print("No hero image found")

    out = ROOT / "output" / "template_preview.jpg"
    out.write_bytes(anime_news_card_pro(item, featured_image_bytes=featured))
    print(f"Preview saved: {out}")
    print(f"Story: {item.title}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
