"""Create anime-aesthetic Instagram reels: beat-synced cuts, color grading, text overlays.

Usage:
    python scripts/make_anime_edit.py <video> --text "line1|line2|line3" [--song bg.mp3] [--output out.mp4]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent

try:
    from imageio_ffmpeg import get_ffmpeg_exe as _ffmpeg
except ImportError:
    def _ffmpeg():
        return "ffmpeg"


def _detect_beats(audio_path: str | Path, start_bpm: float = 120) -> list[float]:
    """Detect beat timestamps using librosa."""
    import librosa
    y, sr = librosa.load(str(audio_path))
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, start_bpm=start_bpm)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)
    return beat_times.tolist()


def _pick_font() -> str:
    font_dir = "C:/Windows/Fonts"
    for fn in ["AGENCYB.TTF", "impact.ttf", "ariblk.ttf", "bahnschrift.ttf"]:
        p = f"{font_dir}/{fn}"
        if os.path.exists(p):
            return p.replace(":", "\\:")
    return "C\\:/Windows/Fonts/arialbd.ttf"


def _escape(text: str) -> str:
    return text.replace("'", "'\\\\\\''").replace(":", "\\\\:").replace("%", "\\\\%")


def _build_segment_filter(
    seg_idx: int,
    start: float,
    end: float,
    text: str,
    font_file: str,
    duration: float,
) -> str:
    """Build filter for one segment: trim + color grade + glow + breathing zoom + text."""
    seg_dur = end - start
    escaped = _escape(text)
    wrapped = escaped
    return (
        f"[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS,fps=30,"
        # Dramatic color grade: cooler shadows, warmer highlights, punchy contrast
        f"eq=saturation=1.45:contrast=1.25:brightness=-0.02,"
        f"colorbalance=rs=-0.08:gs=0.02:bs=0.15:rh=0.02:gh=-0.03:bh=-0.05,"
        # Glow effect
        f"gblur=sigma=1,split[g][base];"
        f"[g]format=rgba,colorchannelmixer=aa=0.25[glow];"
        f"[base][glow]overlay=(W-w)/2:(H-h)/2,"
        # Scale to 9:16
        f"scale=1080:1920:force_original_aspect_ratio=decrease,"
        f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,"
        # Text overlay
        f"drawtext=text='{wrapped}':fontcolor=white:fontsize=28:"
        f"fontfile='{font_file}':x=(w-text_w)/2:y=h*0.78:"
        f"box=1:boxcolor=black@0.35:boxborderw=10:"
        f"shadowcolor=black:shadowx=3:shadowy=3,"
        # Strong vignette
        f"vignette=PI/3.5,"
        # Breathing zoom (slowly zooms in over segment)
        f"zoompan=z='min(1.12,1.0+0.0008*on)':d=1:s=1080x1920:fps=30,"
        # Sharpening after zoom
        f"unsharp=5:5:0.8[v{seg_idx}]"
    )


def _build_concat_filter(seg_count: int, transition_dur: float = 0.4) -> str:
    """Chain segments with xfade transitions."""
    if seg_count == 1:
        return "[v0]null[vout]"
    # Chain sequentially: [v0][v1]xfade[t1]; [t1][v2]xfade[t2]; ...
    parts = []
    offset = 0
    for i in range(seg_count - 1):
        in1 = f"v{i}" if i == 0 else f"t{i}"
        in2 = f"v{i+1}"
        out = f"t{i+1}" if i < seg_count - 2 else "vout"
        parts.append(f"[{in1}][{in2}]xfade=transition=fade:duration={transition_dur}:offset={offset:.2f}[{out}]")
        # Next transition starts after current segment minus overlap
        seg_label = f"v{i+1}"  # placeholder
        offset += 1.0  # simplified; real offset needs segment durations
    return ";".join(parts)


def make_anime_edit(
    video_path: Path,
    text_lines: list[str],
    song_path: Path | None = None,
    output_path: Path | None = None,
    bpm: float = 120,
    transition_dur: float = 0.4,
) -> Path:
    """Create an anime-aesthetic reel from input video."""
    ffmpeg = _ffmpeg()
    font_file = _pick_font()

    # Get duration
    dur_r = subprocess.run(
        [ffmpeg, "-i", str(video_path), "-f", "null", "-"],
        capture_output=True, text=True, timeout=60,
    )
    duration = 15.0
    for line in dur_r.stderr.splitlines():
        if "Duration" in line:
            parts = line.strip().split(",")[0]
            dur = parts.split("Duration:", 1)[-1].strip().split(".")[0]
            h, m, s = dur.split(":")
            duration = int(h) * 3600 + int(m) * 60 + float(s)
            break

    audio_path = video_path
    # Detect beats from video's audio
    beats = _detect_beats(str(audio_path), start_bpm=bpm)
    # Filter beats within video duration
    beats = [b for b in beats if b < duration - 0.5]

    num_segs = len(text_lines)
    if not beats:
        # No beats detected: split evenly
        seg_dur = duration / num_segs
        seg_starts = [i * seg_dur for i in range(num_segs)]
        seg_ends = [(i + 1) * seg_dur for i in range(num_segs)]
        seg_ends[-1] = duration
    else:
        # Distribute segments based on beat density
        seg_edges = [0.0]
        beats_per_seg = max(1, len(beats) // num_segs)
        for i in range(1, num_segs):
            idx = min(i * beats_per_seg, len(beats) - 1)
            seg_edges.append(beats[idx])
        seg_edges.append(duration)
        seg_starts = seg_edges[:-1]
        seg_ends = seg_edges[1:]

    # Ensure we have matching counts
    while len(seg_starts) < len(text_lines):
        seg_starts.append(seg_starts[-1] + 1.0)
        seg_ends.append(min(seg_ends[-1] + 1.0, duration))
    seg_starts = seg_starts[:len(text_lines)]
    seg_ends = seg_ends[:len(text_lines)]
    seg_ends[-1] = duration

    seg_count = len(seg_starts)

    seg_durs = [e - s for s, e in zip(seg_starts, seg_ends)]

    # Build per-segment filters
    seg_filters = []
    for i, (s, e) in enumerate(zip(seg_starts, seg_ends)):
        line = text_lines[i] if i < len(text_lines) else ""
        seg_filters.append(
            _build_segment_filter(i, s, e, line, font_file, seg_durs[i])
        )

    # Build transition chain with xfade
    transition_parts = []
    for i in range(seg_count - 1):
        in1 = f"v{i}" if i == 0 else f"t{i}"
        in2 = f"v{i+1}"
        out = f"t{i+1}" if i < seg_count - 2 else "vout"
        cumulative = sum(seg_durs[:i + 1])
        offset = cumulative - transition_dur * (i + 1)
        transition_parts.append(
            f"[{in1}][{in2}]xfade=transition=fadeblack:duration={transition_dur}:offset={max(0,offset):.2f}[{out}]"
        )

    filter_complex = ";".join(seg_filters)
    if transition_parts:
        filter_complex += ";" + ";".join(transition_parts)
    else:
        filter_complex += ";[v0]null[vout]"

    total_dur = duration

    output = output_path or HERE / "output" / f"anime_edit_{video_path.stem}.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)

    if song_path and song_path.exists():
        cmd = [
            ffmpeg, "-y",
            "-i", str(video_path),
            "-i", str(song_path),
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-map", "1:a",
            "-t", str(total_dur),
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "aac", "-b:a", "128k",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output),
        ]
    else:
        cmd = [
            ffmpeg, "-y",
            "-i", str(video_path),
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-map", "0:a",
            "-t", str(total_dur),
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "aac", "-b:a", "128k",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output),
        ]

    print(f"  Segments: {seg_count}")
    print(f"  Duration: {total_dur:.1f}s")
    print(f"  Beats detected: {len(beats)}")
    for i, (s, e, t) in enumerate(zip(seg_starts, seg_ends, text_lines)):
        print(f"  Seg {i+1}: {s:.1f}s-{e:.1f}s  text='{t}'")

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        print("FFmpeg stderr:", r.stderr[-2000:])
        r.check_returncode()

    print(f"\nOutput: {output} ({output.stat().st_size // 1024} KB)")
    return output


def main() -> int:
    ap = argparse.ArgumentParser(description="Create anime-aesthetic reel from any video")
    ap.add_argument("video", help="Input video file")
    ap.add_argument("--text", default="", help="Pipe-separated text lines for each segment")
    ap.add_argument("--song", default="", help="Background music file (optional)")
    ap.add_argument("--output", "-o", default="", help="Output path")
    ap.add_argument("--bpm", type=float, default=120, help="Starting BPM for beat detection")
    ap.add_argument("--transition", type=float, default=0.4, help="Transition duration in seconds")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        print(f"Video not found: {video}")
        return 1

    text_lines = [t.strip() for t in args.text.split("|") if t.strip()] if args.text else []
    if not text_lines:
        text_lines = ["", ""]

    song = Path(args.song) if args.song else None
    output = Path(args.output) if args.output else None

    make_anime_edit(
        video,
        text_lines=text_lines,
        song_path=song,
        output_path=output,
        bpm=args.bpm,
        transition_dur=args.transition,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
