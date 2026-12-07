"""Auto-discover trending anime scenes — download clips, register dynamic scenes."""
from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

from src.content.anilist import fetch_trending_anime
from src.scene_pool import SCENES, Scene

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
AUTO_REGISTRY = ROOT / "data" / "auto_scenes.json"
OUTPUT = ROOT / "output"

AUTO_SCENES: dict[str, Scene] = {}


def _load_registry() -> dict[str, Any]:
    if AUTO_REGISTRY.exists():
        return json.loads(AUTO_REGISTRY.read_text(encoding="utf-8"))
    return {}


def _save_registry(data: dict[str, Any]) -> None:
    AUTO_REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    AUTO_REGISTRY.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _load_auto_scenes():
    """Populate AUTO_SCENES from registry on import."""
    reg = _load_registry()
    for slug, entry in reg.items():
        AUTO_SCENES[slug] = Scene(
            slug=slug,
            anime=entry["anime"],
            search_query=entry.get("search_query", ""),
            trim_start_s=entry.get("trim_start_s", 30),
            duration_s=entry.get("duration_s", 35),
            text_overlay=entry.get("text_overlay", entry["anime"].upper()),
            caption=entry.get("caption", f"{entry['anime']} — trending now!\n\n#anime #reels"),
            hashtags=entry.get("hashtags", "#anime #reels"),
            notes=f"Auto-discovered: {entry.get('discovered_at', 'unknown')}",
            url_override=entry.get("url_override"),
        )


def _anime_title_key(title: str) -> str:
    """Normalize anime title for comparison."""
    t = title.lower().strip()
    # Remove season/episode info
    t = re.sub(r"\s+\d+(st|nd|rd|th)?\s*(season|cour|part|year)", "", t)
    t = re.sub(r"\s+\d+$", "", t)
    return t.strip()


def _check_already_covered(anime_title: str) -> bool:
    """Check if this EXACT anime title already has an auto-discovered scene.
    
    Only blocks exact title matches (after normalization) against
    the auto-scene registry. Manual scenes do NOT block re-discovery
    so mainstream shows can get fresh auto scenes.
    """
    key = _anime_title_key(anime_title)
    for slug in AUTO_SCENES:
        entry = AUTO_SCENES[slug]
        ek = _anime_title_key(entry.anime)
        if key == ek:
            return True
    return False


_SEARCH_TEMPLATES = [
    "{base} english dub scene clip",
    "{base} english dub episode clip",
    "{base} english dubbed scene",
    "{base} english dub best scene",
    "{base} english dub fight scene",
    "{base} english dub emotional scene",
    "{base} english dub power up scene",
    "{base} english dub funny scene",
    "{base} english dub action scene",
    "{base} english dub dramatic scene",
]

_CAPTION_HOOKS = [
    "This {anime} scene is PEAK",
    "The EXACT moment {anime} went crazy",
    "Still can't get over this {anime} scene...",
    "Wait for it... {anime} goes insane",
    "They didn't have to go this hard",
    "Top 5 {anime} moments of all time?",
    "{anime} was on another level here",
    "The animation in {anime} is insane",
    "This {anime} fight lives rent free in my head",
    "That one {anime} scene that broke the internet",
    "Everyone talking about this {anime} moment",
    "The way {anime} handled this scene was perfect",
    "Unpopular opinion: this is {anime}'s best scene",
    "Still thinking about this {anime} scene weeks later",
    "This {anime} moment had me screaming at my screen",
    "Can we talk about this {anime} scene for a sec",
    "{anime} really said 'watch this' and delivered",
    "This is why {anime} is goated",
]

def _build_search_query(anime_title: str) -> str:
    """Build a YouTube search query for this anime, rotating templates."""
    base = anime_title.lower()
    base = re.sub(r"\s+\d+(st|nd|rd|th)?\s*(season|cour|part|year).*$", "", base).strip()
    import random
    template = random.choice(_SEARCH_TEMPLATES)
    return template.format(base=base)


def _build_caption(anime_title: str) -> str:
    """Generate a punchy caption that hooks viewers — not generic 'X is TRENDING'."""
    import random
    hook = random.choice(_CAPTION_HOOKS).format(anime=anime_title)
    tag = anime_title.lower().replace(" ", "").replace(":", "").replace("-", "")[:20]

    cta = random.choice([
        f"Which scene from {anime_title} is YOUR favorite? Drop it below! 👇",
        f"Rate this {anime_title} scene from 1-10 in the comments 🔥",
        f"What's your take on {anime_title}? Let's discuss 👇",
    ])

    tags = random.choice([
        f"#{tag} #anime #reels #animeedit #animeindia #shonen",
        f"#{tag} #anime #reels #edit #animecommunity",
        f"#{tag} #anime #reels #animeedit #otaku",
    ])

    return f"""{hook}

{cta}

{tags}

- Anime News Daily"""


