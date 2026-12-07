"""viral_video_pipeline.py — Fully automated viral anime short video generator.

Two phases:
  Phase 1: Download fresh trending audio via yt-dlp from a YouTube playlist
  Phase 2: Assemble HD scene pack clips with algorithmic engagement effects

Effects applied per video:
  1. Micro-speed variation (random 1.02-1.05x) — copyright hash bypass
  2. Cinematic color grading — contrast +15%, saturation +10%, brightness -5%
  3. Smart 9:16 centered crop — scale + crop to 1080x1920 keeping focal center
  4. Ken Burns subtle zoom — 100% to 108% over duration
  5. Sharpening — unsharp mask after zoom

Usage:
    python scripts/viral_video_pipeline.py --playlist <youtube_playlist_url>
    python scripts/viral_video_pipeline.py --playlist <url> --count 5 --duration 15
    python scripts/viral_video_pipeline.py --skip-download  (use existing music)

Dependencies:
    pip install yt-dlp
    ffmpeg (must be on PATH)
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path


# ── Paths (configurable via env vars or CLI args) ──────────────────────────

HERE = Path(__file__).resolve().parent.parent
MUSIC_DIR = Path(__file__).resolve().parent.parent / "data" / "music"
ASSETS_MUSIC_DIR = Path(__file__).resolve().parent.parent / "assets" / "music"
CLIPS_DIR = Path(__file__).resolve().parent.parent / "data" / "broll" / "fights"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

MIN_CLIP_DUR = 1.5
MAX_TRACK_SEC = 240


# ───────────────────────────────────────────────────────────────────────────
# Phase 1 — Trending Music Fetching
# ───────────────────────────────────────────────────────────────────────────

def fetch_trending_music(playlist_url: str, max_tracks: int = 5) -> list[Path]:
    """Scrape a YouTube playlist, download audio as 192kbps MP3s.

    Safety checks:
        - skip tracks > 4 minutes
        - skip age-restricted
        - skip duplicates (by normalized title)
    """
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    existing_stems = {f.stem for f in MUSIC_DIR.glob("*.mp3")}
    downloaded: list[Path] = []

    # ── flat scrape playlist (no download yet) ────────────────────────
    try:
        result = subprocess.run(
            ["yt-dlp", "--flat-playlist", "--dump-json", "--no-warnings", playlist_url],
            capture_output=True, text=True, timeout=60,
        )
    except subprocess.TimeoutExpired:
        print("  [TIMEOUT] Playlist listing timed out")
        return downloaded

    entries: list[dict] = []
    for line in result.stdout.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    print(f"  Found {len(entries)} tracks in playlist")

    # ── iterate and download ──────────────────────────────────────────
    for entry in entries:
        if len(downloaded) >= max_tracks:
            break

        title = entry.get("title", "unknown")
        duration = entry.get("duration", 0) or 0
        vid = entry.get("id", "")
        url = entry.get("url") or entry.get("webpage_url") or vid

        # Validate
        if duration > MAX_TRACK_SEC:
            print(f"  SKIP (>4min): {title}")
            continue
        if entry.get("age_limit", 0) and int(entry.get("age_limit", 0)) > 0:
            print(f"  SKIP (age-restricted): {title}")
            continue

        slug = _normalise_stem(title)
        if slug in existing_stems:
            print(f"  SKIP (duplicate): {title}")
            continue

        # Download
        full_url = url if url.startswith("http") else f"https://youtube.com/watch?v={url}"
        out_template = str(MUSIC_DIR / "%(title)s.%(ext)s")

        print(f"  Downloading: {title} ({duration}s)")
        dl_cmd = [
            "yt-dlp", "-x", "--audio-format", "mp3",
            "--audio-quality", "192k", "--no-warnings",
            "-o", out_template, "--print", "filename",
            full_url,
        ]
        try:
            dl_result = subprocess.run(dl_cmd, capture_output=True, text=True, timeout=300)
        except (subprocess.TimeoutExpired, Exception) as exc:
            print(f"    [FAIL] {exc}")
            continue

        out_line = dl_result.stdout.strip().split("\n")[-1] if dl_result.stdout.strip() else ""
        fp = Path(out_line) if out_line and Path(out_line).exists() else _find_new_file(existing_stems)

        if fp is None:
            print(f"    [WARN] No output file detected for: {title}")
            continue

        # Rename to sanitised name
        safe = "".join(c for c in title if c.isalnum() or c in " _-")[:80].strip()
        target = MUSIC_DIR / f"{safe}.mp3"
        if target != fp:
            fp.rename(target)

        downloaded.append(target)
        existing_stems.add(slug)
        print(f"    -> {target.name} ({target.stat().st_size / 1_048_576:.1f}MB)")

    print(f"  Downloaded {len(downloaded)}/{max_tracks} tracks")
    return downloaded


def _normalise_stem(title: str) -> str:
    return "".join(c for c in title.lower() if c.isalnum() or c == " ")[:60].strip()


def _find_new_file(known_stems: set[str]) -> Path | None:
    """Return the most recently created mp3 not in known_stems (if < 30 s old)."""
    candidates = [f for f in MUSIC_DIR.glob("*.mp3") if f.stem not in known_stems]
    if not candidates:
        return None
    newest = max(candidates, key=lambda f: f.stat().st_mtime)
    return newest if time.time() - newest.stat().st_mtime < 30 else None


# ───────────────────────────────────────────────────────────────────────────
# Phase 2 — Viral Video Assembly
# ───────────────────────────────────────────────────────────────────────────

def _get_duration(path: Path) -> float:
    """Get media duration in seconds via ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return float(result.stdout.strip())


