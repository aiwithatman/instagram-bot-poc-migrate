"""Publish rare One Piece deep-lore spoiler posts (Elbaph, Brook, etc.)."""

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
from src.content.anilist import fetch_anime_art, fetch_character_art  # noqa: E402
from src.content.image_gen import spoiler_news_card  # noqa: E402
from src.content.post_analyzer import analyze_post, format_analysis  # noqa: E402
from src.content.spoiler_check import analyze_spoilers, apply_spoiler_label, format_report  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards  # noqa: E402

RARE_TOPICS: dict[str, dict[str, str]] = {
    "elbaph": {
        "headline": "Elbaph Arc — Giant Kingdom Secrets",
        "summary": (
            "Rare manga spoiler: the Elbaph arc reveals why the giants' homeland is the "
            "key to Laugh Tale — connections to Nika, the World Government, and Shanks "
            "that most fans haven't pieced together yet."
        ),
        "caption": """SPOILER ALERT — ONE PIECE MANGA

🏴‍☠️ RARE DEEP LORE: Elbaph Arc

Chapter spoilers reveal a major twist about the giant kingdom — Elbaph arc secrets tied to Joy Boy and the Void Century that most Big 3 pages never cover.

Do NOT read if you're not caught up past Egghead!

What's your Elbaph theory? 👇

#onepiece #onepiecespoilers #elbaph #manga #spoiler #animeindia #animecommunity

— Anime News Daily""",
        "hero": "anime:One Piece",
    },
    "brook": {
        "headline": "Brook's Past — The Rumbar Truth",
        "summary": (
            "Rare spoiler deep-dive: Brook's flashback reveals what really happened to the "
            "Rumbar Pirates before Laboon — the chapter-by-chapter tragedy that hits "
            "different on a re-read."
        ),
        "caption": """SPOILER ALERT — ONE PIECE LORE

🎻 RARE DEEP DIVE: Brook's Past

Brook's flashback reveals the Rumbar Pirates tragedy — chapter spoilers show what really happened before Laboon and why the final song hits different on re-read.

Spoilers for Thriller Bark and beyond. First-time readers scroll past!

Did Brook's backstory break you? 🎻👇

#onepiece #brook #laboon #thrillerbark #onepiecespoilers #spoiler #animeindia #manga

— Anime News Daily""",
        "hero": "character:Brook",
    },
}


def _fetch_hero(spec: str) -> tuple[bytes | None, str, str]:
    kind, name = spec.split(":", 1)
    try:
        if kind == "character":
            art = fetch_character_art(name)
            if art:
                return art.image_bytes, "anilist", art.title
        else:
            art = fetch_anime_art(name, prefer_banner=True)
            if art:
                return art.image_bytes, "anilist", art.title
    except Exception as exc:
        logging.warning("Hero fetch failed: %s", exc)
    return None, "none", ""


def _publish_one(
    topic: dict,
    *,
    slug: str,
    settings: Settings,
    publisher: InstagramPublisher,
    analyze: bool,
) -> str | None:
    title = f"ONE PIECE Rare Spoiler — {topic['headline']}"
    report = analyze_spoilers(topic["caption"], title=title)
    print(format_report(report))
    labeled = apply_spoiler_label(topic["caption"], report)
    if labeled != topic["caption"]:
        print("\nCaption with spoiler label:\n")
        print(labeled)
        print()

    hero_bytes, hero_src, hero_label = _fetch_hero(topic["hero"])
    image_bytes = spoiler_news_card(
        headline=topic["headline"],
        summary=topic["summary"],
        series="ONE PIECE",
        featured_image_bytes=hero_bytes,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    image_path = ROOT / "output" / f"spoiler_{slug}_{stamp}.jpg"
    image_path.write_bytes(image_bytes)
    print(f"Saved: {image_path}")

    if analyze:
        analysis = analyze_post(
            title=title,
            caption=topic["caption"],
            image_path=image_path,
            hero_source=hero_src,
            hero_label=hero_label,
        )
        print(format_analysis(analysis))
        print()

    image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=image_path.stem)
    result = publish_with_guards(
        publisher,
        caption=topic["caption"],
        image_url=image_url,
        meta=PublishMeta(
            post_type="spoiler",
            title=title,
            local_image=str(image_path),
            hero_source=hero_src,
            hero_label=hero_label,
        ),
        force_spoilers=True,  # intentional spoiler posts
    )
    print(f"✓ Published {slug} → {result.media_id}")
    return result.media_id


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish rare One Piece spoiler posts")
    parser.add_argument("--topics", nargs="*", choices=list(RARE_TOPICS), default=list(RARE_TOPICS))
    parser.add_argument("--delay", type=int, default=45)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--analyze", action="store_true")
    args = parser.parse_args()

    for slug in args.topics:
        topic = RARE_TOPICS[slug]
        report = analyze_spoilers(topic["caption"], title=topic["headline"])
        print(f"\n=== {slug.upper()} ===")
        print(format_report(report))

        hero_bytes, hero_src, hero_label = _fetch_hero(topic["hero"])
        image_bytes = spoiler_news_card(
            headline=topic["headline"],
            summary=topic["summary"],
            series="ONE PIECE",
            featured_image_bytes=hero_bytes,
        )
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path = ROOT / "output" / f"spoiler_{slug}_{stamp}.jpg"
        path.write_bytes(image_bytes)
        print(f"Saved: {path} (hero: {hero_src} — {hero_label})")

        if args.analyze:
            print(format_analysis(analyze_post(
                title=topic["headline"],
                caption=topic["caption"],
                image_path=path,
                hero_source=hero_src,
                hero_label=hero_label,
            )))

    if args.dry_run:
        print("\nDry run — not publishing.")
        return 0

    settings = Settings.from_env()
    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    published = []
    for i, slug in enumerate(args.topics):
        try:
            mid = _publish_one(
                RARE_TOPICS[slug],
                slug=slug,
                settings=settings,
                publisher=publisher,
                analyze=False,
            )
            if mid:
                published.append(mid)
        except SpoilerBlockedError as exc:
            print(f"Blocked {slug}: {exc}")
            break
        except (InstagramAPIError, TimeoutError) as exc:
            print(f"Failed {slug}: {exc}")
            break
        if i < len(args.topics) - 1:
            time.sleep(args.delay)

    print(f"\nDone — {len(published)}/{len(args.topics)} published.")
    return 0 if published else 1


if __name__ == "__main__":
    raise SystemExit(main())
