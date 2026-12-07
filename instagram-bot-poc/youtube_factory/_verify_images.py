"""Verify each Short image really shows the subject, using the best available model."""
import base64
import io
import sys
import time
from pathlib import Path

import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import config

d = Path(sys.argv[1])
subject = sys.argv[2] if len(sys.argv) > 2 else "mantis shrimp"

for p in sorted((d / "images").glob("*.png")):
    im = Image.open(p).convert("RGB")
    im.thumbnail((512, 512))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=75)
    b64 = base64.b64encode(buf.getvalue()).decode()
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{config.GEMINI_VISION_MODEL}:generateContent?key={config.GEMINI_API_KEY}")
    body = {"contents": [{"parts": [
        {"text": f"Does this image show a {subject}? Answer only YES or NO."},
        {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 1024,
                             "thinkingConfig": {"thinkingBudget": 0}}}
    try:
        t0 = time.time()
        r = requests.post(url, json=body, timeout=60)
        if r.status_code == 200:
            parts = r.json()["candidates"][0]["content"].get("parts") or []
            txt = " ".join(x.get("text", "") for x in parts).strip()
            print(f"  {p.name:14s} {im.size} -> {txt[:40]} ({time.time()-t0:.0f}s)")
        else:
            print(f"  {p.name:14s} {im.size} -> HTTP {r.status_code}")
    except Exception as e:
        print(f"  {p.name:14s} ERR {type(e).__name__}")
    time.sleep(4)