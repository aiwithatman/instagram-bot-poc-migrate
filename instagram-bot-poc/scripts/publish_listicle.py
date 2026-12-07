"""LLM-generated listicle reel with B-Roll folder system.
Pipeline: LLM script (JSON) → folder pick → TTS → RVC → Whisper timing → composite → publish."""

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

from src.client import InstagramPublisher
from src.config import Settings
from src.media.rvc import text_to_voice_sync
from src.ollama_client import OllamaClient
from src.publish_pipeline import PublishMeta, publish_with_guards
from src.reel_log import log_reel

BROLL_ROOT = ROOT / "data" / "broll"
CATEGORIES = ["fights", "swordsmen", "power_ups", "sad_moments", "heavy_flex"]

LLM_SYSTEM_PROMPT = """You are a viral anime content creator and master scriptwriter for Instagram Reels. Your job is to write high-retention, engaging listicle scripts that are strictly formatted as JSON so a Python script can parse them.

CRITICAL INSTRUCTIONS:
1. You must write the text to fit a specific character voice (e.g., Peter Griffin or Naruto). Keep it punchy, funny, or intense.
2. The output MUST be raw JSON only. Do not include any conversational filler, markdown formatting blocks (like ```json), or notes.
3. The "visual_folder_tag" must exactly match one of these pre-approved folder names: [fights, swordsmen, heavy_flex, sad_moments, power_ups].

JSON Structure Example:
{
  "hook": "Top 3 times anime characters broke the animation budget.",
  "segments": [
    {
      "character_name": "Saitama",
      "voice_script": "Bro, when Saitama fought Boros, the animators literally went god mode. Look at this sequence right here.",
      "visual_folder_tag": "fights"
    },
    {
      "character_name": "Gohan",
      "voice_script": "And you can't forget Gohan going Beast. The aura design alone probably took a whole year to render.",
      "visual_folder_tag": "power_ups"
    }
  ]
}"""


def _pick_broll(tag: str, output_dir: Path) -> Path | None:
    """Pick a random B-Roll clip from the category folder. If folder is empty, download one."""
    folder = BROLL_ROOT / tag
    folder.mkdir(parents=True, exist_ok=True)
    clips = list(folder.glob("*.mp4")) + list(folder.glob("*.mov"))
    if clips:
        return random.choice(clips)
    # No clips in folder — download a placeholder scene from YouTube
    print(f"  B-Roll folder '{tag}' is empty. Downloading a sample clip...")
    return _download_broll(tag, output_dir)


def _download_broll(tag: str, output_dir: Path) -> Path:
    """Download a sample B-Roll clip for the given category from YouTube."""
    import yt_dlp
    query_map = {
        "fights": "anime fight scene hd 60fps no text",
        "swordsmen": "anime sword fight scene hd no text",
        "power_ups": "anime transformation power up hd no text",
        "sad_moments": "anime sad emotional scene hd no text",
        "heavy_flex": "anime character entrance cold hd no text",
    }
    query = query_map.get(tag, f"anime {tag} clip hd")
    dst = output_dir / f"broll_{tag}.mp4"
    ydl_opts = {
        "outtmpl": str(dst), "format": "best[height<=720]",
        "quiet": True, "no_warnings": True,
        "extractor_args": {"youtube": {"player_client": ["android"]}},
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([f"ytsearch:{query}"])
    if dst.exists():
        # Copy to B-Roll folder for future reuse
        import shutil
        shutil.copy2(dst, BROLL_ROOT / tag / dst.name)
        return dst
    raise RuntimeError(f"Could not download B-Roll for tag '{tag}'")


def _get_duration_s(path: Path) -> float:
    probe = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
        capture_output=True, text=True, timeout=15,
    )
    try:
        return float(json.loads(probe.stdout).get("format", {}).get("duration", 0))
    except (ValueError, KeyError, json.JSONDecodeError):
        return 0.0


def _seconds_to_srt(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _whisper_word_timestamps(audio_path: Path) -> list[dict]:
    """Extract word-level timestamps from audio using faster-whisper."""
    from faster_whisper import WhisperModel
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(audio_path), language="en", word_timestamps=True)
    words = []
    for seg in segments:
        if seg.words is None:
            continue
        for w in seg.words:
            words.append({"word": w.word.strip(), "start": w.start, "end": w.end})
    return words


