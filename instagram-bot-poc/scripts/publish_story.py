"""Publish an image or short video clip to Instagram Stories."""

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

from PIL import Image, ImageFilter, ImageOps
from io import BytesIO

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.content.anilist import fetch_anime_art, fetch_character_art  # noqa: E402
from src.content.image_gen import anime_news_card_pro, spoiler_news_card  # noqa: E402
from src.content.rss import NewsItem, fetch_latest_news, fetch_news_by_link  # noqa: E402
from src.media.image_reuse import anilist_image_id, count_prior_posts, fetch_fresh_stock_image  # noqa: E402
from src.content.video_gen import image_to_reel_mp4  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.media.image_reuse import record_used_images  # noqa: E402
from src.media.music import PRESET_MUSIC_QUERIES, MusicError, fetch_reel_music  # noqa: E402
from src.media.video_hosting import VideoHostingError, host_video_public  # noqa: E402
from src.post_log import PostLog, PostRecord  # noqa: E402

def _pad_square_to_story(image_bytes: bytes) -> bytes:
    """Pad a 1080x1080 square image to 9:16 (1080x1920) for Stories."""
    src = Image.open(BytesIO(image_bytes)).convert("RGB")
    w, h = src.size
    target_w, target_h = 1080, 1920
    if w == target_w and h == target_h:
        return image_bytes
    canvas = Image.new("RGB", (target_w, target_h), (8, 8, 14))
    blurred = ImageOps.fit(src, (target_w, target_h), method=Image.Resampling.LANCZOS)
    for _ in range(3):
        blurred = blurred.filter(ImageFilter.GaussianBlur(radius=20))
    canvas.paste(blurred, (0, 0))
    paste_h = min(h, target_h - 80)
    paste_w = int(paste_h * w / h)
    if paste_w > target_w:
        paste_w = target_w
        paste_h = int(paste_w * h / w)
    resized = src.resize((paste_w, paste_h), Image.Resampling.LANCZOS)
    x = (target_w - paste_w) // 2
    y = (target_h - paste_h) // 2
    canvas.paste(resized, (x, y))
    buf = BytesIO()
    canvas.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


STORY_PRESETS: dict[str, dict] = {
    "spoiler_teaser": {
        "headline": "RARE OP SPOILER REEL",
        "summary": "New deep-lore drop on @your_animenews — tap through before it gets buried 👀",
        "series": "ONE PIECE",
        "hero": "anime:One Piece",
        "search": "One Piece",
        "music_query": "epic orchestra dramatic live",
    },
    "jjk_hype": {
        "title": "JJK REEL JUST DROPPED ⚡",
        "summary": "Domain expansion energy on the main feed. Who wins — Gojo or Sukuna?",
        "search": "Jujutsu Kaisen",
        "music_query": "epic rock drums live concert",
    },
}


def _build_image(preset: dict, *, brand: str) -> tuple[bytes, str, str, str]:
    hero_bytes = None
    hero_source = "none"
    hero_label = ""
    hero_id = ""

    hero_spec = preset.get("hero", "")
    if hero_spec:
        kind, name = hero_spec.split(":", 1)
        try:
            art = fetch_character_art(name) if kind == "character" else fetch_anime_art(name, prefer_banner=True)
            if art:
                hero_bytes = art.image_bytes
                hero_source = "anilist"
                hero_label = art.title
                hero_id = anilist_image_id(art)
        except Exception as exc:
            logging.warning("Hero fetch failed: %s", exc)
    elif preset.get("search"):
        hero = fetch_hero_for_title(
            preset["search"],
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
            prefer_banner=True,
        )
        if hero:
            hero_bytes = hero.image_bytes
            hero_source = hero.source
            hero_label = hero.label
            hero_id = hero.image_id

    if preset.get("headline"):
        image_bytes = spoiler_news_card(
            headline=preset["headline"],
            summary=preset["summary"],
            series=preset.get("series", "ANIME"),
            featured_image_bytes=hero_bytes,
        )
    else:
        item = NewsItem(title=preset["title"], summary=preset["summary"], link="", published="")
        image_bytes = anime_news_card_pro(
            item,
            brand=brand,
            category="STORY",
            featured_image_bytes=hero_bytes,
            compact=True,
        )
    return image_bytes, hero_source, hero_label, hero_id


