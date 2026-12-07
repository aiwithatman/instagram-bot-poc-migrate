"""Process a phone-uploaded video: keep original audio, burn in subtitles, add overlays.

Usage:
    python scripts/publish_phone_video.py <pending/file.mp4> [--hook "text"] [--publish]

    python scripts/publish_phone_video.py pending/            # list pending files

The caption/script text is read from pending/<name>.txt (auto-saved from upload form)
or passed via --caption. Subtitles are burned into the video using the provided text.
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["PYTHONIOENCODING"] = "utf-8"

try:
    from imageio_ffmpeg import get_ffmpeg_exe as _ffmpeg
except ImportError:
    def _ffmpeg():
        return "ffmpeg"

from scripts.publish_scene_reel import _build_srt, _escape_drawtext, _wrap_text, _HOOKS

HERE = Path(__file__).resolve().parent.parent
PENDING = HERE / "pending"
OUTPUT = HERE / "output"


def _pick_font() -> str:
    font_dir = "C:/Windows/Fonts"
    for fn in ["AGENCYB.TTF", "impact.ttf", "ariblk.ttf", "bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf", "trebucbd.ttf", "verdanab.ttf", "framd.ttf"]:
        p = f"{font_dir}/{fn}"
        if os.path.exists(p):
            return p.replace(":", "\\:")
    return "C\\:/Windows/Fonts/arialbd.ttf"


def process_video(
    video_path: Path,
    caption_text: str = "",
    hook: str = "",
    output_path: Optional[Path] = None,
) -> Path:
    """Add overlays + subtitles to a video, keeping original audio."""
    ffmpeg = _ffmpeg()
    if output_path is None:
        output_path = OUTPUT / f"processed_{video_path.stem}.mp4"
    OUTPUT.mkdir(exist_ok=True)

    font_file = _pick_font()

    if not hook:
        import random
        hook = random.choice(_HOOKS)

    duration = _get_duration(video_path)
    srt_content = _build_srt(caption_text or hook, max(duration, 3.0))

    srt_path = OUTPUT / f"{video_path.stem}_subs.srt"
    srt_path.write_text(srt_content, encoding="utf-8")

    hook_esc = _escape_drawtext(_wrap_text(hook, 45))

    # Build filter: scale to 9:16 + draw hook (2.5s) + draw text label + draw anime name + subtitles
    filter_parts = (
        f"scale=1080:1920:force_original_aspect_ratio=decrease,"
        f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"drawtext=text='{hook_esc}':fontcolor=white:fontsize=36:"
        f"fontfile='{font_file}':x=(w-text_w)/2:y=h*3/4:"
        f"line_spacing=10:box=1:boxcolor=black@0.7:boxborderw=20:"
        f"enable='between(t,0,2.5)',"
        f"drawtext=text='Gaming News Daily':fontcolor=#00FF00:fontsize=26:"
        f"fontfile='{font_file}':x=(w-text_w)/2:y=80:"
        f"shadowcolor=black:shadowx=3:shadowy=3:"
        f"box=1:boxcolor=black@0.5:boxborderw=15"
    )

    cmd = [
        ffmpeg, "-y",
        "-i", str(video_path.absolute()),
        "-t", str(duration),
        "-vf", filter_parts,
        "-c:v", "libx264", "-preset", "fast",
        "-c:a", "aac", "-b:a", "128k",
        "-map", "0:v:0",
        "-map", "0:a",
        "-movflags", "+faststart",
        str(output_path.absolute()),
    ]

    print(f"Processing: {video_path.name} ({duration}s)")
    print(f"  Hook: {hook}")
    print(f"  Subs: {srt_path.name}")
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(OUTPUT))
    if r.returncode != 0:
        print("FFmpeg stderr:", r.stderr[-1000:])
        r.check_returncode()

    # Clean up SRT
    srt_path.unlink(missing_ok=True)

    print(f"  Output: {output_path}")
    return output_path


def _get_duration(path: Path) -> float:
    ff = _ffmpeg()
    r = subprocess.run(
        [ff, "-i", str(path), "-f", "null", "-"],
        capture_output=True, text=True,
    )
    for line in r.stderr.splitlines():
        if "Duration" in line:
            parts = line.strip().split(",")
            for p in parts:
                if "Duration" in p:
                    dur = p.split("Duration:", 1)[-1].strip().split(".")[0]
                    h, m, s = dur.split(":")
                    return int(h) * 3600 + int(m) * 60 + float(s)
    return 15.0


def list_pending():
    files = sorted(PENDING.glob("*.mp4")) + sorted(PENDING.glob("*.mov")) + sorted(PENDING.glob("*.avi"))
    if not files:
        print("No pending files.")
        return
    print(f"Pending files ({len(files)}):")
    for f in files:
        cap = PENDING / f"{f.stem}.txt"
        txt = f"  caption: {cap.read_text()[:60]}..." if cap.exists() else ""
        print(f"  {f.name} ({f.stat().st_size // 1024} KB){txt}")
    print(f"\n  Process with: python scripts/publish_phone_video.py pending/<filename>")


def main():
    ap = argparse.ArgumentParser(description="Process phone-uploaded video with overlays + subs")
    ap.add_argument("video", nargs="?", help="Path to video file (or omit to list pending)")
    ap.add_argument("--hook", default="", help="Overlay hook text (random if empty)")
    ap.add_argument("--caption", default="", help="Script text for subtitles")
    ap.add_argument("--publish", action="store_true", help="Publish to Instagram after processing")
    ap.add_argument("--auto-describe", "-a", action="store_true",
                    help="Use Gemini Vision to auto-describe the video (generates caption from video frame)")
    ap.add_argument("--output", "-o", default=None, help="Output path")
    args = ap.parse_args()

    if not args.video:
        list_pending()
        return

    video_path = Path(args.video)
    if not video_path.exists():
        video_path = PENDING / args.video
    if not video_path.exists():
        print(f"File not found: {args.video}")
        sys.exit(1)

    # Auto-load caption from .txt companion file
    caption = args.caption
    if not caption:
        cap_path = video_path.parent / f"{video_path.stem}.txt"
        if cap_path.exists():
            caption = cap_path.read_text(encoding="utf-8").strip()

    # Auto-describe with Gemini Vision
    if args.auto_describe and not caption:
        print("Extracting frame for Gemini Vision...")
        ff = _ffmpeg()
        frame_path = OUTPUT / f"_frame_{video_path.stem}.jpg"
        subprocess.run(
            [ff, "-y", "-ss", "1", "-i", str(video_path), "-vframes", "1", "-q:v", "2", str(frame_path)],
            capture_output=True,
        )
        if frame_path.exists():
            try:
                from src.gemini_client import configure as gemini_configure, describe_video_frame, describe_for_caption
                from dotenv import load_dotenv
                load_dotenv()
                gemini_configure(os.getenv("GEMINI_API_KEY", ""))
                print("  Gemini analyzing...")
                caption = describe_for_caption(frame_path.read_bytes())
                print(f"  Auto-caption: {caption}")
            except Exception as e:
                print(f"  Auto-describe failed: {e}")
            frame_path.unlink(missing_ok=True)

    output = process_video(video_path, caption_text=caption, hook=args.hook, output_path=Path(args.output) if args.output else None)

    # Optionally delete the pending file after processing
    # video_path.unlink(missing_ok=True)
    # cap_path = video_path.parent / f"{video_path.stem}.txt"
    # cap_path.unlink(missing_ok=True)

    if args.publish:
        print(f"Publishing: {output}")
        # Reuse InstagramPublisher logic here
        from scripts.publish_scene_reel import InstagramPublisher, publish_with_guards
        from src.config import Settings

        settings = Settings.from_env()
        pub = InstagramPublisher(
            access_token=settings.meta_access_token,
            ig_user_id=settings.ig_user_id,
            api_version=settings.graph_api_version,
        )
        result = publish_with_guards(
            pub,
            caption=caption or "Check this out!",
            video_bytes=output.read_bytes(),
            media_type="REELS",
        )
        print(f"Published: {result}")


if __name__ == "__main__":
    main()
