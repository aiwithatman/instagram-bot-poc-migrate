"""Download a scene, render to 9:16 with blur-stack + overlays, publish to Instagram Reels."""
from __future__ import annotations

import argparse
import asyncio
import dataclasses
import io
import json
import logging
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher
from src.config import Settings
from src.media.video_hosting import host_video_public
from src.publish_pipeline import PublishMeta, publish_with_guards
from src.reel_log import log_reel
from src.auto_scene import AUTO_SCENES
from src.scene_pool import SCENES, Scene
from src.media.music import fetch_reel_music, BRAZILIAN_HOOK_QUERIES

try:
    from scripts.review_reel import review_reel, print_report
    _HAS_REVIEWER = True
except ImportError:
    _HAS_REVIEWER = False

FFMPEG = None


def _ffmpeg() -> str:
    global FFMPEG
    if FFMPEG is None:
        import imageio_ffmpeg
        FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
    return FFMPEG


def _probe_duration(p: Path) -> float:
    import subprocess
    r = subprocess.run(
        [_ffmpeg(), "-i", str(p)],
        capture_output=True, text=True, timeout=120,
    )
    for line in r.stderr.splitlines():
        if "Duration" in line:
            try:
                parts = line.strip().split(",")[0]
                dur_str = parts.split("Duration:", 1)[-1].strip().split(".")[0]
                h, m, s = dur_str.split(":")
                return int(h) * 3600 + int(m) * 60 + float(s)
            except Exception:
                pass
    return 0.0


def _merge_clip_segments(scene: Scene, output_dir: Path) -> Path:
    """Build a merged raw clip from scene.clip_segments (multi-clip reel)."""
    from scripts.publish_fight_analysis import merge_clip_segments

    for seg in scene.clip_segments or []:
        if seg.source.startswith("search:"):
            raise ValueError(
                "clip_segments sources must be direct YouTube URLs "
                "when using publish_scene_reel (search: unsupported here)"
            )
    print(f"Merging {len(scene.clip_segments)} clip segments...")
    raw = merge_clip_segments(scene.clip_segments, output_dir, scene.slug)
    return raw