def _extract_source_group(filepath: Path) -> str:
    """Extract source anime group from filename.
    
    e.g. 'jjk_cc_scene001' -> 'jjk_cc', 'goku4k_scene001' -> 'goku4k',
         'Gojo scenepack.mp4' -> 'gojo scenepack' (no split pattern)
    """
    stem = filepath.stem
    m = __import__("re").match(r"^(.+?)(?:_scene|\d)", stem)
    return m.group(1).lower() if m else stem.lower()


def _pick_clips(target_duration: float, clips_dir: Path, force_group: str = "") -> list[Path]:
    """Randomly sequence .mp4/.mov clips from the SAME anime source to match target_duration."""
    all_clips = sorted(clips_dir.glob("*.mp4")) + sorted(clips_dir.glob("*.mov"))
    if not all_clips:
        raise RuntimeError(f"No clips found in {clips_dir}")

    # Index all clips by duration and source group
    indexed: dict[str, list[tuple[Path, float]]] = {}
    for c in all_clips:
        try:
            d = _get_duration(c)
            if d >= MIN_CLIP_DUR:
                group = _extract_source_group(c)
                indexed.setdefault(group, []).append((c, d))
        except Exception:
            continue

    if not indexed:
        raise RuntimeError("No usable clips found")

    # If force_group is set, filter to that group only
    if force_group:
        force_group = force_group.lower()
        indexed = {g: items for g, items in indexed.items() if g == force_group}
        if not indexed:
            raise RuntimeError(f"Group '{force_group}' not found. Available: {list(indexed.keys())}")

    # Pick a random source group with multiple clips that has enough total duration
    groups = list(indexed.items())
    random.shuffle(groups)
    multi_clip_groups = [(g, items) for g, items in groups if len(items) >= 2]

    selected_group = None
    selected_clips_durs: list[tuple[Path, float]] = []

    for group, items in (multi_clip_groups or groups):
        total = sum(d for _, d in items)
        if total >= target_duration * 0.5:
            selected_group = group
            selected_clips_durs = items.copy()
            random.shuffle(selected_clips_durs)
            break

    if selected_group is None:
        pool = multi_clip_groups or groups
        selected_group, selected_clips_durs = random.choice(pool)
        selected_clips_durs = selected_clips_durs.copy()
        random.shuffle(selected_clips_durs)

    # Greedy pack from within the group
    selected: list[Path] = []
    accum = 0.0

    while accum < target_duration and selected_clips_durs:
        remaining = target_duration - accum
        candidates = [(c, d) for c, d in selected_clips_durs if d <= remaining + 1.0]
        if not candidates:
            candidates = selected_clips_durs  # take any if nothing fits perfectly

        idx = random.randrange(len(candidates))
        c, d = candidates[idx]

        # When candidates IS selected_clips_durs, we already have the index
        if candidates is selected_clips_durs:
            selected_clips_durs.pop(idx)
        else:
            selected_clips_durs.remove((c, d))

        selected.append(c)
        accum += d

    print(f"  Selected {len(selected)} clips from '{selected_group}' ({accum:.1f}s total, target {target_duration:.0f}s)")
    return selected


