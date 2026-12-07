"""Turn template images and stock B-roll into Instagram Reels MP4."""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path
from src.util import ffmpeg_exe

logger = logging.getLogger(__name__)

VIDEO_TOP_RATIO = 0.58  # top band shows B-roll; bottom band shows news card



def ken_burns_broll_bytes(
    image_bytes_list: list[bytes],
    *,
    duration_seconds: float = 6.0,
    fps: int = 30,
    width: int = 1080,
    height: int | None = None,
) -> bytes:
    """Slow zoom/pan on official stills — anime art that actually moves."""
    if not image_bytes_list:
        raise ValueError("ken_burns_broll_bytes requires at least one image")

    if height is None:
        height = int(width * VIDEO_TOP_RATIO)
    height = height // 2 * 2  # must be even for libx264

    ffmpeg = ffmpeg_exe()
    n = len(image_bytes_list)
    frames_per = max(int((duration_seconds / n) * fps), fps)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        inputs: list[str] = []
        zoom = (
            f"zoompan=z='min(zoom+0.0012,1.18)'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames_per}:s={width}x{height}:fps={fps},setsar=1"
        )
        parts: list[str] = []
        for i, data in enumerate(image_bytes_list):
            img_path = tmp / f"frame_{i}.jpg"
            img_path.write_bytes(data)
            inputs.extend(["-loop", "1", "-i", str(img_path)])
            parts.append(f"[{i}:v]{zoom}[v{i}]")

        if n == 1:
            vf = f"[0:v]{zoom}[v]"
            maps = ["-map", "[v]"]
        else:
            concat_in = "".join(f"[v{i}]" for i in range(n))
            vf = ";".join(parts) + f";{concat_in}concat=n={n}:v=1:a=0,setsar=1[v]"
            maps = ["-map", "[v]"]

        out = tmp / "broll.mp4"
        cmd = [
            ffmpeg,
            "-y",
            *inputs,
            "-filter_complex",
            vf,
            *maps,
            "-t",
            str(duration_seconds),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"ken burns ffmpeg failed: {result.stderr[-800:]}")
        return out.read_bytes()


