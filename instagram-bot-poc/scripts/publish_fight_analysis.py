"""Fight analysis reel: fight clip + RVC character analysis voiceover + PiP character art."""
from __future__ import annotations

import argparse
import io
import json
import os
import random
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
from src.config import Settings
from src.content.anilist import AnilistArt, fetch_character_art
from src.gemini_client import configure as gemini_configure, punctuate_script, _call_vision
from src.media.rvc import text_to_voice_sync
from src.media.video_hosting import host_video_public
from src.publish_pipeline import PublishMeta, publish_with_guards
from src.reel_log import log_reel
from src.scene_pool import SCENES, ClipSegment, Scene

FFMPEG = None


def _ffmpeg() -> str:
    global FFMPEG
    if FFMPEG is None:
        import imageio_ffmpeg
        FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
    return FFMPEG


def _seconds_to_srt(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _build_srt(text: str, duration: float, num_segments: int = 6) -> str:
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


def _pick_font() -> str:
    font_dir = "C:/Windows/Fonts"
    for fn in ["AGENCYB.TTF", "impact.ttf", "ariblk.ttf", "bahnschrift.ttf",
                "segoeuib.ttf", "arialbd.ttf", "trebucbd.ttf", "verdanab.ttf"]:
        p = f"{font_dir}/{fn}"
        if os.path.exists(p):
            return p.replace(":", "\\:")
    return "C\\:/Windows/Fonts/arialbd.ttf"


def _escape_drawtext(s: str) -> str:
    # Protect ffmpeg \N newline markers from backslash escape
    s = s.replace("\\N", "\x00N")
    s = s.replace("\\", "\\\\").replace("'", "\u2019").replace(":", "\\:")
    s = s.replace("\x00N", "\\N")
    return s


def _wrap_line(text: str, max_chars: int = 38) -> str:
    """Wrap text to max_chars per line, returns with \\N for drawtext."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 > max_chars and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return "\\N".join(lines)


def _srt_to_sec(ts: str) -> float:
    """Convert SRT timestamp (HH:MM:SS,mmm) to seconds."""
    m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", ts)
    if not m:
        return 0.0
    h, mn, s, ms = int(m[1]), int(m[2]), int(m[3]), int(m[4])
    return h * 3600 + mn * 60 + s + ms / 1000


def _parse_srt_segments(srt_text: str) -> list[tuple[float, float, str]]:
    """Parse SRT text into list of (start_sec, end_sec, text)."""
    segs = []
    for block in srt_text.strip().split("\n\n"):
        lines = block.strip().split("\n")
        if len(lines) < 3:
            continue
        time_match = re.match(r"(\d+:\d+:\d+[,.]\d+)\s*-->\s*(\d+:\d+:\d+[,.]\d+)", lines[1])
        if not time_match:
            continue
        start = _srt_to_sec(time_match.group(1))
        end = _srt_to_sec(time_match.group(2))
        text = " ".join(lines[2:]).strip()
        if text:
            segs.append((start, end, text))
    return segs


def _extract_frame_and_describe(video_path: Path, scene: Scene) -> str:
    """Extract multiple frames + audio snippet for comprehensive vision+audio analysis."""
    import base64
    with tempfile.TemporaryDirectory() as tmpdir:
        t = Path(tmpdir)

        # Extract frames at evenly-spaced intervals through the trimmed segment
        probes = [scene.trim_start_s + scene.duration_s * p for p in [0.15, 0.30, 0.50, 0.70, 0.85]]
        frame_b64s = []
        for i, ss in enumerate(probes):
            fp = t / f"f{i}.jpg"
            r = subprocess.run(
                [_ffmpeg(), "-y", "-ss", str(ss), "-i", str(video_path),
                 "-vframes", "1", "-q:v", "2", str(fp)],
                capture_output=True, timeout=180,
            )
            if r.returncode == 0 and fp.exists():
                frame_b64s.append(base64.b64encode(fp.read_bytes()).decode())

        if not frame_b64s:
            return ""

        # Extract audio snippet mid-fight for dialogue context
        audio_mid = scene.trim_start_s + scene.duration_s * 0.4
        audio_path = t / "clip.mp3"
        subprocess.run(
            [_ffmpeg(), "-y", "-ss", str(audio_mid), "-i", str(video_path),
             "-t", "8", "-vn", "-acodec", "libmp3lame", "-ar", "16000",
             "-ac", "1", str(audio_path)],
            capture_output=True, timeout=180,
        )
        audio_b64 = base64.b64encode(audio_path.read_bytes()).decode() if audio_path.exists() else ""

        # Build vision prompt for each frame
        frames_used = frame_b64s[:3]
        prompt = (
            "You are analyzing a Naruto Shippuden fight scene. "
            "Describe what is happening in this frame in 1-2 sentences. "
            "Identify who is fighting, what jutsus or techniques are being used, "
            "and the strategies involved. Be specific about named techniques "
            "like Raikiri, Earth Grudge Fear, Shadow Possession, etc."
        )

        # Send frames one by one and combine results
        descriptions = []
        for b64 in frames_used:
            try:
                result = _call_vision(base64.b64decode(b64), prompt, model="gemini-2.5-flash")
                descriptions.append(result.strip())
            except Exception as exc:
                print(f"  Frame describe failed: {exc}")
                continue

        if descriptions:
            return " ".join(descriptions)

    return ""


def _generate_analysis_script(scene: Scene, character_name: str, vision_context: str = "", script_override: str = "") -> str:
    """Use Gemini to write fight analysis from character's perspective."""
    if script_override:
        return script_override

    from src.gemini_client import _call
    prompt = (
        f"Write an energetic analysis script (5-7 sentences) as if "
        f"{character_name} is a PROFESSOR teaching students "
        f"about this scene from {scene.anime}. "
        f"Explain specific techniques, abilities, and strategies "
        f"being used in the scene like a teacher breaking it down. "
        f"Start with 'Alright class, gather around!' "
        f"Scene: {scene.text_overlay}. "
        f"Do NOT use emojis. Do NOT use hashtags. Just the script text."
    )
    if vision_context:
        prompt += f"\n\nHere is what's actually happening in the video clip (describe this accurately):\n{vision_context}"
    try:
        result = _call(prompt).strip().strip('"').strip("'")
        return result
    except Exception as exc:
        print(f"  Gemini analysis generation failed: {exc}")
        return ""


def _download_segment(source: str, output_path: Path) -> Path:
    """Download a single segment by URL or search query."""
    import yt_dlp
    if source.startswith("search:"):
        url = f"ytsearch:{source[len('search:'):]}"
        opts_extra = {
            "playlistend": 1,
        }
    else:
        url = source
        opts_extra = {}
    ydl_opts = {
        "outtmpl": str(output_path),
        "format": "bestvideo+bestaudio/best",
        "quiet": True,
        "no_warnings": True,
        "extractor_args": {"youtube": {"player_client": ["tv_embedded", "android"]}},
        "ffmpeg_location": _ffmpeg(),
        "merge_output_format": "mp4",
        **opts_extra,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.extract_info(url, download=True)
    for ext in [".mp4", ".mkv", ".webm"]:
        p = output_path.with_suffix(ext)
        if p.exists():
            if p.suffix != ".mp4":
                mp4 = output_path.with_suffix(".mp4")
                subprocess.run([_ffmpeg(), "-y", "-i", str(p), "-c", "copy", str(mp4)], capture_output=True, timeout=120)
                p.unlink()
                return mp4
            return p
    raise RuntimeError(f"Download failed: {source}")


def merge_clip_segments(segments: list[ClipSegment], output_dir: Path, slug: str) -> Path:
    """Download and merge multiple clip segments with xfade transitions."""
    temp_dir = output_dir / f"merge_{slug}"
    temp_dir.mkdir(exist_ok=True)

    clip_paths = []
    src_cache: dict[str, Path] = {}
    for i, seg in enumerate(segments):
        raw = src_cache.get(seg.source)
        if raw is None or not raw.exists():
            raw = temp_dir / f"src{i}_raw.mp4"
            if not raw.exists():
                print(f"  Downloading segment {i+1}/{len(segments)}: {seg.source[:60]}...")
                _download_segment(seg.source, raw)
            src_cache[seg.source] = raw
        trimmed = temp_dir / f"seg{i}_trim.mp4"
        if not trimmed.exists():
            # Detect actual video duration to avoid YouTube end-cards
            probe_r = subprocess.run(
                [_ffmpeg(), "-i", str(raw)],
                capture_output=True, text=True, timeout=120,
            )
            actual_dur = 999.0
            for line in probe_r.stderr.splitlines():
                if "Duration" in line:
                    parts = line.strip().split(",")[0]
                    dur_str = parts.split("Duration:", 1)[-1].strip().split(".")[0]
                    h, m, s = dur_str.split(":")
                    actual_dur = int(h) * 3600 + int(m) * 60 + float(s)
                    break
            safe_end = min(seg.trim_end_s, actual_dur - 2.5)
            dur = max(1.0, safe_end - seg.trim_start_s)
            subprocess.run(
                [_ffmpeg(), "-y", "-ss", str(seg.trim_start_s), "-i", str(raw),
                 "-t", str(dur), "-c", "copy", str(trimmed)],
                capture_output=True, timeout=120,
            )
        clip_paths.append(trimmed)

    if len(clip_paths) == 1:
        merged = output_dir / f"{slug}_merged.mp4"
        clip_paths[0].rename(merged)
        return merged

    # Build concat + xfade filtergraph
    seg_durs = []
    for i, p in enumerate(clip_paths):
        # Get duration
        dur_r = subprocess.run(
            [_ffmpeg(), "-i", str(p)],
            capture_output=True, text=True, timeout=120,
        )
        dur = 5.0
        for line in dur_r.stderr.splitlines():
            if "Duration" in line:
                parts = line.strip().split(",")[0]
                dur_str = parts.split("Duration:", 1)[-1].strip().split(".")[0]
                h, m, s = dur_str.split(":")
                dur = int(h) * 3600 + int(m) * 60 + float(s)
                break
        seg_durs.append(dur)

    # Build xfade chain
    transition_dur = 0.4
    xfade_parts = []
    for i in range(len(clip_paths) - 1):
        in1 = f"v{i}" if i == 0 else f"t{i}"
        in2 = f"v{i+1}"
        out = f"t{i+1}" if i < len(clip_paths) - 2 else "vout"
        cumulative = sum(seg_durs[:i + 1])
        offset = cumulative - transition_dur * (i + 1)
        xfade_parts.append(
            f"[{in1}][{in2}]xfade=transition=fadeblack:duration={transition_dur}:offset={max(0,offset):.2f}[{out}]"
        )

    # Video chain: normalize inputs, xfade blend, HDR-like grade
    v0 = ";".join(f"[{i}:v]setpts=PTS-STARTPTS,fps=30[v{i}]" for i in range(len(clip_paths)))
    v1 = ";".join(xfade_parts)
    v2 = "[vout]eq=saturation=1.35:contrast=1.12:brightness=0.02," \
         "unsharp=5:5:0.8:5:5:0.0[hdr_vout]"

    # Audio chain: normalize, crossfade each segment in sequence
    a0 = ";".join(
        f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]"
        for i in range(len(clip_paths))
    )
    across = []
    prev = "a0"
    for i in range(1, len(clip_paths)):
        out = "aout" if i == len(clip_paths) - 1 else f"amix{i}"
        across.append(f"[{prev}][a{i}]acrossfade=d={transition_dur}[{out}]")
        prev = out
    a1 = ";".join(across)

    filter_complex = ";".join([v0, v1, v2, a0, a1])

    merged = output_dir / f"{slug}_merged.mp4"
    if merged.exists() and merged.stat().st_size > 1024 * 1024:
        probe = subprocess.run([_ffmpeg(), "-i", str(merged), "-f", "null", "-"], capture_output=True, text=True, timeout=180)
        if probe.returncode == 0:
            print(f"  Using cached merged clip: {merged.name} ({merged.stat().st_size // 1024} KB)")
            return merged
        print(f"  Cached merged clip invalid, re-encoding: {merged.name}")

    inputs = []
    for p in clip_paths:
        inputs.extend(["-i", str(p)])

    partial = output_dir / f"{slug}_merged.partial.mp4"
    cmd = [
        _ffmpeg(), "-y", *inputs,
        "-filter_complex", filter_complex,
        "-map", "[hdr_vout]",
        "-map", f"[{prev}]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-b:a", "128k",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(partial),
    ]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode == 0 and partial.exists() and partial.stat().st_size > 1024 * 1024:
        partial.replace(merged)
    else:
        if r.returncode != 0:
            print(f"Merge error: {r.stderr[-2000:].decode()}")
        partial.unlink(missing_ok=True)
        # Fallback: simple concat
        concat_cmd = [_ffmpeg(), "-y", "-i", f"concat:{'|'.join(str(p) for p in clip_paths)}",
                      "-c", "copy", str(merged)]
        subprocess.run(concat_cmd, capture_output=True, timeout=300)

    if not merged.exists():
        raise RuntimeError("Merge failed")
    print(f"  Merged {len(clip_paths)} clips: {merged} ({merged.stat().st_size // 1024} KB)")
    return merged


def download_scene(scene: Scene, output_dir: Path) -> Path:
    import yt_dlp
    from yt_dlp.utils import MaxDownloadsReached

    if scene.url_override:
        url = scene.url_override
        opts_extra = {}
    else:
        url = f"ytsearch:{scene.search_query}"
        opts_extra = {
            "match_title": r"(?i)^(?!.*\b(AMV|reaction|review|discussion|analysis|explained|ranking|top\s*\d+|opening|ending|compilation|highlights|all\s*scenes|every\s*scene|vs\.?|tribute|edit|fan[\s-]?made|parody|mashup)\b)",
        }

    outtmpl = str(output_dir / f"{scene.slug}_raw.%(ext)s")
    existing = list(output_dir.glob(f"{scene.slug}_raw.*"))
    if existing:
        print(f"Using existing: {existing[0].name}")
        return existing[0]

    ydl_opts = {
        "outtmpl": outtmpl,
        "max_downloads": 1,
        "format": "bestvideo[height>=1080]+bestaudio/bestvideo[height>=720]+bestaudio/best",
        "quiet": True,
        "no_warnings": True,
        "extractor_args": {"youtube": {"player_client": ["android"]}},
        "ffmpeg_location": _ffmpeg(),
        "merge_output_format": "mp4",
        **opts_extra,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
        except MaxDownloadsReached:
            pass
        for p in output_dir.glob(f"{scene.slug}_raw.*"):
            if p.suffix == ".mp4":
                print(f"Downloaded: {p} ({p.stat().st_size // 1024} KB)")
                return p
    raise RuntimeError("Download failed")


def render_fight_analysis(
    scene: Scene,
    character_slug: str,
    output_dir: Path,
    publish: bool = False,
    dry_run: bool = True,
    script_override: str = "",
    pip_image_path: str = "",
    force_duplicate: bool = False,
) -> int:
    import re
    print(f"\n=== Fight Analysis: {scene.text_overlay} ===")
    print(f"Anime: {scene.anime}")
    print(f"Character: {character_slug}")

    # Character config
    char_info = {
        "naruto": {"name": "Naruto Uzumaki", "anilist_name": "Naruto Uzumaki", "rvc_model": "naruto"},
        "luffy": {"name": "Monkey D. Luffy", "anilist_name": "Monkey D. Luffy", "rvc_model": "luffy"},
        "gojo": {"name": "Satoru Gojo", "anilist_name": "Satoru Gojo", "rvc_model": "gojo"},
    }
    info = char_info.get(character_slug)
    if not info:
        print(f"ERROR: Unknown character '{character_slug}'")
        return 1

    # Character-specific fallback scripts when Gemini is unavailable
    FALLBACK_SCRIPTS: dict[str, dict[str, str]] = {
        "gojo": {
            "gojo_explains_nanami": (
                "Alright gather up everyone. I feel like talking about one of my favorite coworkers, "
                "Kento Nanami. You know the guy, ex-salaryman always looking at his watch, "
                "but do not let the corporate vibe fool you because his technique is genuinely brilliant. "
                "The Ratio Technique is pretty straightforward. He divides any target into ten equal segments "
                " — arms, torso, whatever — and then forces a weak point at the seven-to-three mark. "
                "And when he hits that spot it is critical damage. Every single time, "
                "even against curses way stronger than him. From my perspective with the Six Eyes, "
                "his cursed energy management is textbook perfect, zero waste, maximum output, so I approve. "
                "Now the real genius move: Overtime. He made a binding vow with himself — "
                "during work hours he caps his cursed energy at eighty percent, "
                "but once he clocks out it jumps to one twenty. Watch the tie come off, "
                "that is when you know you are in trouble. "
                "And Collapse, the extension technique. He applies the Ratio to the environment itself "
                "creating a weak point in the surrounding structure. One punch and everything comes down around you. "
                "Mahito found that out the hard way. "
                "Nanami does not have infinite power like I do but honestly that makes him more impressive. "
                "He optimized everything, every move, every technique. "
                "He treats jujutsu like a job and he is still one of the best. Class dismissed."
            ),
            "default": (
                "Hey, pay attention. I am only explaining this once. "
                "Cursed energy is not complicated — it is just energy with a grudge. "
                "The real trick is understanding how to use it. Every technique has a loophole, "
                "every binding vow has a price, and every domain expansion has a counter. "
                "Throughout heaven and earth, I alone am the honored one, sure, "
                "but that is because I actually bother to understand the mechanics. "
                "Most sorcerers just brute force everything. Boring. "
                "The strongest sorcerer is not the one with the most cursed energy — "
                "it is the one who knows how to use every tool at their disposal. "
                "Now stop asking questions and watch the clip."
            ),
        },
        "naruto": {
            "kakashi_vs_kakuzu": (
                "Alright class, gather around! Believe it! "
                "Today we are studying one of the most technical fights in shinobi history — "
                "Kakashi Hatake versus Kaakuzu of the Akatsuki! "
                "First, look at Kakuzu's Earth Grudge Fear technique! "
                "Those black threads are not just for show — they let him control "
                "multiple elemental hearts at the same time! That is five lives in one body! "
                "But Kakashi Sensei has the Sharingan! He reads every move before it happens! "
                "And when he sees an opening — Raikiri! Lightning Cutter! "
                "A precision S-Rank technique that cuts through anything! "
                "Kakuzu thinks his elemental masks make him unstoppable, "
                "but he forgot one thing — the Copy Ninja has a counter for everything! "
                "That is why Kakashi is the true MVP of the Leaf Village! Believe it!"
            ),
            "default": (
                "Alright class, gather around! Believe it! "
                "Today we are studying one of the greatest battles in shinobi history! "
                "This fight shows us the true power of teamwork and strategy! "
                "Every shinobi has a unique skillset, and when you combine them properly, "
                "you become unstoppable! The key is to analyze your opponent's weaknesses "
                "and strike at the perfect moment! Never give up — that is my ninja way! "
                "Believe it!"
            ),
        },
        "luffy": {
            "default": (
                "Alright class, gather around! Let me tell you about this incredible fight! "
                "When you are going to be the King of the Pirates, you have to understand "
                "everyone's fighting style! The key is to observe, adapt, and then crush them "
                "with everything you have got! But most importantly — protect your friends! "
                "A real captain never runs from a fight when his crew is in danger! "
                "Gomu Gomu no... GRIFFITH! Wait, wrong show! Anyway, that is my analysis!"
            ),
        },
    }

    fallback = FALLBACK_SCRIPTS.get(character_slug, {}).get(scene.slug) or \
               FALLBACK_SCRIPTS.get(character_slug, {}).get("default") or \
               "Alright class, gather around! Let me break down this incredible scene for you!"

    # Fetch character art for PiP overlay (or use custom image)
    if pip_image_path:
        custom_img = Path(pip_image_path)
        if custom_img.exists():
            art = AnilistArt(kind="custom", title=info["name"], anilist_id=0,
                             image_url="", image_bytes=custom_img.read_bytes())
            print(f"Custom PiP image: {custom_img}")
        else:
            print(f"WARNING: Custom image not found: {custom_img}, falling back to AniList")
            art = fetch_character_art(info["anilist_name"])
    else:
        art = fetch_character_art(info["anilist_name"])
    if not art:
        print("ERROR: Character art not found")
        return 1
    print(f"Character art: {art.image_url} ({len(art.image_bytes)} bytes)")

    # Download scene clip — handle multi-clip merge
    if scene.clip_segments:
        print(f"Merging {len(scene.clip_segments)} clip segments...")
        raw_path = merge_clip_segments(scene.clip_segments, output_dir, scene.slug)
        # Use merged video duration
        dur_r = subprocess.run(
            [str(Path(_ffmpeg()).parent / "ffprobe.exe") if os.path.exists(str(Path(_ffmpeg()).parent / "ffprobe.exe")) else "ffprobe",
             "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(raw_path)],
            capture_output=True, text=True, timeout=120,
        )
        clip_duration = float(dur_r.stdout.strip() or scene.duration_s)
        scene.trim_start_s = 0
        original_duration = scene.duration_s
        scene.duration_s = clip_duration
        print(f"  Merged clip duration: {clip_duration:.1f}s (original scene: {original_duration:.1f}s)")
    else:
        raw_path = download_scene(scene, output_dir)

    # Describe what's actually in the video via Gemini Vision
    print("Describing video frames + audio via Gemini Vision...")
    vision_context = _extract_frame_and_describe(raw_path, scene)
    if vision_context:
        print(f"  Vision context: {vision_context[:200]}...")
    else:
        print("  No vision context available")

    # Generate analysis script based on what's actually in the video
    script = _generate_analysis_script(scene, info["name"], vision_context, script_override)

    if not script:
        print(f"  Using fallback script for {character_slug}/{scene.slug}")
        script = fallback

    print(f"  Script: {script[:150]}...")

    # Punctuate for expressiveness
    try:
        script = punctuate_script(script, info["name"])
        print(f"  Punctuated: {script[:150]}...")
    except Exception as exc:
        print(f"  Punctuation skipped: {exc}")

    # Generate RVC voice
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    voice_path = output_dir / f"analysis_{character_slug}_{stamp}.wav"
    print("Generating RVC voice...")
    text_to_voice_sync(script, str(voice_path), model_name=info["rvc_model"])
    print(f"  Voice: {voice_path}")

    # Get audio duration
    ffprobe = str(Path(_ffmpeg()).parent / "ffprobe.exe")
    if not os.path.exists(ffprobe):
        ffprobe = "ffprobe"
    dur_r = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(voice_path)],
        capture_output=True, text=True, timeout=120,
    )
    voice_duration = float(dur_r.stdout.strip() or 5.0)
    duration = max(voice_duration + 0.5, scene.duration_s)
    print(f"  Voice duration: {voice_duration:.1f}s, Scene: {scene.duration_s}s, Final: {duration:.1f}s")

    # Build SRT
    srt = _build_srt(script, voice_duration)

    # Render
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        srt_path = tmp / "subs.srt"
        srt_path.write_text(srt, encoding="utf-8")

        # Scale character art for PiP (200px wide)
        pip_img = tmp / "pip.png"
        subprocess.run(
            [_ffmpeg(), "-y", "-i", "-", "-vf", "scale=200:-1", str(pip_img)],
            input=art.image_bytes, capture_output=True, timeout=30,
        )

        font_file = _pick_font()
        label = _escape_drawtext(scene.text_overlay)
        anime = _escape_drawtext(scene.anime)

        output_path = output_dir / f"analysis_{character_slug}_{scene.slug}_{stamp}.mp4"

        # Parse SRT into timed segments for dialogue boxes
        srt_segments = _parse_srt_segments(srt)

        # Build drawtext dialogue boxes for each subtitle segment (near PiP)
        dialogue_filters = []
        for start, end, text in srt_segments:
            wrapped = _wrap_line(text, max_chars=35)
            escaped = _escape_drawtext(wrapped)
            dialogue_filters.append(
                f"drawtext=text='{escaped}':fontcolor=#FFFFFF:fontsize=24:"
                f"fontfile='{font_file}':x=(w-text_w)/2:y=H-260:"
                f"box=1:boxcolor=black@0.7:boxborderw=18:line_spacing=8:"
                f"enable='between(t,{start:.1f},{end:.1f})'"
            )
        dialogue_chain = ",".join(dialogue_filters) if dialogue_filters else "null"

        # PiP: character art with colorkey transparency
        pip_chain = (
            f"[1:v]scale=180:-1,colorkey=0xFFFFFF:0.12:0.0,format=rgba[pip];"
            f"[main][pip]overlay=W-w-20:20[with_pip]"
        )

        # FFmpeg: trim clip + scale to 9:16 blur-stack + PiP + dialogue boxes + text overlays
        cmd = [
            _ffmpeg(), "-y",
            "-ss", str(scene.trim_start_s),
            "-i", str(raw_path),
            "-i", str(pip_img),
            "-i", str(voice_path),
            "-t", str(duration),
            "-filter_complex",
            (
                # Video: blur-stack background
                f"[0:v]setpts=PTS-STARTPTS,split[orig][bg];"
                f"[bg]scale=1080:1920:force_original_aspect_ratio=increase,"
                f"crop=1080:1920,boxblur=5:2[bg_blur];"
                f"[orig]scale=1080:1920:force_original_aspect_ratio=decrease,"
                f"eq=saturation=1.35:contrast=1.12:brightness=0.02,"
                f"unsharp=5:5:0.8:5:5:0.0[fg];"
                f"[bg_blur][fg]overlay=(W-w)/2:(H-h)/2[main];"
                # PiP overlay: talking character art
                f"{pip_chain};"
                # Dialogue boxes + text overlays
                f"[with_pip]{dialogue_chain},"
                f"drawtext=text='{label}':fontcolor=#FF4400:fontsize=40:"
                f"fontfile='{font_file}':x=(w-text_w)/2:y=h-text_h-140:"
                f"shadowcolor=black:shadowx=4:shadowy=4:"
                f"box=1:boxcolor=black@0.6:boxborderw=25,"
                f"drawtext=text='{anime}':fontcolor=#FFD700:fontsize=30:"
                f"fontfile='{font_file}':x=(w-text_w)/2:y=80:"
                f"shadowcolor=black:shadowx=3:shadowy=3:"
                f"box=1:boxcolor=black@0.5:boxborderw=15[vout]"
            ),
            # Audio: RVC voice only (no original scene audio)
            "-map", "[vout]",
            "-map", "2:a",
            "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-threads", "4",
            "-c:a", "aac", "-b:a", "128k",
            "-pix_fmt", "yuv420p",
            "-shortest",
            "-movflags", "+faststart",
            str(output_path),
        ]
        r = subprocess.run(cmd, capture_output=True, cwd=tmp, timeout=600)
        if r.returncode != 0:
            print(f"FFmpeg error: {r.stderr[-2000:].decode()}")
            return 1

    print(f"\nReel: {output_path} ({output_path.stat().st_size // 1024} KB)")

    # Build caption: use facts for technique-breakdown style, else fall back to script
    FACTS: dict[str, list[str]] = {
        "gojo_explains_nanami": [
            "Kento Nanami is a Grade 1 Jujutsu Sorcerer and former salaryman",
            "Ratio Technique divides targets into tenths — the 7:3 point is a guaranteed critical hit",
            "Overtime is a binding vow: caps cursed energy during work hours, boosts to 120% after 6 PM",
            "Collapse is the extension technique — creates a weak point in the environment itself, destroying everything around it",
            "Nanami mentored Yuji Itadori during the Mahito investigation arc",
            "His blunt sword delivers precise Ratio strikes without needing a sharp edge",
            "Mahito nicknamed him the '7:3 Sorcerer' after their sewer battle",
        ],
    }
    fact_list = FACTS.get(scene.slug, [])
    if fact_list:
        facts_text = "\n".join(f"\u2022 {f}" for f in fact_list)
        caption = (
            f"{scene.text_overlay}\n\n"
            f"{facts_text}\n\n"
            f"{scene.hashtags}\n\n"
            f"— Anime News Daily India"
        )
    else:
        caption = (
            f"{scene.text_overlay}\n\n"
            f"{script}\n\n"
            f"{scene.hashtags}\n\n"
            f"— Anime News Daily India"
        )

    if dry_run:
        print(f"\nDry run — caption preview:\n{caption[:500]}")
        print("\nPublish with --publish")
        return 0

    # Publish
    if publish:
        from src.content.writer import HASHTAGS as DEFAULT_HASHTAGS
        print("Uploading to Instagram...")
        try:
            ig_settings = Settings.from_env()
            pub = InstagramPublisher(
                access_token=ig_settings.meta_access_token,
                ig_user_id=ig_settings.ig_user_id,
                api_version=ig_settings.graph_api_version,
            )
            result = publish_with_guards(
                pub,
                caption=caption,
                video_bytes=output_path.read_bytes(),
                media_type="REELS",
                meta=PublishMeta(post_type="reel", title=scene.text_overlay, batch_key=scene.slug),
                force_duplicate=force_duplicate,
            )
            print(f"Published: media_id={result.media_id}")
            log_reel(result.media_id, scene.text_overlay, caption, int(duration))
        except InstagramAPIError as e:
            print(f"ERROR: {e}")
            return 1

    return 0


def main() -> int:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="Fight analysis reel with RVC character commentary")
    parser.add_argument("scene_slug", help="Scene slug from scene_pool")
    parser.add_argument("--character", choices=["naruto", "luffy", "gojo"], default="gojo",
                        help="Character to do the analysis")
    parser.add_argument("--script", default="", help="Custom script override (bypasses Gemini + fallback)")
    parser.add_argument("--pip-image", default="", help="Custom PiP character image (local PNG path)")
    parser.add_argument("--publish", action="store_true", help="Publish to Instagram")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="Render only, no publish (default)")
    parser.add_argument("--force-duplicate", action="store_true",
                        help="Skip duplicate check")
    args = parser.parse_args()

    if args.publish:
        args.dry_run = False

    scene = SCENES.get(args.scene_slug)
    if not scene:
        print(f"Scene '{args.scene_slug}' not found. Available Naruto scenes:")
        for k, s in SCENES.items():
            if "naruto" in s.anime.lower() or "boruto" in s.anime.lower():
                print(f"  {k}: {s.text_overlay}")
        return 1

    # Configure Gemini
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        gemini_configure(gemini_key)

    output_dir = ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    return render_fight_analysis(
        scene=scene,
        character_slug=args.character,
        output_dir=output_dir,
        publish=args.publish,
        dry_run=args.dry_run,
        script_override=args.script,
        pip_image_path=args.pip_image,
        force_duplicate=args.force_duplicate,
    )


if __name__ == "__main__":
    raise SystemExit(main())