def download_scene(scene: Scene, output_dir: Path, skip_verification: bool = False) -> Path:
    import yt_dlp

    def _verify_clip(p: Path) -> Path | None:
        """Run file size + vision + ASR checks. Returns path if passed, None if rejected."""
        if skip_verification:
            print(f"  Verification skipped (--skip-verification)")
            return p
        # Minimal sanity: reject <500KB (likely metadata-only download errors)
        if p.stat().st_size < 500 * 1024:
            print(f"  File too small ({p.stat().st_size // 1024} KB < 500 KB), rejecting")
            p.unlink(missing_ok=True)
            return None
        vision_ok = verify_vision_gemini(scene, p)
        if vision_ok is True:
            print(f"  Vision confirmed — clip matches expected scene")
        elif vision_ok is False:
            print(f"  Vision rejected — clip does not match expected scene")
            p.unlink(missing_ok=True)
            return None
        if vision_ok is None and scene.asr_keywords:
            if not verify_asr(scene, p):
                print(f"  ASR rejected — none of {scene.asr_keywords} spoken in trimmed audio")
                p.unlink(missing_ok=True)
                return None
        print(f"Downloaded: {p} ({p.stat().st_size // 1024} KB)")
        return p

    # Try direct URL first
    if scene.url_override:
        url = scene.url_override
        opts_extra: dict = {}
        outtmpl = str(output_dir / f"{scene.slug}_raw.%(ext)s")
        existing = list(output_dir.glob(f"{scene.slug}_raw.*"))
        if existing:
            cached = _verify_clip(existing[0])
            if cached:
                return cached
            # Verification failed, delete and re-download
            existing[0].unlink()
        ydl_opts = {
            "outtmpl": outtmpl, "format": "best",
            "quiet": True, "no_warnings": True,
            "extractor_args": {"youtube": {"player_client": ["android"]}},
            "ffmpeg_location": _ffmpeg(), **opts_extra,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
            for p in output_dir.glob(f"{scene.slug}_raw.*"):
                if p.suffix == ".mp4" and _verify_clip(p):
                    return p
            raise RuntimeError("Direct URL download failed")

    # Try primary + fallback search queries in order
    import re
    exclude_pat = re.compile(r"(?i)(AMV|reaction|review|discussion|analysis|explained|ranking|top\s*\d+|opening|ending|compilation|highlights|all\s*scenes|every\s*scene|tribute|edit|fan[\s-]?made|parody|mashup|manga\s*(panel|colored|fight)|slide\s*show|voice\s*actor|legendary\s*VA|performed\s*by|convention|behind\s*the\s*scenes|Q&A|interview|masakazu|morita)")
    queries = [scene.search_query] + (scene.fallback_queries or [])
    outtmpl = str(output_dir / f"{scene.slug}_raw.%(ext)s")

    # Build a prioritized list of (label, url) attempts.
    # For each query, if a channel_handle is set, try the channel search first,
    # then fall back to the general YouTube search with that same query.
    attempts: list[tuple[str, str]] = []
    for query in queries:
        if scene.channel_handle:
            chan_url = f"https://www.youtube.com/@{scene.channel_handle}/search?query={query.replace(' ', '+')}"
            attempts.append((f"channel@{scene.channel_handle}", chan_url))
        attempts.append(("ytsearch", f"ytsearch:{query}"))

    for attempt_idx, (mode, url) in enumerate(attempts):
        # Clean any previous failed download
        for p in output_dir.glob(f"{scene.slug}_raw.*"):
            p.unlink(missing_ok=True)

        # Step 1: Extract search results (no download) to inspect titles
        search_opts = {
            "quiet": True, "no_warnings": True, "extract_flat": "in_playlist",
            "extractor_args": {"youtube": {"player_client": ["android"]}},
            "ffmpeg_location": _ffmpeg(),
        }
        with yt_dlp.YoutubeDL(search_opts) as ydl:
            try:
                info = ydl.extract_info(url, download=False)
            except Exception as exc:
                print(f"  [{mode}] attempt {attempt_idx + 1}/{len(attempts)} search failed: {exc}")
                continue

        entries = info.get("entries") or [info]
        if not entries:
            print(f"  [{mode}] query returned 0 results")
            continue

        chosen_entry = None
        for entry in entries[:5]:
            entry_id = entry.get("id", "") or ""
            # Skip entries that aren't actual YouTube videos (channel search pages, etc.)
            if not entry_id or len(entry_id) != 11:
                print(f"  [{mode}] skip (no video id): '{entry.get('title', '')[:60]}'")
                continue
            entry_title = entry.get("title", "") or ""
            # Skip AMV/reaction/edit/etc
            if exclude_pat.search(entry_title):
                print(f"  [{mode}] skip (excluded): '{entry_title[:70]}'")
                continue
            # Check match_require pattern
            if scene.match_require:
                if not re.search(scene.match_require, entry_title, re.I):
                    print(f"  [{mode}] skip (no match): '{entry_title[:70]}'")
                    continue
            chosen_entry = entry
            ch = entry.get("channel", entry.get("uploader", ""))
            print(f"  [{mode}] matched: {entry_title[:80]}  (by {ch})  id={entry_id}")
            break

        if not chosen_entry:
            continue

        # Step 2: Download only the chosen video
        video_url = chosen_entry.get("webpage_url") or f"https://www.youtube.com/watch?v={chosen_entry['id']}"
        dl_opts = {
            "outtmpl": outtmpl, "format": "best",
            "quiet": True, "no_warnings": True,
            "extractor_args": {"youtube": {"player_client": ["android"]}},
            "ffmpeg_location": _ffmpeg(),
        }
        with yt_dlp.YoutubeDL(dl_opts) as ydl:
            try:
                ydl.download([video_url])
            except Exception as exc:
                print(f"  Download failed: {exc}")
                continue

        for p in output_dir.glob(f"{scene.slug}_raw.*"):
            if p.suffix == ".mp4" and _verify_clip(p):
                return p

    raise RuntimeError(
        f"All {len(attempts)} search attempts failed for '{scene.slug}'. "
        "Set url_override or improve search queries."
    )


def _extract_frames(video_path: Path, num_frames: int = 4) -> list[bytes]:
    """Extract evenly-spaced frames from video as JPEG bytes via ffmpeg."""
    import subprocess, tempfile, math
    # Get duration
    probe = subprocess.run(
        [_ffmpeg(), "-i", str(video_path)],
        capture_output=True, text=True, timeout=120
    )
    duration_s = 15.0  # fallback
    for line in probe.stderr.splitlines():
        if "Duration:" in line:
            try:
                h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
                duration_s = int(h) * 3600 + int(m) * 60 + float(s)
            except: pass
    frames: list[bytes] = []
    for i in range(num_frames):
        t = duration_s * (i + 0.5) / num_frames
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmpname = tmp.name
        subprocess.run(
            [_ffmpeg(), "-ss", str(t), "-i", str(video_path),
             "-frames:v", "1", "-q:v", "5", "-y", tmpname],
            capture_output=True, timeout=120
        )
        try:
            data = Path(tmpname).read_bytes()
            if len(data) > 1000:
                frames.append(data)
        finally:
            Path(tmpname).unlink(missing_ok=True)
    return frames


def verify_vision_gemini(scene: Scene, raw_path: Path) -> bool | None:
    """Use Gemini vision to verify clip matches scene.
    Returns: True=accept, False=reject, None=skip (no key/no desc/error)."""
    import google.genai as genai
    from google.genai import types

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None  # skip

    if not scene.match_require and not scene.asr_keywords and not scene.text_overlay:
        return None  # skip — nothing to verify against

    frames = _extract_frames(raw_path, num_frames=4)
    if not frames:
        print("  Vision: could not extract frames, skipping vision check")
        return None  # skip — let ASR handle it

    description = scene.text_overlay or scene.slug
    prompt = (
        "You are an expert anime scene auditor. Verify if this video clip matches the expected scene.\n\n"
        f"Expected Scene: {description}\n"
        f"Search query used: {scene.search_query}\n\n"
        "Analyze the provided frames step by step:\n"
        "Step 1 [Visual Action]: What physical actions are happening?\n"
        "Step 2 [Characters]: Which characters are visible?\n"
        "Step 3 [Context]: What setting or background elements are present?\n"
        "Step 4 [The Match Verdict]: Does this match the Expected Scene? Answer YES or NO.\n"
        "Step 5 [Confidence]: Rate 1-10.\n\n"
        "Output exactly:\n"
        "VERDICT: [YES/NO]\n"
        "CONFIDENCE: [1-10]\n"
        "REASON: [one sentence]"
    )

    try:
        client = genai.Client(api_key=api_key)
        contents = [prompt]
        for frame in frames:
            contents.append(types.Part.from_bytes(data=frame, mime_type="image/jpeg"))
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
        )
        text = resp.text.strip()
        print(f"  Vision verdict:\n{text}")
        if "VERDICT: YES" in text:
            return True
        print("  Vision rejected — clip does not match expected scene")
        return False
    except Exception as e:
        print(f"  Vision error ({e}), skipping vision check")
        return None  # skip — let ASR handle it


