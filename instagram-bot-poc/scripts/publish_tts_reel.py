"""Batchless TTS experiment — narrated anime scene reels.

Downloads a trending scene, generates a TTS voiceover explaining it,
mixes TTS with the video, and publishes as a Reel.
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

from src.media.tts import generate_tts, mix_tts_with_music, TTSError
from src.util import ffmpeg_exe

# TTS narration templates per category
NARRATION_TEMPLATES = {
    "fight": [
        "This is one of the most insane fights in anime history. Watch closely — the animation here is absolutely unreal.",
        "This fight scene broke the internet for a reason. The choreography, the music, everything is perfect.",
        "When this fight dropped, the entire anime community lost their minds. Here's why.",
    ],
    "power_up": [
        "This power-up moment gave everyone chills. The buildup was insane, and the payoff was legendary.",
        "This is the moment everything changed. The animation team went absolutely crazy here.",
        "When this character unlocked their true power, it became one of the most iconic scenes in anime.",
    ],
    "reveal": [
        "This reveal shocked the entire anime community. Nobody saw this coming.",
        "The way this was foreshadowed and then delivered — peak storytelling.",
        "This reveal changed everything we thought we knew about the story.",
    ],
    "emotional": [
        "This scene hits different every time you watch it. The music, the voice acting, everything is perfect.",
        "This is the kind of scene that makes anime special. Pure emotion, perfectly delivered.",
        "This emotional moment is why anime hits harder than any other medium.",
    ],
}

# Default narration for any category
DEFAULT_NARRATION = [
    "This is one of the most iconic moments in anime history. The animation is absolutely incredible.",
    "This scene went viral for a reason. The attention to detail here is insane.",
    "Peak anime right here. This moment gave everyone goosebumps.",
]


def download_scene(url: str, output_path: Path) -> Path:
    yt_dlp = str(ROOT / ".venv" / "Scripts" / "yt-dlp.exe")
    cmd = [
        yt_dlp, url,
        "-f", "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080]",
        "--merge-output-format", "mp4",
        "-o", str(output_path),
        "--no-playlist", "--no-warnings",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp failed: {result.stderr[-300:]}")
    return output_path


def trim_and_crop(video_path: Path, output_path: Path, start_s: float, duration_s: float) -> Path:
    ffmpeg = ffmpeg_exe()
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


def main() -> int:
    load_dotenv(ROOT / ".env")

    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--slug", help="Specific scene slug")
    parser.add_argument("--voice", default="guy", help="TTS voice (guy/jenny/aria)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    from src.scene_pool import SCENES
    from src.content_planner import load_used_slugs
    from src.reel_log import log_reel

    used = load_used_slugs()

    # Pick a scene
    if args.slug:
        scene = SCENES.get(args.slug)
        if not scene:
            print(f"Scene '{args.slug}' not found")
            return 1
        scene_slug = args.slug
    else:
        # Pick a high-engagement scene not yet used
        candidates = [
            (slug, s) for slug, s in SCENES.items()
            if slug not in used and s.url_override
        ]
        if not candidates:
            print("No unused scenes with url_override available")
            return 1
        # Prefer fight/power_up categories
        fight_power = [(slug, s) for slug, s in candidates if s.category in ("fight", "power_up")]
        if fight_power:
            scene_slug, scene = random.choice(fight_power)
        else:
            scene_slug, scene = random.choice(candidates)

    print(f"\n{'='*60}")
    print(f"  TTS EXPERIMENT: {scene.text_overlay}")
    print(f"  Anime: {scene.anime}")
    print(f"  Category: {scene.category}")
    print(f"  Voice: {args.voice}")
    print(f"{'='*60}\n")

    if args.dry_run:
        # Generate TTS script only
        templates = NARRATION_TEMPLATES.get(scene.category, DEFAULT_NARRATION)
        narration = random.choice(templates)
        script = f"{scene.text_overlay}. {narration}"
        print(f"TTS Script ({len(script)} chars):")
        print(f"  {script}")
        return 0

    output_dir = ROOT / "output"
    output_dir.mkdir(exist_ok=True)

    raw_path = output_dir / f"tts_{scene_slug}_raw.mp4"
    trimmed_path = output_dir / f"tts_{scene_slug}_trimmed.mp4"
    tts_path = output_dir / f"tts_{scene_slug}_voice.mp3"
    mixed_path = output_dir / f"tts_{scene_slug}_mixed.mp3"
    final_path = output_dir / f"tts_{scene_slug}_reel.mp4"

    try:
        # 1. Generate TTS narration
        print("Generating TTS narration...")
        templates = NARRATION_TEMPLATES.get(scene.category, DEFAULT_NARRATION)
        narration = random.choice(templates)
        script = f"{scene.text_overlay}. {narration}"
        print(f"  Script: {script[:80]}...")

        tts_bytes = generate_tts(script, voice=args.voice, rate="+15%")
        tts_path.write_bytes(tts_bytes)
        print(f"  TTS generated: {len(tts_bytes)} bytes")

        # 2. Download scene
        print("Downloading scene...")
        download_scene(scene.url_override, raw_path)

        # 3. Trim + crop
        print(f"Trimming to {scene.duration_s}s at {scene.trim_start_s}s...")
        trim_and_crop(raw_path, trimmed_path, scene.trim_start_s, scene.duration_s)

        # 4. Mix TTS with music (quiet background)
        print("Mixing TTS with background music...")
        from src.media.music import fetch_reel_music, MusicError
        tts_audio_path = output_dir / f"tts_{scene_slug}_voice.mp3"
        tts_audio_path.write_bytes(tts_bytes)

        ffmpeg = ffmpeg_exe()
        mixed_audio_path = output_dir / f"tts_{scene_slug}_mixed.m4a"
        music_found = False
        try:
            track = fetch_reel_music(
                "epic orchestral cinematic",
                preset=scene.category,
                pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
                pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            )
            # Get TTS duration
            probe = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(tts_audio_path)],
                capture_output=True, text=True
            )
            tts_dur = 5.0
            try:
                tts_dur = float(json.loads(probe.stdout)["format"]["duration"])
            except Exception:
                pass

            mix_cmd = [
                ffmpeg, "-y",
                "-i", str(tts_audio_path),
                "-i", str(track.path),
                "-filter_complex",
                f"[0:a]volume=1.0[tts];"
                f"[1:a]volume=0.08,aloop=loop=-1:size=2e+09,atrim=0:{tts_dur}[music];"
                f"[tts][music]amix=inputs=2:duration=first[a]",
                "-map", "[a]",
                "-c:a", "aac", "-b:a", "128k",
                str(mixed_audio_path),
            ]
            result = subprocess.run(mix_cmd, capture_output=True, text=True)
            if result.returncode == 0:
                music_found = True
                print(f"  Music: {track.source} -- {track.title}")
            else:
                print(f"  Music mix failed, using TTS only: {result.stderr[-200:]}")
        except MusicError:
            print("  No background music (TTS only)")

        if not music_found:
            # TTS only
            convert_cmd = [
                ffmpeg, "-y",
                "-i", str(tts_audio_path),
                "-c:a", "aac", "-b:a", "128k",
                str(mixed_audio_path),
            ]
            subprocess.run(convert_cmd, capture_output=True, text=True)

        # 5. Combine video + mixed audio
        print("Combining video + audio...")
        cmd = [
            ffmpeg, "-y",
            "-i", str(trimmed_path),
            "-i", str(mixed_audio_path),
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(final_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg combine failed: {result.stderr[-300:]}")

        # 6. Publish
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

        caption = (
            f"{scene.text_overlay} — {scene.anime} 🔥\n\n"
            f"{narration}\n\n"
            f"{' '.join(scene.hashtags[:5])} #anime #animeedit #fyp #viral"
        )
        video_bytes = final_path.read_bytes()
        media_id = ""

        try:
            if not settings.meta_access_token.startswith("IGA"):
                result = publisher.publish_reel_resumable(
                    caption=caption, video_bytes=video_bytes, media_type="REELS"
                )
                media_id = result.media_id
                print(f"Published via resumable! media_id={media_id}")
            else:
                raise ValueError("IGA token needs hosted URL")
        except Exception as exc:
            print(f"Resumable failed ({exc}), trying hosted URL...")
            with host_video_public(final_path, video_bytes=video_bytes, name=final_path.stem) as video_url:
                container_id = publisher.create_media_container(
                    caption=caption, video_url=video_url, media_type="REELS"
                )
                publisher.wait_for_container(container_id, timeout_seconds=120)
                media_id = publisher.publish_container(container_id)
                print(f"Published via hosted URL! media_id={media_id}")

        log_reel(
            media_id=media_id,
            slug=f"tts_{scene_slug}",
            anime=scene.anime,
            title=f"TTS: {scene.text_overlay}",
            caption=caption,
            duration_s=int(scene.duration_s),
            audio="edge_tts",
            text_overlay=scene.text_overlay,
            notes=f"Voice: {args.voice}, Script: {script[:100]}",
        )
        print(f"\nTTS experiment published! media_id={media_id}")

    except Exception as exc:
        print(f"\nTTS experiment failed: {exc}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        for p in [raw_path, trimmed_path, tts_path, tts_audio_path, mixed_audio_path]:
            p.unlink(missing_ok=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
