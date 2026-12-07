"""Character news reels: character art + RVC voice + Ken Burns + subtitles + music."""
from __future__ import annotations

import argparse
import io
import logging
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher
from src.config import Settings as _Settings
from src.content.anilist import fetch_character_art
from src.gemini_client import punctuate_script
from src.content.rss import fetch_latest_news
from src.media.music import fetch_reel_music, MusicError
from src.media.rvc import text_to_voice_sync
from src.media.video_hosting import host_video_public
from src.publish_pipeline import PublishMeta, publish_with_guards
from src.util import ffmpeg_exe

CHARACTERS: dict[str, dict] = {
    "jiraiya": {
        "name": "Jiraiya",
        "rvc_model": "jiraiya",
        "anilist_name": "Jiraiya",
        "voice_id": "jiraiya",
        "greeting": "Ero-sennin!",
        "signoff": "This is Jiraiya-sama! Signing off for Anime News Daily India!",
    },
    "naruto": {
        "name": "Naruto Uzumaki",
        "rvc_model": "naruto",
        "anilist_name": "Naruto Uzumaki",
        "voice_id": "naruto",
        "greeting": "Believe it!",
        "signoff": "This is Naruto signing off for Anime News Daily India! Believe it!",
    },
    "luffy": {
        "name": "Monkey D. Luffy",
        "rvc_model": "luffy",
        "anilist_name": "Monkey D. Luffy",
        "voice_id": "luffy",
        "greeting": "Shishishi!",
        "signoff": "This is Luffy! See ya! Shishishi!",
    },
    "goku": {
        "name": "Son Goku",
        "rvc_model": "goku",
        "anilist_name": "Son Goku",
        "voice_id": "goku",
        "greeting": "Hey guys!",
        "signoff": "This is Goku! See you next time!",
    },
    "gojo": {
        "name": "Satoru Gojo",
        "rvc_model": "gojo",
        "anilist_name": "Satoru Gojo",
        "voice_id": "gojo",
        "greeting": "Hmph.",
        "signoff": "Read Anime News Daily India. Or don't. I don't care.",
    },
}

HASHTAGS = "#anime #animenews #animeindia #animecommunity #otaku #weeb #animenewsdailyindia"