def verify_asr(scene: Scene, raw_path: Path) -> bool:
    """Run Whisper ASR on the trimmed audio segment and check for scene.asr_keywords."""
    import subprocess
    import whisper
    from difflib import SequenceMatcher
    from pathlib import Path

    ffmpeg = _ffmpeg()
    trim_s = scene.trim_start_s
    dur_s = scene.duration_s
    wav_path = raw_path.with_suffix(".check.wav")

    try:
        subprocess.run(
            [ffmpeg, "-y", "-ss", str(trim_s), "-i", str(raw_path),
             "-t", str(dur_s), "-vn", "-acodec", "pcm_s16le",
             "-ar", "16000", "-ac", "1", str(wav_path)],
            capture_output=True, text=True, timeout=120,
        )
        if not wav_path.exists() or wav_path.stat().st_size < 1000:
            print("  ASR: extracted audio too small — rejecting (likely wrong content)")
            wav_path.unlink(missing_ok=True)
            return False

        model = whisper.load_model("tiny")
        result = model.transcribe(str(wav_path), language="en")
        text = (result.get("text") or "").lower()
        segments = result.get("segments") or []
        words = " ".join(s.get("text", "") for s in segments).lower()
        full_text = f"{text} {words}"
        print(f"  ASR transcript: \"{full_text[:150]}\"")

        # If transcript is very short (<5 words), it's likely noise/non-speech — inconclusive
        if len(full_text.split()) < 5:
            print(f"  ASR transcript too short — likely noise/non-speech, accepting (inconclusive)")
            wav_path.unlink(missing_ok=True)
            return True

        # Fuzzy match: check if any keyword matches any transcript word with >= 0.5 similarity
        transcript_words = set(full_text.split())
        for kw in scene.asr_keywords:
            kw_lower = kw.lower()
            # Exact substring match first (fast)
            if kw_lower in full_text:
                print(f"  ASR keyword matched: \"{kw}\"")
                wav_path.unlink(missing_ok=True)
                return True
            # Fuzzy match for Whisper transcription errors (e.g. "sankano" for "zanka")
            for tw in transcript_words:
                if SequenceMatcher(None, kw_lower, tw).ratio() >= 0.5:
                    print(f"  ASR fuzzy match: \"{kw}\" ≈ \"{tw}\"")
                    wav_path.unlink(missing_ok=True)
                    return True

        print(f"  ASR rejected — none of {scene.asr_keywords} spoken in trimmed audio")
        wav_path.unlink(missing_ok=True)
        return False
    except Exception as exc:
        print(f"  ASR check failed: {exc}")
        wav_path.unlink(missing_ok=True)
        return False  # fail closed — don't accept if ASR errors


