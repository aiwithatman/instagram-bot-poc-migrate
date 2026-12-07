"""Content planner — researches trending anime, picks best scenes, produces daily plan.

Flow:
  1. Auto-discover new scenes from recently aired episodes (src/discover_scenes.py)
  2. Load curated popular_scenes database (52+ anime, 170+ scenes)
  3. Load trending anime from AniList cache
  4. Check used slugs across all logs (NEVER reuse)
  5. Pick N scenes per slot from trending anime (fallback to full pool)
  6. Save daily plan -> output/daily_plan.json
"""
from __future__ import annotations

import json
import logging
import random
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
POPULAR_SCENES_PATH = ROOT / "data" / "popular_scenes.json"
TRENDING_CACHE_PATH = ROOT / "data" / "trending_anime_cache.json"
DAILY_PLAN_PATH = ROOT / "output" / "daily_plan.json"
DISCOVERED_PATH = ROOT / "data" / "auto_discovered_scenes.json"

SLOT_REEL_COUNTS = {"morning": 2, "afternoon": 2, "evening": 3, "late": 1}


def load_popular_scenes() -> dict:
    if POPULAR_SCENES_PATH.exists():
        return json.loads(POPULAR_SCENES_PATH.read_text(encoding="utf-8"))
    return {}


def load_trending_anime() -> list[str]:
    if TRENDING_CACHE_PATH.exists():
        data = json.loads(TRENDING_CACHE_PATH.read_text(encoding="utf-8"))
        return [t.lower() for t in data.get("trending", [])]
    return []


def _normalize_for_dedup(text: str) -> str:
    """Normalize a scene title/slug for dedup — strips punctuation and variant noise."""
    import re
    t = (text or "").upper().strip()
    t = re.sub(r"[^\w]", " ", t, flags=re.UNICODE)
    t = re.sub(r"\s+", "_", t).strip("_")
    return t


def load_used_slugs() -> set[str]:
    """Collect every slug + normalized title ever posted, so nothing repeats.

    Also indexes every known scene by BOTH its slug and its hook/title so a scene
    that was previously posted under slug=None (legacy log entries) is still blocked.
    """
    used = set()
    for path in [ROOT / "output" / "batch_log.json", ROOT / "output" / "reel_log.json"]:
        if path.exists():
            try:
                log = json.loads(path.read_text(encoding="utf-8"))
                for entry in (log if isinstance(log, list) else []):
                    slug = entry.get("slug") or ""
                    if slug:
                        used.add(slug)
                        used.add(_normalize_for_dedup(slug))
                    title = (entry.get("title") or "").strip()
                    if title:
                        used.add(title.upper().replace(" ", "_"))
                        used.add(_normalize_for_dedup(title))
            except Exception:
                pass
    post_path = ROOT / "data" / "post_history.jsonl"
    if post_path.exists():
        try:
            for line in post_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                ph = json.loads(line)
                title = (ph.get("title") or "").strip()
                if title:
                    used.add(title.upper().replace(" ", "_"))
                    used.add(_normalize_for_dedup(title))
        except Exception:
            pass

    return used

def _scene_blocked(sc: dict, used: set) -> bool:
    """Check if a candidate scene matches anything in the used set (slug OR title OR hook)."""
    if sc.get("slug") in used:
        return True
    if _normalize_for_dedup(sc.get("slug", "")) in used:
        return True
    for key in ["title", "hook", "text_overlay"]:
        val = sc.get(key, "")
        if not val:
            continue
        if val.upper().replace(" ", "_") in used or _normalize_for_dedup(val) in used:
            return True
    return False


def _anime_matches_trending(anime_name: str, trending_lower: list[str]) -> bool:
    name_lower = anime_name.lower()
    for t in trending_lower:
        if t in name_lower or name_lower in t:
            return True
    return False


def run_auto_discovery() -> dict:
    """Run scene discovery from recently aired episodes and new trending anime."""
    try:
        from src.discover_scenes import discover_all
        result = discover_all(limit_per_source=3)
        discovered = []
        for key in ["recent_episode_scenes", "new_trending_anime"]:
            discovered.extend(result.get(key, []))
        if discovered:
            logger.info("Auto-discovered %d new scene(s)", len(discovered))
        return result
    except Exception as exc:
        logger.warning("Auto-discovery skipped: %s", exc)
        return {}


# Category priority per slot — ensures variety
SLOT_CATEGORY_ORDER = {
    "morning": ["reveal", "power_up", "fight", "comedy", "sad", "thriller", "meta", "misc"],
    "afternoon": ["fight", "power_up", "thriller", "reveal", "sad", "comedy", "meta", "misc"],
    "evening": ["fight", "power_up", "thriller", "reveal", "sad", "comedy", "meta", "misc"],
    "late": ["comedy", "sad", "misc", "thriller", "reveal", "power_up", "meta", "fight"],
}


