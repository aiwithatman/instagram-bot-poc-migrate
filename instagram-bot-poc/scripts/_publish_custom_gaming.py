"""Custom gaming batch: Uncharted 4 + Zelda TOTK + God of War Ragnarok.

Publishes 3 specific items with logging to gaming_batch_log.json.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramPublisher
from src.config import Settings
from src.content.image_gen import anime_news_card_pro
from src.content.rss import NewsItem
from src.media.hosting import upload_to_imgbb
from src.publish_pipeline import PublishMeta, publish_with_guards

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger(__name__)

GAME_ART = ROOT / "output" / "game_art"
GAMING_LOG = ROOT / "data" / "gaming_batch_log.json"

# Import helpers from run_gaming_batch module
sys.path.insert(0, str(ROOT / "scripts"))
from run_gaming_batch import (
    _content_hash,
    _load_game_art,
    _load_gaming_log,
    _save_gaming_log,
    _today_stamp,
    _date_batch_key,
    _date_title,
    generate_post,
    POSTS,
    REELS,
    CAROUSELS,
)

CUSTOM_PICKS = [
    {"slug": "uncharted_4_facts_v1", "type": "post"},
    {"slug": "zelda_totk_facts_v1", "type": "post"},
    {"slug": "god_of_war_ragnarok_facts", "type": "post"},
]


def main() -> int:
    settings = Settings.from_env(require_meta=True)

    print("")
    print("=" * 60)
    print("  CUSTOM GAMING BATCH")
    print("=" * 60)
    print()
    print("  Publishing:")
    for p in CUSTOM_PICKS:
        print("    [%s] %s" % (p["type"], p["slug"]))
    print()

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    content_keys = []
    content_hashes = []
    summaries = []

    for pick in CUSTOM_PICKS:
        slug = pick["slug"]
        t = pick["type"]
        print("--- [%s] %s ---" % (t.upper(), slug))

        if t == "post":
            entry = POSTS.get(slug)
            if entry is None:
                print("  SKIP: unknown slug %s" % slug)
                continue

            path = generate_post(slug, entry)
            if path is None:
                print("  FAILED: generate_post returned None")
                continue

            img_bytes = path.read_bytes()
            image_url = upload_to_imgbb(
                img_bytes, api_key=settings.imgbb_api_key, name=path.stem
            )
            print("  Uploaded to ImgBB")

            publish_with_guards(
                publisher,
                caption="%s\n\n\u2014 %s" % (entry["caption"], _today_stamp()),
                image_url=image_url,
                meta=PublishMeta(
                    post_type="gaming",
                    title=_date_title(entry["title"]),
                    batch_key=_date_batch_key("gaming:%s" % slug),
                ),
                force_duplicate=True,
            )
            mid = getattr(publisher, "last_publish_result", None)
            print("  Published! media_id=%s" % (mid.media_id if mid else "?"))
            content_keys.append(slug)
            content_hashes.append(
                _content_hash(entry.get("title", ""), entry.get("summary", ""))
            )
            summaries.append((entry.get("summary", "") or "")[:120])

    # Log to gaming_batch_log
    _log_batch(content_keys, content_hashes, summaries)

    print()
    print("=" * 60)
    print("  CUSTOM GAMING BATCH COMPLETE")
    print("=" * 60)
    return 0


def _log_batch(content_keys, content_hashes, summaries):
    log = _load_gaming_log()
    log.append(
        {
            "ran_at": datetime.now(timezone.utc).timestamp(),
            "content_keys": content_keys,
            "content_hashes": content_hashes,
            "summaries": summaries,
        }
    )
    _save_gaming_log(log)


if __name__ == "__main__":
    raise SystemExit(main())
