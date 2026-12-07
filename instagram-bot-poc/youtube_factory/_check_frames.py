"""Extract real frames from the final video and verify they show the subject."""
import base64
import io
import subprocess
import sys
import time
from pathlib import Path

import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import config

video = sys.argv[1]
subject = sys.argv[2] if len(sys.argv) > 2 else "mantis shrimp"
tmp = Path(video).parent / "_frames"
tmp.mkdir(exist_ok=True)

dur = float(subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
     "-of", "default=nw=1:nk=1", video],
    capture_output=True, text=True).stdout.strip())

times = [dur * f for f in (0.05, 0.22, 0.40, 0.58, 0.80, 0.95)]
url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
       f"{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}")

for i, t in enumerate(times):
    p = tmp / f"frame_{i}.jpg"
    subprocess.run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", video,
                    "-frames:v", "1", str(p)], capture_output=True)
    if not p.exists():
        continue
    im = Image.open(p).convert("RGB")
    im.thumbnail((640, 640))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    b64 = base64.b64encode(buf.getvalue()).decode()
    body = {"contents": [{"parts": [
        {"text": (f"This is a frame from a video about the {subject}. "
                  f"Does this frame clearly show a {subject}? Answer only YES or NO.")},
        {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 1024,
                             "thinkingConfig": {"thinkingBudget": 0}}}
    try:
        r = requests.post(url, json=body, timeout=90)
        parts = r.json()["candidates"][0]["content"].get("parts") or []
        txt = " ".join(x.get("text", "") for x in parts).strip()
        print(f"  t={t:5.1f}s  frame_{i}  ->  {txt[:30]}")
    except Exception as e:
        print(f"  t={t:5.1f}s  ERR {type(e).__name__}")
    time.sleep(4)