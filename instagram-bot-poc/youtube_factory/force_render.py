import sys
from pathlib import Path

# Add the project root to sys.path
sys.path.insert(0, r"C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\youtube_factory")

import config
import json
import assemble
import visuals
import voice
import thumbnail
import seo

def force_render():
    print("Starting forced render for Voynich Manuscript...")
    outdir = Path(r"C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\youtube_factory\output\voynich-manuscript")
    
    # 1. Load the manual script
    script_file = outdir / "script.json"
    script = json.loads(script_file.read_text(encoding="utf-8"))
    print(f"Using script: {script['title']}")

    # 2. Generate Visuals (using the new Moondream/AI-fallback logic)
    print("Generating visuals...")
    img_dir, img_results = visuals.generate_all(script, outdir)
    
    # 3. Prepare Audio (using the dummy files we already made)
    # We need to simulate the 'segments' list that pipeline.py usually creates
    segments = []
    parts = [("hook", script["hook"])]
    for i, sc in enumerate(script["scenes"]):
        parts.append((f"scene_{i:02d}", sc["narration"]))
    parts.append(("outro", script["outro"]))
    
    for name, text in parts:
        mp3 = outdir / "audio" / f"{name}.wav" # We made .wav files
        # The original code expects .mp3, but assemble.py just needs a path for the dummy.
        # We'll rename them to .mp3 to fool the pipeline if needed, or just pass them.
        # Actually, assemble.py uses the duration.
        import subprocess
        res = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)], capture_output=True, text=True)
        dur = float(res.stdout.strip())
        segments.append({"name": name, "mp3": mp3, "dur": dur})

    # 4. Calculate offsets
    offsets = []
    cursor = 0.0
    for i, seg in enumerate(segments):
        pre = config.FIRST_PRE_PAD if i == 0 else config.PRE_PAD
        offsets.append(cursor + pre)
        cursor += pre + seg["dur"] + config.POST_PAD
    total_dur = cursor

    # 5. Captions (dummy srt)
    srt_path = outdir / "captions.srt"
    srt_path.write_text("1\n00:00:00,000 --> 00:00:05,000\nManual Bypass Test\n", encoding="utf-8")

    # 6. Final Assembly (THE CINEMATIC PART)
    final_path = outdir / "video.mp4"
    print("Running assemble.assemble()...")
    assemble.assemble(outdir, segments, offsets, total_dur, srt_path, final_path, 
                      hook_card=assemble.hook_card_text(script))
    
    print(f"SUCCESS! Video rendered at: {final_path}")

if __name__ == "__main__":
    force_render()