def _generate_captioned_clip(
    broll_path: Path,
    audio_path: Path,
    word_timestamps: list[dict],
    output_path: Path,
    bar_duration: float,
) -> Path:
    """Composite B-Roll + RVC audio + word-by-word captions into final reel."""
    broll_dur = _get_duration_s(broll_path)
    clip_dur = min(bar_duration, broll_dur)

    ffmpeg = "ffmpeg"

    # Build ASS subtitle file in output_dir (avoids colon-in-path issues on Windows)
    ass_path = Path(output_path) / "listicle_captions.ass"
    script_info = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "WrapStyle: 1\n"
        "ScaledBorderAndShadow: yes\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Agency FB,78,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,1,3,2,2,10,10,80,1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events = []
    for w in word_timestamps:
        start = _seconds_to_srt(w["start"])
        end = _seconds_to_srt(w["end"])
        txt = w["word"].replace("{", "\\{").replace("}", "\\}")
        events.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{txt}")
    events.sort(key=lambda e: e)
    ass_path.write_text(script_info + "\n".join(events), encoding="utf-8")

    out = Path(output_path) / "listicle_reel.mp4"

    # Cinematic color grade chain (contrast +15%, saturation +10%, brightness -5%, sharpen)
    color_filter = (
        "eq=contrast=1.15:saturation=1.1:brightness=-0.05,"
        "unsharp=5:5:0.8:3:3:0.4"
    )

    cmd = [
        ffmpeg, "-y",
        "-ss", "0", "-i", str(broll_path),
        "-i", str(audio_path),
        "-t", str(clip_dur),
        "-filter_complex",
        f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,{color_filter},subtitles=output/listicle_captions.ass:original_size=1080x1920[v]",
        "-map", "[v]", "-map", "1:a",
        "-c:v", "libx264", "-preset", "fast",
        "-c:a", "aac",
        "-movflags", "+faststart",
        str(out),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=300)
    # Clean up ASS file
    ass_path.unlink(missing_ok=True)
    print(f"  Reel rendered: {out}")
    return out