def _pick_audio_segment(
    music_path: Path, target_dur: float, audio_dur: float | None = None,
) -> tuple[float, float, float]:
    """Pick an audio segment starting at a detected beat using librosa onset detection.

    Returns (start_sec, end_sec, effective_duration).
    Skips the first 15% (intro lull) and picks a random strong onset time
    that leaves room for the full target duration.
    """
    if audio_dur is None:
        audio_dur = _get_duration(music_path)
    if audio_dur <= target_dur * 1.5:
        return (0.0, audio_dur, audio_dur)

    try:
        import librosa
        y, sr = librosa.load(str(music_path), sr=22050, mono=True)
        onset_frames = librosa.onset.onset_detect(y=y, sr=sr, backtrack=True, units="time")
        # Filter: skip intro zone (first 15%), keep only beats that fit target_dur
        min_start = audio_dur * 0.15
        max_start = audio_dur - target_dur
        beats = [t for t in onset_frames if min_start <= t <= max_start]
        if beats:
            start = random.choice(beats)
            end = start + target_dur
            return (start, end, target_dur)
    except Exception:
        pass

    # Fallback: random offset from middle 60%
    early = audio_dur * 0.20
    late = max(early, audio_dur - target_dur - 1)
    start = random.uniform(early, min(late, audio_dur * 0.60))
    end = start + target_dur
    return (start, end, target_dur)


