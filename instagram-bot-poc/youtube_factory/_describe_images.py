"""Describe each image so we can see what it ACTUALLY shows."""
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

for p in sorted((d / "images").glob("*.png")):
    im = Image.open(p).convert("RGB")
    orig = im.size
    im.thumbnail((640, 640))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    b64 = base64.b64encode(buf.getvalue()).decode()
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}")
    body = {"contents": [{"parts": [
        {"text": ("Describe this image in one sentence. What animal or object is the main "
                  "subject? Is it a mantis shrimp (stomatopod)?")},
        {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 1024,
                             "thinkingConfig": {"thinkingBudget": 0}}}
    try:
        r = requests.post(url, json=body, timeout=90)
        parts = r.json()["candidates"][0]["content"].get("parts") or []
        txt = " ".join(x.get("text", "") for x in parts).strip()
        print(f"\n{p.name} {orig}:")
        print(f"   {txt[:280]}")
    except Exception as e:
        print(f"\n{p.name}: ERR {type(e).__name__}")
    time.sleep(4)