def main() -> int:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="Publish a listicle reel from LLM script")
    parser.add_argument("--topic", default="top 3 strongest anime characters",
                        help="Topic for the listicle script")
    parser.add_argument("--voice", default="peter_griffin",
                        choices=["peter_griffin", "naruto", "goku", "gojo", "luffy", "stewie_griffin"],
                        help="RVC character voice")
    parser.add_argument("--segments", type=int, default=3, help="Number of listicle segments (1-5)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force-duplicate", action="store_true")
    parser.add_argument("--keep-video", action="store_true")
    parser.add_argument("--review", action="store_true")
    parser.add_argument("--no-publish", action="store_true", help="Render only, skip publish")
    args = parser.parse_args()

    output_dir = ROOT / "output"
    output_dir.mkdir(exist_ok=True)

    # Stage 1: LLM generates script as JSON
    print("--- Stage 1: LLM Script Generation ---")
    ollama = OllamaClient()
    if not ollama.check_available():
        print("Ollama not available. Start with: ollama serve")
        return 1

    llm_prompt = (
        f"Create a listicle about: {args.topic}\n"
        f"Number of segments: {args.segments}\n"
        f"Character voice: {args.voice}\n"
        f"Total script length: 15-30 seconds.\n"
        f"Make the '{args.voice}' voice_script lines sound like {args.voice} would say them."
    )
    result = ollama.generate(
        prompt=llm_prompt,
        system=LLM_SYSTEM_PROMPT,
        temperature=0.8,
        max_tokens=1024,
    )
    if result.error or not result.text:
        print(f"LLM generation failed: {result.error}")
        return 1

    # Parse JSON from LLM output
    script = None
    text = result.text.strip()
    # Try to extract JSON from markdown code block if present
    json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if json_match:
        text = json_match[1].strip()
    try:
        script = json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object in the text
        brace_start = text.find("{")
        brace_end = text.rfind("}")
        if brace_start >= 0 and brace_end > brace_start:
            try:
                script = json.loads(text[brace_start:brace_end + 1])
            except json.JSONDecodeError:
                pass
    if not script:
        print(f"Could not parse JSON from LLM output:\n{text[:300]}")
        return 1

    hook = script.get("hook", args.topic)
    segments = script.get("segments", [])
    if not segments:
        print("LLM returned no segments")
        return 1
    print(f"  Hook: {hook}")
    print(f"  Segments: {len(segments)}")

    # Stage 2: Pick B-Roll clips for each segment
    print("--- Stage 2: B-Roll Selection ---")
    broll_paths = []
    for seg in segments:
        tag = seg.get("visual_folder_tag", "fights")
        if tag not in CATEGORIES:
            tag = "fights"
        clip = _pick_broll(tag, output_dir)
        if not clip:
            print(f"  No clip available for '{tag}', using random category")
            clip = _pick_broll(random.choice(CATEGORIES), output_dir)
        seg["_broll_path"] = str(clip)
        broll_paths.append(clip)
        print(f"  [{tag}] {clip.name}")

    # Stage 3: Join all voice scripts into one text
    print("--- Stage 3: Audio Generation ---")
    full_script = " ".join(s["voice_script"] for s in segments)
    audio_path = output_dir / f"listicle_audio_{args.voice}.wav"
    text_to_voice_sync(full_script, str(audio_path), model_name=args.voice)
    audio_dur = _get_duration_s(audio_path)
    print(f"  Audio duration: {audio_dur:.1f}s ({args.voice})")

    # Stage 4: Whisper word-level timestamps
    print("--- Stage 4: Word-Level Timing ---")
    words = _whisper_word_timestamps(audio_path)
    print(f"  Words detected: {len(words)}")
    if not words:
        print("Whisper returned no words, falling back to SRT-based timing")
        return 1
    # Scale timestamps to fit within segment durations
    total_words = len(words)
    seg_word_count = max(1, total_words // len(segments))
    for i, seg in enumerate(segments):
        start_idx = i * seg_word_count
        end_idx = start_idx + seg_word_count if i < len(segments) - 1 else total_words
        seg_words = words[start_idx:end_idx]
        if seg_words:
            seg_start = seg_words[0]["start"]
            seg_end = seg_words[-1]["end"]
            # Map B-Roll clip duration to word range
            clip_path = Path(seg["_broll_path"])
            clip_dur = _get_duration_s(clip_path)
            # Adjust end time to not exceed clip duration
            word_dur = seg_end - seg_start
            if word_dur > clip_dur:
                scale = clip_dur / word_dur
                for w in seg_words:
                    w["start"] = seg_start + (w["start"] - seg_start) * scale
                    w["end"] = seg_start + (w["end"] - seg_start) * scale

    # Stage 5: Composite — for simplicity, use the first B-Roll for the whole reel
    # and overlay all words. A multi-clip version would concat segments.
    print("--- Stage 5: Composite ---")
    primary_broll = broll_paths[0]
    reel_path = _generate_captioned_clip(
        primary_broll, audio_path, words, output_dir, bar_duration=audio_dur,
    )

    if args.dry_run:
        print(f"\nDry run — saved {reel_path}")
        return 0

    # Stage 6: Publish
    if args.no_publish:
        print(f"\nRendered (no publish): {reel_path}")
        return 0

    print("--- Stage 6: Publishing ---")
    settings = Settings.from_env()
    reel_bytes = reel_path.read_bytes()
    pub = InstagramPublisher(
        access_token=settings.ig_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )
    caption = (
        f"{hook}\n\n"
        + "\n".join(f"{i+1}. {s['character_name']}" for i, s in enumerate(segments))
        + "\n\nWhich one is your favorite? Drop it below!\n\n"
        "#anime #reels #animeedit #listicle #animeshorts #fyp"
    )
    meta = PublishMeta(
        post_type="reel",
        title=hook,
        batch_key=f"listicle_{args.topic[:20].replace(' ', '_')}_{args.voice}",
    )
    result = publish_with_guards(
        pub, caption=caption, video_bytes=reel_bytes,
        media_type="REELS", meta=meta,
        force_spoilers=False, force_duplicate=args.force_duplicate,
    )
    log_reel(
        slug=meta.batch_key, media_id=result.media_id,
        video_path=str(reel_path), status="posted",
        caption=caption,
    )
    print(f"  Published: media_id={result.media_id}")

    if not args.keep_video:
        audio_path.unlink(missing_ok=True)
        for p in broll_paths:
            if p.parent == output_dir:
                p.unlink(missing_ok=True)
        print("  Cleaned up temp files")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