def _search_and_download(scene: Scene) -> Path | None:
    """Download a clip from YouTube for this scene. Returns path or None."""
    try:
        import yt_dlp
        from yt_dlp.utils import MaxDownloadsReached
    except ImportError:
        logger.error("yt-dlp not installed")
        return None

    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    if scene.url_override:
        url = scene.url_override
        opts_extra: dict = {}
    else:
        url = f"ytsearch:{scene.search_query}"
        opts_extra = {
            "match_title": r"(?i)^(?!.*\b(AMV|reaction|review|discussion|analysis|explained|ranking|top\s*\d+|opening|ending|compilation|highlights|all\s*scenes|every\s*scene|vs\.?|tribute|edit|fan[\s-]?made|parody|mashup)\b)",
        }

    outtmpl = str(OUTPUT / f"{scene.slug}_raw.%(ext)s")

    # Skip download if file already exists
    existing = list(OUTPUT.glob(f"{scene.slug}_raw.*"))
    if existing:
        logger.info("Raw file already exists: %s", existing[0].name)
        return existing[0]

    ydl_opts = {
        "outtmpl": outtmpl,
        "max_downloads": 1,
        "max_filesize": 50_000_000,  # skip full episodes — clips only
        "format": "best",
        "quiet": True,
        "no_warnings": True,
        "extractor_args": {"youtube": {"player_client": ["android"]}},
        "ffmpeg_location": ffmpeg,
        **opts_extra,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
            entry = info if info.get("requested_downloads") else info["entries"][0]
        except MaxDownloadsReached:
            pass
        except Exception as exc:
            logger.warning("yt-dlp failed for %s: %s", scene.slug, exc)
            return None
        for p in OUTPUT.glob(f"{scene.slug}_raw.*"):
            if p.suffix == ".mp4":
                logger.info("Downloaded: %s (%d KB)", p.name, p.stat().st_size // 1024)
                return p
        logger.warning("No MP4 found for %s", scene.slug)
        return None


def discover_new_scenes(limit: int = 5) -> list[Scene]:
    """Fetch trending + recent episode anime, find ones without scenes, download clips, register.

    Returns list of newly registered Scene objects.
    """
    # Combine trending and recently aired for more variety
    trending = fetch_trending_anime(limit=30)
    try:
        recent = fetch_trending_recent_episodes(limit=20)
        trending.extend(recent)
    except Exception:
        pass
    new_scenes: list[Scene] = []
    registry = _load_registry()

    # Minimum popularity to avoid truly obscure shows that have no dub clips
    MIN_POPULARITY = 15000

    count = 0
    seen_titles: set[str] = set()
    for t in trending:
        if count >= limit:
            break

        title = t["title"]
        pop = t.get("popularity", 0)
        if pop < MIN_POPULARITY:
            logger.debug("Too obscure (pop=%s): %s", pop, title)
            continue
        if _check_already_covered(title):
            logger.debug("Already covered: %s", title)
            continue
        # Avoid same anime appearing twice across different seasons/entries
        title_key = _anime_title_key(title)
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)

        # Check if already in registry
        slug = _title_to_slug(title)
        if slug in registry:
            logger.info("Already discovered: %s (%s)", title, slug)
            continue

        logger.info("New trending anime: %s (pop=%s)", title, t["popularity"])

        # Build scene
        search_q = _build_search_query(title)
        scene = Scene(
            slug=slug,
            anime=title[:60],
            search_query=search_q,
            trim_start_s=30,
            duration_s=35,
            text_overlay=title.upper()[:60],
            caption=_build_caption(title),
            hashtags=f"#anime #reels #trending",
            notes=f"Auto-discovered from AniList trending (pop={t['popularity']})",
        )

        # Download
        raw_path = _search_and_download(scene)
        if raw_path is None:
            logger.warning("Skipping %s — download failed", title)
            continue

        # Register + persist immediately
        registry[slug] = {
            "slug": slug,
            "anime": scene.anime,
            "search_query": scene.search_query,
            "trim_start_s": scene.trim_start_s,
            "duration_s": scene.duration_s,
            "text_overlay": scene.text_overlay,
            "caption": scene.caption,
            "hashtags": scene.hashtags,
            "discovered_at": str(t["id"]),
        }
        AUTO_SCENES[slug] = scene
        _save_registry(registry)
        new_scenes.append(scene)
        count += 1
        logger.info("Registered auto scene: %s (%s)", slug, title)

    if not new_scenes:
        logger.info("No new auto scenes discovered")

    return new_scenes


def _title_to_slug(title: str) -> str:
    """Convert anime title to a URL-safe slug."""
    s = title.lower().strip()
    s = re.sub(r"[^a-z0-9\s]", "", s)
    s = re.sub(r"\s+", "_", s).strip("_")
    s = re.sub(r"season\s*\d+.*$", "", s).strip("_")
    s = re.sub(r"cour\s*\d+.*$", "", s).strip("_")
    s = re.sub(r"part\s*\d+.*$", "", s).strip("_")
    s = s[:40].strip("_")
    return f"auto_{s}" if s else f"auto_{hash(title) % 10000}"


# Load auto scenes on import
_load_auto_scenes()
