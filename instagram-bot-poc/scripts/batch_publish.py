"""Publish multiple anime news posts from RSS (spaced apart for safety)."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generate_and_publish import build_post  # noqa: E402
from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards  # noqa: E402
from src.content.writer import caption_from_template  # noqa: E402
from src.content.rss import fetch_latest_news  # noqa: E402


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Batch publish anime news posts")
    parser.add_argument("--count", type=int, default=3, help="Number of posts to publish")
    parser.add_argument("--start-index", type=int, default=0, help="RSS start index (0=newest)")
    parser.add_argument("--delay", type=int, default=45, help="Seconds between posts")
    parser.add_argument("--force-spoilers", action="store_true", help="Publish even if spoiler check is HIGH")
    args = parser.parse_args()

    settings = Settings.from_env()
    if not settings.has_imgbb:
        print("ERROR: IMGBB_API_KEY required")
        return 1

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    published = []
    for i in range(args.count):
        rss_index = args.start_index + i
        logging.info("=== Post %d/%d (RSS index %d) ===", i + 1, args.count, rss_index)

        # Override caption with engagement hook rotation
        item = fetch_latest_news(index=rss_index)
        settings_for_post = settings
        post = build_post(settings=settings_for_post, rss_index=rss_index, use_ai_image=False)
        post["caption"] = caption_from_template(
            item, brand=settings.ig_brand_name, hook_index=i
        )

        try:
            result = publish_with_guards(
                publisher,
                caption=post["caption"],
                image_url=post["image_url"],
                meta=PublishMeta(
                    post_type="news_batch",
                    title=item.title,
                    local_image=post.get("local_image", ""),
                    source_link=post.get("source_link", ""),
                ),
                force_spoilers=args.force_spoilers,
            )
            published.append((item.title, result.media_id))
            print(f"✓ Published: {item.title[:60]}… → {result.media_id}")
        except SpoilerBlockedError as exc:
            print(f"✗ Spoiler blocked at index {rss_index}: {exc}")
            break
        except (InstagramAPIError, TimeoutError) as exc:
            print(f"✗ Failed at index {rss_index}: {exc}")
            break

        if i < args.count - 1:
            logging.info("Waiting %ds before next post…", args.delay)
            time.sleep(args.delay)

    print(f"\nDone — {len(published)}/{args.count} posts published.")
    return 0 if published else 1


if __name__ == "__main__":
    raise SystemExit(main())
