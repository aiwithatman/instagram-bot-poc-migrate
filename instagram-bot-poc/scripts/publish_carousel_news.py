"""Publish a multi-slide news carousel (5 slides) to Instagram feed.

Generates 5 full-background image cards with HDR-style hero images,
then creates + publishes a carousel container via Graph API.

Usage:
    python scripts/publish_carousel_news.py               # publish live
    python scripts/publish_carousel_news.py --dry-run      # generate images only
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import textwrap
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from PIL import Image, ImageDraw, ImageFont, ImageOps

from src.client import InstagramAPIError, InstagramPublisher
from src.config import Settings
from src.content.rss import NewsItem
from src.media.hero_image import fetch_hero_for_title
from src.media.hosting import upload_to_imgbb
from src.media.gemini_image import generate_card
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards

CARD_SIZE = (1080, 1080)
PRO_BG = (8, 8, 14)
PRO_ACCENT = (255, 45, 85)
PRO_ACCENT_2 = (255, 184, 0)
PRO_TEXT = (255, 255, 255)
PRO_MUTED = (180, 180, 200)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/Library/Fonts/Arial Bold.ttf" if bold else "/Library/Fonts/Arial.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _draw_gradient_overlay(draw: ImageDraw.ImageDraw, w: int, h: int) -> None:
    """Dark gradient top + bottom for text readability over backgrounds."""
    for y in range(320):
        alpha = int(220 * (1 - y / 320))
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
    for y in range(h - 260, h):
        alpha = int(220 * (y - (h - 260)) / 260)
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
    center = Image.new("RGBA", (w, 460), (0, 0, 0, 110))
    return center


def carousel_slide_card(
    *,
    background_bytes: bytes | None,
    category: str,
    title: str,
    summary: str,
    footer: str,
    brand: str = "Anime News Daily",
    slide_number: int = 1,
    total_slides: int = 5,
) -> bytes:
    w, h = CARD_SIZE
    base = Image.new("RGBA", CARD_SIZE, PRO_BG)

    if background_bytes:
        try:
            bg = Image.open(BytesIO(background_bytes)).convert("RGB")
            bg = ImageOps.fit(bg, CARD_SIZE, method=Image.Resampling.LANCZOS)
            base.paste(bg, (0, 0))
        except Exception:
            pass

    center_overlay = _draw_gradient_overlay(ImageDraw.Draw(base), w, h)
    base.paste(center_overlay, (0, 290), center_overlay)

    draw = ImageDraw.Draw(base)

    badge_fill = PRO_ACCENT_2 if slide_number == 1 else PRO_ACCENT
    badge_text = category.upper()
    badge_w = max(200, 40 + len(badge_text) * 17)
    draw.rounded_rectangle([(56, 116), (56 + badge_w, 176)], radius=8, fill=badge_fill)
    badge_fg = (20, 20, 20) if badge_fill == PRO_ACCENT_2 else (255, 255, 255)
    draw.text((56 + badge_w // 2, 146), badge_text, font=_load_font(24, bold=True), fill=badge_fg, anchor="mm")

    draw.rounded_rectangle([(w - 320, 116), (w - 56, 176)], radius=8, fill=(16, 16, 24))
    draw.text((w - 188, 146), brand.upper(), font=_load_font(20, bold=True), fill=PRO_TEXT, anchor="mm")

    title_wrapped = textwrap.fill(title.upper(), width=18)
    draw.multiline_text(
        (540, 400), title_wrapped,
        font=_load_font(50, bold=True), fill=PRO_TEXT,
        anchor="mm", spacing=8, align="center",
    )

    summary_wrapped = textwrap.fill(summary, width=36)
    draw.multiline_text(
        (540, 530), summary_wrapped,
        font=_load_font(26), fill=PRO_MUTED,
        anchor="mm", spacing=6, align="center",
    )

    draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    draw.text((48, h - 50), footer, font=_load_font(24, bold=True), fill=PRO_TEXT, anchor="lm")
    draw.text((w - 48, h - 50), f"{slide_number}/{total_slides}  →", font=_load_font(22), fill=PRO_ACCENT_2, anchor="rm")

    rgb = Image.new("RGB", CARD_SIZE, PRO_BG)
    rgb.paste(base, mask=base.split()[3])
    buf = BytesIO()
    rgb.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


NEWS_SLIDES: list[dict] = [
    {
        "category": "BREAKING",
        "title": "Dragon Ball Z Now on Crunchyroll India",
        "summary": "All episodes available in English dub & sub! Will they bring Dragon Ball GT too? 🤔 @crunchyroll — drop your guess below!",
        "footer": "🔥  DBZ IS BACK  •  TAG A FRIEND WHO NEEDS TO KNOW",
        "hero_query": "Dragon Ball Z Goku Saiyan",
    },
    {
        "category": "BLACK CLOVER",
        "title": "Season 2 Confirmed for October 2026",
        "summary": "Director Ayataka Tanemura returns! World premiere of episode 1 at Anime Expo on July 4. 10-min recap now on YouTube.",
        "footer": "🍀  HYPE IS REAL  •  WILL YOU WATCH? 👇",
        "hero_query": "Black Clover Asta magic sword",
    },
    {
        "category": "DEMON SLAYER",
        "title": "Bakery Collab with Heart Bread ANTIQUE",
        "summary": "Character-themed bread, sweets & ufotable artwork! Tanjiro Pull-Apart, Nezuko Strawberry, Zenitsu Egg Bread — July 1 to Aug 31.",
        "footer": "🍞  WHICH BREAD WOULD YOU TRY?  •  COMMENT BELOW",
        "hero_query": "Demon Slayer Tanjiro Kamado fire",
    },
    {
        "category": "MUSHOKU TENSEI",
        "title": "Season 3 Premieres July 6 on Crunchyroll",
        "summary": "New trailer dropped! Rudeus moves forward with Sylphiette and Roxy. The most anticipated isekai return of Summer 2026.",
        "footer": "⚡  READY FOR RUDEUS?  •  DROP A 🔥 IF HYPED",
        "hero_query": "Mushoku Tensei Rudeus magic fantasy",
    },
    {
        "category": "TRENDING",
        "title": "Spring 2026 Top Anime Rankings",
        "summary": "Re:Zero S4 tops the charts! Wistoria S2, Witch Hat Atelier, Classroom of the Elite S4 in top 10. What's your #1 this season?",
        "footer": "📺  WHAT ARE YOU WATCHING?  •  COMMENT YOUR FAVE",
        "hero_query": "anime spring season 2026 collage",
    },
]

MAIN_CAPTION = """🔥 ANIME NEWS ROUNDUP — JUNE 2026

