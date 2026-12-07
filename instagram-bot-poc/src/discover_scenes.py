"""Auto-discover new anime scenes from recently aired episodes.

Uses AniList to find trending anime and recently aired episodes,
then generates scene entries for the popular_scenes database.

Scene schema:
    slug: unique identifier
    title: short display name
    search_query: YouTube search query
    duration_s: recommended clip length
    trim_start_s: where to start trimming
    hook: text overlay for first 2.5s
    type: fight, transformation, emotional, comedy, etc.
"""
from __future__ import annotations

import json
import logging
import os
import random
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
POPULAR_SCENES_PATH = ROOT / "data" / "popular_scenes.json"
AUTO_DISCOVERED_PATH = ROOT / "data" / "auto_discovered_scenes.json"
TRENDING_CACHE_PATH = ROOT / "data" / "trending_anime_cache.json"
BATCH_LOG_PATH = ROOT / "output" / "batch_log.json"
REEL_LOG_PATH = ROOT / "output" / "reel_log.json"
POST_HISTORY_PATH = ROOT / "data" / "post_history.jsonl"

# Known scene types for generating hooks
HOOK_TEMPLATES = {
    "fight": [
        "{a} — {b} VS {c}",
        "{a} — THE ULTIMATE CLASH",
        "{a} — THIS FIGHT IS INSANE",
    ],
    "transformation": [
        "{a} — NEW FORM UNLOCKED",
        "{a} — POWER UP",
        "{a} — THE EVOLUTION",
    ],
    "awakening": [
        "{a} — POWER AWAKENS",
        "{a} — FIRST TIME",
        "{a} — THE DEBUT",
    ],
    "emotional": [
        "{a} — THIS SCENE BROKE ME",
        "{a} — I'M NOT CRYING",
        "{a} — HEARTBREAKING",
    ],
    "reveal": [
        "{a} — THE TRUTH REVEALED",
        "{a} — SHOCKING REVEAL",
        "{a} — WAIT WHAT",
    ],
    "fight": [
        "{a} — BEST FIGHT EVER",
        "{a} — IT'S HIM",
    ],
    "comedy": [
        "{a} — FUNNIEST MOMENT",
        "{a} — I CAN'T 💀",
    ],
    "sports": [
        "{a} — PEAK SPORTS ANIME",
        "{a} — THE MOMENT",
    ],
    "action": [
        "{a} — PEAK CINEMA",
        "{a} — THE ULTIMATE MOMENT",
    ],
}

SEARCH_TEMPLATES = [
    "{anime} episode {ep} english dub scene",
    "{anime} episode {ep} english dub clip",
    "{anime} episode {ep} best scene english",
    "{anime} episode {ep} fight english dub",
]

# Type detection keywords in episode descriptions
TYPE_KEYWORDS = {
    "fight": ["fight", "battle", "clash", "vs", "versus", "duel", "combat"],
    "transformation": ["transform", "evolve", "upgrade", "awaken", "power up", "new form"],
    "emotional": ["die", "death", "goodbye", "sacrifice", "tears", "cry", "sad", "heartbreaking"],
    "reveal": ["reveal", "secret", "truth", "identity", "betrayal", "twist"],
    "comedy": ["funny", "comedy", "joke", "laugh", "hilarious"],
}


def load_popular_scenes() -> dict:
    if POPULAR_SCENES_PATH.exists():
        return json.loads(POPULAR_SCENES_PATH.read_text(encoding="utf-8"))
    return {}


def save_popular_scenes(db: dict) -> None:
    POPULAR_SCENES_PATH.write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")


def _slugify(title: str, anime: str, ep: int) -> str:
    s = f"{anime}_{title}_{ep}".lower().strip()
    s = "".join(c for c in s if c.isalnum() or c in " _-")
    s = s.replace(" ", "_").replace("-", "_")[:45].strip("_")
    while "__" in s:
        s = s.replace("__", "_")
    return s


def _detect_type(text: str) -> str:
    text_lower = text.lower()
    for t, keywords in TYPE_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return t
    return "action"


def _build_hook(anime: str, scene_type: str) -> str:
    templates = HOOK_TEMPLATES.get(scene_type, HOOK_TEMPLATES["action"])
    template = random.choice(templates)
    return template.format(a=anime.upper()[:20])


def _build_search(anime: str, episode: int) -> str:
    template = random.choice(SEARCH_TEMPLATES)
    return template.format(anime=anime, ep=episode)


def _anime_title_key(title: str) -> str:
    t = title.lower().strip()
    import re
    t = re.sub(r"\s+\d+(st|nd|rd|th)?\s*(season|cour|part|year)", "", t)
    t = re.sub(r"\s+\d+$", "", t)
    return t.strip()


def _make_anime_variants(name: str) -> list[str]:
    """Generate variant names for matching (e.g. "Dr. STONE" -> ["Dr. STONE", "Dr STONE", "dr stone"])."""
    variants = [name]
    cleaned = name.replace(".", "").replace(":", "").replace("-", " ").strip()
    if cleaned != name:
        variants.append(cleaned)
    return [v.lower() for v in variants]


