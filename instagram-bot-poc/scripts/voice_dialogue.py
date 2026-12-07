"""Generate multi-character voice conversations using RVC voices.

Usage:
    python scripts/voice_dialogue.py --script "Naruto: Believe it!|Goku: What was that?|Luffy: Meat!" --output output/conversation.wav
    python scripts/voice_dialogue.py --file script.txt --output output/conversation.wav

Script format (one line per character):
    Naruto: Believe it!
    Goku: What was that, weird hair?
    Luffy: Shishishi, I like him!
    Gojo: You're all so loud.
"""
import argparse
import os
import sys
import tempfile
import asyncio
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from src.media.rvc import text_to_voice_sync

CHARACTER_VOICES = {
    "naruto": "naruto",
    "goku": "goku",
    "luffy": "luffy",
    "gojo": "gojo",
    "stewie": "stewie_griffin",
    "peter": "peter_griffin",
}


def parse_script(text: str):
    lines = []
    for line in text.strip().split("|"):
        line = line.strip()
        if ":" in line:
            char, _, dialogue = line.partition(":")
            lines.append((char.strip().lower(), dialogue.strip()))
    return lines


def parse_script_file(path: str):
    lines = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" in line:
                char, _, dialogue = line.partition(":")
                lines.append((char.strip().lower(), dialogue.strip()))
    return lines


def generate_dialogue(script_lines: list, output_path: str, silence_ms: int = 500):
    clips = []
    temp_dir = tempfile.mkdtemp()
    
    for i, (char, dialogue) in enumerate(script_lines):
        voice = CHARACTER_VOICES.get(char)
        if not voice:
            print(f"Unknown character '{char}', skipping. Available: {list(CHARACTER_VOICES.keys())}")
            continue
        clip_path = os.path.join(temp_dir, f"clip_{i:03d}.wav")
        print(f"[{i+1}/{len(script_lines)}] {char}: {dialogue}")
        text_to_voice_sync(dialogue, clip_path, model_name=voice)
        clips.append(clip_path)
    
    if not clips:
        print("No clips generated.")
        return
    
    concat_path = os.path.join(temp_dir, "concat.txt")
    with open(concat_path, "w") as f:
        for clip in clips:
            f.write(f"file '{os.path.abspath(clip)}'\n")
            if silence_ms > 0:
                silence_path = clip.replace(".wav", "_silence.wav")
                sr = "44100"
                dur = f"{silence_ms / 1000:.3f}"
                subprocess.run([
                    "ffmpeg", "-y", "-f", "lavfi", "-i",
                    f"anullsrc=r={sr}:cl=mono", "-t", dur,
                    silence_path
                ], capture_output=True)
                f.write(f"file '{os.path.abspath(silence_path)}'\n")
    
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", concat_path, "-c", "copy", output_path
    ], check=True)
    
    print(f"Dialogue saved to {output_path}")

    import shutil
    shutil.rmtree(temp_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Generate multi-character RVC dialogue")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--script", help="Inline script (lines separated by |)")
    group.add_argument("--file", help="Script file path")
    parser.add_argument("--output", default="output/dialogue.wav", help="Output WAV path")
    parser.add_argument("--silence", type=int, default=500, help="Silence between lines (ms)")
    args = parser.parse_args()
    
    if args.file:
        lines = parse_script_file(args.file)
    else:
        lines = parse_script(args.script)
    
    if not lines:
        print("No valid script lines found.")
        return
    
    print(f"Generated dialogue with {len(lines)} lines")
    print(f"Characters: {set(c for c, _ in lines)}")
    generate_dialogue(lines, args.output, args.silence)


if __name__ == "__main__":
    main()
