"""Publish a One Piece (or custom) spoiler post with alert on image + caption."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.content.image_gen import spoiler_news_card  # noqa: E402
from src.content.spoiler_check import analyze_spoilers, apply_spoiler_label, format_report  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards  # noqa: E402

ONE_PIECE_HEADLINE = "Joy Boy & Luffy — The Awakening Connection"
ONE_PIECE_SUMMARY = (
    "Latest manga chapters reveal a major twist linking Joy Boy to Luffy's "
    "Gear awakening. Egghead arc changes the entire One Piece timeline."
)

ONE_PIECE_CAPTION = """🏴‍☠️ ONE PIECE — Manga Spoiler Discussion

Chapter 1125 reveals a major twist about Joy Boy and Luffy's awakening — and it's shaking the entire fandom.

Don't read if you're not caught up on the manga!

Have you seen it yet? 👇
Drop 🏴‍☠️ if you're team Straw Hat forever!

#onepiece #onepiecemanga #onepieceanime #animenews #animeindia #animecommunity #manga

— Anime News Daily"""


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish a spoiler post (One Piece default)")
    parser.add_argument("--dry-run", action="store_true", help="Preview only — no API publish")
    parser.add_argument("--force-spoilers", action="store_true", help="Override HIGH spoiler block")
    parser.add_argument("--headline", default=ONE_PIECE_HEADLINE)
    parser.add_argument("--summary", default=ONE_PIECE_SUMMARY)
    parser.add_argument("--caption", default=ONE_PIECE_CAPTION)
    parser.add_argument("--series", default="ONE PIECE")
    args = parser.parse_args()

    title = f"{args.series} Spoiler — {args.headline}"
    report = analyze_spoilers(args.caption, title=title)
    print(format_report(report))
    final_caption = apply_spoiler_label(args.caption, report)
    if final_caption != args.caption:
        print("\nCaption with spoiler label:\n")
        print(final_caption)
        print()

    hero = fetch_hero_for_title(
        f"{args.series} {args.headline}",
        pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
        pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
        unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
        prefer_banner=True,
    )
    bg = hero.image_bytes if hero else None
    if hero:
        logging.info("Hero: %s — %s", hero.source, hero.label)

    image_bytes = spoiler_news_card(
        headline=args.headline,
        summary=args.summary,
        series=args.series,
        featured_image_bytes=bg,
    )

    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    image_path = out_dir / f"spoiler_{stamp}.jpg"
    image_path.write_bytes(image_bytes)
    print(f"Image saved: {image_path}")

    if args.dry_run:
        print("\nDry run — not publishing.")
        return 0

    settings = Settings.from_env()
    if not settings.has_imgbb:
        print("ERROR: IMGBB_API_KEY required in .env")
        return 1

    image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=image_path.stem)
    logging.info("Hosted at %s", image_url)

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    image_ids = (hero.image_id,) if hero and hero.image_id else ()
    try:
        result = publish_with_guards(
            publisher,
            caption=args.caption,
            image_url=image_url,
            meta=PublishMeta(
                post_type="spoiler",
                title=title,
                local_image=str(image_path),
                image_ids=image_ids,
            ),
            force_spoilers=args.force_spoilers,
        )
    except SpoilerBlockedError as exc:
        print(f"\nBlocked: {exc}")
        print("Re-run with --force-spoilers if this intentional spoiler post is OK.")
        return 1
    except (InstagramAPIError, TimeoutError) as exc:
        print(f"\nPublish failed: {exc}")
        return 1

    print(f"\nPublished! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