def image_to_reel_mp4(
    image_bytes: bytes,
    *,
    output_path: Path,
    duration_seconds: float = 6.0,
    fps: int = 30,
    size: int = 1080,
    audio_path: Path | None = None,
    music_volume: float = 0.45,
    audio_offset: float = 0.0,
) -> Path:
    """
    Create a short square MP4 from a still image (Instagram Reels compatible).
    H.264 + AAC, yuv420p, 1080×1080, 3–90 seconds.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_jpg = output_path.with_suffix(".src.jpg")
    tmp_jpg.write_bytes(image_bytes)

    ffmpeg = ffmpeg_exe()
    fade_out = max(0.3, duration_seconds - 0.4)
    vf = (
        f"scale={size}:{size}:force_original_aspect_ratio=decrease,"
        f"pad={size}:{size}:(ow-iw)/2:(oh-ih)/2,"
        f"format=yuv420p"
    )

    if audio_path and audio_path.is_file():
        af = (
            f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration_seconds},"
            f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out}:d=0.4,"
            f"volume={music_volume}[a]"
        )
        cmd = [
            ffmpeg,
            "-y",
            "-loop",
            "1",
            "-i",
            str(tmp_jpg),
            "-ss",
            str(audio_offset),
            "-i",
            str(audio_path),
            "-filter_complex",
            af,
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-vf",
            vf,
            "-t",
            str(duration_seconds),
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(output_path),
        ]
        logger.info(
            "Rendering reel %ss with music (%s) → %s",
            duration_seconds,
            audio_path.name,
            output_path,
        )
    else:
        cmd = [
            ffmpeg,
            "-y",
            "-loop",
            "1",
            "-i",
            str(tmp_jpg),
            "-vf",
            vf,
            "-t",
            str(duration_seconds),
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
        logger.info("Rendering reel %ss → %s", duration_seconds, output_path)

    result = subprocess.run(cmd, capture_output=True, text=True)
    tmp_jpg.unlink(missing_ok=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr[-500:]}")
    return output_path


def stock_and_card_to_reel_mp4(
    video_bytes: bytes,
    image_bytes: bytes,
    *,
    output_path: Path,
    duration_seconds: float = 6.0,
    fps: int = 30,
    size: int = 1080,
    audio_path: Path | None = None,
    music_volume: float = 0.45,
    layout: str = "split",
    audio_offset: float = 0.0,
) -> Path:
    """
    Compose a reel: royalty-free B-roll + news card + optional music.
    layout: split (video top + card bottom) or overlay (dimmed full-bleed + centered card).
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_vid = output_path.with_suffix(".broll.mp4")
    tmp_jpg = output_path.with_suffix(".card.jpg")
    tmp_vid.write_bytes(video_bytes)
    tmp_jpg.write_bytes(image_bytes)

    ffmpeg = ffmpeg_exe()
    fade_out = max(0.3, duration_seconds - 0.4)
    top_h = int(size * VIDEO_TOP_RATIO)
    bottom_h = size - top_h

    if layout == "overlay":
        card_w = int(size * 0.88)
        vf = (
            f"[0:v]scale={size}:{size}:force_original_aspect_ratio=increase,"
            f"crop={size}:{size},eq=brightness=-0.12,setsar=1[bg];"
            f"[1:v]scale={card_w}:-1:force_original_aspect_ratio=decrease[card];"
            f"[bg][card]overlay=(W-w)/2:(H-h)/2:format=auto,format=yuv420p[v]"
        )
    else:
        vf = (
            f"[0:v]scale={size}:{top_h}:force_original_aspect_ratio=increase,"
            f"crop={size}:{top_h},setsar=1[v0];"
            f"[1:v]scale={size}:{bottom_h}:force_original_aspect_ratio=decrease,"
            f"pad={size}:{bottom_h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1[v1];"
            f"[v0][v1]vstack=inputs=2,format=yuv420p[v]"
        )

    if audio_path and audio_path.is_file():
        af = (
            f"[2:a]aloop=loop=-1:size=2e+09,atrim=0:{duration_seconds},"
            f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out}:d=0.4,"
            f"volume={music_volume}[a]"
        )
        cmd = [
            ffmpeg,
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(tmp_vid),
            "-loop",
            "1",
            "-i",
            str(tmp_jpg),
            "-ss",
            str(audio_offset),
            "-i",
            str(audio_path),
            "-filter_complex",
            vf + ";" + af,
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-t",
            str(duration_seconds),
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(output_path),
        ]
    else:
        cmd = [
            ffmpeg,
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(tmp_vid),
            "-loop",
            "1",
            "-i",
            str(tmp_jpg),
            "-filter_complex",
            vf,
            "-map",
            "[v]",
            "-t",
            str(duration_seconds),
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output_path),
        ]

    logger.info(
        "Rendering video reel %ss (%s layout) → %s",
        duration_seconds,
        layout,
        output_path,
    )
    result = subprocess.run(cmd, capture_output=True, text=True)
    tmp_vid.unlink(missing_ok=True)
    tmp_jpg.unlink(missing_ok=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr[-800:]}")
    return output_path