Your weekly dose of the biggest anime headlines in one place!

1️⃣ Dragon Ball Z is finally on Crunchyroll India — all episodes in English dub & sub! Will DB GT follow? 🤔
2️⃣ Black Clover Season 2 confirmed for October 2026 — first trailer at Anime Expo!
3️⃣ Demon Slayer × Heart Bread ANTIQUE bakery collab with ufotable art — July 1!
4️⃣ Mushoku Tensei Season 3 premieres July 6 — new trailer dropped!
5️⃣ Spring 2026 trending chart — Re:Zero S4 dominates!

Which news hits hardest? Drop your thoughts 👇
@crunchyroll bring DB GT to India too! 🙏

#animenews #dbz #blackclover #demonslayer #mushokutensei #crunchyroll #animeindia #anime #trendinganime"""


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish anime news carousel")
    parser.add_argument("--dry-run", action="store_true", help="Generate images only, no API calls")
    parser.add_argument("--force-spoilers", action="store_true", help="Override spoiler block")
    args = parser.parse_args()

    settings = Settings.from_env()
    pexels = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay = os.getenv("PIXABAY_API_KEY", "").strip()
    unsplash = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)

    image_bytes_list: list[bytes] = []
    image_urls: list[str] = []

    for i, slide in enumerate(NEWS_SLIDES):
        num = i + 1
        logging.info("=== Slide %d/%d: %s ===", num, len(NEWS_SLIDES), slide["title"])

        hero = fetch_hero_for_title(
            slide["hero_query"],
            pexels_api_key=pexels,
            pixabay_api_key=pixabay,
            unsplash_access_key=unsplash,
            prefer_banner=True,
        )
        if hero:
            bg = hero.image_bytes
            logging.info("  Hero: %s — %s", hero.source, hero.label)
        else:
            logging.info("  No hero image — generating AI card")
            bg = generate_card(slide["title"])

        card = carousel_slide_card(
            background_bytes=bg,
            category=slide["category"],
            title=slide["title"],
            summary=slide["summary"],
            footer=slide["footer"],
            brand=settings.ig_brand_name,
            slide_number=num,
            total_slides=len(NEWS_SLIDES),
        )

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = out_dir / f"carousel_{num}_{stamp}.jpg"
        out_path.write_bytes(card)
        print(f"  Saved: {out_path}")
        image_bytes_list.append(card)

        if not args.dry_run:
            url = upload_to_imgbb(card, api_key=settings.imgbb_api_key, name=out_path.stem)
            image_urls.append(url)
            logging.info("  Uploaded: %s", url)

    if args.dry_run:
        print("\nDry run — images saved to output/. No API calls made.")
        return 0

    if not settings.has_imgbb:
        print("ERROR: IMGBB_API_KEY required to host images.")
        return 1

    if not settings.has_meta_credentials:
        print("ERROR: META_ACCESS_TOKEN and IG_USER_ID required to publish.")
        return 1

    tokens_to_try = [settings.ig_token, settings.meta_access_token] if settings.ig_token else [settings.meta_access_token]

    last_error: Exception | None = None
    for token in tokens_to_try:
        publisher = InstagramPublisher(
            access_token=token,
            ig_user_id=settings.ig_user_id,
            api_version=settings.graph_api_version,
        )
        child_ids: list[str] = []
        try:
            for i, (img_bytes, url) in enumerate(zip(image_bytes_list, image_urls)):
                cid = publisher.create_media_container(
                    caption="",
                    image_url=url,
                    is_carousel_item=True,
                )
                child_ids.append(cid)
                logging.info("  Child container %d/%d: %s", i + 1, len(image_urls), cid)

            carousel_id = publisher.create_carousel_container(
                caption=MAIN_CAPTION,
                children_ids=child_ids,
            )
            logging.info("Carousel container: %s", carousel_id)

            publisher.wait_for_container(carousel_id, timeout_seconds=300, poll_interval_seconds=8)
            media_id = publisher.publish_container(carousel_id)
            print(f"Published! media_id={media_id}")

            from src.post_log import PostLog, PostRecord
            log = PostLog()
            log.append(
                PostRecord.now(
                    media_id=media_id,
                    container_id=carousel_id,
                    post_type="carousel_news",
                    title="Anime News Roundup — June 2026",
                    caption=MAIN_CAPTION,
                    image_url="",
                    spoiler_level=0,
                    spoiler_score=0,
                    source_link="",
                )
            )
            return 0

        except (InstagramAPIError, TimeoutError) as exc:
            last_error = exc
            print(f"  Token ({token[:8]}...) failed: {exc}")
            if child_ids:
                print(f"  Created {len(child_ids)} child containers that may need cleanup.")
            continue

    print(f"All tokens failed. Last error: {last_error}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
