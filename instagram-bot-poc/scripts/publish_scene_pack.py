"""Publish a scene pack reel — single high-rated scene with phonk music.

Downloads a scene from YouTube, trims it, adds text overlay,
mixes with phonk/brazilian bass music from the local pool, and publishes.
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.media.music import fetch_reel_music, MusicError
from src.util import ffmpeg_exe


def download_scene(url: str, output_path: Path) -> Path:
    """Download scene from YouTube via yt-dlp."""
    yt_dlp = str(ROOT / ".venv" / "Scripts" / "yt-dlp.exe")
    cmd = [
        yt_dlp,
        url,
        "-f", "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080]",
        "--merge-output-format", "mp4",
        "-o", str(output_path),
        "--no-playlist",
        "--no-warnings",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp failed: {result.stderr[-300:]}")
    return output_path


def get_video_duration(video_path: Path) -> float:
    """Return video duration in seconds via ffprobe."""
    probe_cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", str(video_path)
    ]
    probe = subprocess.run(probe_cmd, capture_output=True, text=True)
    try:
        return float(json.loads(probe.stdout)["format"]["duration"])
    except (KeyError, json.JSONDecodeError):
        return 0.0


def trim_scene(
    video_path: Path,
    output_path: Path,
    start_s: float,
    duration_s: float,
) -> Path:
    """Trim scene and pad to 9:16 with text overlay."""
    ffmpeg = ffmpeg_exe()
    # Get source dimensions
    probe_cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_streams", str(video_path)
    ]
    probe = subprocess.run(probe_cmd, capture_output=True, text=True)
    streams = json.loads(probe.stdout).get("streams", [])
    src_w, src_h = 1920, 1080
    for s in streams:
        if s.get("codec_type") == "video":
            src_w = int(s.get("width", 1920))
            src_h = int(s.get("height", 1080))
            break

    # Scale + crop to 9:16 (1080x1920)
    # If source is 16:9 landscape, crop center and scale up
    if src_w / src_h > 9 / 16:
        # Landscape: crop width to 9:16 ratio, then scale
        target_h = 1920
        target_w = int(target_h * 9 / 16)
        scale_filter = (
            f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
            f"crop={target_w}:{target_h}"
        )
    else:
        # Portrait or square: just scale to 1080x1920
        scale_filter = (
            f"scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920"
        )

    cmd = [
        ffmpeg, "-y",
        "-ss", str(start_s),
        "-i", str(video_path),
        "-t", str(duration_s),
        "-vf", scale_filter,
        "-r", "30",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg trim failed: {result.stderr[-300:]}")
    return output_path


def add_text_overlay(
    video_path: Path,
    output_path: Path,
    text: str,
) -> Path:
    """Add text overlay to video using ffmpeg drawtext."""
    ffmpeg = ffmpeg_exe()

    # Escape special characters for ffmpeg drawtext
    safe_text = text.replace("'", "\\'").replace(":", "\\:")

    filter_complex = (
        f"drawtext=text='{safe_text}':"
        f"fontsize=72:fontcolor=white:borderw=3:bordercolor=black:"
        f"x=(w-text_w)/2:y=h*0.42:"
        f"fontfile=C\\\\:/Windows/Fonts/impact.ttf"
    )

    cmd = [
        ffmpeg, "-y",
        "-i", str(video_path),
        "-vf", filter_complex,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        # Fallback: skip text overlay
        import shutil
        shutil.copy2(video_path, output_path)
    return output_path


def mix_music(
    video_path: Path,
    music_path: Path,
    output_path: Path,
) -> Path:
    """Mix phonk/brazilian bass music with the scene video."""
    ffmpeg = ffmpeg_exe()

    # Get video duration
    probe_cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", str(video_path)
    ]
    probe = subprocess.run(probe_cmd, capture_output=True, text=True)
    try:
        duration = float(json.loads(probe.stdout)["format"]["duration"])
    except (KeyError, json.JSONDecodeError):
        duration = 20.0

    filter_complex = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration},"
        f"afade=t=in:st=0:d=0.3,afade=t=out:st={max(0.3, duration - 0.5)}:d=0.5,"
        f"volume=0.8[a]"
    )

    cmd = [
        ffmpeg, "-y",
        "-i", str(video_path),
        "-i", str(music_path),
        "-filter_complex", filter_complex,
        "-map", "0:v", "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "128k",
        "-t", str(duration),
        "-movflags", "+faststart",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg mix failed: {result.stderr[-300:]}")
    return output_path


def main() -> int:
    load_dotenv(ROOT / ".env")

    import argparse
    parser = argparse.ArgumentParser(description="Publish a scene pack reel")
    parser.add_argument("--slug", help="Specific scene pack slug to publish")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--verify", action="store_true",
                        help="Download + probe the scene WITHOUT publishing (URL/timestamp check)")
    args = parser.parse_args()

    from src.scene_pack import get_random_pack_scene, get_scene_pack_pool
    from src.reel_log import log_reel

    # Get used slugs to avoid repeats
    try:
        from src.content_planner import load_used_slugs
        used_slugs = load_used_slugs()
    except Exception:
        used_slugs = set()

    if args.slug:
        scene = next((s for s in get_scene_pack_pool() if s.slug == args.slug), None)
        if not scene:
            print(f"Scene pack slug '{args.slug}' not found")
            return 1
    else:
        scene = get_random_pack_scene(exclude_slugs=used_slugs)
        if not scene:
            print("All scene pack scenes have been used")
            return 1

    print(f"\n{'='*60}")
    print(f"  SCENE PACK: {scene.title}")
    print(f"  Anime: {scene.anime}")
    print(f"  Duration: {scene.duration_s}s")
    print(f"{'='*60}\n")

    if args.dry_run:
        print("Dry run — skipping download and publish")
        return 0

    output_dir = ROOT / "output"
    output_dir.mkdir(exist_ok=True)

    if args.verify:
        raw_path = output_dir / f"pack_{scene.slug}_raw.mp4"
        try:
            print("Verifying: downloading scene from YouTube...")
            download_scene(scene.url, raw_path)
            dur = get_video_duration(raw_path)
            print(f"  OK — downloaded {raw_path.name} ({dur:.1f}s)")
            print(f"  Scene trim: {scene.trim_start_s}s for {scene.duration_s}s (video must be at least {scene.trim_start_s + scene.duration_s:.0f}s long)")
            if scene.trim_start_s + scene.duration_s > dur:
                print(f"  [FAIL] Trim window exceeds video duration ({dur:.1f}s) — fix trim_start_s/duration_s")
                return 1
            print("  VERIFIED OK — safe to publish")
            return 0
        except Exception as exc:
            print(f"  [FAIL] Verification failed: {exc}")
            return 1
        finally:
            raw_path.unlink(missing_ok=True)

    raw_path = output_dir / f"pack_{scene.slug}_raw.mp4"
    trimmed_path = output_dir / f"pack_{scene.slug}_trimmed.mp4"
    overlaid_path = output_dir / f"pack_{scene.slug}_overlaid.mp4"
    final_path = output_dir / f"pack_{scene.slug}_reel.mp4"

    # Retry with different scenes if YouTube URL is unavailable
    for attempt in range(3):
        try:
            print("Downloading scene from YouTube...")
            download_scene(scene.url, raw_path)
            break
        except Exception as exc:
            print(f"  [WARN] Download failed for {scene.slug}: {exc}")
            if attempt < 2:
                scene = get_random_pack_scene(exclude_slugs=used_slugs | {scene.slug})
                if not scene:
                    print("No more scenes to try")
                    return 1
                print(f"  Retrying with: {scene.title}")
                raw_path = output_dir / f"pack_{scene.slug}_raw.mp4"
                trimmed_path = output_dir / f"pack_{scene.slug}_trimmed.mp4"
                overlaid_path = output_dir / f"pack_{scene.slug}_overlaid.mp4"
                final_path = output_dir / f"pack_{scene.slug}_reel.mp4"
            else:
                print(f"  Failed after 3 attempts")
                return 1

    try:

        # 2. Trim
        print(f"Trimming to {scene.duration_s}s at {scene.trim_start_s}s...")
        trim_scene(raw_path, trimmed_path, scene.trim_start_s, scene.duration_s)

        # 3. Text overlay
        print(f"Adding text overlay: {scene.text_overlay}")
        add_text_overlay(trimmed_path, overlaid_path, scene.text_overlay)

        # 4. Mix with phonk music
        print("Fetching phonk/brazilian bass music...")
        track = fetch_reel_music(
            "brazilian phonk bass aggressive",
            preset="phonk",
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
        )
        print(f"Music: {track.source} — {track.title}")
        mix_music(overlaid_path, track.path, final_path)

        # 5. Publish
        print("\nPublishing to Instagram...")
        from src.client import InstagramPublisher
        from src.config import Settings
        from src.media.video_hosting import host_video_public

        settings = Settings.from_env()
        publisher = InstagramPublisher(
            access_token=settings.meta_access_token,
            ig_user_id=settings.ig_user_id,
            api_version=settings.graph_api_version,
        )

        video_bytes = final_path.read_bytes()
        media_id = ""

        try:
            if not settings.meta_access_token.startswith("IGA"):
                result = publisher.publish_reel_resumable(
                    caption=scene.caption, video_bytes=video_bytes, media_type="REELS"
                )
                media_id = result.media_id
                print(f"Published via resumable! media_id={media_id}")
            else:
                raise ValueError("IGA token needs hosted URL")
        except Exception as exc:
            print(f"Resumable failed ({exc}), trying hosted URL...")
            with host_video_public(final_path, video_bytes=video_bytes, name=final_path.stem) as video_url:
                container_id = publisher.create_media_container(
                    caption=scene.caption, video_url=video_url, media_type="REELS"
                )
                publisher.wait_for_container(container_id, timeout_seconds=120)
                media_id = publisher.publish_container(container_id)
                print(f"Published via hosted URL! media_id={media_id}")

        # Log
        log_reel(
            media_id=media_id,
            slug=scene.slug,
            anime=scene.anime,
            title=scene.title,
            caption=scene.caption,
            duration_s=int(scene.duration_s),
            audio=f"{track.source}: {track.title}",
            text_overlay=scene.text_overlay,
        )
        print(f"\nScene pack published! media_id={media_id}")

    except Exception as exc:
        print(f"\nScene pack failed: {exc}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        # Cleanup temp files
        for p in [raw_path, trimmed_path, overlaid_path]:
            p.unlink(missing_ok=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