def _latest_pending_image() -> Path | None:
    """Return the most recent image file from pending/ FTP uploads."""
    pending = ROOT / "pending"
    if not pending.exists():
        return None
    images = sorted(
        [f for f in pending.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")],
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )
    return images[0] if images else None


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish Instagram Story")
    parser.add_argument("--preset", choices=list(STORY_PRESETS))
    parser.add_argument("--rss-index", type=int, help="Build story from RSS news item (ANN-only index)")
    parser.add_argument("--article-link", help="Build story from RSS article link (merged feed)")
    parser.add_argument("--gaming-slug", help="Gaming spotlight slug (e.g. god_of_war_laufey)")
    parser.add_argument("--image", type=Path, help="Use existing image")
    parser.add_argument("--video", type=Path, help="Use existing MP4")
    parser.add_argument("--from-ftp", action="store_true", help="Take latest image from pending/ FTP uploads")
    parser.add_argument("--with-music", action="store_true", help="Build 5s story clip with background audio")
    parser.add_argument("--image-offset", type=int, default=0, help="Stock image index offset to avoid repeats")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not args.preset and not args.image and not args.video and args.rss_index is None and args.article_link is None and not args.gaming_slug and not args.from_ftp:
        parser.error("Provide --preset, --rss-index, --article-link, --gaming-slug, --image, --video, or --from-ftp")

    # Handle --from-ftp: use latest image uploaded to pending/
    if args.from_ftp or (args.image is None and args.video is None and not args.preset and args.rss_index is None and args.article_link is None and not args.gaming_slug):
        ftp_img = _latest_pending_image()
        if not ftp_img:
            print("No pending images found in pending/ — upload via FTP first")
            return 1
        print(f"Using FTP uploaded image: {ftp_img}")
        args.image = ftp_img

    settings = Settings.from_env(require_meta=not args.dry_run)
    preset = STORY_PRESETS.get(args.preset or "", {})
    story_title = ""
    hero_ids: list[str] = []

    if args.rss_index is not None:
        item = fetch_latest_news(index=args.rss_index)
        hero = fetch_hero_for_title(
            item.title,
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
            prefer_banner=True,
            start_index=args.image_offset,
        )
        hero_bytes = hero.image_bytes if hero else None
        hero_ids = [hero.image_id] if hero and hero.image_id else []
        image_bytes = anime_news_card_pro(
            item,
            brand=settings.ig_brand_name,
            category="STORY",
            featured_image_bytes=hero_bytes,
            compact=True,
        )
        story_title = item.title
        preset = {"title": item.title}
    elif args.article_link is not None:
        item = fetch_news_by_link(args.article_link)
        hero = fetch_hero_for_title(
            item.title,
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
            prefer_banner=True,
            start_index=args.image_offset,
        )
        hero_bytes = hero.image_bytes if hero else None
        hero_ids = [hero.image_id] if hero and hero.image_id else []
        image_bytes = anime_news_card_pro(
            item,
            brand=settings.ig_brand_name,
            category="STORY",
            featured_image_bytes=hero_bytes,
            compact=True,
        )
        story_title = item.title
        preset = {"title": item.title}
    elif args.gaming_slug:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "publish_gaming_spotlight",
            ROOT / "scripts" / "publish_gaming_spotlight.py",
        )
        gaming_mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(gaming_mod)
        GAMING = gaming_mod.GAMING

        if args.gaming_slug not in GAMING:
            parser.error(f"Unknown gaming slug: {args.gaming_slug}")
        entry = GAMING[args.gaming_slug]
        # Dedup: skip gaming story if same slug posted within 28 days
        cutoff = datetime.now(timezone.utc).timestamp() - (28 * 86400)
        for line in (ROOT / "data" / "post_history.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                post = json.loads(line)
            except json.JSONDecodeError:
                continue
            bk = post.get("extra", {}).get("batch_key", "")
            if f"gaming:{args.gaming_slug}" in bk:
                try:
                    pub_ts = datetime.fromisoformat(post["published_at"]).timestamp()
                except (ValueError, TypeError):
                    continue
                if pub_ts > cutoff:
                    logging.warning("Gaming slug '%s' posted within 28 days — skipping", args.gaming_slug)
                    print(f"SKIPPED: {args.gaming_slug} already posted within 28 days")
                    return 0
        hero_bytes = None
        hero_ids = []
        try:
            stock, iid = fetch_fresh_stock_image(
                entry["stock_query"],
                pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
                pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
                unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
                start_index=count_prior_posts(f"gaming:{args.gaming_slug}"),
            )
            hero_bytes = stock.image_bytes
            hero_ids = [iid]
        except Exception as exc:
            logging.warning("Stock hero failed (%s)", exc)
        item = NewsItem(title=entry["title"], summary=entry["summary"], link="", published="")
        image_bytes = anime_news_card_pro(
            item,
            brand=settings.ig_brand_name,
            category="GAMING",
            featured_image_bytes=hero_bytes,
            compact=True,
        )
        story_title = entry["title"]
        preset = {"title": entry["title"]}

    if args.video:
        media_path = args.video
        video_bytes = media_path.read_bytes()
        image_url = ""
    elif args.image:
        image_bytes = args.image.read_bytes()
        media_path = args.image
        if args.with_music:
            audio_path = None
            try:
                music_q = preset.get("music_query") or PRESET_MUSIC_QUERIES.get(args.preset or "", "") or "synthwave electronic orchestral epic live"
                track = fetch_reel_music(
                    music_q,
                    preset=args.preset or "",
                    pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
                    pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
                )
                audio_path = track.path
                print(f"Music: {track.source} — {track.title}")
            except MusicError as exc:
                logging.warning("Story music unavailable: %s", exc)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            media_path = ROOT / "output" / f"story_{stamp}.mp4"
            image_to_reel_mp4(
                image_bytes,
                output_path=media_path,
                duration_seconds=5.0,
                audio_path=audio_path,
                music_volume=0.5,
            )
            video_bytes = media_path.read_bytes()
            image_url = ""
        else:
            video_bytes = None
            image_url = ""
        story_title = story_title or media_path.stem
    elif args.rss_index is not None or args.article_link is not None or args.gaming_slug:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        if args.with_music:
            audio_path = None
            try:
                music_q = "anime orchestral epic live cinematic"
                track = fetch_reel_music(
                    music_q,
                    preset="news",
                    pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
                    pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
                )
                audio_path = track.path
                print(f"Music: {track.source} — {track.title}")
            except MusicError as exc:
                logging.warning("Story music unavailable: %s", exc)
            media_path = ROOT / "output" / f"story_{stamp}.mp4"
            image_to_reel_mp4(
                image_bytes,
                output_path=media_path,
                duration_seconds=5.0,
                audio_path=audio_path,
                music_volume=0.5,
            )
            video_bytes = media_path.read_bytes()
            image_url = ""
        else:
            media_path = ROOT / "output" / f"story_{stamp}.jpg"
            media_path.write_bytes(image_bytes)
            video_bytes = None
            image_url = ""
    else:
        image_bytes, _, _, hero_id = _build_image(preset, brand=settings.ig_brand_name)
        if hero_id:
            hero_ids = [hero_id]
        story_title = story_title or preset.get("title") or preset.get("headline") or ""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        if args.with_music:
            audio_path = None
            try:
                track = fetch_reel_music(
                    preset.get("music_query") or PRESET_MUSIC_QUERIES.get("jjk", "epic orchestra live"),
                    preset=args.preset or "",
                    pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
                    pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
                )
                audio_path = track.path
                print(f"Music: {track.source} — {track.title}")
            except MusicError as exc:
                logging.warning("Story music unavailable: %s", exc)
            media_path = ROOT / "output" / f"story_{stamp}.mp4"
            image_to_reel_mp4(
                image_bytes,
                output_path=media_path,
                duration_seconds=5.0,
                audio_path=audio_path,
                music_volume=0.5,
            )
            video_bytes = media_path.read_bytes()
            image_url = ""
        else:
            media_path = ROOT / "output" / f"story_{stamp}.jpg"
            media_path.write_bytes(image_bytes)
            video_bytes = None
            image_url = ""

    if args.dry_run:
        print(f"Dry run — saved {media_path}")
        return 0

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        if video_bytes is not None:
            with host_video_public(media_path, video_bytes=video_bytes, name=media_path.stem) as video_url:
                container_id = publisher.create_media_container(
                    caption="",
                    video_url=video_url,
                    media_type="STORIES",
                )
                publisher.wait_for_container(container_id, timeout_seconds=120)
                media_id = publisher.publish_container(container_id)
        else:
            if not image_url:
                if not settings.has_imgbb:
                    print("ERROR: IMGBB_API_KEY required for story images")
                    return 1
                story_image_bytes = _pad_square_to_story(image_bytes)
                image_url = upload_to_imgbb(
                    story_image_bytes,
                    api_key=settings.imgbb_api_key,
                    name=media_path.stem,
                )
            container_id = publisher.create_media_container(
                caption="",
                image_url=image_url,
                media_type="STORIES",
            )
            media_id = publisher.publish_container(container_id)
    except (InstagramAPIError, VideoHostingError, TimeoutError) as exc:
        print(f"Story failed: {exc}")
        return 1

    if hero_ids:
        record_used_images(hero_ids, label=story_title, source=f"story:{args.preset or media_path.stem}")

    PostLog().append(
        PostRecord.now(
            media_id=media_id,
            container_id=container_id,
            post_type="story",
            title=story_title or preset.get("title") or preset.get("headline") or media_path.stem,
            caption="",
            image_url=image_url or "",
            local_image=str(media_path),
        )
    )

    if media_path.exists() and media_path.parent == ROOT / "output":
        media_path.unlink()
        print(f"Cleaned up: {media_path.name}")

    print(f"Story published! media_id={media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
