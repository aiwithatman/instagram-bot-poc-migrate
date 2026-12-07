"""Publish a locally-rendered reel clip with text overlay via Instagram API."""
from __future__ import annotations

import io
import logging
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher
from src.config import Settings
from src.media.video_hosting import host_video_public
from src.publish_pipeline import PublishMeta, publish_with_guards
from src.reel_log import log_reel

import argparse
import subprocess


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish a locally-rendered reel")
    parser.add_argument("input", help="Path to local video file")
    parser.add_argument("--title", required=True, help="Text overlay title")
    parser.add_argument("--anime", default="", help="Anime name (top overlay)")
    parser.add_argument("--caption", required=True, help="Caption text")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"File not found: {input_path}")
        return 1

    output_path = input_path.parent / f"{input_path.stem}_overlaid.mp4"

    import os
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    font_dir = "C:/Windows/Fonts"
    _FONT_PRIORITY = [
        "AGENCYB.TTF", "impact.ttf", "ariblk.ttf",
        "bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf",
        "trebucbd.ttf", "verdanab.ttf", "framd.ttf",
    ]
    font_file = None
    for fn in _FONT_PRIORITY:
        p = os.path.join(font_dir, fn)
        if os.path.exists(p):
            font_file = p.replace(":", "\\:")
            break
    if not font_file:
        font_file = "C\\:/Windows/Fonts/arialbd.ttf"

    def wrap(t, n):
        ws, l = t.split(), []
        c = ""
        for w in ws:
            s = " " if c else ""
            if len(c + s + w) <= n:
                c = c + s + w
            else:
                l.append(c)
                c = w
        if c:
            l.append(c)
        return "\\n".join(l)

    def esc(s):
        return s.replace("\\", "\\\\").replace("'", "\u2019").replace(":", "\\:")

    label = esc(wrap(args.title, 35))
    anime = esc(wrap(args.anime, 55))

    cmd = [
        ffmpeg, "-y",
        "-i", str(input_path),
        "-vf",
        f"scale=1080:1920:force_original_aspect_ratio=decrease,"
        f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"drawtext=text='{label}':fontcolor=#FF4400:fontsize=44:"
        f"fontfile='{font_file}':x=(w-text_w)/2:y=h-text_h-130:"
        f"shadowcolor=black:shadowx=4:shadowy=4:"
        f"box=1:boxcolor=black@0.6:boxborderw=25,"
        f"drawtext=text='{anime}':fontcolor=#FFD700:fontsize=30:"
        f"fontfile='{font_file}':x=(w-text_w)/2:y=80:"
        f"shadowcolor=black:shadowx=3:shadowy=3:"
        f"box=1:boxcolor=black@0.5:boxborderw=15",
        "-c:v", "libx264", "-preset", "fast",
        "-c:a", "aac",
        "-movflags", "+faststart",
        str(output_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    print(f"Rendered: {output_path} ({output_path.stat().st_size // 1024} KB)")

    if args.dry_run:
        return 0

    settings = Settings.from_env()
    video_bytes = output_path.read_bytes()
    caption = args.caption

    with host_video_public(output_path, video_bytes=video_bytes, name=output_path.stem) as video_url:
        print(f"Video URL: {video_url}")

        tokens = [settings.meta_access_token]
        if settings.ig_token:
            tokens.append(settings.ig_token)

        last_error = None
        for idx, token in enumerate(tokens):
            try:
                publisher = InstagramPublisher(
                    access_token=token,
                    ig_user_id=settings.ig_user_id,
                    api_version=settings.graph_api_version,
                )
                result = publish_with_guards(
                    publisher,
                    caption=caption,
                    video_url=video_url,
                    media_type="REELS",
                    meta=PublishMeta(post_type="reel", title=args.title),
                    force_spoilers=False,
                )
                log_reel(
                    media_id=result.media_id,
                    title=args.title,
                    caption=caption,
                    duration_s=0,
                    dubbed=True,
                )
                print(f"\nReel published! media_id={result.media_id} (token: {'primary' if idx == 0 else 'IGA fallback'})")
                return 0
            except (InstagramAPIError, TimeoutError) as exc:
                last_error = exc
                print(f"  Token {'primary' if idx == 0 else 'IGA fallback'} failed: {exc}")

    raise SystemExit(str(last_error))


if __name__ == "__main__":
    raise SystemExit(main())
