"""Publish featured anime spotlight posts (Kaiju No. 8, Frieren, Big 3, etc.)."""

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
from src.content.anilist import fetch_anime_art  # noqa: E402
from src.content.image_gen import anime_news_card_pro, big_three_card  # noqa: E402
from src.content.rss import NewsItem  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.publish_pipeline import PublishMeta, publish_with_guards  # noqa: E402

HASHTAGS = "#anime #animenews #animeindia #animecommunity #otaku #weeb"

FEATURED: list[dict] = [
    {
        "slug": "kaiju_no_8",
        "card_title": "KAIJU NO. 8 — DEFENSE FORCE HYPE",
        "summary": (
            "Kafka Hibino's kaiju transformation shook the genre. Monster battles, "
            "Defense Force drama, and non-stop action — Kaiju No. 8 is essential 2026 shonen."
        ),
        "caption": """🦖 KAIJU NO. 8 — Anime You Can't Skip

Kafka went from cleanup crew to Japan's most dangerous kaiju — and fans are still losing it over every episode.

Who's your favorite Defense Force member? 👇

#kaijuno8 #kaiju8 #anime #shonen #animenews #animeindia #animecommunity

— Anime News Daily""",
        "anilist_search": "Kaiju No. 8",
        "category": "SPOTLIGHT",
    },
    {
        "slug": "frieren",
        "card_title": "FRIEREN — BEYOND JOURNEY'S END",
        "summary": (
            "The elf mage who outlived her heroes. Quiet, emotional, legendary — "
            "Frieren proved fantasy anime can make the entire internet cry."
        ),
        "caption": """✨ FRIEREN: BEYOND JOURNEY'S END

Not every anime needs loud battles. Frieren's story about time, memory, and what we leave behind hit different.

Did you cry during Frieren? Be honest 😭👇

#frieren #sousounofrieren #anime #fantasy #animenews #animeindia #animecommunity

— Anime News Daily""",
        "anilist_search": "Frieren: Beyond Journey's End",
        "category": "SPOTLIGHT",
    },
    {
        "slug": "big_three",
        "type": "big_three",
        "card_title": "THE BIG 3 — ONE PIECE • NARUTO • BLEACH",
        "summary": (
            "The holy trinity of shonen. Luffy, Naruto, and Ichigo shaped generations — "
            "and they're STILL dominating conversations in 2026."
        ),
        "caption": """👑 THE BIG 3 OF ANIME

One Piece. Naruto. Bleach.

Three series that defined shonen forever. Different journeys, same legendary status.

Rank your Big 3: 1st, 2nd, 3rd 👇

#onepiece #naruto #bleach #big3 #shonen #anime #animeindia #animecommunity

— Anime News Daily""",
        "covers": ["One Piece", "Naruto", "Bleach"],
        "category": "LEGENDS",
    },
]


def _build_image(entry: dict, *, brand: str, pexels: str, pixabay: str, unsplash: str = "") -> tuple[bytes, str, str, str | None]:
    if entry.get("type") == "big_three":
        covers: list[bytes] = []
        labels: list[str] = []
        for name in entry["covers"]:
            art = fetch_anime_art(name, prefer_banner=False)
            covers.append(art.image_bytes)
            labels.append(name.upper())
        image_bytes = big_three_card(
            headline=entry["card_title"],
            summary=entry["summary"],
            cover_images=covers,
            labels=labels,
            brand=brand,
        )
        return image_bytes, "anilist", "One Piece + Naruto + Bleach", None

    hero = fetch_hero_for_title(
        entry["anilist_search"],
        pexels_api_key=pexels,
        pixabay_api_key=pixabay,
        unsplash_access_key=unsplash,
        prefer_banner=True,
    )
    item = NewsItem(
        title=entry["card_title"],
        summary=entry["summary"],
        link="",
        published="",
    )
    image_bytes = anime_news_card_pro(
        item,
        brand=brand,
        category=entry.get("category", "SPOTLIGHT"),
        featured_image_bytes=hero.image_bytes if hero else None,
    )
    return (
        image_bytes,
        hero.source if hero else "none",
        hero.label if hero else "",
        hero.image_id if hero else None,
    )


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish featured anime spotlight posts")
    parser.add_argument("--delay", type=int, default=45, help="Seconds between posts")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--only", choices=[e["slug"] for e in FEATURED], help="Publish one topic only")
    args = parser.parse_args()

    settings = Settings.from_env()
    pexels = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay = os.getenv("PIXABAY_API_KEY", "").strip()
    unsplash = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()

    entries = [e for e in FEATURED if not args.only or e["slug"] == args.only]
    publisher = None
    if not args.dry_run:
        if not settings.has_imgbb:
            print("ERROR: IMGBB_API_KEY required")
            return 1
        publisher = InstagramPublisher(
            access_token=settings.meta_access_token,
            ig_user_id=settings.ig_user_id,
            api_version=settings.graph_api_version,
        )

    published = []
    for i, entry in enumerate(entries):
        logging.info("=== Featured: %s ===", entry["slug"])
        image_bytes, hero_src, hero_label, hero_image_id = _build_image(
            entry, brand=settings.ig_brand_name, pexels=pexels, pixabay=pixabay, unsplash=unsplash
        )

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = ROOT / "output" / f"featured_{entry['slug']}_{stamp}.jpg"
        out_path.write_bytes(image_bytes)
        print(f"Saved: {out_path} (hero: {hero_src} — {hero_label})")

        if args.dry_run:
            continue

        image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=out_path.stem)
        image_ids = (hero_image_id,) if hero_image_id else ()
        try:
            result = publish_with_guards(
                publisher,
                caption=entry["caption"],
                image_url=image_url,
                meta=PublishMeta(
                    post_type="featured",
                    title=entry["card_title"],
                    local_image=str(out_path),
                    hero_source=hero_src,
                    hero_label=hero_label,
                    image_ids=image_ids,
                ),
            )
            published.append((entry["slug"], result.media_id))
            print(f"✓ Published {entry['slug']} → {result.media_id}")
        except (InstagramAPIError, TimeoutError) as exc:
            print(f"✗ Failed: {exc}")
            break

        if i < len(entries) - 1:
            logging.info("Waiting %ds…", args.delay)
            time.sleep(args.delay)

    print(f"\nDone — {len(published)}/{len(entries)} featured posts published.")
    return 0 if args.dry_run or published else 1


if __name__ == "__main__":
    raise SystemExit(main())
