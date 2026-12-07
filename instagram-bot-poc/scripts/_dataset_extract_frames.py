"""Extract frames at 1fps from all mp4s in output/ for vision dataset."""
import subprocess, shutil, sys
from pathlib import Path

ffmpeg = shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"
output_dir = Path("output")
frames_dir = Path("data/vision_dataset/raw_frames")
frames_dir.mkdir(parents=True, exist_ok=True)

# Find all reel and raw mp4s
videos = list(output_dir.glob("*_reel.mp4")) + list(output_dir.glob("*_raw.mp4"))
print(f"Found {len(videos)} videos")

for v in sorted(videos):
    stem = v.stem
    # Create a per-video frame folder
    vid_dir = frames_dir / stem
    vid_dir.mkdir(exist_ok=True)
    
    # Count existing frames
    existing = len(list(vid_dir.glob("*.jpg")))
    if existing > 0:
        print(f"  {stem}: {existing} frames already extracted, skipping")
        continue
    
    # Extract frames at 1fps
    result = subprocess.run([
        ffmpeg, "-i", str(v), "-vf", "fps=1",
        "-q:v", "5", str(vid_dir / "frame_%04d.jpg")
    ], capture_output=True, text=True, timeout=300)
    
    if result.returncode == 0:
        count = len(list(vid_dir.glob("*.jpg")))
        print(f"  {stem}: {count} frames extracted")
    else:
        print(f"  {stem}: ERROR — {result.stderr[-150:]}")

print("\nDone! Frames saved to data/vision_dataset/raw_frames/")
