"""Publish a fresh Naruto news card (not debate/ranking)."""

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
from src.content.anilist import fetch_anime_art, attribution  # noqa: E402
from src.content.image_gen import anime_news_card_pro  # noqa: E402
from src.content.rss import NewsItem  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.media.image_reuse import anilist_image_id, fetch_fresh_stock_image  # noqa: E402
from src.publish_pipeline import DuplicateBlockedError, PublishMeta, publish_with_guards  # noqa: E402

NARUTO_NEWS = NewsItem(
    title="Naruto 20th Anniversary — 4 New Episodes Confirmed for Late 2026",
    summary=(
        "Studio Pierrot's long-delayed Naruto 20th anniversary specials are back on track — "
        "four brand-new episodes set in the classic Team 7 era (pre-timeskip) are slated for late 2026. "
        "Production reports say animation is being polished after the 2023 delay for higher quality."
    ),
    link="https://www.animenewsnetwork.com/interest/2023-08-28/naruto-anime-20th-anniversary-project-delayed/.211772",
    published="",
)

CAPTION = """🍥 NARUTO NEWS — 20th Anniversary Episodes Are Coming

After years of waiting, Studio Pierrot confirmed the Naruto 20th anniversary project is moving forward — 4 brand-new episodes landing late 2026! 🔥

Classic Team 7 era. Naruto, Sasuke & Sakura under Kakashi. Fresh animation — not a remake.

For the first time since 2012, Naruto joins One Piece & Bleach with new anime in the same year. The Big 3 reunion is real.

Are you hyped? Drop 🍥 if you never left the Hidden Leaf 👇

#naruto #narutoshippuden #boruto #animenews #anime #animeindia #animecommunity #shonen #big3 #weeb #otaku

— Anime News Daily"""


def _fresh_naruto_hero(
    *,
    pexels: str,
    pixabay: str,
    unsplash: str = "",
) -> tuple[bytes | None, str, str, list[str]]:
    """AniList Naruto banner/cover if unused, else fresh stock."""
    from src.media.image_reuse import load_used_image_ids

    used = load_used_image_ids()
    for prefer_banner in (True, False):
        try:
            art = fetch_anime_art("Naruto", prefer_banner=prefer_banner)
            if art:
                iid = anilist_image_id(art)
                if iid not in used:
                    return art.image_bytes, "anilist", art.title, [iid]
        except Exception:
            continue

    stock, iid = fetch_fresh_stock_image(
        "naruto anime key art",
        pexels_api_key=pexels,
        pixabay_api_key=pixabay,
        unsplash_access_key=unsplash,
    )
    return stock.image_bytes, stock.source, stock.query, [iid]


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish Naruto news post")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force-duplicate", action="store_true")
    args = parser.parse_args()

    pexels = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay = os.getenv("PIXABAY_API_KEY", "").strip()
    unsplash = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
    settings = Settings.from_env(require_meta=not args.dry_run)

    hero_bytes, hero_source, hero_label, image_ids = _fresh_naruto_hero(
        pexels=pexels, pixabay=pixabay, unsplash=unsplash
    )
    logging.info("Hero: %s — %s", hero_source, hero_label)

    image_bytes = anime_news_card_pro(
        NARUTO_NEWS,
        brand=settings.ig_brand_name,
        category="NARUTO",
        featured_image_bytes=hero_bytes,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = ROOT / "output" / f"naruto_news_{stamp}.jpg"
    out_path.write_bytes(image_bytes)
    print(f"Image saved: {out_path}")

    if args.dry_run:
        print("Dry run — not publishing.")
        return 0

    image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=out_path.stem)
    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        result = publish_with_guards(
            publisher,
            caption=CAPTION,
            image_url=image_url,
            meta=PublishMeta(
                post_type="news",
                title=NARUTO_NEWS.title,
                local_image=str(out_path),
                source_link=NARUTO_NEWS.link,
                hero_source=hero_source,
                hero_label=hero_label,
                batch_key="news:naruto_20th",
                image_ids=tuple(image_ids),
            ),
            force_duplicate=args.force_duplicate,
        )
    except DuplicateBlockedError as exc:
        print(exc)
        return 1
    except (InstagramAPIError, TimeoutError) as exc:
        print(f"Publish failed: {exc}")
        return 1

    print(f"Published! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
