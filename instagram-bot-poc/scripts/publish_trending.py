"""Publish posts about top trending anime (carousel-style feed batch)."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.content.image_gen import anime_news_card_pro  # noqa: E402
from src.content.rss import NewsItem  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402
from src.publish_pipeline import DuplicateBlockedError, PublishMeta, publish_with_guards  # noqa: E402

# Maps 1-based trending slot → smart_batch batch_key
TRENDING_BATCH_KEYS: dict[int, str] = {
    1: "feed:trending_jjk",
    3: "feed:trending_op",
}


# Top trending anime — edit as the season changes
TRENDING: list[dict[str, str]] = [
    {
        "title": "Jujutsu Kaisen",
        "summary": "Domain expansions, cursed energy battles — JJK remains the most talked-about shonen worldwide.",
        "hook": "Gojo or Sukuna — who's more iconic? 👇",
    },
    {
        "title": "Demon Slayer",
        "summary": "Ufotable animation + emotional story = Demon Slayer keeps breaking records every season.",
        "stock": "japanese sword festival night",
        "hook": "Best fight so far? Comment below 🔥",
    },
    {
        "title": "One Piece",
        "summary": "Egghead arc hype, Gear 5, and a live-action series — One Piece is bigger than ever in 2026.",
        "stock": "anime pirate ship ocean sunset",
        "hook": "How many episodes are you behind? 🏴‍☠️",
    },
    {
        "title": "Frieren: Beyond Journey's End",
        "summary": "The fantasy anime that made everyone cry — Frieren proved slow-burn storytelling still wins.",
        "stock": "fantasy forest magical landscape",
        "hook": "Did Frieren make you cry? Be honest 😭",
    },
    {
        "title": "Dandadan",
        "summary": "Aliens, ghosts, and pure chaos — Dandadan is the breakout hit fans can't stop recommending.",
        "stock": "dandadan anime key art",
        "hook": "Team Momo or Team Okarun? 👇",
    },
    {
        "title": "Solo Leveling",
        "summary": "From webtoon legend to global anime sensation — Sung Jin-Woo's rise dominates timelines.",
        "stock": "gaming setup neon dark room",
        "hook": "Rate the adaptation 1-10 👇",
    },
    {
        "title": "Chainsaw Man",
        "summary": "Denji's wild ride continues — dark, stylish, and always trending on every platform.",
        "stock": "manga bookstore japan night",
        "hook": "Best character in CSM? 👇",
    },
    {
        "title": "Spy x Family",
        "summary": "Wholesome, hilarious, and perfect — the Forger family owns everyone's heart.",
        "stock": "family dinner cozy warm lights",
        "hook": "Anya or Bond — who's cuter? 🥜",
    },
    {
        "title": "My Hero Academia",
        "summary": "Final saga energy — MHA debates are everywhere as the story heads toward its climax.",
        "stock": "superhero city skyline sunset",
        "hook": "Who's your #1 hero? 👇",
    },
    {
        "title": "Blue Lock",
        "summary": "Ego, strikers, and insane animation — Blue Lock made football anime a global phenomenon.",
        "stock": "soccer stadium night lights crowd",
        "hook": "Isagi or Rin? Pick your side ⚽",
    },
]

HASHTAGS = "#anime #trendinganime #animenews #animeindia #animecommunity #otaku #weeb"


def _caption(entry: dict, *, brand: str, index: int) -> str:
    return "\n".join(
        [
            f"🔥 TRENDING #{index + 1} — {entry['title'].upper()}",
            "",
            entry["summary"],
            "",
            entry["hook"],
            "",
            HASHTAGS,
            "",
            f"— {brand}",
        ]
    )


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish trending anime posts")
    parser.add_argument("--count", type=int, default=10, help="How many to publish (max 10)")
    parser.add_argument("--only", type=int, help="Publish single trending slot (1–10)")
    parser.add_argument("--delay", type=int, default=45, help="Seconds between posts")
    parser.add_argument("--dry-run", action="store_true", help="Generate images only")
    args = parser.parse_args()

    settings = Settings.from_env()
    pexels = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay = os.getenv("PIXABAY_API_KEY", "").strip()
    unsplash = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
    count = min(args.count, len(TRENDING))
    if args.only:
        if not 1 <= args.only <= len(TRENDING):
            print(f"--only must be 1–{len(TRENDING)}")
            return 1
        indices = [args.only - 1]
    else:
        indices = list(range(count))

    publisher = None
    if not args.dry_run:
        publisher = InstagramPublisher(
            access_token=settings.meta_access_token,
            ig_user_id=settings.ig_user_id,
            api_version=settings.graph_api_version,
        )

    published = []
    for slot, i in enumerate(indices):
        entry = TRENDING[i]
        logging.info("=== Trending %d/%d: %s ===", i + 1, len(indices), entry["title"])

        hero = fetch_hero_for_title(
            entry["title"],
            pexels_api_key=pexels,
            pixabay_api_key=pixabay,
            unsplash_access_key=unsplash,
            prefer_banner=True,
        )
        featured = hero.image_bytes if hero else None
        if hero:
            logging.info("Hero %s: %s", entry["title"], hero.label)

        item = NewsItem(
            title=f"Trending: {entry['title']}",
            summary=entry["summary"],
            link="",
            published="",
        )
        image_bytes = anime_news_card_pro(
            item,
            brand=settings.ig_brand_name,
            category="TRENDING",
            featured_image_bytes=featured,
        )

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = ROOT / "output" / f"trending_{i + 1}_{stamp}.jpg"
        out_path.write_bytes(image_bytes)
        print(f"Saved: {out_path}")

        if args.dry_run:
            continue

        image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=out_path.stem)
        caption = _caption(entry, brand=settings.ig_brand_name, index=i)

        try:
            image_ids = (hero.image_id,) if hero and hero.image_id else ()
            result = publish_with_guards(
                publisher,
                caption=caption,
                image_url=image_url,
                meta=PublishMeta(
                    post_type="trending",
                    title=f"Trending #{i + 1}: {entry['title']}",
                    local_image=str(out_path),
                    hero_source=hero.source if hero else "none",
                    hero_label=hero.label if hero else "",
                    batch_key=TRENDING_BATCH_KEYS.get(i + 1, f"feed:trending_{i + 1}"),
                    image_ids=image_ids,
                ),
            )
            published.append((entry["title"], result.media_id))
            print(f"✓ Published {entry['title']} → {result.media_id}")
        except DuplicateBlockedError as exc:
            print(f"✗ Duplicate blocked {entry['title']}: {exc}")
            break
        except (InstagramAPIError, TimeoutError) as exc:
            print(f"✗ Failed {entry['title']}: {exc}")
            break

        if slot < len(indices) - 1 and not args.only:
            logging.info("Waiting %ds…", args.delay)
            time.sleep(args.delay)

    print(f"\nDone — {len(published)}/{len(indices)} trending posts published.")
    return 0 if args.dry_run or published else 1


if __name__ == "__main__":
    raise SystemExit(main())
