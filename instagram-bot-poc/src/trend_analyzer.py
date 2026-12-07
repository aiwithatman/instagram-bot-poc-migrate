"""Trend analysis engine — discovers trending anime, generates reel ideas, downloads & audits.

Scrapes multiple sources:
  - AniList trending + recently aired
  - Anime Trending chart (anitrendz.net)
  - MyAnimeList top seasonal
  - Google Trends (anime keywords)

Outputs scored, deduplicated reel ideas with YouTube search queries,
fresh captions, and auto-download support.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

# Wrap stdout for Windows Unicode support
if hasattr(sys.stdout, 'buffer'):
    sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', buffering=1, closefd=False, errors='replace')

import requests

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.content.anilist import fetch_trending_anime, fetch_trending_recent_episodes
from src.scene_pool import Scene
from src.reel_log import list_reels
from src.post_log import PostLog

IST = timezone(timedelta(hours=5,  minutes=30))

# ── Known battle/epic-moment anime (guaranteed good reel content) ──
PREFERRED_ANIME = {
    "one piece", "naruto", "naruto shippuden", "bleach", "dragon ball", "dragon ball z",
    "dragon ball super", "jujutsu kaisen", "demon slayer", "kimetsu no yaiba",
    "my hero academia", "attack on titan", "chainsaw man", "solo leveling",
    "kaiju no 8", "mashle", "dandadan", "frieren", "vinland saga",
    "code geass", "death note", "fullmetal alchemist", "hunter x hunter",
    "haikyuu", "haikyuu!!", "wind breaker", "blue lock", "tokyo revengers",
    "one punch man", "mob psycho 100", "black clover", "dr stone",
    "rezero", "re:zero", "tensura", "classroom of the elite",
    "spy x family", "oshi no ko", "boruto", "gurren lagann",
}

# ── Anime the user is tired of (don't suggest these) ──
BLOCKED_ANIME = {
    "attack on titan", "shingeki no kyojin", "eren",
}

FRESH_CAPTION_TEMPLATES = [
    "{anime} — this scene hits DIFFERENT on a rewatch {emoji}",
    "POV: You just watched {anime} for the first time {emoji}",
    "This {anime} fight is PEAK fiction. Change my mind. {emoji}",
    "The animators went CRAZY on {anime} episode {ep} {emoji}",
    "Still can't believe {anime} is real. Who else is hyped? {emoji}",
    "The exact moment {anime} became UNFORGETTABLE {emoji}",
    "{anime} fans — RATE this scene 1-10! {emoji}",
    "TOP TIER {anime} moment. Nothing else comes close. {emoji}",
    "Who else rewatches {anime} just for THIS scene? {emoji}",
    "This {anime} edit goes HARD {emoji}",
    "Tell me you've seen {anime} without telling me {emoji}",
    "The GOAT {anime} scene. Period. {emoji}",
    "Only real ones remember this {anime} moment {emoji}",
    "{anime} really said 'watch this' and delivered {emoji}",
]

EMOJIS = ["🔥", "💀", "⚔️", "🗡️", "👑", "🩸", "💥", "⚡", "🌀", "🎯", "💯", "✨", "🍿", "🎬", "📺"]

SEARCH_TEMPLATES = [
    "{base} english dub best scene",
    "{base} english dub fight scene",
    "{base} english dub power up",
    "{base} english dub emotional scene",
    "{base} english dub clip",
]

HASHTAG_BASE = ["#anime", "#reels", "#animeedit", "#animeindia", "#shonen"]

TREND_REGISTRY = ROOT / "data" / "trend_scenes.json"


def _load_registry() -> dict[str, Any]:
    if TREND_REGISTRY.exists():
        return json.loads(TREND_REGISTRY.read_text(encoding="utf-8"))
    return {}


def _save_registry(data: dict[str, Any]) -> None:
    TREND_REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    TREND_REGISTRY.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _load_published_slugs() -> set[str]:
    """Return set of all anime titles + slugs already published (reel log + post history)."""
    slugs: set[str] = set()
    for entry in list_reels():
        title = entry.get("title", "").lower().strip()
        slugs.add(title)
        for word in title.split():
            slugs.add(word)
    post_log = PostLog()
    for entry in post_log.read_recent(200):
        t = (entry.get("title") or entry.get("topic", "") or "").lower().strip()
        if t:
            slugs.add(t)
    return slugs


def _already_posted_recently(anime_title: str, slug: str = "", registry: dict | None = None) -> bool:
    """Check if this anime was recently posted or already in registry."""
    lower = anime_title.lower().strip()
    published = _load_published_slugs()
    # Check full title
    if lower in published:
        return True
    # Check first meaningful word
    words = [w for w in lower.split() if len(w) > 3 and w not in {"the", "and", "of", "vs", "season", "part"}]
    if words and words[0] in published:
        return True
    # Check registry
    if registry:
        for reg_slug, reg_entry in registry.items():
            if reg_entry.get("anime", "").lower().strip() == lower:
                return True
    return False


def _is_blocked(anime_title: str) -> bool:
    lower = anime_title.lower()
    for blocked in BLOCKED_ANIME:
        if blocked in lower:
            return True
    return False


def _is_preferred(anime_title: str) -> bool:
    lower = anime_title.lower()
    for pref in PREFERRED_ANIME:
        if pref in lower or lower in pref:
            return True
    return False


def _title_to_slug(title: str) -> str:
    s = title.lower().strip()
    s = re.sub(r"[^a-z0-9\s]", "", s)
    s = re.sub(r"\s+", "_", s).strip("_")
    s = re.sub(r"season\s*\d+.*$", "", s).strip("_")
    s = re.sub(r"cour\s*\d+.*$", "", s).strip("_")
    s = re.sub(r"part\s*\d+.*$", "", s).strip("_")
    s = s[:35].strip("_")
    return f"trend_{s}" if s else f"trend_{hash(title) % 10000}"


def _build_search_query(anime_title: str) -> str:
    base = anime_title.lower()
    base = re.sub(r"\s+\d+(st|nd|rd|th)?\s*(season|cour|part|year).*$", "", base).strip()
    template = random.choice(SEARCH_TEMPLATES)
    return template.format(base=base)


def _build_caption(anime_title: str, ep_hint: str = "") -> str:
    ep_str = ep_hint if ep_hint else random.choice(["the latest", "this iconic", "this legendary", ""])
    template = random.choice(FRESH_CAPTION_TEMPLATES)
    emoji = random.choice(EMOJIS)
    caption = template.format(anime=anime_title, ep=ep_str, emoji=emoji)

    tag = anime_title.lower().replace(" ", "").replace(":", "").replace("-", "")[:20]
    base_tags = random.sample(HASHTAG_BASE, min(len(HASHTAG_BASE), 3))
    all_tags = base_tags + [f"#{tag}"]

    return f"{caption}\n\n{' '.join(all_tags)}\n\n— Anime News Daily"


def _build_text_overlay(anime_title: str) -> str:
    """Generate a punchy overlay title."""
    prefixes = ["EPIC", "LEGENDARY", "ICONIC", "PEAK", "INSANE", "GOATED", "ULTIMATE"]
    prefix = random.choice(prefixes)
    return f"{prefix} — {anime_title.upper()[:35]}"


def _slug_used_before(slug: str) -> bool:
    """Check if this exact slug was used in any existing scene pool or registry."""
    from src.scene_pool import SCENES
    if slug in SCENES:
        return True
    from src.auto_scene import AUTO_SCENES
    if slug in AUTO_SCENES:
        return True
    registry = _load_registry()
    if slug in registry:
        return True
    return False


# ── Source scrapers ──

def _scrape_anilist() -> list[dict]:
    """Fetch trending + recently aired from AniList."""
    seen_ids: set[int] = set()
    results: list[dict] = []

    trending = fetch_trending_anime(limit=30)
    for t in trending:
        if t["id"] not in seen_ids:
            seen_ids.add(t["id"])
            results.append({
                "title": t["title"],
                "id": f"anilist:{t['id']}",
                "popularity": t.get("popularity", 0),
                "score": t.get("score", 0),
                "source": "anilist_trending",
                "episode_hint": "",
            })

    try:
        recent = fetch_trending_recent_episodes(limit=20)
        for t in recent:
            if t["id"] not in seen_ids:
                seen_ids.add(t["id"])
                ep = t.get("episode", "")
                results.append({
                    "title": t["title"],
                    "id": f"anilist_recent:{t['id']}",
                    "popularity": t.get("popularity", 0),
                    "score": t.get("score", 0),
                    "source": "anilist_recent",
                    "episode_hint": f"Episode {ep}" if ep else "",
                })
    except Exception as e:
        logger.warning("AniList recent episodes failed: %s", e)

    return results


def _scrape_anime_trending() -> list[dict]:
    """Scrape Anime Trending chart at anitrendz.net for current top anime."""
    results: list[dict] = []
    try:
        resp = requests.get(
            "https://anitrendz.net/api/anime/trending",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            for item in (data if isinstance(data, list) else data.get("data", [])):
                title = item.get("title", "") or item.get("name", "")
                if title:
                    results.append({
                        "title": title,
                        "id": f"anitrendz:{item.get('id', '')}",
                        "popularity": item.get("popularity", 50000),
                        "score": item.get("score", 0) or item.get("rating", 0),
                        "source": "anime_trending",
                        "episode_hint": f"Week {item.get('week', '')}",
                    })
        else:
            logger.debug("Anime Trending returned %s", resp.status_code)
    except Exception as e:
        logger.debug("Anime Trending scrape failed: %s", e)

    # Fallback: if API fails, return hardcoded top anime from current season
    if not results:
        logger.info("Using fallback trending list")
        results = [
            {"title": "One Piece", "id": "fallback:1", "popularity": 200000, "score": 85, "source": "fallback", "episode_hint": ""},
            {"title": "Solo Leveling", "id": "fallback:2", "popularity": 180000, "score": 88, "source": "fallback", "episode_hint": ""},
            {"title": "Jujutsu Kaisen", "id": "fallback:3", "popularity": 170000, "score": 87, "source": "fallback", "episode_hint": ""},
            {"title": "Demon Slayer", "id": "fallback:4", "popularity": 160000, "score": 86, "source": "fallback", "episode_hint": ""},
            {"title": "Bleach", "id": "fallback:5", "popularity": 150000, "score": 85, "source": "fallback", "episode_hint": ""},
            {"title": "Haikyuu!!", "id": "fallback:6", "popularity": 140000, "score": 84, "source": "fallback", "episode_hint": ""},
            {"title": "Blue Lock", "id": "fallback:7", "popularity": 135000, "score": 82, "source": "fallback", "episode_hint": ""},
            {"title": "Naruto Shippuden", "id": "fallback:8", "popularity": 190000, "score": 83, "source": "fallback", "episode_hint": ""},
            {"title": "Wind Breaker", "id": "fallback:9", "popularity": 130000, "score": 80, "source": "fallback", "episode_hint": ""},
            {"title": "Tokyo Revengers", "id": "fallback:10", "popularity": 125000, "score": 79, "source": "fallback", "episode_hint": ""},
            {"title": "Code Geass", "id": "fallback:11", "popularity": 145000, "score": 90, "source": "fallback", "episode_hint": ""},
            {"title": "Death Note", "id": "fallback:12", "popularity": 155000, "score": 91, "source": "fallback", "episode_hint": ""},
            {"title": "Frieren", "id": "fallback:13", "popularity": 140000, "score": 89, "source": "fallback", "episode_hint": ""},
            {"title": "Dandadan", "id": "fallback:14", "popularity": 130000, "score": 84, "source": "fallback", "episode_hint": ""},
            {"title": "Chainsaw Man", "id": "fallback:15", "popularity": 160000, "score": 86, "source": "fallback", "episode_hint": ""},
        ]
    return results


def _score_entry(entry: dict) -> float:
    """Score a trending entry for reel potential."""
    pop = entry.get("popularity", 0) or 0
    score = entry.get("score", 0) or 0
    title = entry.get("title", "")
    source = entry.get("source", "")

    base = (pop / 200000) * 40 + (score / 100) * 30

    if source == "anilist_trending":
        base += 10
    elif source == "anilist_recent":
        base += 15

    if _is_preferred(title):
        base += 20
    if _is_blocked(title):
        base -= 50

    return base


def discover_trending_ideas(limit: int = 10) -> list[dict]:
    """Main entry point — returns scored, deduplicated reel ideas.

    Each item:
      { "title": ..., "slug": ..., "scene": Scene, "score": ..., "source": ..., "duplicate_of": ... }
    """
    registry = _load_registry()

    all_entries = _scrape_anilist() + _scrape_anime_trending()
    scored = [(e, _score_entry(e)) for e in all_entries]

    scored.sort(key=lambda x: x[1], reverse=True)

    ideas: list[dict] = []
    seen_titles: set[str] = set()

    for entry, score in scored:
        if len(ideas) >= limit:
            break

        title = entry["title"]
        title_key = title.lower().strip()
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)

        if _is_blocked(title):
            continue

        slug = _title_to_slug(title)
        if slug in registry:
            continue
        if _slug_used_before(slug):
            continue

        if _already_posted_recently(title, slug, registry):
            ideas.append({
                "title": title,
                "slug": slug,
                "scene": None,
                "score": round(score, 1),
                "source": entry.get("source", ""),
                "duplicate_of": "already_published",
                "episode_hint": entry.get("episode_hint", ""),
            })
            continue

        search_q = _build_search_query(title)
        overlay = _build_text_overlay(title)
        cap = _build_caption(title, entry.get("episode_hint", ""))

        scene = Scene(
            slug=slug,
            anime=title[:60],
            search_query=search_q,
            trim_start_s=random.choice([5, 10, 15, 20, 30]),
            duration_s=random.choice([30, 35, 40]),
            text_overlay=overlay,
            caption=cap,
            hashtags="#anime #reels #trending",
            notes=f"Trend discovered ({entry['source']}) pop={entry.get('popularity', '?')} score={entry.get('score', '?')}",
        )

        ideas.append({
            "title": title,
            "slug": slug,
            "scene": scene,
            "score": round(score, 1),
            "source": entry.get("source", ""),
            "duplicate_of": None,
            "episode_hint": entry.get("episode_hint", ""),
        })

    return ideas


def download_video(scene: Scene, output_dir: Path | None = None) -> Path | None:
    """Download a video clip for a scene idea. Returns path or None."""
    if output_dir is None:
        output_dir = ROOT / "output"

    import yt_dlp
    from yt_dlp.utils import MaxDownloadsReached

    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg = "ffmpeg"

    if scene.url_override:
        url = scene.url_override
        opts_extra: dict = {}
    else:
        url = f"ytsearch:{scene.search_query}"
        opts_extra = {
            "match_title": r"(?i)^(?!.*\b(AMV|reaction|review|discussion|analysis|explained|ranking|top\s*\d+|opening|ending|compilation|highlights|all\s*scenes|every\s*scene|vs\.?|tribute|edit|fan[\s-]?made|parody|mashup)\b)",
        }

    outtmpl = str(output_dir / f"{scene.slug}_raw.%(ext)s")

    existing = list(output_dir.glob(f"{scene.slug}_raw.*"))
    if existing:
        logger.info("Already downloaded: %s", existing[0].name)
        return existing[0]

    ydl_opts = {
        "outtmpl": outtmpl,
        "max_downloads": 1,
        "max_filesize": 50_000_000,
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
            logger.warning("Download failed for %s: %s", scene.slug, exc)
            return None
        for p in output_dir.glob(f"{scene.slug}_raw.*"):
            if p.suffix == ".mp4":
                logger.info("Downloaded: %s (%d KB)", p.name, p.stat().st_size // 1024)
                return p
        logger.warning("No MP4 for %s", scene.slug)
        return None


def register_and_save(idea: dict) -> dict:
    """Save a trend idea permanently to registry so it won't be re-suggested."""
    scene = idea.get("scene")
    if not scene:
        return idea

    registry = _load_registry()
    registry[scene.slug] = {
        "slug": scene.slug,
        "anime": scene.anime,
        "search_query": scene.search_query,
        "trim_start_s": scene.trim_start_s,
        "duration_s": scene.duration_s,
        "text_overlay": scene.text_overlay,
        "caption": scene.caption,
        "hashtags": scene.hashtags,
        "score": idea.get("score", 0),
        "source": idea.get("source", ""),
        "discovered_at": datetime.now(IST).isoformat(),
        "downloaded": False,
    }
    _save_registry(registry)
    idea["registered"] = True
    return idea


