"""Review and rate a reel file based on objective quality metrics + engagement potential.

Usage:
    python review_reel.py <reel_path>
    python review_reel.py <reel_path> --json     # machine-readable output
    python review_reel.py output/sasori_vs_sakura_chiyo_reel.mp4

Ratings: A (excellent), B (good), C (acceptable), D (poor), F (fail)
Scored on resolution, bitrate, brightness, contrast, blur, duration, engagement.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

try:
    from src.gemini_client import configure as _gemini_configure, review_commentary
    _HAS_GEMINI = True
except ImportError:
    _HAS_GEMINI = False

try:
    from src.util import project_root
    ROOT = project_root()
except ImportError:
    ROOT = Path(__file__).resolve().parents[1]

OWL_ART = r"""
         /\_ /\
        (  O O  )
         \  V  /
         /_____\
        /       \
       /  _____  \
      /  /     \  \
     /  /       \  \
    /  /         \  \
   /  /           \  \
   \  \           /  /
    \  \         /  /
     \  \       /  /
      \  )     (  /
       \/      \/
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        for candidate in ["ffmpeg", "ffmpeg.exe"]:
            try:
                subprocess.run([candidate, "-version"], capture_output=True, check=True)
                return candidate
            except (FileNotFoundError, subprocess.CalledProcessError):
                continue
        raise RuntimeError("ffmpeg not found - install imageio-ffmpeg or add ffmpeg to PATH")


def _run(cmd: list[str], timeout: int = 30) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, timeout=timeout)


def _run_stderr(cmd: list[str], timeout: int = 30) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.stderr


# ---------------------------------------------------------------------------
# Step 1 - Metadata
# ---------------------------------------------------------------------------

def _probe(path: str, ffmpeg: str) -> dict[str, Any]:
    stderr = _run_stderr([ffmpeg, "-i", path], timeout=15)
    info: dict[str, Any] = {
        "file_path": path,
        "file_size_mb": round(Path(path).stat().st_size / 1_048_576, 1),
    }
    for line in stderr.splitlines():
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", line)
        if m:
            dur_s = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            info["duration_s"] = round(dur_s, 1)
            info["duration_display"] = _fmt_seconds(dur_s)
            break
    for line in stderr.splitlines():
        m = re.search(r"bitrate:\s*(\d+)\s*kb/s", line)
        if m:
            info["total_bitrate_kbps"] = float(m.group(1))
            break
    for line in stderr.splitlines():
        m = re.search(r"Stream #0:\d+.*Video:\s*(\S+)", line)
        if m:
            info["video_codec"] = m.group(1).split("(")[0]
            rm = re.search(r"(?<!\w)(\d{3,})x(\d{3,})(?!\w)", line)
            if rm:
                info["width"] = int(rm.group(1))
                info["height"] = int(rm.group(2))
                info["resolution"] = f"{info['width']}x{info['height']}"
            fm = re.search(r"(\d+(?:\.\d+)?)\s*fps", line)
            if fm:
                info["fps"] = float(fm.group(1))
            pm = re.search(r"(yuv\w+|rgb\w+|nv\d+)", line)
            if pm:
                info["pixel_format"] = pm.group(1)
            bm = re.search(r"(\d+)\s*kb/s", line)
            if bm:
                info["video_bitrate_kbps"] = float(bm.group(1))
            break
    for line in stderr.splitlines():
        m = re.search(r"Stream #0:\d+.*Audio:\s*(\S+)", line)
        if m:
            info["audio_codec"] = m.group(1).split("(")[0]
            cm = re.search(r"(\d+)\s*Hz", line)
            if cm:
                info["audio_sample_rate"] = int(cm.group(1))
            chm = re.search(r"(mono|stereo|5\.1|7\.1)", line)
            if chm:
                info["audio_channels"] = {"mono": 1, "stereo": 2, "5.1": 6, "7.1": 8}.get(chm.group(1), 2)
            bm = re.search(r"(\d+)\s*kb/s", line)
            if bm:
                info["audio_bitrate_kbps"] = float(bm.group(1))
            break
    info.setdefault("total_bitrate_kbps", 0)
    info.setdefault("video_bitrate_kbps", 0)
    info.setdefault("width", 0)
    info.setdefault("height", 0)
    info.setdefault("resolution", "?")
    info.setdefault("fps", 0)
    info.setdefault("video_codec", "?")
    info.setdefault("pixel_format", "?")
    info.setdefault("audio_codec", "?")
    info.setdefault("audio_bitrate_kbps", 0)
    info.setdefault("audio_channels", 0)
    info.setdefault("audio_sample_rate", 0)
    return info