def discover_from_recent_episodes(limit: int = 5) -> list[dict]:
    """Fetch recently aired episodes from AniList and generate scene entries.

    For each trending anime with a new episode, generates a scene entry
    and adds it to the popular_scenes database.
    """
    try:
        from src.content.anilist import fetch_trending_anime, fetch_trending_recent_episodes
    except ImportError:
        logger.error("Can't import anilist — skipping discovery")
        return []

    db = load_popular_scenes()
    used_slugs = set()
    for anime, scenes in db.items():
        for s in scenes:
            used_slugs.add(s["slug"])

    # Get anime names already in DB (with variants for matching)
    db_anime_lower = {}
    for anime_name in db:
        for variant in _make_anime_variants(anime_name):
            db_anime_lower[variant] = anime_name

    trending = fetch_trending_anime(limit=30)
    trending_names = {_anime_title_key(a["title"]): a["title"] for a in trending}

    try:
        recent = fetch_trending_recent_episodes(limit=20)
    except Exception:
        recent = []

    new_scenes = []
    processed_anime = set()

    # Process recent episodes first
    for entry in recent:
        if len(new_scenes) >= limit:
            break

        title = entry.get("title", "")
        episode = entry.get("episode", 0)
        if not title or not episode:
            continue

        anime_key = _anime_title_key(title)
        if anime_key in processed_anime:
            continue

        # Check if this anime is already in DB
        title_lower = title.lower()
        matched_db_name = None
        for variant, db_name in db_anime_lower.items():
            if variant in title_lower or title_lower in variant:
                matched_db_name = db_name
                break

        if not matched_db_name:
            continue  # Skip anime not in our curated DB

        processed_anime.add(anime_key)

        # Skip if already has a scene for this episode range
        ep_keyword = f"ep{episode}"
        has_ep = any(ep_keyword in s["slug"] or str(episode) in s.get("notes", "") for s in db.get(matched_db_name, []))
        if has_ep:
            continue

        scene_type = _detect_type(title)
        slug = f"{matched_db_name[:20].lower().replace(' ', '_')}_ep{episode}"

        if slug in used_slugs:
            continue

        new_scene = {
            "slug": slug,
            "title": f"Episode {episode} Highlight",
            "search_query": _build_search(title, episode),
            "duration_s": 15,
            "trim_start_s": 5,
            "hook": _build_hook(matched_db_name, scene_type),
            "type": scene_type,
            "notes": f"Auto-discovered from episode {episode} airing, source: {title}",
        }

        new_scenes.append(new_scene)
        logger.info("Discovered: %s — %s (ep %d)", matched_db_name, slug, episode)

    # Append new scenes to database
    for sc in new_scenes:
        anime_name = None
        for variant, db_name in db_anime_lower.items():
            if _anime_title_key(sc["notes"]) or True:
                # Find which anime this scene belongs to
                for entry in recent:
                    if _anime_title_key(entry.get("title", "")) == _anime_title_key(sc.get("notes", "")):
                        pass
                break

        # Simplified: extract anime name from slug
        for db_anime in db:
            if db_anime.lower().replace(" ", "_") in sc["slug"]:
                anime_name = db_anime
                break

        if anime_name:
            db.setdefault(anime_name, [])
            db[anime_name].append(sc)
            save_popular_scenes(db)
            logger.info("Added to DB: %s -> %s", anime_name, sc["slug"])

    return new_scenes


PENDING_PATH = ROOT / "data" / "pending_discovered.json"


def _load_pending() -> dict:
    if PENDING_PATH.exists():
        return json.loads(PENDING_PATH.read_text(encoding="utf-8"))
    return {}


def _save_pending(pending: dict) -> None:
    PENDING_PATH.write_text(json.dumps(pending, indent=2, ensure_ascii=False), encoding="utf-8")


def discover_from_trending(limit: int = 5) -> list[dict]:
    """Find trending anime NOT yet in DB and stash in pending_discovered.json for manual review."""
    try:
        from src.content.anilist import fetch_trending_anime
    except ImportError:
        return []

    db = load_popular_scenes()
    pending = _load_pending()
    trending = fetch_trending_anime(limit=30)

    new_scenes = []
    for anime in trending:
        if len(new_scenes) >= limit:
            break

        title = anime.get("title", "")
        pop = anime.get("popularity", 0)
        if pop < 15000:
            continue

        # Check if already in DB or pending
        already_has = False
        for db_name in db:
            if _anime_title_key(title) == _anime_title_key(db_name):
                already_has = True
                break
        if already_has:
            continue
        for p_name in pending:
            if _anime_title_key(title) == _anime_title_key(p_name):
                already_has = True
                break
        if already_has:
            continue

        scene_type = "action"
        slug = f"featured_{_anime_title_key(title).replace(' ', '_')[:30]}"

        new_scene = {
            "slug": slug,
            "title": f"{title} Highlight Scene",
            "search_query": f"{title} english dub best scene clip",
            "duration_s": 15,
            "trim_start_s": 5,
            "hook": _build_hook(title, scene_type),
            "type": scene_type,
            "notes": f"Auto-discovered from trending (pop={pop}), not yet curated",
        }

        pending[title] = [new_scene]
        _save_pending(pending)
        new_scenes.append(new_scene)
        logger.info("New trending anime stashed in pending: %s — %s", title, slug)

    return new_scenes


def discover_all(limit_per_source: int = 3) -> dict:
    """Run both discovery methods and return results."""
    recent = discover_from_recent_episodes(limit=limit_per_source)
    trending = discover_from_trending(limit=limit_per_source)
    return {"recent_episode_scenes": recent, "new_trending_anime": trending}


def print_discovery_report(result: dict) -> None:
    print("\n=== DISCOVERY REPORT ===")
    recent = result.get("recent_episode_scenes", [])
    new_anime = result.get("new_trending_anime", [])
    print(f"Scenes from recent episodes: {len(recent)}")
    for sc in recent:
        print(f"  + {sc['slug']}: {sc['hook']}")
    print(f"New trending anime added: {len(new_anime)}")
    for sc in new_anime:
        print(f"  + {sc['slug']}: {sc['hook']}")
    if not recent and not new_anime:
        print("  Nothing new discovered")
    print()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = discover_all(limit_per_source=5)
    print_discovery_report(result)