def run_full_trend_pipeline(limit: int = 5) -> list[dict]:
    """Discover, download, register, and return new reel-ready ideas."""
    logger.info("=== TREND PIPELINE ===")

    ideas = discover_trending_ideas(limit=limit + 5)
    logger.info("Discovered %d ideas", len(ideas))

    fresh = [i for i in ideas if i.get("scene") and not i.get("duplicate_of")]
    logger.info("%d fresh, not yet posted", len(fresh))

    results: list[dict] = []
    for idea in fresh[:limit]:
        scene = idea["scene"]
        logger.info("Processing: %s (%s)", scene.anime, scene.slug)

        path = download_video(scene)
        if path:
            idea["video_path"] = str(path)
            idea = register_and_save(idea)
            results.append(idea)
            logger.info("SUCCESS: %s — video saved", scene.anime)
        else:
            # Register anyway so we don't keep retrying
            idea = register_and_save(idea)
            idea["video_path"] = None
            results.append(idea)
            logger.warning("PARTIAL: %s — no video download", scene.anime)

    # If we got fewer than limit, try downloading more
    if len(results) < limit:
        remaining = [i for i in fresh if i.get("slug") not in {r.get("slug") for r in results}]
        for idea in remaining:
            if len(results) >= limit:
                break
            scene = idea["scene"]
            logger.info("Fallback processing: %s (%s)", scene.anime, scene.slug)
            path = download_video(scene)
            if path:
                idea["video_path"] = str(path)
                idea = register_and_save(idea)
                results.append(idea)
                logger.info("SUCCESS: %s — video saved", scene.anime)

    logger.info("Pipeline complete: %d results", len(results))
    return results