def _fmt_seconds(s: float) -> str:
    m, s = divmod(int(s), 60)
    return f"{m:02d}:{s:02d}"


# ---------------------------------------------------------------------------
# Step 2 - Frame analysis (brightness, contrast, blur)
# ---------------------------------------------------------------------------

def _sample_frames(path: str, ffmpeg: str, w: int, h: int, duration_s: float = 30,
                   num_frames: int = 8) -> list[bytes]:
    duration = duration_s if duration_s > 1 else 30
    total_frames = int(duration * 30)
    stride = max(1, total_frames // num_frames) if total_frames > num_frames else 1
    out_w, out_h = 320, int(320 * h / w) if w else 180
    out_h = max(16, out_h // 2 * 2)
    cmd = [
        ffmpeg, "-i", path,
        "-vf", f"select=not(mod(n\\,{stride})),scale={out_w}:{out_h},format=gray",
        "-frames:v", str(num_frames),
        "-f", "rawvideo", "-pix_fmt", "gray", "-", "-an",
    ]
    try:
        result = _run(cmd, timeout=120)
        raw = result.stdout
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        return []
    frame_size = out_w * out_h
    frames = []
    for i in range(num_frames):
        offset = i * frame_size
        if offset + frame_size <= len(raw):
            frames.append(raw[offset:offset + frame_size])
    return frames


def _analyze_frames(frames: list[bytes]) -> dict[str, Any]:
    if not frames:
        return {
            "brightness": 0, "contrast": 0, "blur_score": 0,
            "brightness_grade": "F", "contrast_grade": "F", "blur_grade": "F",
            "frames_sampled": 0, "note": "no frames extracted",
        }
    all_pixels = b"".join(frames)
    pixels = list(all_pixels)
    num_pixels = len(pixels)
    mean_brightness = sum(pixels) / num_pixels
    variance = sum((p - mean_brightness) ** 2 for p in pixels) / num_pixels
    std_dev = variance ** 0.5
    blur_scores = []
    for frame in frames:
        fw = int((len(frame)) ** 0.5)
        fh = len(frame) // fw
        row = lambda r, c: frame[r * fw + c] if 0 <= r < fh and 0 <= c < fw else 0
        lap_sum = 0
        lap_count = 0
        for r in range(1, fh - 1):
            for c in range(1, fw - 1):
                lap = abs(4 * row(r, c) - row(r - 1, c) - row(r + 1, c) - row(r, c - 1) - row(r, c + 1))
                lap_sum += lap
                lap_count += 1
        blur_scores.append(lap_sum / max(lap_count, 1))
    avg_blur = sum(blur_scores) / len(blur_scores) if blur_scores else 0
    return {
        "brightness": round(mean_brightness, 1),
        "contrast": round(std_dev, 1),
        "blur_score": round(avg_blur, 2),
        "brightness_grade": _grade_brightness(mean_brightness),
        "contrast_grade": _grade_contrast(std_dev),
        "blur_grade": _grade_blur(avg_blur),
        "frames_sampled": len(frames),
    }


def _grade_brightness(v: float) -> str:
    if 90 <= v <= 160: return "A"
    if 70 <= v <= 180: return "B"
    if 50 <= v <= 200: return "C"
    if 30 <= v <= 220: return "D"
    return "F"


def _grade_contrast(v: float) -> str:
    if v >= 50: return "A"
    if v >= 35: return "B"
    if v >= 20: return "C"
    if v >= 10: return "D"
    return "F"


def _grade_blur(v: float) -> str:
    if v >= 30: return "A"
    if v >= 20: return "B"
    if v >= 10: return "C"
    if v >= 5: return "D"
    return "F"


# ---------------------------------------------------------------------------
# Step 3 - Grade resolution, bitrate, duration
# ---------------------------------------------------------------------------

def _grade_resolution(w: int, h: int) -> str:
    if w >= 1080 and h >= 1920: return "A"
    if w >= 720 and h >= 1280: return "B"
    if w >= 480 and h >= 854: return "C"
    return "D"


def _grade_bitrate(kbps: float, w: int, h: int) -> str:
    pixels = w * h
    if pixels == 0: return "C"
    bpp = (kbps * 1000) / (pixels * 30) if pixels else 0
    if bpp >= 0.08: return "A"
    if bpp >= 0.05: return "B"
    if bpp >= 0.03: return "C"
    if bpp >= 0.015: return "D"
    return "F"


def _grade_duration(dur_s: float) -> str:
    if 15 <= dur_s <= 90: return "A"
    if 10 <= dur_s <= 120: return "B"
    if 5 <= dur_s <= 180: return "C"
    return "D"


# ---------------------------------------------------------------------------
# Step 4 - Text overlay check
# ---------------------------------------------------------------------------

def _check_text_overlay(path: str, ffmpeg: str, w: int, h: int) -> dict[str, Any]:
    if h < 100:
        return {"text_overlay_detected": False, "text_confidence": 0, "note": "resolution too small"}
    crop_h = min(120, h // 4)
    cmd = [
        ffmpeg, "-i", path,
        "-vf", f"crop=iw:{crop_h}:0:ih-{crop_h},scale=320:-2,format=gray",
        "-frames:v", "5", "-f", "rawvideo", "-pix_fmt", "gray", "-", "-an",
    ]
    try:
        result = _run(cmd, timeout=60)
        raw = result.stdout
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        return {"text_overlay_detected": False, "text_confidence": 0, "note": "timeout"}
    if not raw:
        return {"text_overlay_detected": False, "text_confidence": 0, "note": "no data"}
    pixels = list(raw)
    avg_brightness = sum(pixels) / len(pixels) if pixels else 255
    detected = avg_brightness < 60
    confidence = round(max(0, min(100, (1 - avg_brightness / 120) * 100)), 1)
    return {
        "text_overlay_detected": detected,
        "text_confidence": confidence,
        "bottom_brightness": round(avg_brightness, 1),
    }


# ---------------------------------------------------------------------------
# Step 5 - Engagement analysis
# ---------------------------------------------------------------------------

# Scene/character popularity weights based on general anime trend data
_POPULARITY_WEIGHTS: dict[str, float] = {
    "luffy": 0.95, "gear5": 0.98, "zoro": 0.90, "ichigo": 0.85, "bankai": 0.88,
    "gojo": 0.95, "sukuna": 0.90, "jjk": 0.93, "jujutsu": 0.93, "yuji": 0.80,
    "eren": 0.90, "levi": 0.92, "aot": 0.88, "attack on titan": 0.88,
    "naruto": 0.92, "sasuke": 0.88, "kakashi": 0.85,
    "one piece": 0.90, "goku": 0.88, "dragon ball": 0.85,
    "demon slayer": 0.90, "tanjiro": 0.88, "zenitsu": 0.82,
    "mashle": 0.78, "mob psycho": 0.82, "solo leveling": 0.88,
    "frieren": 0.85, "dandadan": 0.82, "chainsaw man": 0.85,
    "vinland": 0.75, "thorfinn": 0.75, "rezero": 0.80, "subaru": 0.78,
    "eminence": 0.75, "overlord": 0.78,
}

# High-engagement scene types
_SCENE_TYPES: dict[str, float] = {
    "transformation": 0.95, "awakening": 0.95, "powerup": 0.90,
    "bankai": 0.92, "gear": 0.95, "domain": 0.90,
    "fight": 0.85, "vs": 0.82, "battle": 0.82,
    "reveal": 0.80, "first": 0.78, "final": 0.75,
    "sad": 0.70, "death": 0.72, "emotional": 0.70,
    "comedy": 0.65, "funny": 0.62, "dance": 0.68,
}


def _search_trending_anime() -> list[str]:
    """Search for currently trending anime topics on the web."""
    try:
        from urllib.request import urlopen, Request
        import urllib.error
        req = Request(
            "https://www.google.com/search?q=trending+anime+2026+shounen+instagram",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        raw = urlopen(req, timeout=8).read().decode("utf-8", errors="replace")
        topics = set()
        for keyword in list(_POPULARITY_WEIGHTS.keys()) + [
            "anime", "shounen", "trending", "viral", "must watch",
        ]:
            if keyword.lower() in raw.lower():
                topics.add(keyword)
        return list(topics)
    except Exception:
        return []


def _detect_voiceover(path: str, ffmpeg: str) -> dict[str, Any]:
    """Analyze audio for signs of fan narration/commentary.

    NOTE: This is a heuristic check complementing the match_title filter
    in download_scene() which is the primary defense. Continuous audio
    is common in action anime scenes — treat results as advisory.
    """
    import json
    result: dict[str, Any] = {
        "voiceover_suspected": False,
        "silence_ratio": 0.0,
        "avg_silence_duration_s": 0.0,
        "silence_count": 0,
        "note": "",
    }
    try:
        stderr = _run_stderr([
            ffmpeg, "-i", path, "-af",
            "silencedetect=noise=-30dB:d=0.3",
            "-f", "null", "-",
        ], timeout=30)
        starts: list[float] = []
        ends: list[float] = []
        for line in stderr.splitlines():
            m = re.search(r"silence_start:\s*([\d.]+)", line)
            if m:
                starts.append(float(m.group(1)))
            m = re.search(r"silence_end:\s*([\d.]+)", line)
            if m:
                ends.append(float(m.group(1)))
        if not starts or not ends:
            result["note"] = "continuous audio (common in anime action scenes)"
            return result
        total_silence = 0.0
        for s, e in zip(starts, ends):
            total_silence += e - s
        silence_ratio = total_silence / max(starts[-1] if starts else 1, 1)
        avg_silence = total_silence / max(len(starts), 1)
        result["silence_ratio"] = round(silence_ratio, 3)
        result["avg_silence_duration_s"] = round(avg_silence, 2)
        result["silence_count"] = len(starts)
        if silence_ratio < 0.05 and len(starts) < 3:
            result["voiceover_suspected"] = True
            result["note"] = "nearly continuous audio — likely voiceover"
        elif silence_ratio < 0.10 and len(starts) < 5:
            result["voiceover_suspected"] = True
            result["note"] = "very sparse silence — suspected commentary"
        else:
            result["note"] = "natural silence pattern — likely native anime audio"
    except Exception as e:
        result["note"] = f"analysis failed: {e}"
    return result


def _score_engagement(meta: dict[str, Any], filename: str) -> dict[str, Any]:
    """Score engagement potential based on popularity, trends, and scene type.

    Uses filename (contains scene slug) and metadata to estimate how well
    this reel is likely to perform.
    """
    name_lower = filename.lower().replace("_", " ").replace("-", " ")

    popularity_scores = []
    matched_keywords = []
    for keyword, weight in _POPULARITY_WEIGHTS.items():
        if keyword in name_lower:
            popularity_scores.append(weight)
            matched_keywords.append(keyword)

    scene_scores = []
    matched_scenes = []
    for stype, weight in _SCENE_TYPES.items():
        if stype in name_lower:
            scene_scores.append(weight)
            matched_scenes.append(stype)

    # Optional web trend check
    trending = _search_trending_anime()
    trend_boost = 0
    for kw in matched_keywords:
        if kw in trending:
            trend_boost = max(trend_boost, 0.10)

    # Technical engagement factors
    dur = meta.get("duration_s", 30)
    duration_factor = 1.0
    if 15 <= dur <= 35:
        duration_factor = 1.0
    elif dur < 10:
        duration_factor = 0.6
    elif dur > 60:
        duration_factor = 0.7

    quality = meta.get("fps", 0)
    quality_factor = 1.0 if quality >= 29 else 0.8

    pop_score = max(popularity_scores) if popularity_scores else 0.4
    scene_score = max(scene_scores) if scene_scores else 0.5

    raw_score = (pop_score * 0.4 + scene_score * 0.3 + duration_factor * 0.15 + quality_factor * 0.15)
    raw_score = min(1.0, raw_score + trend_boost)

    if raw_score >= 0.85:
        grade = "A"
        label = "HIGH VIRAL POTENTIAL"
    elif raw_score >= 0.70:
        grade = "B"
        label = "SOLID ENGAGEMENT"
    elif raw_score >= 0.55:
        grade = "C"
        label = "AVERAGE"
    elif raw_score >= 0.40:
        grade = "D"
        label = "LOW INTEREST"
    else:
        grade = "F"
        label = "POOR"

    return {
        "engagement_score": round(raw_score, 3),
        "engagement_grade": grade,
        "engagement_label": label,
        "matched_keywords": matched_keywords,
        "matched_scenes": matched_scenes,
        "trending_matches": trending,
        "trend_boost": round(trend_boost, 2),
        "factors": {
            "popularity": round(pop_score, 2),
            "scene_type": round(scene_score, 2),
            "duration": round(duration_factor, 2),
            "quality": round(quality_factor, 2),
        },
    }


# ---------------------------------------------------------------------------
# Step 6 - Overall rating
# ---------------------------------------------------------------------------

_GRADE_POINTS = {"A": 5, "B": 4, "C": 3, "D": 2, "F": 1, "N/A": 0}


def _compute_overall(grades: dict[str, str]) -> tuple[str, float]:
    scores = [_GRADE_POINTS.get(g, 0) for g in grades.values()]
    avg = sum(scores) / len(scores) if scores else 0
    if avg >= 4.5: return "A PREMIUM", avg
    if avg >= 3.5: return "B GOOD", avg
    if avg >= 2.5: return "C ACCEPTABLE", avg
    if avg >= 1.5: return "D POOR", avg
    return "F UNPUBLISHABLE", avg


# ---------------------------------------------------------------------------
# Main review
# ---------------------------------------------------------------------------

def review_reel(path: str) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    ff = _ffmpeg_exe()
    report: dict[str, Any] = {
        "reviewed_at": datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(),
        "file": str(p.resolve()),
        "file_exists": True,
    }

    meta = _probe(path, ff)
    report["metadata"] = meta

    w = meta.get("width", 0)
    h = meta.get("height", 0)
    dur = meta.get("duration_s", 30)

    frames = _sample_frames(path, ff, w, h, duration_s=dur)
    frame_analysis = _analyze_frames(frames)
    report["frame_analysis"] = frame_analysis

    text = _check_text_overlay(path, ff, w, h)
    report["text_overlay"] = text

    engagement = _score_engagement(meta, p.stem)
    report["engagement"] = engagement

    voiceover = _detect_voiceover(path, ff)
    report["voiceover"] = voiceover

    bitrate = meta.get("video_bitrate_kbps", meta.get("total_bitrate_kbps", 0))

    grades = {
        "resolution": _grade_resolution(w, h),
        "bitrate": _grade_bitrate(bitrate, w, h),
        "brightness": frame_analysis.get("brightness_grade", "N/A"),
        "contrast": frame_analysis.get("contrast_grade", "N/A"),
        "blur": frame_analysis.get("blur_grade", "N/A"),
        "duration": _grade_duration(dur),
        "engagement": engagement.get("engagement_grade", "N/A"),
    }
    if text.get("text_overlay_detected"):
        grades["text_overlay"] = "A"
    else:
        grades["text_overlay"] = "C"

    report["grades"] = grades
    overall_label, overall_score = _compute_overall(grades)
    report["overall_rating"] = overall_label
    report["overall_score"] = round(overall_score, 2)

    # AI commentary
    try:
        if _HAS_GEMINI and os.environ.get("GEMINI_API_KEY"):
            _gemini_configure(os.environ["GEMINI_API_KEY"])
            commentary = review_commentary(p.stem, overall_score, dur)
            report["_ai_commentary"] = commentary
    except Exception:
        pass

    return report


def print_owl() -> None:
    print(OWL_ART)
    print("    Reviewer Owl is watching...")
    print()


def print_report(r: dict[str, Any]) -> None:
    w = 60
    print(f"{'=' * w}")
    print(f"  REEL REVIEWER  |  {Path(r['file']).name}")
    print(f"{'=' * w}")

    m = r["metadata"]
    print(f"\n  [FILE] {m.get('file_size_mb', '?')} MB  |  {m.get('duration_display', '?')}  |  "
          f"{m.get('resolution', '?')} @ {m.get('fps', '?')}fps")
    print(f"  [VIDEO] {m.get('video_codec', '?')}  |  {m.get('video_bitrate_kbps', '?')} kbps  |  "
          f"pix_fmt {m.get('pixel_format', '?')}")
    if m.get("audio_codec") and m["audio_codec"] != "?":
        print(f"  [AUDIO] {m['audio_codec']}  |  {m.get('audio_bitrate_kbps', '?')} kbps  |  "
              f"{m.get('audio_channels', '?')}ch  |  {m.get('audio_sample_rate', '?')} Hz")

    print(f"\n  {'-' * w}")
    print(f"  {'Metric':<22} {'Value':<22} {'Grade':<10}")
    print(f"  {'-' * w}")
    grades = r["grades"]
    e = r["engagement"]
    metrics = [
        ("Resolution", f"{m.get('resolution', '?')}"),
        ("Bitrate", f"{m.get('video_bitrate_kbps', '?')} kbps"),
        ("Brightness", f"{r['frame_analysis'].get('brightness', '?')}"),
        ("Contrast", f"{r['frame_analysis'].get('contrast', '?')}"),
        ("Blur", f"{r['frame_analysis'].get('blur_score', '?')}"),
        ("Duration", f"{m.get('duration_display', '?')}"),
        ("Text Overlay", f"{'Yes' if r['text_overlay'].get('text_overlay_detected') else 'No'}"),
        ("Engagement", f"{e.get('engagement_label', '?')} ({e.get('engagement_score', '?')})"),
    ]
    keys = ["resolution", "bitrate", "brightness", "contrast", "blur",
            "duration", "text_overlay", "engagement"]
    for (label, val), key in zip(metrics, keys):
        grade = grades.get(key, "?")
        print(f"  {label:<22} {str(val):<22} {grade:<10}")

    print(f"\n  {'-' * w}")
    print(f"  {'* OVERALL':<22} {r['overall_rating']:<22} (score: {r['overall_score']})")

    if _HAS_GEMINI and r.get("_ai_commentary"):
        print(f"\n  [AI] {r['_ai_commentary']}")

    print(f"{'=' * w}")

    if e.get("matched_keywords"):
        print(f"\n  [ENGAGEMENT] Keywords matched: {', '.join(e['matched_keywords'][:5])}")
    if e.get("trending_matches"):
        print(f"  [TRENDS] Trending matches: {', '.join(e['trending_matches'][:5])}")
        print(f"  [TRENDS] Trend boost: +{e.get('trend_boost', 0)}")

    recs = []
    if m.get("width", 0) < 1080 or m.get("height", 0) < 1920:
        recs.append(f"Resolution {m.get('resolution', '?')} below 1080x1920")
    if r["frame_analysis"].get("brightness", 50) < 50:
        recs.append("Too dark - consider brightening")
    if r["frame_analysis"].get("brightness", 128) > 200:
        recs.append("Overexposed - consider darkening")
    if r["frame_analysis"].get("blur_grade", "") in ("D", "F"):
        recs.append(f"High blur ({r['frame_analysis'].get('blur_score', '?')}) - check source")
    if not r["text_overlay"].get("text_overlay_detected"):
        recs.append("No text overlay - reel title may not be visible")
    dur = m.get("duration_s", 0)
    if dur < 10:
        recs.append("Very short (<10s) - Instagram may not process well")
    if dur > 90:
        recs.append("Long reel (>90s) - retention may drop off")
    if e.get("engagement_grade") in ("D", "F"):
        recs.append("Low engagement score - consider trending anime/scene")

    v = r.get("voiceover", {})
    if v.get("voiceover_suspected"):
        recs.append(f"VOICEOVER DETECTED — {v.get('note', 'suspected commentary')}")
        recs.append("Use --tts flag to strip audio and add TTS narration")
    elif v.get("note"):
        print(f"\n  [AUDIO] {v['note']}")

    if recs:
        print(f"\n  [TIP] Recommendations:")
        for rec in recs:
            print(f"     - {rec}")

    print()


def save_report(r: dict[str, Any]) -> None:
    log_dir = ROOT / "output" / "reviews"
    log_dir.mkdir(parents=True, exist_ok=True)
    fname = f"review_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    path = log_dir / fname
    path.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  [SAVED] Full report saved to {path}")


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    path = sys.argv[1]
    as_json = "--json" in sys.argv

    print_owl()

    try:
        report = review_reel(path)
    except FileNotFoundError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)
    except RuntimeError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("[ERROR] Analysis timed out - file may be corrupt or too large")
        sys.exit(1)

    if as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_report(report)
    save_report(report)


if __name__ == "__main__":
    main()
