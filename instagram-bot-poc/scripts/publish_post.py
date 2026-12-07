"""CLI: publish a single post from JSON or RSS."""

from __future__ import annotations

import argparse
import json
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
from src.content.image_gen import anime_news_card_pro  # noqa: E402
from src.content.rss import fetch_latest_news, fetch_news_by_link  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards  # noqa: E402


def load_post(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        data = json.load(f)

    if not data.get("caption"):
        raise ValueError("Post JSON must include 'caption'")

    media_type = data.get("media_type", "IMAGE").upper()
    if media_type == "IMAGE" and not data.get("image_url"):
        raise ValueError("IMAGE posts require 'image_url'")
    if media_type != "IMAGE" and not data.get("video_url"):
        raise ValueError(f"{media_type} posts require 'video_url'")

    return data


def _build_news_post(item, settings):
    hero = fetch_hero_for_title(
        item.title,
        pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
        pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
        unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
        prefer_banner=True,
    )
    art = hero.image_bytes if hero else None
    image_ids = [hero.image_id] if hero and hero.image_id else []
    image_bytes = anime_news_card_pro(item, brand=settings.ig_brand_name, featured_image_bytes=art)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = ROOT / "output" / f"news_{stamp}.jpg"
    out.write_bytes(image_bytes)
    image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=out.stem)
    if image_ids:
        from src.media.image_reuse import record_used_images
        record_used_images(image_ids, label=item.title, source=f"news:{stamp}")
    if out.exists():
        out.unlink()
        print(f"Cleaned up: {out.name}")
    return {
        "image_url": image_url,
        "caption": f"{item.title}\n\n{item.summary[:500]}\n\n— {settings.ig_brand_name}\n\n#anime #animenews #animeindia #animecommunity #otaku #weeb",
        "media_type": "IMAGE",
        "title": item.title,
        "source_link": item.link,
    }

def build_from_rss(index: int, settings: Settings) -> dict:
    item = fetch_latest_news(index=index)
    return _build_news_post(item, settings)

def build_from_article_link(link: str, settings: Settings) -> dict:
    item = fetch_news_by_link(link)
    return _build_news_post(item, settings)


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish one Instagram post via Graph API")
    parser.add_argument("post_file", type=Path, nargs="?", help="Path to post JSON (see posts/example_post.json)")
    parser.add_argument("--rss-index", type=int, help="Build post from RSS news item (ANN-only index)")
    parser.add_argument("--article-link", help="Build post from RSS article link (merged feed)")
    parser.add_argument("--dry-run", action="store_true", help="Validate only; do not call API")
    parser.add_argument("--force-spoilers", action="store_true", help="Publish even if spoiler check is HIGH")
    args = parser.parse_args()

    if args.rss_index is not None:
        pass
    elif args.article_link is not None:
        pass
    elif not args.post_file or not args.post_file.exists():
        parser.error("Provide --rss-index, --article-link, or a valid post_file path")
        return 1

    settings = Settings.from_env()
    if args.rss_index is not None:
        post = build_from_rss(args.rss_index, settings)
    elif args.article_link is not None:
        post = build_from_article_link(args.article_link, settings)
    else:
        try:
            post = load_post(args.post_file)
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"ERROR: {exc}")
            return 1

    media_type = post.get("media_type", "IMAGE").upper()
    print("Post payload:")
    print(f"  type:    {media_type}")
    print(f"  caption: {post['caption'][:80]}{'...' if len(post['caption']) > 80 else ''}")
    if post.get("image_url"):
        print(f"  image:   {post['image_url']}")
    if post.get("video_url"):
        print(f"  video:   {post['video_url']}")

    if args.dry_run:
        print("\nDry run — no API calls made.")
        return 0

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        result = publish_with_guards(
            publisher,
            caption=post["caption"],
            image_url=post.get("image_url"),
            video_url=post.get("video_url"),
            media_type=media_type,
            meta=PublishMeta(
                post_type="rss" if args.rss_index is not None else ("article_link" if args.article_link is not None else "json"),
                title=post.get("title", args.post_file.stem if args.post_file else "rss_post"),
                source_link=post.get("source_link", ""),
            ),
            force_spoilers=args.force_spoilers,
        )
    except SpoilerBlockedError as exc:
        print(f"\n{exc}")
        return 1
    except (InstagramAPIError, TimeoutError) as exc:
        print(f"\nPublish failed: {exc}")
        return 1

    print(f"\nSuccess!")
    print(f"  container_id: {result.container_id}")
    print(f"  media_id:     {result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