def dialogue_reel_mp4(
    background_bytes: bytes,
    char_a_bytes: bytes | None,
    char_b_bytes: bytes | None,
    dialogue_audio_paths: list[tuple[str, Path]],
    *,
    output_path: Path,
    subtitle_texts: list[str] = None,
    duration_seconds: float = 15.0,
    char_a_name: str = "",
    char_b_name: str = "",
) -> Path:
    """Compose a dialogue reel: Minecraft background + 2 character portraits + subtitles + dual TTS."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = ffmpeg_exe()
    subtitle_texts = subtitle_texts or []

    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        bg = tmp / "bg.mp4"
        bg.write_bytes(background_bytes)

        ca = tmp / "char_a.png"
        if char_a_bytes:
            ca.write_bytes(char_a_bytes)
        cb = tmp / "char_b.png"
        if char_b_bytes:
            cb.write_bytes(char_b_bytes)

        # Pre-scale background to 720p to save memory
        bg_scaled = tmp / "bg_scaled.mp4"
        subprocess.run([
            ffmpeg, "-y", "-i", str(bg),
            "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,eq=brightness=-0.15",
            "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
            "-an", str(bg_scaled),
        ], capture_output=True, text=True, check=True)

        # Concatenate all TTS audio segments
        audio_concat = tmp / "audio_concat.txt"
        audio_segments = []
        for speaker, apath in dialogue_audio_paths:
            segment_path = tmp / f"seg_{len(audio_segments)}.m4a"
            audio_segments.append(str(segment_path))
            import shutil
            shutil.copy2(apath, segment_path)

        with open(audio_concat, "w") as f:
            for seg in audio_segments:
                f.write(f"file '{seg}'\n")

        mixed_audio = tmp / "mixed.m4a"
        concat_cmd = [
            ffmpeg, "-y", "-f", "concat", "-safe", "0",
            "-i", str(audio_concat),
            "-c:a", "aac", "-b:a", "64k",
            str(mixed_audio),
        ]
        subprocess.run(concat_cmd, capture_output=True, text=True, check=True)

        inputs = ["-stream_loop", "-1", "-i", str(bg_scaled)]
        filters = ["[0:v]setsar=1[bg]"]
        n = 1

        # Character A overlay
        if char_a_bytes:
            inputs.extend(["-loop", "1", "-i", str(ca)])
            filters.append(f"[{n}:v]scale=180:270:force_original_aspect_ratio=decrease,setsar=1[ca]")
            filters.append("[bg][ca]overlay=20:H-h-30[bg]")
            n += 1

        # Character B overlay
        if char_b_bytes:
            inputs.extend(["-loop", "1", "-i", str(cb)])
            filters.append(f"[{n}:v]scale=180:270:force_original_aspect_ratio=decrease,setsar=1[cb]")
            filters.append("[bg][cb]overlay=W-w-20:H-h-30[bg]")
            n += 1

        # Subtitle overlay
        if subtitle_texts:
            from PIL import Image, ImageDraw, ImageFont
            from src.fonts import load_font
            font = load_font(22, bold=True)
            font_small = load_font(18)

            img = Image.new("RGBA", (720, 160), (0, 0, 0, 180))
            draw = ImageDraw.Draw(img)
            for st in subtitle_texts[:1]:
                if ":" in st:
                    sp, tx = st.split(":", 1)
                    draw.text((30, 10), sp.strip(), font=font, fill=(255, 200, 50, 255))
                    draw.text((30, 42), tx.strip(), font=font_small, fill=(255, 255, 255, 255))
                else:
                    draw.text((30, 25), st, font=font, fill=(255, 255, 255, 255))

            ov = tmp / "sub.png"
            img.save(ov)
            inputs.extend(["-loop", "1", "-i", str(ov)])
            filters.append(f"[{n}:v]format=rgba[sub]")
            filters.append("[bg][sub]overlay=0:H-h[final]")
            n += 1
        else:
            filters.append("[bg]copy[final]")

        cmd = [
            ffmpeg, "-y",
            *inputs,
            "-i", str(mixed_audio),
            "-filter_complex", ";".join(filters),
            "-map", "[final]",
            "-map", f"{n}:a",
            "-t", str(duration_seconds),
            "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "64k",
            "-movflags", "+faststart",
            "-shortest",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"dialogue ffmpeg failed: {result.stderr[-1000:]}")
    return output_path