def generate_viral_video(
    target_duration: float = 15,
    music_path: Path | None = None,
    clips_dir: Path = CLIPS_DIR,
    output_dir: Path = OUTPUT_DIR,
    force_group: str = "",
) -> Path | None:
    """Assemble one viral video — clips + audio + all engagement effects.

    Effects (applied via a single ffmpeg filter chain):
      1. Micro-speed variation (random 1.02-1.05x) — copyright hash bypass
      2. Cinematic color grading — contrast +15%, saturation +10%, brightness -5%
      3. Scale + centre crop to 1080x1920 (9:16)
      4. Ken Burns zoom — 100% to 108% over video duration
      5. Unsharp mask (light sharpen) after zoom
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # ── music selection ───────────────────────────────────────────────
    if music_path is None or not music_path.exists():
        music_files = sorted(MUSIC_DIR.glob("*.mp3"))
        if not music_files:
            music_files = sorted(ASSETS_MUSIC_DIR.rglob("*.mp3"))
        if not music_files:
            print("[ERROR] No music files found. Run with --playlist first.")
            return None
        music_path = random.choice(music_files)

    audio_dur = _get_duration(music_path)
    audio_start, audio_end, effective_dur = _pick_audio_segment(
        music_path, min(target_duration, audio_dur), audio_dur
    )

    # ── clip selection ────────────────────────────────────────────────
    clips = _pick_clips(effective_dur, clips_dir, force_group)

    # ── micro-speed (single factor applied to all clips equally) ──────
    speed = round(random.uniform(1.02, 1.05), 3)

    # ── concat demuxer file ───────────────────────────────────────────
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        concat_file = Path(f.name)
        for c in clips:
            f.write(f"file '{c.resolve()}'\n")

    ts = time.strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"viral_{ts}.mp4"
    fps = 30

    try:
        filter_chain = (
            f"[0:v]"
            f"setpts={1/speed}*PTS,"
            f"eq=contrast=1.15:saturation=1.1:brightness=-0.05,"
            f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            f"zoompan=z='min(1.08,1+0.0003*on)':d=1:s=1080x1920:fps={fps},"
            f"unsharp=5:5:0.5,format=yuv420p[vout]"
        )

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_file),
            "-i", str(music_path),
            "-filter_complex",
            f"[1:a]atrim=start={audio_start}:duration={effective_dur},asetpts=PTS-STARTPTS,volume=0.85[aout];{filter_chain}",
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            str(output_path),
        ]

        subprocess.run(cmd, capture_output=True, timeout=600)

        if output_path.exists():
            mb = output_path.stat().st_size / 1_048_576
            print(f"  Rendered: {output_path.name} ({mb:.1f}MB, {effective_dur:.0f}s from {audio_start:.0f}s-{audio_end:.0f}s) @ {speed}x speed")
            return output_path

        print("[ERROR] Render failed — no output file")
        return None

    except subprocess.TimeoutExpired:
        print("[ERROR] Render timed out")
        return None
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return None
    finally:
        concat_file.unlink(missing_ok=True)


# ───────────────────────────────────────────────────────────────────────────
# CLI Entry Point
# ───────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Viral Anime Video Pipeline — auto-download music + generate reels",
    )
    parser.add_argument("--playlist", type=str, default="",
                        help="YouTube playlist URL for trending music")
    parser.add_argument("--count", type=int, default=5,
                        help="Number of video variations (default: 5)")
    parser.add_argument("--duration", type=float, default=15,
                        help="Target video duration in seconds (default: 15)")
    parser.add_argument("--max-tracks", type=int, default=5,
                        help="Max audio tracks to download (default: 5)")
    parser.add_argument("--skip-download", action="store_true",
                        help="Skip Phase 1, use existing music")
    parser.add_argument("--clips-dir", type=str, default=str(CLIPS_DIR),
                        help=f"Clip directory (default: {CLIPS_DIR})")
    parser.add_argument("--music-dir", type=str, default=str(MUSIC_DIR),
                        help=f"Music directory (default: {MUSIC_DIR})")
    parser.add_argument("--output-dir", type=str, default=str(OUTPUT_DIR),
                        help=f"Output directory (default: {OUTPUT_DIR})")
    parser.add_argument("--group", type=str, default="",
                        help="Force a specific source group (e.g. 'goku', 'jjk_dark')")

    args = parser.parse_args()

    # Allow runtime override of global dirs
    music_dir = Path(args.music_dir)
    clips_dir = Path(args.clips_dir)
    output_dir = Path(args.output_dir)

    music_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    # ── Phase 1 ───────────────────────────────────────────────────────
    if not args.skip_download:
        if not args.playlist:
            print("[ERROR] Provide --playlist URL or use --skip-download")
            sys.exit(1)
        print("=" * 60)
        print("PHASE 1: Fetching trending music")
        print("=" * 60)
        fetch_trending_music(args.playlist, max_tracks=args.max_tracks)
    else:
        print(f"Skipping download. Using music from {music_dir}")

    if not list(music_dir.glob("*.mp3")):
        print("[ERROR] No music available.")
        sys.exit(1)

    # ── Phase 2 ───────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print(f"PHASE 2: Generating {args.count} viral videos")
    print("=" * 60)

    music_files = sorted(music_dir.glob("*.mp3"))
    successes = 0

    for i in range(args.count):
        print(f"\n--- Variation {i + 1}/{args.count} ---")
        try:
            out = generate_viral_video(
                target_duration=args.duration,
                music_path=random.choice(music_files),
                clips_dir=clips_dir,
                output_dir=output_dir,
                force_group=args.group,
            )
            if out:
                successes += 1
        except Exception as exc:
            print(f"  [FAIL] Variation {i + 1}: {exc}")

    print(f"\n{'=' * 60}")
    print(f"Done: {successes}/{args.count} videos rendered in {output_dir}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
