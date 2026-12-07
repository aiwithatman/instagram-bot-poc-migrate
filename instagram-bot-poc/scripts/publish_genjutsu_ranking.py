"""Publish Top Genjutsu Users ranked post."""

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
from src.content.anilist import fetch_anime_art  # noqa: E402
from src.content.image_gen import ranking_list_card  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.publish_pipeline import DuplicateBlockedError, PublishMeta, publish_with_guards  # noqa: E402

GENJUTSU_RANKING: list[tuple[int, str, str]] = [
    (1, "Itachi Uchiha", "Tsukuyomi · Susanoo · elite mastery"),
    (2, "Shisui Uchiha", "Kotoamatsukami — untraceable genjutsu"),
    (3, "Madara Uchiha", "Infinite Tsukuyomi tier power"),
    (4, "Obito Uchiha", "Kamui + Sharingan illusion games"),
    (5, "Sasuke Uchiha", "Genjutsu + Rinnegan scaling"),
    (6, "Orochimaru", "Body-switch · legendary illusionist"),
    (7, "Kurenai Yuhi", "Top non-Uchiha genjutsu specialist"),
]

CAPTION = """👁️ TOP GENJUTSU USERS — RANKED

Sharingan legends dominate the list… but does Kurenai deserve higher? 👀

Our ranking:
1️⃣ Itachi — Tsukuyomi king
2️⃣ Shisui — Kotoamatsukami
3️⃣ Madara — Infinite Tsukuyomi
4️⃣ Obito — Kamui mind games
5️⃣ Sasuke — Rinnegan + genjutsu
6️⃣ Orochimaru — elite illusions
7️⃣ Kurenai — best non-Uchiha

Who's TOO HIGH or TOO LOW? Drop your full list in the comments 👇

Tag someone who still argues about Itachi vs Madara genjutsu!

#naruto #narutoshippuden #genjutsu #itachi #madara #sasuke #anime #animedebate #animeindia #animecommunity #weeb #otaku

— Anime News Daily"""


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish Top Genjutsu Users ranking")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    hero_bytes: bytes | None = None
    hero_label = "none"
    try:
        art = fetch_anime_art("Naruto", prefer_banner=True)
        if art:
            hero_bytes = art.image_bytes
            hero_label = art.title
            logging.info("Hero: AniList %s", art.title)
    except Exception as exc:
        logging.warning("Hero fetch failed: %s", exc)

    image_bytes = ranking_list_card(
        title="TOP GENJUTSU USERS",
        subtitle="POWER RANKED",
        entries=GENJUTSU_RANKING,
        brand="Anime News Daily",
        category="DEBATE",
        featured_image_bytes=hero_bytes,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = ROOT / "output" / f"genjutsu_ranking_{stamp}.jpg"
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
            caption=CAPTION,
            image_url=image_url,
            meta=PublishMeta(
                post_type="ranking",
                title="Top Genjutsu Users Ranked",
                local_image=str(out_path),
                hero_source="anilist" if hero_bytes else "none",
                hero_label=hero_label,
                batch_key="feed:genjutsu",
            ),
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