def _candidates_by_category(
    scenes_dict: dict, used: set, picked_global: set, trending_lower: list[str],
) -> dict[str, list[dict]]:
    """Group unused scenes by category, with trending flag."""
    buckets: dict[str, list[dict]] = {}
    for anime, scenes in scenes_dict.items():
        is_trending = _anime_matches_trending(anime, trending_lower)
        for sc in scenes:
            if sc["slug"] in picked_global or _scene_blocked(sc, used):
                continue
            cat = sc.get("category", "misc")
            if cat not in buckets:
                buckets[cat] = []
            buckets[cat].append({**sc, "anime": anime, "_trending": is_trending})
    return buckets


def plan_daily_content() -> dict:
    popular = load_popular_scenes()
    trending = load_trending_anime()
    used = load_used_slugs()

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    slots_plan = {}
    picked_global: set[str] = set()

    for slot, count in SLOT_REEL_COUNTS.items():
        picks: list[dict] = []
        buckets = _candidates_by_category(popular, used, picked_global, trending)
        cat_order = SLOT_CATEGORY_ORDER.get(slot, list(buckets.keys()))

        # Round-robin through categories: pick ONE per category per cycle.
        # Trending candidates in each category get priority.
        now = datetime.now(timezone.utc).isoformat()
        used_in_slot: set[str] = set()
        # Separate trending vs rest per category for priority ordering
        trending_buckets: dict[str, list[dict]] = {}
        rest_buckets: dict[str, list[dict]] = {}
        for cat, cands in buckets.items():
            tr = [c for c in cands if c["_trending"]]
            re = [c for c in cands if not c["_trending"]]
            random.shuffle(tr)
            random.shuffle(re)
            trending_buckets[cat] = tr
            rest_buckets[cat] = re

        def _pick_one(cat: str) -> dict | None:
            """Pop one unused candidate from trending or rest bucket."""
            for bucket in [trending_buckets.get(cat, []), rest_buckets.get(cat, [])]:
                for idx, sc in enumerate(bucket):
                    if sc["slug"] not in used_in_slot and sc["slug"] not in picked_global:
                        return bucket.pop(idx)
            return None

        while len(picks) < count:
            any_picked = False
            for cat in cat_order:
                if len(picks) >= count:
                    break
                chosen = _pick_one(cat)
                if chosen:
                    chosen["order_time"] = now
                    picks.append(chosen)
                    picked_global.add(chosen["slug"])
                    used_in_slot.add(chosen["slug"])
                    any_picked = True
            if not any_picked:
                break  # No more candidates in any category

        # Fallback: any category if slots still empty
        if len(picks) < count:
            fallback = []
            for anime, scenes in popular.items():
                for sc in scenes:
                    if sc["slug"] not in picked_global and not _scene_blocked(sc, used):
                        fallback.append({**sc, "anime": anime})
            random.shuffle(fallback)
            for sc in fallback:
                if len(picks) >= count:
                    break
                sc["order_time"] = now
                picks.append(sc)
                picked_global.add(sc["slug"])

        slots_plan[slot] = picks

    plan = {
        "date": today,
        "planned_at": datetime.now(timezone.utc).isoformat(),
        "trending_anime": trending,
        "slots": slots_plan,
    }

    DAILY_PLAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    DAILY_PLAN_PATH.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Daily plan saved (%d slots, %d total scenes)",
                len(slots_plan), sum(len(v) for v in slots_plan.values()))
    return plan


def print_plan(plan: dict) -> None:
    today = plan.get("date", "?")
    trending = plan.get("trending_anime", [])
    print(f"\n{'='*60}")
    print(f"  CONTENT PLAN — {today}")
    print(f"  Trending anime: {len(trending)}")
    print(f"{'='*60}")

    for slot, scenes in plan.get("slots", {}).items():
        count = SLOT_REEL_COUNTS.get(slot, "?")
        print(f"\n  [{slot.upper()}] ({count} reels)")
        for sc in scenes:
            anime = sc.get("anime", "?")
            duration = sc.get("duration_s", "?")
            is_trending = " [TRENDING]" if _anime_matches_trending(anime, [t.lower() for t in trending]) else ""
            print(f"    {sc['slug']:40s} {anime:35s} {duration}s{is_trending}")
    print()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = run_auto_discovery()
    plan = plan_daily_content()
    print_plan(plan)
