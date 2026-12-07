"""Publish a revamped VS debate card (default: Rock Lee vs Gaara)."""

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
from src.content.image_gen import fight_debate_card  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.media.hero_image import fetch_debate_heroes  # noqa: E402
from src.publish_pipeline import DuplicateBlockedError, PublishMeta, publish_with_guards  # noqa: E402

LEE_GAARA_CAPTION = """🥊 ANIME DEBATE — Chunin Exams Edition

Rock Lee vs Gaara — still one of the most iconic fights in anime history.

Lee dropped his weights and went ALL OUT… but Gaara's sand was unstoppable. 🏜️

Who wins if they fight again TODAY? 👇
Team Lee 💪 or Team Gaara 🏜️?

Tag someone who still gets chills watching this fight!

#naruto #anime #animedebate #rocklee #gaara #animeindia #animecommunity #weeb

— Anime News Daily"""


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish VS debate post")
    parser.add_argument("--left", default="ROCK LEE")
    parser.add_argument("--right", default="GAARA")
    parser.add_argument("--subtitle", default="CHUNIN EXAMS")
    parser.add_argument("--question", default="WHO WINS THIS FIGHT?")
    parser.add_argument("--caption", default=LEE_GAARA_CAPTION)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--force-duplicate",
        action="store_true",
        help="Publish even if same debate was posted recently",
    )
    args = parser.parse_args()

    pexels = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay = os.getenv("PIXABAY_API_KEY", "").strip()
    unsplash = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()

    left_img, right_img, left_src, right_src, image_ids = fetch_debate_heroes(
        args.left.replace("_", " "),
        args.right.replace("_", " "),
        pexels_api_key=pexels,
        pixabay_api_key=pixabay,
        unsplash_access_key=unsplash,
    )
    logging.info("Debate heroes: %s / %s", left_src, right_src)

    image_bytes = fight_debate_card(
        fighter_left=args.left,
        fighter_right=args.right,
        subtitle=args.subtitle,
        question=args.question,
        left_image_bytes=left_img,
        right_image_bytes=right_img,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = ROOT / "output" / f"debate_{stamp}.jpg"
    out_path.write_bytes(image_bytes)
    print(f"Image saved: {out_path}")

    if args.dry_run:
        print("Dry run — not publishing.")
        return 0

    settings = Settings.from_env()
    image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=out_path.stem)
    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        result = publish_with_guards(
            publisher,
            caption=args.caption,
            image_url=image_url,
            meta=PublishMeta(
                post_type="debate",
                title=f"{args.left} vs {args.right}",
                local_image=str(out_path),
                hero_source=f"{left_src}+{right_src}",
                hero_label=f"{args.left} vs {args.right}",
                batch_key="feed:debate",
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
