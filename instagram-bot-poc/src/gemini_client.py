"""Gemini AI integration for comment analysis, hook generation, and review commentary."""

from __future__ import annotations

import json
import logging
import random
from dataclasses import dataclass
from typing import Literal

logger = logging.getLogger(__name__)

API_KEY: str = ""
_MODEL = "gemini-2.5-flash-lite"


def configure(key: str) -> None:
    global API_KEY
    API_KEY = key.strip()


def _call_vision(image_bytes: bytes, prompt: str, model: str = "gemini-2.5-flash") -> str:
    """Send an image + text prompt to Gemini Vision."""
    import base64
    import urllib.request

    if not API_KEY:
        raise RuntimeError("Gemini API key not configured. Call configure(key) first.")

    b64 = base64.b64encode(image_bytes).decode()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={API_KEY}"
    body = json.dumps({
        "contents": [{
            "parts": [
                {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                {"text": prompt},
            ]
        }],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1024},
    }).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        resp = urllib.request.urlopen(req)
        result = json.loads(resp.read())
        return result["candidates"][0]["content"]["parts"][0]["text"]
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:200]
        raise RuntimeError(f"Gemini Vision API error ({e.code}): {msg}")


def _call(prompt: str, model: str = _MODEL, retries: int = 3) -> str:
    import time
    import urllib.request

    if not API_KEY:
        raise RuntimeError("Gemini API key not configured. Call configure(key) first.")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={API_KEY}"
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048},
        }
    ).encode()

    last_err = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        try:
            resp = urllib.request.urlopen(req, timeout=60)
            result = json.loads(resp.read())
            return result["candidates"][0]["content"]["parts"][0]["text"]
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:200]
            last_err = RuntimeError(f"Gemini API error ({e.code}): {msg}")
            wait = 2 ** attempt
            logger.warning("Gemini call attempt %d/%d failed (%s), retrying in %ds...",
                           attempt + 1, retries, msg[:80], wait)
            time.sleep(wait)
        except Exception as e:
            last_err = RuntimeError(f"Gemini call failed: {e}")
            wait = 2 ** attempt
            logger.warning("Gemini call attempt %d/%d failed (%s), retrying in %ds...",
                           attempt + 1, retries, str(e)[:80], wait)
            time.sleep(wait)
    raise last_err


def generate_hook(scene_slug: str, character: str, anime: str, moment: str) -> str:
    """Generate a 3-5 word hook text for the opening 2.5s of a reel."""
    prompt = (
        f"Generate a short, punchy hook (3-7 words) for an Instagram reel about "
        f"{anime} — scene: {character} {moment}. "
        f"No hashtags, no quotes, no emojis. Just the hook text. Vary it up. Examples: "
        f"'The animation in this is unreal', 'This scene lives rent free',"
        f"'Rewinding this part over and over', 'Most satisfying moment ever',"
        f"'Everything about this is perfect', 'Peak character writing'"
    )
    try:
        return _call(prompt).strip().strip("\"'")
    except RuntimeError as e:
        logger.warning("Hook generation failed: %s", e)
        return random.choice([
            "Peak fiction right here",
            "The way this was animated \U0001f525",
            "This scene changed everything",
            "One of the best anime fights ever",
            "Absolute masterpiece of a scene",
            "Breathtaking fight choreography",
            "Cant believe this is real",
        ])


def generate_reply(comment_text: str, post_title: str) -> str:
    """Generate a context-aware reply to a user comment."""
    prompt = (
        f"You run an anime Instagram page. Reply naturally to this comment on a post "
        f"titled '{post_title}'. Comment: \"{comment_text}\" "
        f"Keep it short (1-2 sentences), friendly, and engaging. "
        f"Ask a question if possible to keep the conversation going."
    )
    try:
        return _call(prompt).strip().strip("\"'")
    except RuntimeError as e:
        logger.warning("Reply generation failed: %s", e)
        return "Thanks for watching! Which anime should we cover next?"


def describe_video_frame(image_bytes: bytes) -> str:
    """Identify characters, setting, and action in a video frame."""
    return _call_vision(
        image_bytes,
        "Describe this video frame in 2-3 sentences. Identify the game or anime, any characters, "
        "and what is happening. If it looks like gaming footage, mention the game. "
        "If anime, mention the series. Keep it concise."
    )


def describe_for_caption(image_bytes: bytes) -> str:
    """Generate a short caption-friendly description for Instagram."""
    return _call_vision(
        image_bytes,
        "Write one engaging sentence describing this scene for an Instagram reel caption. "
        "Mention characters and what makes the moment exciting. "
        "Use a hook-style tone like an excited fan."
    )


def is_anime_art_gemini(image_bytes: bytes) -> bool:
    """Use Gemini Vision to determine if an image is anime/illustration vs real photo."""
    resp = _call_vision(
        image_bytes,
        "Is this image anime art, manga art, cartoon, or digital illustration? "
        "Reply with ONLY one word: YES or NO. "
        "YES = it is anime/manga/cartoon/illustration/digital art. "
        "NO = it is a real photograph of real people, real animals, real places, or real objects."
    )
    result = resp.strip().upper()
    return result.startswith("YES")


def review_commentary(title: str, tech_score: float, duration_s: int) -> str:
    """Generate a fun one-line commentary about a reel review result."""
    grade = "S" if tech_score >= 4.5 else "A" if tech_score >= 4.0 else "B" if tech_score >= 3.0 else "C"
    prompt = (
        f"Generate one funny line (max 100 chars, no emojis) about an "
        f"Instagram reel of '{title}' that scored {grade} ({tech_score}/5.0). "
        f"Make it sound like an anime fan reviewing their own edit."
    )
    try:
        return _call(prompt).strip().strip("\"'")
    except RuntimeError as e:
        logger.warning("Review commentary failed: %s", e)
        return f"Score: {tech_score:.2f}/5.0 — {grade} tier"


def punctuate_script(text: str, character: str) -> str:
    """Add expressive punctuation to voice script for natural TTS rhythm."""
    prompt = (
        f"Add expressive punctuation to this {character} anime character voice script "
        f"so the text-to-speech sounds energetic and natural. "
        f"Add exclamation marks, commas, ellipses, dashes, and question marks "
        f"to control pacing and emotion. DO NOT change any words. "
        f"DO NOT add emojis or hashtags. Return ONLY the punctuated script.\n\n"
        f"Script: {text}"
    )
    try:
        result = _call(prompt).strip().strip('"').strip("'")
        return result
    except RuntimeError as e:
        logger.warning("Script punctuation failed: %s", e)
        return text
