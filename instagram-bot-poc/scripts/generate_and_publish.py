"""Generate anime news content with AI and optionally publish to Instagram."""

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

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards  # noqa: E402
from src.content.image_gen import anime_news_card_pro, image_with_openai, news_card_image  # noqa: E402
from src.content.rss import fetch_latest_news  # noqa: E402
from src.content.writer import caption_from_template, caption_with_openai  # noqa: E402
from src.content.post_analyzer import format_analysis  # noqa: E402
from src.media.hero_image import HeroImage, fetch_hero_for_title  # noqa: E402
from src.media.hosting import upload_public  # noqa: E402


def _fetch_hero(
    title: str,
    *,
    pexels_key: str,
    pixabay_key: str,
    unsplash_key: str = "",
    hero_image_path: Path | None = None,
) -> HeroImage | None:
    return fetch_hero_for_title(
        title,
        local_path=hero_image_path,
        pexels_api_key=pexels_key,
        pixabay_api_key=pixabay_key,
        unsplash_access_key=unsplash_key,
    )


def build_post(
    *,
    settings: Settings,
    rss_index: int,
    use_ai_image: bool,
    template: str = "pro",
    hero_image_path: Path | None = None,
) -> dict:
    """Build post dict including hero metadata for analyzer + log."""
    item = fetch_latest_news(index=rss_index)
    logging.info("News: %s", item.title)

    if settings.has_openai:
        caption = caption_with_openai(item, api_key=settings.openai_api_key, brand=settings.ig_brand_name)
        logging.info("Caption generated with OpenAI")
    else:
        caption = caption_from_template(item, brand=settings.ig_brand_name)
        logging.info("Caption generated from template (set OPENAI_API_KEY for AI captions)")

    hero: HeroImage | None = None
    if use_ai_image and settings.has_openai:
        image_bytes = image_with_openai(item, api_key=settings.openai_api_key)
        logging.info("Image generated with DALL-E")
    else:
        hero = _fetch_hero(
            item.title,
            pexels_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            unsplash_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
            hero_image_path=hero_image_path,
        )
        featured = hero.image_bytes if hero else None
        if template == "pro":
            image_bytes = anime_news_card_pro(
                item, brand=settings.ig_brand_name, featured_image_bytes=featured
            )
            logging.info(
                "Image: pro template + %s (%s)",
                hero.source if hero else "placeholder",
                hero.label if hero else "—",
            )
        else:
            image_bytes = news_card_image(item, brand=settings.ig_brand_name.upper(), template="classic")
            logging.info("Image: classic template")

    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    image_path = out_dir / f"post_{stamp}.jpg"
    image_path.write_bytes(image_bytes)
    logging.info("Saved local image: %s", image_path)

    image_url = upload_public(
        image_bytes,
        imgbb_api_key=settings.imgbb_api_key,
        name=f"anime-news-{stamp}",
    )
    host = "imgbb" if settings.has_imgbb else "catbox (POC fallback)"
    logging.info("Uploaded via %s: %s", host, image_url)

    return {
        "title": item.title,
        "source_link": item.link,
        "image_url": image_url,
        "local_image": str(image_path),
        "caption": caption,
        "media_type": "IMAGE",
        "hero_source": hero.source if hero else "none",
        "hero_label": hero.label if hero else "",
        "hero_attribution": hero.attribution if hero else "",
        "hero_image_id": hero.image_id if hero else "",
    }


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Generate anime news post and optionally publish")
    parser.add_argument("--rss-index", type=int, default=0, help="Which RSS item to use (0=newest)")
    parser.add_argument("--ai-image", action="store_true", help="Use DALL-E instead of template card")
    parser.add_argument("--template", choices=["pro", "classic"], default="pro", help="Image template (pro = Anime India style)")
    parser.add_argument("--hero-image", type=Path, help="Local photo for template hero slot (e.g. event pics)")
    parser.add_argument("--analyze", action="store_true", help="Run post analyzer before publish")
    parser.add_argument("--publish", action="store_true", help="Publish to Instagram after generation")
    parser.add_argument("--dry-run", action="store_true", help="Generate only; never call Instagram API")
    parser.add_argument("--force-spoilers", action="store_true", help="Publish even if spoiler check is HIGH")
    args = parser.parse_args()

    settings = Settings.from_env(require_meta=args.publish and not args.dry_run)
    post = build_post(
        settings=settings,
        rss_index=args.rss_index,
        use_ai_image=args.ai_image,
        template=args.template,
        hero_image_path=args.hero_image,
    )

    posts_dir = ROOT / "posts" / "generated"
    posts_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    post_file = posts_dir / f"anime_news_{stamp}.json"
    post_file.write_text(json.dumps(post, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("\n--- Generated post ---")
    print(f"Title:   {post['title']}")
    print(f"Image:   {post['local_image']}")
    print(f"URL:     {post['image_url'] or '(none — add IMGBB_API_KEY)'}")
    print(f"Saved:   {post_file}")
    print(f"\nCaption preview:\n{post['caption'][:400]}{'...' if len(post['caption']) > 400 else ''}")
    if post.get("hero_source"):
        print(f"\nHero: {post['hero_source']} — {post.get('hero_label', '')}")

    if args.analyze:
        from src.content.post_analyzer import analyze_post

        report = analyze_post(
            title=post["title"],
            caption=post["caption"],
            image_path=Path(post["local_image"]),
            hero_source=post.get("hero_source", "unknown"),
            hero_label=post.get("hero_label", ""),
        )
        print(f"\n{format_analysis(report)}")

    if args.dry_run or not args.publish:
        print("\nGeneration complete. Review output/ and posts/generated/.")
        if not args.publish:
            print("To publish: python scripts/generate_and_publish.py --publish")
        return 0

    if not post["image_url"]:
        print("\nERROR: Cannot publish without a public image URL. Set IMGBB_API_KEY in .env")
        return 1

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        image_ids = ()
        if post.get("hero_image_id"):
            image_ids = (post["hero_image_id"],)

        result = publish_with_guards(
            publisher,
            caption=post["caption"],
            image_url=post["image_url"],
            meta=PublishMeta(
                post_type="news",
                title=post.get("title", ""),
                local_image=post.get("local_image", ""),
                source_link=post.get("source_link", ""),
                hero_source=post.get("hero_source", ""),
                hero_label=post.get("hero_label", ""),
                image_ids=image_ids,
            ),
            force_spoilers=args.force_spoilers,
        )
    except SpoilerBlockedError as exc:
        print(f"\n{exc}")
        return 1
    except (InstagramAPIError, TimeoutError) as exc:
        print(f"\nPublish failed: {exc}")
        return 1

    print(f"\nPublished! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