def download_music(query: str, output_dir: Path) -> Path | None:
    """Download background music audio from a YouTube search query."""
    import yt_dlp
    from yt_dlp.utils import MaxDownloadsReached

    url = f"ytsearch:{query} audio"
    outtmpl = str(output_dir / "bg_music.%(ext)s")
    ydl_opts = {
        "outtmpl": outtmpl,
        "max_downloads": 1,
        "format": "bestaudio/best",
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}],
        "extractor_args": {"youtube": {"player_client": ["android"]}},
        "ffmpeg_location": _ffmpeg(),
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            ydl.extract_info(url, download=True)
        except MaxDownloadsReached:
            pass
        for p in output_dir.glob("bg_music.*"):
            if p.suffix in (".mp3", ".m4a", ".aac"):
                print(f"Downloaded music: {p} ({p.stat().st_size // 1024} KB)")
                return p
        return None


def generate_tts_audio(text: str, output_path: Path, voice: str = "en-US-GuyNeural") -> Path | None:
    """Generate TTS audio file from text using edge-tts."""
    try:
        import edge_tts
        tts = edge_tts.Communicate(text, voice)
        asyncio.run(tts.save(str(output_path)))
        if output_path.exists():
            print(f"TTS audio: {output_path} ({output_path.stat().st_size // 1024} KB)")
            return output_path
    except Exception as e:
        print(f"  [TTS] Failed: {e}")
    return None


_HOOKS = [
    "This is pure cinema",
    "No dialogue needed.",
    "The buildup was unreal",
    "Chills every single time",
    "This moment deserved an award",
    "They really went all out",
    "Nothing hits like this",
    "Absolute chills",
    "The timing was perfect",
    "This is why we watch anime",
    "Might be the best scene ever",
    "They knew exactly what they were doing",
]


