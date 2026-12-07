"""Quick video probe."""
import json, os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

video = r"C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\output\jinwoo_throne_room_reel.mp4"
size_mb = os.path.getsize(video) / (1024 * 1024)
print(f"File: {video}")
print(f"Size: {size_mb:.1f} MB")

import imageio_ffmpeg
ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

r = subprocess.run(
    [ffmpeg_path, "-i", video], capture_output=True, text=True,
)
# ffmpeg prints format info to stderr
for line in (r.stderr or "").splitlines():
    if "Stream" in line or "Duration" in line:
        print(line.strip())
