"""Generate ANIME NEWS DAILY updates card and publish as a reel with background music."""
from __future__ import annotations

import io
import json
import logging
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from PIL import Image

from scripts.generate_updates_card import fetch_images, generate_card, load_agency, pick_entries

from src.client import InstagramPublisher
from src.config import Settings
from src.media.music import MusicError, fetch_reel_music
from src.media.video_hosting import host_video_public
from src.post_log import PostLog, PostRecord
from src.util import ffmpeg_exe


def pad_to_reel(img: Image.Image) -> Image.Image:
    """Pad image to 9:16 (1080x1920) with solid black bars — no blur."""
    target_w, target_h = 1080, 1920
    w, h = img.size
    if w == target_w and h == target_h:
        return img

    canvas = Image.new("RGB", (target_w, target_h), (0, 0, 0))

    # Scale to fit width, center vertically
    paste_w = target_w - 40
    paste_h = int(paste_w * h / w)
    if paste_h > target_h:
        paste_h = target_h
        paste_w = int(paste_h * w / h)

    resized = img.resize((paste_w, paste_h), Image.Resampling.LANCZOS)
    x = (target_w - paste_w) // 2
    y = (target_h - paste_h) // 2
    canvas.paste(resized, (x, y))
    return canvas


def render_reel(image_bytes: bytes, audio_path: Path | None, output_path: Path, duration: float = 8.0) -> Path:
    """Convert image to 9:16 MP4 with optional background music using ffmpeg."""
    ffmpeg = ffmpeg_exe()

    pad_img = Image.open(io.BytesIO(image_bytes))
    reel_img = pad_to_reel(pad_img)
    reel_jpg = output_path.with_suffix(".reel.jpg")
    reel_img.save(reel_jpg, "JPEG", quality=95)

    fade_out = max(0.3, duration - 0.4)

    if audio_path and audio_path.is_file():
        # Get audio duration to determine if we need looping
        probe_cmd = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(audio_path)]
        probe = subprocess.run(probe_cmd, capture_output=True, text=True)
        audio_dur = 8.0
        try:
            audio_dur = float(json.loads(probe.stdout)["format"]["duration"])
        except Exception:
            pass

        if audio_dur >= duration:
            # Track is long enough — just trim with fade (no loop needed)
            af = (
                f"[1:a]atrim=0:{duration},"
                f"afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out}:d=0.5,"
                f"volume=0.35[a]"
            )
        else:
            # Track is short — loop with crossfade to avoid hard splice
            fade_len = min(0.3, audio_dur * 0.15)  # 15% of track or 0.3s
            af = (
                f"[1:a]aloop=loop=-1:size=2e+09,"
                f"afade=t=in:st=0:d={fade_len},"
                f"afade=t=out:st={audio_dur - fade_len}:d={fade_len},"
                f"atrim=0:{duration},"
                f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out}:d=0.4,"
                f"volume=0.35[a]"
            )
        cmd = [
            ffmpeg, "-y",
            "-loop", "1",
            "-i", str(reel_jpg),
            "-ss", "0",
            "-i", str(audio_path),
            "-filter_complex", af,
            "-map", "0:v", "-map", "[a]",
            "-t", str(duration),
            "-r", "30",
            "-c:v", "libx264", "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            str(output_path),
        ]
    else:
        cmd = [
            ffmpeg, "-y",
            "-loop", "1",
            "-i", str(reel_jpg),
            "-t", str(duration),
            "-r", "30",
            "-c:v", "libx264", "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output_path),
        ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    reel_jpg.unlink(missing_ok=True)

    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {result.stderr[-500:]}")

    print(f"Reel video: {output_path} ({output_path.stat().st_size // 1024} KB)")
    return output_path


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    # Pick entries with dedup (exclude previous card's anime)
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--exclude-file", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    exclude_titles: list[str] = list(args.exclude)
    if args.exclude_file and args.exclude_file.exists():
        exclude_titles.extend(json.loads(args.exclude_file.read_text(encoding="utf-8")))

    import scripts.generate_updates_card as guc
    entries = pick_entries(count=5, exclude_titles=exclude_titles)
    guc.ENTRIES = entries

    # Save picked titles to dedup file (all-time tracking)
    picked_titles = [e["title"] for e in entries]
    print(f"Card entries: {', '.join(picked_titles)}")
    if args.exclude_file:
        existing: list[str] = []
        if args.exclude_file.exists():
            existing = json.loads(args.exclude_file.read_text(encoding="utf-8"))
        all_used = list(set(existing + picked_titles))
        args.exclude_file.write_text(json.dumps(all_used), encoding="utf-8")

    # 1. Generate the card image
    print("Fetching anime art from AniList...")
    images = fetch_images()
    h = 130 + (420 + 20) * 5 + 28
    print(f"Generating card (1080x{h})...")
    card = generate_card(images)
    image_bytes = io.BytesIO()
    card.save(image_bytes, format="PNG")
    image_bytes = image_bytes.getvalue()
    print(f"Card generated: {len(image_bytes) // 1024} KB")

    # 2. Get background music (prefer anime OST pool for cards)
    print("Fetching background music...")
    audio_path = None
    try:
        track = fetch_reel_music(
            "anime epic orchestral dramatic",
            preset="anime_ost",
            brazilian_hook=False,
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
        )
        audio_path = track.path
        print(f"Music: {track.source} — {track.title}")
    except MusicError as exc:
        logging.warning("Music unavailable: %s", exc)

    # 3. Render reel video (8 seconds)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    reel_path = ROOT / "output" / f"updates_reel_{stamp}.mp4"
    render_reel(image_bytes, audio_path, reel_path, duration=8.0)

    if args.dry_run:
        print("Dry run — card generated, skipping publish")
        reel_path.unlink(missing_ok=True)
        return 0

    # 4. Publish as REELS
    settings = Settings.from_env()
    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    topics = " \u2022 ".join(e["title"] for e in entries)
    anime_tags = " ".join(f"#{t.lower().replace(' ','').replace(':','').replace('-','')}" for t in picked_titles)
    # Use dynamic hashtags engine
    try:
        from src.hashtag_engine import get_hashtags
        hashtags = get_hashtags("Anime", post_type="card")
    except Exception:
        hashtags = "#animenews #anime #animeupdate #animenewsdaily #fyp"
    caption = (
        "ANIME NEWS DAILY \U0001f4f0\n\n"
        f"{topics}\n\n"
        "Weekly anime update \u2014 latest episodes, arcs, and trending moments!\n"
        "Which are you watching?\n\n"
        f"{hashtags}"
    )

    video_bytes = reel_path.read_bytes()

    # Try resumable upload (works with EAG tokens)
    container_id = ""
    media_id = ""
    try:
        if not settings.meta_access_token.startswith("IGA"):
            result = publisher.publish_reel_resumable(
                caption=caption, video_bytes=video_bytes, media_type="REELS"
            )
            container_id = result.container_id
            media_id = result.media_id
            print(f"Published via resumable upload! media_id={media_id}")
        else:
            raise ValueError("IGA token needs hosted URL")
    except Exception as exc:
        print(f"Resumable failed ({exc}), trying hosted URL...")
        with host_video_public(reel_path, video_bytes=video_bytes, name=reel_path.stem) as video_url:
            container_id = publisher.create_media_container(
                caption=caption, video_url=video_url, media_type="REELS"
            )
            publisher.wait_for_container(container_id, timeout_seconds=120)
            media_id = publisher.publish_container(container_id)
            print(f"Published via hosted URL! media_id={media_id}")

    PostLog().append(
        PostRecord.now(
            media_id=media_id,
            container_id=container_id,
            post_type="reel",
            title="ANIME NEWS DAILY",
            caption=caption,
            local_image=str(reel_path),
        )
    )

    reel_path.unlink(missing_ok=True)
    print("Done!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
