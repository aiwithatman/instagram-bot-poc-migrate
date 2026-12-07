"""BEST REEL PIPELINE — One absolute banger reel per day.

Picks THE single best scene from scene_pool.py using strict quality criteria:
  - Trending anime ONLY
  - Info/educational captions (proven winner, no "Do You Remember")
  - 30-45s duration
  - Cinematic/epic categories preferred
  - English dubbed, known-good sources
  - Captions optimized for followers + engagement

Only 1 reel per day. Quality over quantity.
Must be absolutely engaging — content worth following for.

Usage:
    .\.venv\Scripts\python.exe scripts\publish_best_reel.py [--dry-run] [--scene SLUG]
"""

from __future__ import annotations

import json
import logging
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

if hasattr(sys.stdout, 'buffer'):
    sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', buffering=1, closefd=False, errors='replace')

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))

BEST_LOG = ROOT / "output" / "best_reel_log.json"
PERFORMANCE_CHECKPOINT = ROOT / "output" / "best_reel_checkpoint.json"

MIN_DURATION_S = 28
MAX_DURATION_S = 45
IDEAL_DURATION_S = (30, 40)


def _normalize_title(t: str) -> str:
    """Normalize for matching — strip punctuation, collapse whitespace."""
    t = t.upper()
    t = re.sub(r'[^A-Z0-9\s]', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t


def _load_used_slugs() -> set[str]:
    """Load used slugs from ALL sources with aggressive dedup."""
    slugs = set()
    from src.scene_pool import SCENES

    # Own best-reel log
    if BEST_LOG.exists():
        try:
            data = json.loads(BEST_LOG.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for entry in data:
                    s = entry.get("slug", "") or ""
                    if s:
                        slugs.add(s)
        except Exception:
            pass

    # Collect all published caption fingerprints from reel_log + post_history
    published_captions: list[str] = []

    reel_log_path = ROOT / "output" / "reel_log.json"
    if reel_log_path.exists():
        try:
            data = json.loads(reel_log_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for entry in data:
                    s = entry.get("slug", "") or ""
                    if s:
                        slugs.add(s)
                    cap = _normalize_title(entry.get("caption_preview", "") or "")
                    if cap and len(cap) > 30:
                        published_captions.append(cap)
        except Exception:
            pass

    # Post history (jsonl)
    post_hist = ROOT / "data" / "post_history.jsonl"
    if post_hist.exists():
        try:
            for line in post_hist.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                ph = json.loads(line)
                cap = _normalize_title(ph.get("caption", "") or "")
                if cap and len(cap) > 30:
                    published_captions.append(cap)
        except Exception:
            pass

    # Check every scene against all published captions
    for slug, scene in SCENES.items():
        sc_title = _normalize_title(getattr(scene, "text_overlay", "") or "")
        sc_cap = _normalize_title(getattr(scene, "caption", "") or "")
        sc_search = (getattr(scene, "search_query", "") or "").lower()

        for pub_cap in published_captions:
            # Title match (lenient)
            if sc_title and len(sc_title) > 10:
                if sc_title in pub_cap or pub_cap in sc_title:
                    slugs.add(slug)
                    break
            # Caption fingerprint (first 60 chars)
            if sc_cap and len(sc_cap) > 30:
                fp = sc_cap[:60]
                if fp in pub_cap or pub_cap[:60] in sc_cap:
                    slugs.add(slug)
                    break
            # Search query in caption
            if sc_search and len(sc_search) > 15:
                keywords = sc_search.split()[:3]
                if all(k in pub_cap for k in keywords):
                    slugs.add(slug)
                    break

    return slugs


ALWAYS_TRENDING = {
    "hunter x hunter", "demon slayer", "code geass", "fullmetal alchemist",
    "naruto shippuden", "naruto", "dragon ball z", "dragon ball super",
    "attack on titan", "death note", "steins;gate", "cowboy bebop",
    "vinland saga",
}


def _load_trending_anime() -> list[str]:
    p = ROOT / "data" / "trending_anime_cache.json"
    if p.exists():
        try:
            return [t.lower() for t in json.loads(p.read_text(encoding="utf-8")).get("trending", [])]
        except Exception:
            pass
    return []


def _is_trending(anime: str, trending: list[str]) -> bool:
    al = anime.lower()
    if any(t in al or al in t for t in trending):
        return True
    return any(always in al or al in always for always in ALWAYS_TRENDING)


def _caption_quality(caption: str) -> int:
    """Score how engaging a caption is for driving followers."""
    if not caption:
        return -100
    upper = caption.upper()
    score = 0

    # Info style (proven winner)
    if " \u2014 " in caption or " \u2013 " in caption:
        score += 50
    if "?" not in caption:
        score += 20

    # Word count sweet spot (30-55 words = substantive but not verbose)
    wc = len(caption.split())
    if 30 <= wc <= 55:
        score += 30
    elif wc >= 20:
        score += 10
    else:
        score -= 20

    # Engagement hooks that drive follows
    follow_hooks = ["follow", "save", "share", "drop your", "tag", "comment"]
    if any(h in caption.lower() for h in follow_hooks):
        score += 15

    # Penalties
    if "DO YOU REMEMBER" in upper:
        score -= 200
    if "iykyk" in caption.lower():
        score -= 50
    if len([c for c in caption if c == "?"]) > 1:
        score -= 20

    return score


def _score_best_scene(slug: str, scene, trending: list[str], used: set[str]) -> int:
    score = 0

    if slug in used:
        return -999

    if not _is_trending(scene.anime, trending):
        return -999  # ONLY trending anime for best reel

    # Duration
    d = getattr(scene, "duration_s", 15)
    if IDEAL_DURATION_S[0] <= d <= IDEAL_DURATION_S[1]:
        score += 40
    elif MIN_DURATION_S <= d <= MAX_DURATION_S:
        score += 20
    else:
        score -= 30

    # Caption quality
    cap = getattr(scene, "caption", "")
    score += _caption_quality(cap)

    # Category
    cat = getattr(scene, "category", "misc").lower()
    if cat in ("power_up", "fight", "reveal"):
        score += 20
    elif cat in ("sad", "thriller"):
        score += 10
    elif cat == "comedy":
        score -= 10

    # Known good source
    if getattr(scene, "url_override", None):
        score += 20

    # Clip segments = more engaging
    if getattr(scene, "clip_segments", None):
        score += 15

    score += random.randint(-3, 3)
    return score


def pick_best_reel() -> tuple[str, "Scene", int] | None:
    from src.scene_pool import SCENES
    trending = _load_trending_anime()
    used = _load_used_slugs()

    scored = [(slug, scene, _score_best_scene(slug, scene, trending, used)) for slug, scene in SCENES.items()]
    scored.sort(key=lambda x: x[2], reverse=True)

    if not scored or scored[0][2] < 50:
        print("  No scene meets the best-reel quality threshold")
        return None

    return scored[0]


def _run_publish(slug: str) -> str:
    """Publish and return media_id (empty string on failure)."""
    from src.media.music import BRAZILIAN_HOOK_QUERIES
    from src.scene_pool import SCENES

    python = str(ROOT / ".venv" / "Scripts" / "python.exe")
    script = str(ROOT / "scripts" / "publish_scene_reel.py")

    # Pick a Brazilian hook music query based on the scene's anime
    scene = SCENES.get(slug)
    preset = ""
    music_query = ""
    if scene:
        preset = scene.anime.lower().replace(" ", "_").replace("!!", "")
        music_query = BRAZILIAN_HOOK_QUERIES.get(preset, "")

    cmd = [python, script, slug, "--skip-verification"]
    if preset in BRAZILIAN_HOOK_QUERIES:
        cmd += ["--music-preset", preset]
    elif music_query:
        cmd += ["--music", music_query]
    print(f"  Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print(result.stderr[-500:])
    if result.returncode != 0:
        return ""
    # Extract media_id from stdout
    for line in result.stdout.splitlines():
        m = re.search(r'media_id=(\d+)', line)
        if m:
            return m.group(1)
    return ""


def _log_best_reel(slug: str, scene, media_id: str = "") -> None:
    entry = {
        "media_id": media_id,
        "slug": slug,
        "anime": scene.anime,
        "title": getattr(scene, "text_overlay", slug),
        "caption_preview": (getattr(scene, "caption", "") or "")[:120],
        "duration_s": getattr(scene, "duration_s", 0),
        "category": getattr(scene, "category", "misc"),
        "published_at": datetime.now(IST).isoformat(),
    }
    existing = []
    if BEST_LOG.exists():
        try:
            existing = json.loads(BEST_LOG.read_text(encoding="utf-8"))
            if not isinstance(existing, list):
                existing = []
        except Exception:
            existing = []
    existing.append(entry)
    BEST_LOG.parent.mkdir(parents=True, exist_ok=True)
    BEST_LOG.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")


def _save_checkpoint(slug: str, scene, media_id: str = "") -> None:
    """Save a checkpoint with the reel's initial stats so we can check performance tomorrow."""
    checkpoint = {
        "media_id": media_id,
        "slug": slug,
        "anime": scene.anime,
        "title": getattr(scene, "text_overlay", slug),
        "caption": (getattr(scene, "caption", "") or "")[:200],
        "duration_s": getattr(scene, "duration_s", 0),
        "category": getattr(scene, "category", "misc"),
        "published_at": datetime.now(IST).isoformat(),
        "check_at": (datetime.now(IST) + timedelta(hours=24)).isoformat(),
        "initial_metrics": {
            "likes": 0,
            "reach": 0,
            "views": 0,
            "saves": 0,
            "shares": 0,
        },
        "notes": "BEST REEL — Check performance after 24h. Compare with avg (100-150 views, 0-5 likes). Target: 1000+ views, 20+ likes."
    }
    PERFORMANCE_CHECKPOINT.parent.mkdir(parents=True, exist_ok=True)
    PERFORMANCE_CHECKPOINT.write_text(json.dumps(checkpoint, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n  [CHECKPOINT] Saved to {PERFORMANCE_CHECKPOINT.name}")
    print(f"  Check at: {checkpoint['check_at']}")
    print(f"  Target: 1000+ views, 20+ likes (baseline: 100-150 views)")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = set(a for a in sys.argv[1:] if a.startswith("--"))

    dry_run = "--dry-run" in flags
    specific_slug = ""
    for f in flags:
        if f.startswith("--scene="):
            specific_slug = f.split("=", 1)[1]
    if args and not specific_slug:
        specific_slug = args[0]

    from src.scene_pool import SCENES

    if specific_slug:
        if specific_slug not in SCENES:
            print(f"  Scene '{specific_slug}' not found in scene_pool")
            return 1
        pick = (specific_slug, SCENES[specific_slug], 100)
    else:
        pick = pick_best_reel()

    if not pick:
        print("  No reel qualifies for best-reel pipeline")
        return 0

    slug, scene, score = pick

    print(f"\n{'='*60}")
    print(f"  BEST REEL — Today's pick")
    print(f"{'='*60}")
    print(f"  Score:   {score}")
    print(f"  Slug:    {slug}")
    print(f"  Anime:   {scene.anime}")
    print(f"  Title:   {getattr(scene, 'text_overlay', slug)}")
    print(f"  Duration: {getattr(scene, 'duration_s', '?')}s")
    print(f"  Category: {getattr(scene, 'category', 'misc')}")
    print(f"  Caption: {(getattr(scene, 'caption', '') or '')[:100]}...")

    if dry_run:
        print(f"\n  [DRY-RUN] Would publish")
        return 0

    print(f"\n  Publishing...")
    media_id = _run_publish(slug)
    if not media_id:
        print(f"  [FAIL] Publish failed or media_id not found")
        return 1

    _log_best_reel(slug, scene, media_id=media_id)
    _save_checkpoint(slug, scene, media_id=media_id)
    print(f"\n[v] Best reel published: {slug}")
    print(f"  Check performance tomorrow at output/best_reel_checkpoint.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