def _seconds_to_srt(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _build_srt(text: str, duration: float, num_segments: int = 4, offset: float = 0) -> str:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if not sentences:
        return ""
    seg_size = max(1, (len(sentences) + num_segments - 1) // num_segments)
    chunks = [" ".join(sentences[i:i+seg_size]) for i in range(0, len(sentences), seg_size)]
    chunks = chunks[:num_segments]
    lines = []
    seg_dur = duration / len(chunks)
    for i, chunk in enumerate(chunks):
        s = _seconds_to_srt(i * seg_dur + offset)
        e = _seconds_to_srt((i + 1) * seg_dur + offset)
        lines.append(str(i + 1))
        lines.append(f"{s} --> {e}")
        lines.append(chunk)
        lines.append("")
    return "\n".join(lines)


def _build_script(title: str, summary: str, char_info: dict, include_greeting: bool = True) -> str:
    greeting = char_info["greeting"]
    signoff = char_info["signoff"]
    name = char_info["name"]
    if include_greeting:
        char_lines = [
            f'{greeting} {name} here!',
            f'Did you hear about {title}?',
            f'{summary[:300].rstrip(".")}.',
            signoff,
        ]
    else:
        char_lines = [
            f'{name} here!',
            f'Did you hear about {title}?',
            f'{summary[:300].rstrip(".")}.',
            signoff,
        ]
    return " ".join(char_lines)


def _get_font() -> str:
    candidates = [
        "C:\\Windows\\Fonts\\Arial.ttf",
        "C:\\Windows\\Fonts\\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        p = Path(path)
        if p.exists():
            return p.as_posix()
    return "Arial"


def _audio_duration_ffprobe(path: str | Path) -> float:
    ffprobe = str(Path(ffmpeg_exe()).parent / "ffprobe.exe")
    if not Path(ffprobe).exists():
        ffprobe = "ffprobe"
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, timeout=30,
    )
    return float(result.stdout.strip() or 0)


def _escape_ffmpeg(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\u2019").replace(":", "\\:")


def render_character_reel(
    character_art: bytes,
    script_text: str,
    voice_path: str | Path,
    music_path: str | Path | None,
    output_path: str | Path,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = ffmpeg_exe()

    voice_duration = _audio_duration_ffprobe(voice_path)
    duration = max(voice_duration + 0.5, 8.0)
    font = _escape_ffmpeg(_get_font())

    srt = _build_srt(script_text, voice_duration)

    headline = _escape_ffmpeg(script_text[:80].strip())
    brand = _escape_ffmpeg("Anime News Daily India")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        img_path = tmp / "char.jpg"
        img_path.write_bytes(character_art)
        srt_path = tmp / "subs.srt"
        srt_path.write_text(srt, encoding="utf-8")

        # Step 1: render video with correct aspect ratio + text overlays
        raw_video = tmp / "raw.mp4"
        scale_draw = (
            f"scale=1080:1920:force_original_aspect_ratio=decrease,"
            f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"drawtext=fontfile='{font}':text='{headline}'"
            f":x=(w-text_w)/2:y=h*0.05:fontsize=32"
            f":fontcolor=white:shadowcolor=black:shadowx=2:shadowy=2:box=1,"
            f"drawtext=fontfile='{font}':text='{brand}'"
            f":x=(w-text_w)/2:y=h*0.88:fontsize=28"
            f":fontcolor=white:shadowcolor=black:shadowx=2:shadowy=2:box=1"
        )

        r = subprocess.run(
            [ffmpeg, "-y", "-loop", "1", "-i", str(img_path),
             "-vf", scale_draw,
             "-t", str(duration),
             "-c:v", "libx264", "-preset", "fast",
             "-pix_fmt", "yuv420p",
             "-r", "30",
             str(raw_video)],
            capture_output=True, timeout=120,
        )
        if r.returncode != 0:
            raise RuntimeError(f"step1 failed: {r.stderr[-1000:].decode() if isinstance(r.stderr, bytes) else r.stderr[-1000:]}")

        # Step 2: add audio (voice + optional music) + subtitles
        input_args = [str(raw_video), str(voice_path)]
        filter_parts = ["[0:v]subtitles=subs.srt:original_size=1080x1920:force_style='FontName=Agency FB,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H80000000,Alignment=2,MarginV=80'[v]"]
        has_music = music_path and Path(music_path).exists()

        if has_music:
            input_args.append(str(music_path))
            filter_parts.append(
                f"[1:a]adelay=0|0,volume=1.5[a_voice];"
                f"[2:a]aloop=loop=-1:size=2e+09,atrim=0:{duration},"
                f"volume=0.08[a_music];"
                f"[a_voice][a_music]amix=inputs=2:duration=first[a]"
            )
        else:
            filter_parts.append("[1:a]adelay=0|0,volume=1.5[a]")

        fc = ";".join(filter_parts)
        streaming_args = []
        for arg in input_args:
            streaming_args.extend(["-i", str(arg)])
        r2 = subprocess.run(
            [ffmpeg, "-y", *streaming_args,
             "-filter_complex", fc,
             "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-preset", "fast",
             "-c:a", "aac", "-b:a", "128k",
             "-pix_fmt", "yuv420p",
             "-shortest",
             str(output_path)],
            capture_output=True, cwd=tmp, timeout=300,
        )
        if r2.returncode != 0:
            raise RuntimeError(f"step2 failed: {r2.stderr[-1000:].decode() if isinstance(r2.stderr, bytes) else r2.stderr[-1000:]}")

    return output_path


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish character voice news reel")
    parser.add_argument("--rss-index", type=int, default=0, help="RSS news index")
    parser.add_argument("--character", choices=list(CHARACTERS.keys()), default="naruto",
                        help="Character to narrate")
    parser.add_argument("--publish", action="store_true", help="Publish to Instagram")
    parser.add_argument("--dry-run", action="store_true", help="Render only, no publish")
    parser.add_argument("--force-spoilers", action="store_true")
    parser.add_argument("--music", help="Music preset name")
    args = parser.parse_args()

    char_info = CHARACTERS[args.character]
    print(f"Character: {char_info['name']} ({char_info['rvc_model']})")

    item = fetch_latest_news(index=args.rss_index)
    print(f"News: {item.title}")

    art = fetch_character_art(char_info["anilist_name"])
    if not art:
        print("ERROR: Character art not found on AniList")
        return 1
    print(f"Art: {art.image_url} ({len(art.image_bytes)} bytes)")

    script = _build_script(item.title, item.summary, char_info)

    print(f"Script: {script[:120]}...")

    print("Punctuating script for expressiveness...")
    try:
        script = punctuate_script(script, char_info["name"])
        print(f"Punctuated: {script[:150]}...")
    except Exception as exc:
        print(f"Punctuation skipped: {exc}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    voice_path = ROOT / "output" / f"char_{args.character}_{stamp}.wav"
    print("Generating RVC voice...")
    text_to_voice_sync(script, str(voice_path), model_name=char_info["rvc_model"])
    print(f"Voice: {voice_path}")

    music_path: Path | None = None
    if args.music:
        try:
            track = fetch_reel_music(
                args.music, preset=args.music,
                pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
                pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            )
            music_path = track.path
            print(f"Music: {track.source}: {track.title}")
        except MusicError as exc:
            print(f"Music unavailable: {exc}")

    mp4_path = ROOT / "output" / f"char_reel_{args.character}_{stamp}.mp4"
    print("Rendering reel...")
    render_character_reel(
        character_art=art.image_bytes,
        script_text=script,
        voice_path=voice_path,
        music_path=music_path,
        output_path=mp4_path,
    )
    print(f"Reel: {mp4_path}")

    caption = (
        f"{item.title}\n\n"
        f"{script}\n\n"
        f"{HASHTAGS}\n\n"
        f"— Anime News Daily India"
    )

    if args.dry_run:
        print(f"\nDry run — caption preview:\n{caption[:300]}...")
        return 0

    if not args.publish:
        print("\nDone. Use --publish to upload to Instagram.")
        return 0

    settings = Settings.from_env()
    if not settings.has_meta:
        print("ERROR: META_ACCESS_TOKEN required for publish")
        return 1

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    video_url = next(host_video_public(mp4_path, name=f"char-reel-{args.character}-{stamp}"))
    print(f"Hosted: {video_url}")

    try:
        result = publish_with_guards(
            publisher,
            caption=caption,
            video_url=video_url,
            media_type="REELS",
            meta=PublishMeta(
                post_type=f"character_reel_{args.character}",
                title=f"{char_info['name']}: {item.title}",
                local_image=str(mp4_path),
                source_link=item.link,
            ),
            force_spoilers=args.force_spoilers,
        )
        print(f"Published! media_id={result.media_id}")
    except (InstagramAPIError, TimeoutError) as exc:
        print(f"Publish failed: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