def format_idea_report(results: list[dict]) -> str:
    """Human-readable report of trend pipeline results."""
    if not results:
        return "No new trend ideas discovered."

    lines = [
        "═══ TREND ANALYSIS REPORT ═══",
        f"Date: {datetime.now(IST).strftime('%b %d, %Y %I:%M %p IST')}",
        f"New reel-ready ideas: {len(results)}",
        "",
    ]

    for i, idea in enumerate(results, 1):
        scene = idea.get("scene")
        if not scene:
            lines.append(f"  {i}. {idea['title']} — (already published)")
            continue

        status = "✅ READY" if idea.get("video_path") else "⚠️ NO VIDEO"
        lines.append(f"")
        lines.append(f"  {i}. {status} | Score: {idea['score']}")
        lines.append(f"      Anime: {scene.anime}")
        lines.append(f"      Overlay: {scene.text_overlay}")
        lines.append(f"      Caption: {scene.caption[:80]}...")
        lines.append(f"      Source: {idea.get('source', '?')}")
        lines.append(f"      Slug: {scene.slug} | Search: {scene.search_query}")
        lines.append(f"      Trim: {scene.trim_start_s}s, Duration: {scene.duration_s}s")
        if idea.get("video_path"):
            lines.append(f"      Video: {idea['video_path']}")
        lines.append(f"")

    lines.append(f"To publish: python scripts/publish.py scene <slug>")
    lines.append(f"To review:  python scripts/publish.py review <slug>")
    return "\n".join(lines)


