"""Scene ranker — selects the best scenes for today's reels.

Uses multiple signals:
  - Trending anime (AniList top 10)
  - Scene quality score (action, dialogue, visual)
  - Freshness (never reuse EVER)
  - Ollama reasoning (optional AI pick)
  - Content diversity (mix anime/eras)
"""

from __future__ import annotations

import json
import logging
import random
from datetime import datetime, timezone
from pathlib import Path

from src.reel_checker import _load_used_slugs_ever

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
TRENDING_CACHE = ROOT / "data" / "trending_anime_cache.json"

# Scene quality scoring — simple heuristic weights
QUALITY_WEIGHTS = {
    "has_url_override": 15,
    "duration_in_sweet_spot": 10,
    "has_clip_segments": 5,
    "is_trending_anime": 25,
    "fresh_ever": 50,
}

# AniList season-to-month mapping for "currently airing"
TRENDING_ANIME_SOURCES = {"anilist", "crunchyroll", "twitter_trends"}


def _load_trending_anime() -> list[str]:
    """Load trending anime names (from cache or AniList)."""
    if TRENDING_CACHE.exists():
        try:
            data = json.loads(TRENDING_CACHE.read_text(encoding="utf-8"))
            return data.get("trending", [])
        except Exception:
            pass
    return []


def _is_trending(anime_name: str) -> bool:
    trending = _load_trending_anime()
    name_lower = anime_name.lower()
    for t in trending:
        if t.lower() in name_lower or name_lower in t.lower():
            return True
    return False


def _duration_score(duration_s: float) -> int:
    if 12 <= duration_s <= 18:
        return 10
    elif 7 <= duration_s <= 25:
        return 5
    return 0


def rank_scenes(scenes: dict[str, "Scene"], count: int = 5) -> list[tuple[str, "Scene", int]]:
    """Rank available scenes and return top N.

    Returns list of (slug, scene, score) sorted by score descending.
    """
    used_ever = _load_used_slugs_ever()
    trending = _load_trending_anime()
    trending_lower = [t.lower() for t in trending]

    scored: list[tuple[str, "Scene", int]] = []

    for slug, scene in scenes.items():
        score = 0

        # Freshness: never used = big boost
        if slug not in used_ever:
            score += QUALITY_WEIGHTS["fresh_ever"]

        # Trending anime boost
        anime_lower = scene.anime.lower()
        if any(t in anime_lower or anime_lower in t for t in trending_lower):
            score += QUALITY_WEIGHTS["is_trending_anime"]

        # URL override = likely a known good source
        if scene.url_override:
            score += QUALITY_WEIGHTS["has_url_override"]

        # Multi-clip segments = more engaging
        if scene.clip_segments:
            score += QUALITY_WEIGHTS["has_clip_segments"]

        # Duration bonus
        score += _duration_score(scene.duration_s)

        # Small random factor to prevent identical picks daily
        score += random.randint(-5, 5)

        scored.append((slug, scene, score))

    # Sort by score descending
    scored.sort(key=lambda x: x[2], reverse=True)

    return scored[:count]


def pick_daily_reels(
    scenes: dict[str, "Scene"],
    count: int = 5,
    prefer_trending_ratio: float = 0.6,
) -> list[tuple[str, "Scene", int]]:
    """Pick reels for today — mix of trending + quality + random.

    Uses Ollama for AI-enhanced selection when available, otherwise
    falls back to heuristic scoring.

    Args:
        scenes: Pool of available scenes
        count: How many reels to pick
        prefer_trending_ratio: What fraction should be from trending anime
    """
    ranked = rank_scenes(scenes, count=count * 2)

    trending_count = max(1, int(count * prefer_trending_ratio))
    trending_picks = []
    regular_picks = []

    for slug, scene, score in ranked:
        if _is_trending(scene.anime) and len(trending_picks) < trending_count:
            trending_picks.append((slug, scene, score))
        elif len(regular_picks) < count - len(trending_picks):
            regular_picks.append((slug, scene, score))

    picks = trending_picks + regular_picks
    picks = picks[:count]

    # If Ollama is available, let it pick the #1 best scene
    try:
        from src.ollama_client import OllamaClient
        client = OllamaClient()
        if client.check_available():
            slug_list = [(s[0], s[1].anime) for s in picks]
            trending = _load_trending_anime()
            best = client.pick_best_scene(slug_list, trending)
            if best:
                # Promote the AI-chosen scene to first position
                for i, (slug, scene, score) in enumerate(picks):
                    if slug == best and i > 0:
                        picks.insert(0, picks.pop(i))
                        logger.info("Ollama picked #1: %s", best)
                        break
    except Exception:
        pass  # Fall through to shuffled picks

    random.shuffle(picks)  # Mix up order for variety
    return picks
