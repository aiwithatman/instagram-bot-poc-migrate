"""Publish a royalty-free stock photo (Pexels/Pixabay) to Instagram."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.media.stock import attribution_line, fetch_stock_image  # noqa: E402

# Good queries for anime-adjacent vibes (stock sites rarely have licensed anime characters)
SUGGESTED_QUERIES = [
    "tokyo neon night",
    "japan street anime",
    "manga bookstore",
    "cosplay convention",
    "japanese temple sunset",
]


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish a Pexels/Pixabay image to Instagram")
    parser.add_argument("--query", default="tokyo neon night", help="Search keywords")
    parser.add_argument("--index", type=int, default=0, help="Result index if multiple matches")
    parser.add_argument("--caption", help="Custom caption (attribution appended)")
    parser.add_argument("--dry-run", action="store_true", help="Download only, do not publish")
    parser.add_argument("--force-spoilers", action="store_true", help="Publish even if spoiler check is HIGH")
    parser.add_argument("--list-queries", action="store_true", help="Show suggested search terms")
    args = parser.parse_args()

    if args.list_queries:
        print("Suggested queries (anime-adjacent, license-safe stock photos):")
        for q in SUGGESTED_QUERIES:
            print(f"  - {q}")
        return 0

    import os
    from dotenv import load_dotenv

    load_dotenv()
    pexels_key = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay_key = os.getenv("PIXABAY_API_KEY", "").strip()
    unsplash_key = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()

    try:
        image = fetch_stock_image(
            args.query,
            pexels_api_key=pexels_key,
            pixabay_api_key=pixabay_key,
            unsplash_access_key=unsplash_key,
            index=args.index,
        )
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1

    out = ROOT / "output" / f"stock_{image.source}_{args.index}.jpg"
    out.write_bytes(image.image_bytes)
    logging.info("Saved %s (%dx%d)", out, image.width, image.height)
    logging.info("Source: %s by %s", image.source, image.photographer)

    caption = args.caption or (
        f"🌸 Anime vibes from Japan\n\n"
        f"Building the best anime community in India 🇮🇳\n"
        f"Follow for daily news & debates!\n\n"
        f"{attribution_line(image)}"
    )
    if attribution_line(image) not in caption:
        caption = f"{caption.rstrip()}\n\n{attribution_line(image)}"

    caption += "\n\n#anime #animeindia #japan #otaku #animenews #weebindia"

    if args.dry_run:
        print(f"\nDry run — image saved to {out}")
        print(f"Caption:\n{caption}")
        return 0

    settings = Settings.from_env()
    if not settings.has_imgbb:
        print("ERROR: IMGBB_API_KEY required")
        return 1

    image_url = upload_to_imgbb(
        image.image_bytes,
        api_key=settings.imgbb_api_key,
        name=f"stock-{image.source}",
    )
    logging.info("Hosted: %s", image_url)

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        result = publish_with_guards(
            publisher,
            caption=caption,
            image_url=image_url,
            meta=PublishMeta(post_type="stock", title=args.query, local_image=str(out)),
            force_spoilers=args.force_spoilers,
        )
    except SpoilerBlockedError as exc:
        print(f"Blocked: {exc}")
        return 1
    except (InstagramAPIError, TimeoutError) as exc:
        print(f"Publish failed: {exc}")
        return 1

    print(f"Published! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
