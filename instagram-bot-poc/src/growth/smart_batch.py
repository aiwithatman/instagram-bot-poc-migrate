"""Build tomorrow's publish queue from analytics + post history."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.util import data_path

from src.growth.analytics import fetch_media_insights, load_post_history, score_post_types  # noqa: E402
from src.growth.duplicate_check import find_duplicate, recently_used_keys  # noqa: E402

# pool key → publish command (relative to project root)
BATCH_POOL: list[dict] = [
    {
        "key": "reel:elbaph",
        "label": "Reel — Elbaph OP spoiler (top reach)",
        "category": "reel_spoiler",
        "title_hints": ["elbaph", "giant kingdom"],
        "cmd": [sys.executable, "scripts/publish_reel.py", "--preset", "elbaph"],
        "base_score": 10.0,
    },
    {
        "key": "reel:brook",
        "label": "Reel — Brook rare spoiler",
        "category": "reel_spoiler",
        "title_hints": ["brook", "rumbar"],
        "cmd": [sys.executable, "scripts/publish_reel.py", "--preset", "brook"],
        "base_score": 9.5,
    },
    {
        "key": "reel:jjk",
        "label": "Reel — JJK hype",
        "category": "reel_trending",
        "title_hints": ["jujutsu", "jjk", "gojo", "sukuna"],
        "cmd": [sys.executable, "scripts/publish_reel.py", "--preset", "jjk"],
        "base_score": 8.0,
    },
    {
        "key": "reel:dandadan",
        "label": "Reel — Dandadan breakout",
        "category": "reel_trending",
        "title_hints": ["dandadan"],
        "cmd": [sys.executable, "scripts/publish_reel.py", "--preset", "dandadan"],
        "base_score": 6.0,
    },
    {
        "key": "reel:boruto",
        "label": "Reel — Boruto underrated",
        "category": "reel_trending",
        "title_hints": ["boruto"],
        "cmd": [sys.executable, "scripts/publish_reel.py", "--preset", "boruto"],
        "base_score": 5.0,
    },
    {
        "key": "reel:kaiju",
        "label": "Reel — Kaiju No. 8 hype",
        "category": "reel_trending",
        "title_hints": ["kaiju"],
        "cmd": [sys.executable, "scripts/publish_reel.py", "--preset", "kaiju"],
        "base_score": 5.5,
    },
    {
        "key": "reel:frieren",
        "label": "Reel — Frieren emotional",
        "category": "reel_trending",
        "title_hints": ["frieren"],
        "cmd": [sys.executable, "scripts/publish_reel.py", "--preset", "frieren"],
        "base_score": 5.0,
    },
    {
        "key": "feed:genjutsu",
        "label": "Feed — Top Genjutsu ranked",
        "category": "feed_debate",
        "title_hints": ["genjutsu"],
        "cmd": [sys.executable, "scripts/publish_genjutsu_ranking.py"],
        "base_score": 7.0,
    },
    {
        "key": "feed:debate",
        "label": "Feed — Lee vs Gaara debate",
        "category": "feed_debate",
        "title_hints": ["lee", "gaara", "debate"],
        "cmd": [sys.executable, "scripts/publish_debate.py"],
        "base_score": 6.5,
    },
    {
        "key": "feed:trending_jjk",
        "label": "Feed — JJK trending card",
        "category": "feed_news",
        "title_hints": ["trending #1", "jujutsu kaisen"],
        "cmd": [sys.executable, "scripts/publish_trending.py", "--only", "1"],
        "base_score": 4.0,
    },
    {
        "key": "feed:trending_op",
        "label": "Feed — One Piece trending card",
        "category": "feed_news",
        "title_hints": ["trending #3", "one piece"],
        "cmd": [sys.executable, "scripts/publish_trending.py", "--only", "3"],
        "base_score": 4.0,
    },
    {
        "key": "gaming:elden_ring",
        "label": "Feed — Elden Ring spotlight",
        "category": "gaming",
        "title_hints": ["elden ring"],
        "cmd": [sys.executable, "scripts/publish_gaming_spotlight.py", "--slug", "elden_ring"],
        "base_score": 5.0,
    },
    {
        "key": "gaming:black_myth_wukong",
        "label": "Feed — Black Myth Wukong spotlight",
        "category": "gaming",
        "title_hints": ["wukong", "black myth"],
        "cmd": [sys.executable, "scripts/publish_gaming_spotlight.py", "--slug", "black_myth_wukong"],
        "base_score": 5.0,
    },
    {
        "key": "story:spoiler",
        "label": "Story — OP spoiler teaser",
        "category": "story",
        "title_hints": ["spoiler teaser", "rare op"],
        "cmd": [sys.executable, "scripts/publish_story.py", "--preset", "spoiler_teaser", "--with-music"],
        "base_score": 4.0,
    },
]

CATEGORY_BOOST = {
    "reel_spoiler": 2.0,
    "reel_trending": 1.5,
    "reel": 1.5,
    "feed_debate": 1.2,
    "ranking": 1.2,
    "debate": 1.2,
    "gaming": 1.0,
    "feed_news": 0.6,
    "trending": 0.6,
    "news": 0.5,
    "featured": 0.7,
}


@dataclass
class PlannedItem:
    """A single item in the smart batch plan."""

    key: str
    label: str
    score: float
    reason: str
    cmd: list[str]


def _history_key(hist: dict) -> str | None:
    title = (hist.get("title") or "").lower()
    for item in BATCH_POOL:
        if any(h in title for h in item["title_hints"]):
            return item["key"]
    return None


def _item_score(
    item: dict,
    *,
    type_scores: dict[str, float],
    insight_avg_reach: float,
) -> tuple[float, str]:
    score = item["base_score"]
    reasons: list[str] = [f"base={item['base_score']}"]

    cat = item["category"]
    boost = CATEGORY_BOOST.get(cat, 1.0)
    # Boost from live analytics post_type performance
    if cat == "reel_spoiler":
        reel_score = type_scores.get("reel", 0)
        if reel_score:
            score += reel_score * 0.15
            reasons.append(f"reel_avg_reach={reel_score:.0f}")
    elif cat.startswith("reel"):
        reel_score = type_scores.get("reel", 0)
        score += reel_score * 0.1
        if reel_score:
            reasons.append(f"reel_avg_reach={reel_score:.0f}")
    elif cat == "feed_debate":
        d = max(type_scores.get("debate", 0), type_scores.get("ranking", 0))
        score += d * 0.1
    elif cat == "gaming":
        score += 1.0
        reasons.append("gaming_mix")

    score *= boost
    if insight_avg_reach > 50:
        reasons.append("account_reels_performing")
    return score, "; ".join(reasons)


def build_smart_plan(
    *,
    count: int = 6,
    cooldown_hours: int = 96,
    min_spoiler_reels: int = 1,
    min_reels: int = 3,
    allow_repeats: bool = False,
) -> list[PlannedItem]:
    insights = fetch_media_insights(limit=30)
    history = load_post_history()
    type_scores = score_post_types(insights, history)
    used = recently_used_keys(hours=cooldown_hours)

    reel_reaches = [r["reach"] for r in insights if r["type"] in {"VIDEO", "REELS"}]
    insight_avg = sum(reel_reaches) / len(reel_reaches) if reel_reaches else 0

    scored: list[PlannedItem] = []
    blocked: list[PlannedItem] = []
    for item in BATCH_POOL:
        score, reason = _item_score(item, type_scores=type_scores, insight_avg_reach=insight_avg)
        planned = PlannedItem(
            key=item["key"],
            label=item["label"],
            score=score,
            reason=reason,
            cmd=item["cmd"],
        )
        if item["key"] in used:
            blocked.append(
                PlannedItem(
                    key=item["key"],
                    label=item["label"],
                    score=score * 0.01,
                    reason=reason + f"; blocked_cooldown_{cooldown_hours}h",
                    cmd=item["cmd"],
                )
            )
            continue
        scored.append(planned)

    scored.sort(key=lambda x: x.score, reverse=True)

    # Double-check: drop anything that matches live Instagram or local log
    verified: list[PlannedItem] = []
    for item in scored:
        pool = next(i for i in BATCH_POOL if i["key"] == item.key)
        dup = find_duplicate(
            title=pool["label"],
            caption=pool["label"],
            batch_key=item.key,
            cooldown_hours=cooldown_hours,
            check_instagram=True,
        )
        if dup:
            continue
        verified.append(item)
    scored = verified

    picked: list[PlannedItem] = []
    picked_keys: set[str] = set()
    categories: dict[str, int] = {}

    def _pool_item(key: str) -> dict:
        return next(i for i in BATCH_POOL if i["key"] == key)

    def _reel_count() -> int:
        return sum(
            1 for p in picked if _pool_item(p.key)["category"].startswith("reel")
        )

    def _try_add(candidate: PlannedItem) -> bool:
        if candidate.key in picked_keys or len(picked) >= count:
            return False
        cat = _pool_item(candidate.key)["category"]
        picked.append(candidate)
        picked_keys.add(candidate.key)
        categories[cat] = categories.get(cat, 0) + 1
        return True

    # Ensure minimum spoiler reels
    for c in scored:
        if categories.get("reel_spoiler", 0) >= min_spoiler_reels:
            break
        if _pool_item(c.key)["category"] == "reel_spoiler":
            _try_add(c)

    # Ensure minimum total reels
    for c in scored:
        if _reel_count() >= min_reels:
            break
        if _pool_item(c.key)["category"].startswith("reel"):
            _try_add(c)

    # Fill rest by score (no duplicate keys in same batch)
    for c in scored:
        if len(picked) >= count:
            break
        if c.key not in picked_keys:
            _try_add(c)

    if len(picked) < count and allow_repeats and blocked:
        for c in sorted(blocked, key=lambda x: x.score, reverse=True):
            if len(picked) >= count:
                break
            if c.key not in picked_keys:
                c = PlannedItem(
                    key=c.key,
                    label=c.label + " (repeat)",
                    score=c.score,
                    reason=c.reason,
                    cmd=c.cmd,
                )
                _try_add(c)

    return picked[:count]


def save_plan(plan: list[PlannedItem], path: Path | None = None) -> Path:
    """Save a smart batch plan to a JSON file.

    Args:
        plan: The list of planned items.
        path: Output path (defaults to data/smart_batch_plan.json).

    Returns:
        The path the plan was saved to.
    """
    out = path or data_path("smart_batch_plan.json")
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "items": [
            {
                "key": p.key,
                "label": p.label,
                "score": round(p.score, 2),
                "reason": p.reason,
                "cmd": p.cmd,
            }
            for p in plan
        ],
    }
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out


def print_plan(plan: list[PlannedItem], *, used: set[str], cooldown_hours: int = 96) -> None:
    print("\n🧠 SMART BATCH PLAN (analytics-driven)\n")
    if used:
        print(f"Blocked (posted in last {cooldown_hours}h): {', '.join(sorted(used))}\n")
    if not plan:
        print("  ⚠️  No fresh content available. Lower --cooldown-hours or add new presets.\n")
    for i, p in enumerate(plan, 1):
        print(f"  {i}. [{p.score:.1f}] {p.label}")
        print(f"     why: {p.reason}")
        print(f"     key: {p.key}")
    print()
