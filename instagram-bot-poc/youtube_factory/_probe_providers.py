"""Quick availability probe: which free providers are alive right now?"""
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
import config


def probe_gemini(model):
    try:
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={config.GEMINI_API_KEY}",
            json={"contents": [{"parts": [{"text": "Reply with the single word: ok"}]}],
                  "generationConfig": {"maxOutputTokens": 16, "temperature": 0}},
            timeout=30)
        if r.status_code == 200:
            parts = r.json()["candidates"][0]["content"].get("parts") or []
            txt = " ".join(p.get("text", "") for p in parts).strip()[:20]
            return f"OK  ({txt!r})"
        return f"HTTP {r.status_code}: {r.text[:90]}"
    except Exception as e:
        return f"EXC {type(e).__name__}: {e}"


def probe_pollinations():
    try:
        r = requests.get("https://text.pollinations.ai/say ok", timeout=30)
        return f"HTTP {r.status_code}: {r.text[:60]!r}" if r.status_code != 200 else f"OK ({r.text[:30]!r})"
    except Exception as e:
        return f"EXC {type(e).__name__}: {e}"


def probe_ollama():
    try:
        r = requests.post("http://localhost:11434/api/generate",
                          json={"model": "llama3.2:1b", "prompt": "say ok",
                                "stream": False, "options": {"num_predict": 8}},
                          timeout=60)
        return f"HTTP {r.status_code}: {r.json().get('response','')[:30]!r}"
    except Exception as e:
        return f"EXC {type(e).__name__}: {e}"


print("gemini flash (scripts) :", probe_gemini("gemini-2.5-flash"))
print("gemini flash-lite      :", probe_gemini(config.GEMINI_VISION_MODEL))
print("pollinations text      :", probe_pollinations())
print("ollama llama3.2:1b     :", probe_ollama())