def _seconds_to_srt(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _build_srt(text: str, duration: float, num_segments: int = 4) -> str:
    """Split text into timed SRT subtitles spread across *duration* seconds."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if not sentences:
        return ""
    seg_size = max(1, (len(sentences) + num_segments - 1) // num_segments)
    chunks = [" ".join(sentences[i:i+seg_size]) for i in range(0, len(sentences), seg_size)]
    chunks = chunks[:num_segments]
    lines = []
    seg_dur = duration / len(chunks)
    for i, chunk in enumerate(chunks):
        s = _seconds_to_srt(i * seg_dur)
        e = _seconds_to_srt((i + 1) * seg_dur)
        lines.append(str(i + 1))
        lines.append(f"{s} --> {e}")
        lines.append(chunk)
        lines.append("")
    return "\n".join(lines)


def _escape_drawtext(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\u2019").replace(":", "\\:").replace("%", "%%").replace(";", "\\;")


def _wrap_text(text: str, max_chars: int) -> str:
    """Insert \\n at word boundaries to keep lines ≤ max_chars."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for w in words:
        sep = " " if current else ""
        candidate = current + sep + w
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return "\\n".join(lines)


def _build_filter(scene: Scene, hook: str, font_file: str, subs_path: str | None = None) -> str:
    label_raw = scene.text_overlay
    anime = _escape_drawtext(scene.anime)

    # Limit hook to 3 lines to prevent overlap with label text
    hook_lines = _wrap_text(hook, 45).split("\\n")
    if len(hook_lines) > 3:
        hook_lines = hook_lines[:3]
        hook_lines[-1] = hook_lines[-1][:35] + "..."
    hook_wrapped = _escape_drawtext("\\n".join(hook_lines))

    # Limit label to 2 lines
    label_lines = _wrap_text(label_raw, 35).split("\\n")
    if len(label_lines) > 2:
        label_lines = label_lines[:2]
        label_lines[-1] = label_lines[-1][:30] + "..."
    label_wrapped = _escape_drawtext("\\n".join(label_lines))

    base = (
        f"split[orig][bg];"
        f"[bg]scale=1080:1920:force_original_aspect_ratio=increase,"
        f"crop=1080:1920,boxblur=20:5[bg];"
        f"[orig]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,"
        f"drawtext=text='{hook_wrapped}':fontcolor=white:fontsize=36:"
        f"fontfile='{font_file}':x=(w-text_w)/2:y=h*3/4-60:"
        f"line_spacing=10:"
        f"box=1:boxcolor=black@0.7:boxborderw=20:"
        f"enable='between(t,0,2.5)',"
        f"drawtext=text='{label_wrapped}':fontcolor=#FF4400:fontsize=44:"
        f"fontfile='{font_file}':x=(w-text_w)/2:y=h-text_h-130:"
        f"shadowcolor=black:shadowx=4:shadowy=4:"
        f"box=1:boxcolor=black@0.6:boxborderw=25,"
        f"drawtext=text='{anime}':fontcolor=#FFD700:fontsize=30:"
        f"fontfile='{font_file}':x=(w-text_w)/2:y=80:"
        f"shadowcolor=black:shadowx=3:shadowy=3:"
        f"box=1:boxcolor=black@0.5:boxborderw=15[vout]"
    )
    if subs_path:
        # Use just the filename — FFmpeg runs from output_dir
        base += f";[vout]subtitles={subs_path}:original_size=1080x1920:force_style='FontName=Agency FB,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H80000000,Alignment=2,MarginV=80'[vout]"
    return base


def trim_and_overlay(
    raw_path: Path, scene: Scene, output_dir: Path,
    bg_music_path: Path | None = None,
    hook: str = "",
    tts_audio_path: Path | None = None,
    subs_path: Path | None = None,
) -> Path:
    import subprocess

    import os
    import random
    output_path = output_dir / f"{scene.slug}_reel.mp4"
    font_dir = "C:/Windows/Fonts"
    _FONT_PRIORITY = [
        "AGENCYB.TTF", "impact.ttf", "ariblk.ttf",
        "bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf",
        "trebucbd.ttf", "verdanab.ttf", "framd.ttf",
    ]
    font_file = None
    for fn in _FONT_PRIORITY:
        p = f"{font_dir}/{fn}"
        if os.path.exists(p):
            font_file = p.replace(":", "\\:").replace("/", "/")
            break
    if not font_file:
        font_file = "C\\:/Windows/Fonts/arialbd.ttf"
    duration = scene.duration_s
    if not hook:
        hook = random.choice(_HOOKS)

    subs_arg = subs_path.name if subs_path else None  # just filename for cwd-based resolve
    filter_graph = _build_filter(scene, hook, font_file, subs_path=subs_arg)

    if bg_music_path:
        if tts_audio_path:
            cmd = [
                _ffmpeg(), "-y",
                "-ss", str(scene.trim_start_s),
                "-i", str(raw_path),
                "-i", str(tts_audio_path),
                "-i", str(bg_music_path),
                "-t", str(duration),
                "-filter_complex",
                f"[1:a]volume=2.0[tts];"
                f"[2:a]volume=0.10,aloop=loop=-1:size=2000000000,atrim=0:{duration}[music];"
                f"[tts][music]amix=inputs=2:duration=first[a];"
                f"{filter_graph}",
                "-map", "[vout]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "fast",
                "-c:a", "aac", "-b:a", "128k",
                "-shortest",
                "-movflags", "+faststart",
                str(output_path),
            ]
        else:
            cmd = [
                _ffmpeg(), "-y",
                "-ss", str(scene.trim_start_s),
                "-i", str(raw_path),
                "-i", str(bg_music_path),
                "-t", str(duration),
                "-filter_complex",
                f"[0:a]volume=1.0[scene];"
                f"[1:a]volume=0.15,aloop=loop=-1:size=2000000000,atrim=0:{duration}[music];"
                f"[scene][music]amix=inputs=2:duration=first[a];"
                f"{filter_graph}",
                "-map", "[vout]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "fast",
                "-c:a", "aac", "-b:a", "128k",
                "-shortest",
                "-movflags", "+faststart",
                str(output_path),
            ]
    elif tts_audio_path:
        cmd = [
            _ffmpeg(), "-y",
            "-ss", str(scene.trim_start_s),
            "-i", str(raw_path),
            "-i", str(tts_audio_path),
            "-t", str(duration),
            "-filter_complex",
            f"[1:a]volume=2.0,atrim=0:{duration}[a];"
            f"{filter_graph}",
            "-map", "[vout]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "fast",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(output_path),
        ]
    else:
        cmd = [
            _ffmpeg(), "-y",
            "-ss", str(scene.trim_start_s),
            "-i", str(raw_path),
            "-t", str(duration),
            "-filter_complex",
            f"{filter_graph}",
            "-map", "[vout]",
            "-map", "0:a",
            "-c:v", "libx264", "-preset", "fast",
            "-c:a", "aac",
            "-movflags", "+faststart",
            str(output_path),
        ]
    subprocess.run(cmd, check=True, capture_output=True, cwd=str(output_dir))
    print(f"Trimmed + overlaid: {output_path}")
    return output_path


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish a scene reel")
    parser.add_argument("scene", help="Scene slug from scene_pool, content planner, or popular_scenes.json")
    parser.add_argument("--music", help="YouTube search query for background music (e.g. 'Bling-Bang-Bang-Born Creepy Nuts')")
    parser.add_argument("--music-preset", help="Music preset name for dedup library (e.g. 'one_piece', 'jjk')")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force-duplicate", action="store_true")
    parser.add_argument("--keep-video", action="store_true", help="Keep raw download after publish")
    parser.add_argument("--hook", help="Hook text overlay (first 2.5s). Random if omitted")
    parser.add_argument("--review", action="store_true", help="Auto-review the rendered reel after publish")
    parser.add_argument("--tts", action="store_true", help="Replace original audio with TTS narration")
    parser.add_argument("--tts-voice", default="en-US-GuyNeural", help="Edge TTS voice (default en-US-GuyNeural)")
    parser.add_argument("--skip-verification", action="store_true", help="Skip vision/ASR verification (use after manual VLC review)")
    args = parser.parse_args()

    if args.scene in SCENES:
        scene = SCENES[args.scene]
    elif args.scene in AUTO_SCENES:
        scene = AUTO_SCENES[args.scene]
    else:
        # Fallback: lookup from popular_scenes.json
        try:
            pop = json.loads((ROOT / "data" / "popular_scenes.json").read_text(encoding="utf-8"))
            for anime, sc_list in pop.items():
                for s in sc_list:
                    if s["slug"] == args.scene:
                        scene = Scene(
                            slug=s["slug"],
                            anime=anime,
                            search_query=s.get("search_query", f"{anime} clip"),
                            trim_start_s=s.get("trim_start_s", 5),
                            duration_s=s.get("duration_s", 15),
                            text_overlay=s.get("hook", args.scene.upper().replace("_", " ")),
                            caption=s.get("caption", f"{anime} clip.\n\n#anime #reels"),
                            hashtags=s.get("hashtags", "#anime #reels"),
                            notes=s.get("notes", "From popular_scenes"),
                            url_override=s.get("url_override"),
                            fallback_queries=s.get("fallback_queries"),
                            match_require=s.get("match_require"),
                            channel_handle=s.get("channel_handle"),
                            asr_keywords=s.get("asr_keywords"),
                        )
                        break
                if "scene" in locals():
                    break
        except Exception:
            pass
        if "scene" not in locals():
            print(f"Unknown scene: {args.scene}")
            return 1
    output_dir = ROOT / "output"
    output_dir.mkdir(exist_ok=True)

    print(f"--- Scene: {scene.text_overlay} ({scene.anime}) ---")
    print(f"Search: {scene.search_query}")
    print(f"Trim: {scene.trim_start_s}s — {scene.trim_start_s + scene.duration_s}s ({scene.duration_s}s)")

    tts_audio = None
    subs_path = None
    reel: Path | None = None
    raw: Path | None = None
    bg_music = None

    # Fast path: reuse a previously rendered reel (e.g. produced by --dry-run)
    # only when no media options would change the render anyway.
    if not args.dry_run and not args.music and not args.music_preset and not args.tts and not args.hook:
        cached_reel = output_dir / f"{scene.slug}_reel.mp4"
        if cached_reel.exists() and cached_reel.stat().st_size > 1_000_000:
            import subprocess as _sp
            try:
                vr = _sp.run([_ffmpeg(), "-v", "error", "-i", str(cached_reel), "-f", "null", "-"], capture_output=True, timeout=180)
            except Exception:
                vr = None
            if vr is not None and vr.returncode == 0:
                print(f"Using cached rendered reel: {cached_reel.name} ({cached_reel.stat().st_size // 1024} KB) — skipping merge+render")
                reel = cached_reel

    if reel is None and args.music_preset:
        if args.music_preset in BRAZILIAN_HOOK_QUERIES:
            print(f"Using music preset: {args.music_preset}")
            bg_music_path = fetch_reel_music(query=args.music_preset, preset=args.music_preset)
            bg_music = bg_music_path.path
        else:
            print(f"Unknown music preset '{args.music_preset}', available: {', '.join(BRAZILIAN_HOOK_QUERIES)}")
    elif reel is None and args.music:
        print(f"Downloading background music: {args.music}")
        bg_music = download_music(args.music, output_dir)
        if bg_music:
            print(f"Background music: {bg_music.name}")

    if reel is not None:
        raw = None
    elif getattr(scene, "local_file", None):
        src = output_dir / scene.local_file
        raw = src
        if not raw.exists():
            print(f"Local file not found: {raw}")
            return 1
        print(f"Using local file: {raw.name} ({raw.stat().st_size // 1024} KB)")
        if not args.skip_verification:
            try:
                import subprocess as _sp
                probe = _sp.run([_ffmpeg(), "-v", "error", "-i", str(raw), "-f", "null", "-"], capture_output=True, timeout=180)
                if probe.returncode != 0:
                    print("  Local file probe failed")
            except Exception as _e:
                print(f"  Probe error: {_e}")
    elif scene.clip_segments:
        raw = _merge_clip_segments(scene, output_dir)
        if not args.skip_verification:
            import subprocess as _sp
            probe = _sp.run(
                [_ffmpeg(), "-i", str(raw)],
                capture_output=True, text=True, timeout=120,
            )
            merged_dur = 0.0
            for line in probe.stderr.splitlines():
                if "Duration" in line:
                    try:
                        parts = line.strip().split(",")[0]
                        dur_str = parts.split("Duration:", 1)[-1].strip().split(".")[0]
                        h, m, s = dur_str.split(":")
                        merged_dur = int(h) * 3600 + int(m) * 60 + float(s)
                    except Exception:
                        pass
            if merged_dur > 30:
                print(f"  NOTE: merged clip is {merged_dur:.0f}s (long reel). Consider trimming beats.")
        scene = dataclasses.replace(scene, trim_start_s=0.0, duration_s=_probe_duration(raw))
    else:
        raw = download_scene(scene, output_dir, skip_verification=args.skip_verification)

    tts_audio = None
    subs_path = None
    if reel is None and args.tts:
        print(f"Generating TTS narration ({args.tts_voice})...")
        tts_text = scene.text_overlay + ". " + scene.caption.split("\n")[0][:200]
        tts_path = output_dir / f"{scene.slug}_tts.mp3"
        tts_audio = generate_tts_audio(tts_text, tts_path, voice=args.tts_voice)
        if tts_audio:
            srt = _build_srt(tts_text, scene.duration_s)
            srt_path = output_dir / f"{scene.slug}_subs.srt"
            srt_path.write_text(srt, encoding="utf-8")
            subs_path = srt_path
            print(f"Subtitles: {srt_path} ({len(srt.splitlines())} lines)")

    if reel is None:
        reel = trim_and_overlay(raw, scene, output_dir, bg_music_path=bg_music, hook=args.hook or "", tts_audio_path=tts_audio, subs_path=subs_path)

    if bg_music and bg_music.exists():
        bg_music.unlink()
        print("Cleaned up background music")

    if raw is not None and not args.keep_video:
        raw.unlink(missing_ok=True)
        print(f"Cleaned up raw: {raw.name}")

    if args.dry_run:
        print(f"\nDry run — saved {reel}")
        return 0

    settings = Settings.from_env()
    video_bytes = reel.read_bytes()
    caption = scene.caption

    # Strip hashtags baked into caption text — only hashtag_engine output is used
    import re as _re
    caption = _re.sub(r"#\S+\s*", "", caption).strip()
    # Collapse any resulting double-blank-lines
    caption = _re.sub(r"\n{3,}", "\n\n", caption).strip()

    # Use dynamic rotating hashtag engine (5 tags max, Instagram 2025+ limit)
    try:
        from src.hashtag_engine import get_hashtags
        hashtags = get_hashtags(scene.anime, post_type="reel")
        caption += "\n\n" + hashtags
    except Exception:
        if scene.hashtags:
            caption += "\n\n" + scene.hashtags

    if bg_music:
        caption += "\n\n🎵 BGM: " + args.music

    if tts_audio and tts_audio.exists():
        tts_audio.unlink()
        print("Cleaned up TTS audio")
    if subs_path and subs_path.exists():
        subs_path.unlink()
        print("Cleaned up subtitles")

    def _publish_with(token: str, video_url: str | None = None, use_resumable: bool = False) -> PublishResult:
        pub = InstagramPublisher(
            access_token=token,
            ig_user_id=settings.ig_user_id,
            api_version=settings.graph_api_version,
        )
        return publish_with_guards(
            pub,
            caption=caption,
            video_url=None if use_resumable else video_url,
            video_bytes=video_bytes if use_resumable else None,
            media_type="REELS",
            meta=PublishMeta(post_type="reel", title=scene.text_overlay, batch_key=scene.slug, slug=scene.slug, anime=scene.anime),
            force_spoilers=False,
            force_duplicate=args.force_duplicate,
        )

    def _log_and_exit(result: PublishResult, label: str) -> None:
        # Note: log_reel already called by publish_pipeline — skip duplicate
        print(f"\nReel published! media_id={result.media_id} ({label})")
        if args.review and _HAS_REVIEWER:
            try:
                report = review_reel(str(reel))
                print_report(report)
            except Exception as e:
                print(f"  [REVIEW] Auto-review failed: {e}")
        raise SystemExit(0)

    last_error = None

    # Try EAG token with resumable upload first (skip hosting)
    if settings.meta_access_token and not settings.meta_access_token.startswith("IGA"):
        try:
            result = _publish_with(settings.meta_access_token, use_resumable=True)
            _log_and_exit(result, "EAG resumable")
        except (InstagramAPIError, TimeoutError) as exc:
            last_error = exc
            print(f"  EAG resumable failed: {exc} — trying hosted URL")

    # Fallback: host video, then try IGA / EAG tokens
    with host_video_public(reel, video_bytes=video_bytes, name=reel.stem) as video_url:
        print(f"Video URL: {video_url}")

        fallback_tokens: list[tuple[str, str]] = []
        if settings.ig_token:
            fallback_tokens.append((settings.ig_token, "IGA"))
        if settings.meta_access_token:
            fallback_tokens.append((settings.meta_access_token, "EAG (URL)"))

        for token, label in fallback_tokens:
            try:
                result = _publish_with(token, video_url=video_url)
                _log_and_exit(result, label)
            except (InstagramAPIError, TimeoutError) as exc:
                last_error = exc
                print(f"  {label} failed: {exc}")

    raise SystemExit(str(last_error))


if __name__ == "__main__":
    raise SystemExit(main())