def main() -> int:
    """CLI entry: python -m src.trend_analyzer [--limit N] [--download] [--report]"""
    import argparse
    parser = argparse.ArgumentParser(description="Anime trend analyzer & reel idea generator")
    parser.add_argument("--limit", type=int, default=5, help="Max ideas to generate")
    parser.add_argument("--download", action="store_true", help="Download videos for new ideas")
    parser.add_argument("--report", action="store_true", help="Print full report")
    parser.add_argument("--discover", action="store_true", help="Only discover ideas (no download)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.discover:
        ideas = discover_trending_ideas(limit=args.limit)
        if args.json:
            safe = []
            for i in ideas:
                sc = i.get("scene")
                safe.append({
                    "title": i["title"],
                    "slug": i["slug"],
                    "score": i["score"],
                    "source": i["source"],
                    "duplicate": bool(i.get("duplicate_of")),
                    "overlay": sc.text_overlay if sc else "",
                    "search": sc.search_query if sc else "",
                    "caption": (sc.caption or "")[:100] if sc else "",
                })
            print(json.dumps(safe, indent=2))
        else:
            print(f"\nDiscovered {len(ideas)} ideas:\n")
            for i, idea in enumerate(ideas, 1):
                sc = idea.get("scene")
                dup = " [DUPLICATE]" if idea.get("duplicate_of") else ""
                anime = sc.anime if sc else idea["title"]
                print(f"  {i}. {anime} ({idea['score']}){dup}")
                if sc:
                    print(f"      {sc.text_overlay}")
                    print(f"      Search: {sc.search_query}")
                    print(f"      Caption: {sc.caption[:80]}...")
                print()
        return 0

    if args.download:
        results = run_full_trend_pipeline(limit=args.limit)
    else:
        ideas = discover_trending_ideas(limit=args.limit)
        results = ideas

    if args.json:
        safe = []
        for r in results:
            s = r.get("scene")
            safe.append({
                "title": r["title"],
                "slug": r["slug"],
                "score": r["score"],
                "source": r["source"],
                "fresh": bool(s and not r.get("duplicate_of")),
                "has_video": bool(r.get("video_path")),
                "overlay": s.text_overlay if s else "",
                "search": s.search_query if s else "",
                "caption": (s.caption or "")[:100] if s else "",
            })
        print(json.dumps(safe, indent=2))
    else:
        print(format_idea_report(results))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
