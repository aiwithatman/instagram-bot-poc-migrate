"""Publish a dialogue reel: two anime characters talking over Minecraft gameplay."""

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

from src.client import InstagramAPIError, InstagramPublisher
from src.config import Settings
from src.content.anilist import fetch_character_art
from src.content.video_gen import dialogue_reel_mp4
from src.media.music import MusicError, fetch_reel_music
from src.media.stock_video import PRESET_VIDEO_QUERIES, StockVideoError, fetch_stock_video
from src.media.tts import TTSError, generate_tts, mix_tts_with_music, _audio_duration_ffprobe
from src.media.video_hosting import VideoHostingError, host_video_public
from src.publish_pipeline import PublishMeta, publish_with_guards


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish dialogue reel with Minecraft background")
    parser.add_argument("--character-a", required=True, help="Left character name (AniList)")
    parser.add_argument("--character-b", required=True, help="Right character name (AniList)")
    parser.add_argument("--voice-a", default="jenny", help="TTS voice for character A")
    parser.add_argument("--voice-b", default="guy", help="TTS voice for character B")
    parser.add_argument("--dialogue", required=True, help="Dialogue lines: 'Naruto:Believe it!|Sasuke:You are annoying'")
    parser.add_argument("--background-query", default="minecraft gameplay", help="Stock video search for background")
    parser.add_argument("--caption", default="", help="Instagram caption")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--video-url", help="Skip hosting — use this public MP4 URL")
    args = parser.parse_args()

    settings = Settings.from_env(require_meta=not args.dry_run)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    # Parse dialogue
    dialogue_lines: list[str] = args.dialogue.split("|")
    print(f"Dialogue: {len(dialogue_lines)} lines")

    # Fetch character art
    char_a_art = fetch_character_art(args.character_a)
    char_b_art = fetch_character_art(args.character_b)
    char_a_bytes = char_a_art.image_bytes if char_a_art else None
    char_b_bytes = char_b_art.image_bytes if char_b_art else None
    print(f"Character A: {args.character_a} ({'found' if char_a_bytes else 'NOT FOUND'})")
    print(f"Character B: {args.character_b} ({'found' if char_b_bytes else 'NOT FOUND'})")

    # Fetch background video (Minecraft gameplay)
    bg_bytes: bytes | None = None
    try:
        stock = fetch_stock_video(
            args.background_query,
            preset="",
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
        )
        bg_bytes = stock.video_bytes
        print(f"Background: {stock.source} — {stock.creator} ({stock.track_id})")
    except StockVideoError as exc:
        print(f"Background video failed: {exc}")
        return 1

    # Generate TTS for each line
    tts_segments: list[tuple[str, Path]] = []
    total_duration = 0.0
    for i, line in enumerate(dialogue_lines):
        if ":" not in line:
            print(f"Line {i}: missing speaker colon — skipping")
            continue
        speaker, text = line.split(":", 1)
        speaker = speaker.strip()
        text = text.strip()
        char_a_first = args.character_a.lower().split()[0]
        voice = args.voice_a if speaker.lower() == char_a_first else args.voice_b
        print(f"  [{speaker}] {text} (voice={voice})")
        try:
            tts_bytes = generate_tts(text, backend="edge", voice=voice, rate="+20%")
            tts_file = ROOT / "output" / f"dial_{stamp}_{i}.m4a"
            mix_tts_with_music(tts_bytes, None, output_path=tts_file)
            dur = _audio_duration_ffprobe(tts_file)
            tts_segments.append((speaker, tts_file))
            total_duration += dur
        except TTSError as exc:
            print(f"  TTS failed for {speaker}: {exc}")
            return 1

    print(f"Total TTS duration: {total_duration:.1f}s")

    # Build subtitle texts
    subtitle_texts = [line.replace(":", ": ") for line in dialogue_lines if ":" in line]

    # Generate video
    caption = args.caption or (
        f"🎭 {args.character_a} meets {args.character_b}\n"
        f"What would they talk about? Drop your take below 👇\n"
        f"#anime #reels #animeedit #fyp #animeindia"
    )

    mp4_path = ROOT / "output" / f"dialogue_{stamp}.mp4"
    dialogue_reel_mp4(
        bg_bytes,
        char_a_bytes,
        char_b_bytes,
        tts_segments,
        output_path=mp4_path,
        subtitle_texts=subtitle_texts,
        duration_seconds=total_duration + 2.0,
        char_a_name=args.character_a,
        char_b_name=args.character_b,
    )

    video_bytes = mp4_path.read_bytes()
    print(f"Video: {mp4_path} ({len(video_bytes) // 1024} KB)")

    if args.dry_run:
        print("Dry run — video saved, not published.")
        return 0

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        if args.video_url:
            result = publish_with_guards(
                publisher, caption=caption, video_url=args.video_url,
                media_type="REELS",
                meta=PublishMeta(post_type="reel", title=f"{args.character_a} x {args.character_b}", local_image=str(mp4_path)),
            )
        else:
            with host_video_public(mp4_path, video_bytes=video_bytes, name=mp4_path.stem) as video_url:
                print(f"Video URL: {video_url}")
                result = publish_with_guards(
                    publisher, caption=caption, video_url=video_url,
                    media_type="REELS",
                    meta=PublishMeta(post_type="reel", title=f"{args.character_a} x {args.character_b}", local_image=str(mp4_path)),
                )
    except (InstagramAPIError, VideoHostingError, TimeoutError) as exc:
        print(f"Publish failed: {exc}")
        return 1

    print(f"\nDialogue reel published! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
