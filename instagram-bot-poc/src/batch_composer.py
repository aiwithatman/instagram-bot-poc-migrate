"""Batch composer — plans 4 daily slots with 5-Division Strategy.

5-Division Strategy:
  Division 1 (Raw Clips): Raw anime clips, NO background music, original dialogue only
  Division 2 (Cards): Story/news cards with REAL anime OSTs (Bleach/Naruto/One Piece)
  Division 3 (Scene Packs): Scene packs with Brazilian phonk, 1/day
  Division 4 (Gaming): Gaming 1-2 posts after midnight (Death Stranding, Alan Wake 2, Ghost of Yotei)
  Division 5 (Bankai/TTS): Ad-hoc ONLY, NOT scheduled, NOT in planner

Slot breakdown (total ~5-7 reels + 1-2 cards):
  morning   (08:00–10:00): 2 reels
  afternoon (12:00–14:00): 2 reels, 1 story card
  evening   (17:00–19:00): 2-3 reels
  late      (21:00–01:30): 1 reel (gaming if available), 1 story card
"""

from __future__ import annotations

import json
import random
from datetime import date, datetime, time, timezone, timedelta
from pathlib import Path
from typing import Any

BATCH_LOG_PATH = Path(__file__).resolve().parents[1] / "output" / "batch_log.json"
REEL_LOG_PATH = Path(__file__).resolve().parents[1] / "output" / "reel_log.json"
POST_HISTORY_PATH = Path(__file__).resolve().parents[1] / "data" / "post_history.jsonl"

SCENE_COOLDOWN_DAYS = 28
RSS_COOLDOWN_DAYS = 14
SLOTS_PER_DAY = 4

# Reverse map: text_overlay → slug (from scene_pool)
try:
    from src.scene_pool import SCENES as SP
    _OVERLAY_TO_SLUG = {s.text_overlay.strip().upper(): slug for slug, s in SP.items()}
except Exception:
    _OVERLAY_TO_SLUG = {}
RANDOM_DELAY_MINUTES: dict[str, int] = {
    "morning": 90,
    "afternoon": 90,
    "evening": 90,
    "late": 240,
}

# Per-slot reel count — focus on reels throughout the day
SLOT_REEL_COUNTS: dict[str, int] = {
    "morning": 2,
    "afternoon": 2,
    "evening": 3,
    "late": 1,
}
SLOT_CARD_COUNTS: dict[str, int] = {
    "morning": 1,
    "afternoon": 0,
    "evening": 1,
    "late": 0,
}

SLOTS: list[dict[str, Any]] = [
    {"label": "morning", "base_time": time(8, 0), "desc": "Morning (08:00–09:30) — 2 reels + 1 updates card"},
    {"label": "afternoon", "base_time": time(12, 0), "desc": "Afternoon (12:00–13:30) — 2 reels"},
    {"label": "evening", "base_time": time(17, 0), "desc": "Evening (17:00–18:30) — 3 reels + 1 updates card"},
    {"label": "late", "base_time": time(21, 0), "desc": "Late (21:00–01:00) — 1 reel"},
]


def resolve_schedule(slot_label: str) -> time:
    """Return a randomized time within the slot's window."""
    base = next(s["base_time"] for s in SLOTS if s["label"] == slot_label)
    max_delay = RANDOM_DELAY_MINUTES.get(slot_label, 90)
    delay_m = random.randint(0, max_delay)
    base_dt = datetime.combine(date.today(), base)
    randomized = base_dt + timedelta(minutes=delay_m)
    return randomized.time()


def _load_batch_log() -> list[dict[str, Any]]:
    if BATCH_LOG_PATH.exists():
        return json.loads(BATCH_LOG_PATH.read_text(encoding="utf-8"))
    return []


def _save_batch_log(log: list[dict[str, Any]]) -> None:
    BATCH_LOG_PATH.write_text(
        json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _load_reel_log() -> list[dict[str, Any]]:
    if REEL_LOG_PATH.exists():
        return json.loads(REEL_LOG_PATH.read_text(encoding="utf-8"))
    return []


def used_scene_slugs(since_days: int = SCENE_COOLDOWN_DAYS) -> set[str]:
    """Return scene slugs used in the last N days (to avoid repeats)."""
    cutoff = datetime.now(timezone.utc).timestamp() - since_days * 86400
    used: set[str] = set()

    # From batch log
    log = _load_batch_log()
    for entry in log:
        ts = datetime.fromisoformat(entry["planned_at"]).timestamp()
        if ts >= cutoff:
            for item in entry.get("items", []):
                if item["type"] == "scene_reel":
                    used.add(item.get("slug", ""))

    # From reel_log
    for rl in _load_reel_log():
        try:
            ts = datetime.fromisoformat(rl["published_at"]).timestamp()
        except (KeyError, ValueError):
            continue
        if ts >= cutoff:
            title = (rl.get("title") or "").strip().upper()
            if title in _OVERLAY_TO_SLUG:
                used.add(_OVERLAY_TO_SLUG[title])

    # From post_history (manual publishes)
    if POST_HISTORY_PATH.exists():
        for line in POST_HISTORY_PATH.read_text(encoding="utf-8").splitlines():
            try:
                ph = json.loads(line)
            except json.JSONDecodeError:
                continue
            try:
                ts = datetime.fromisoformat(ph["published_at"]).timestamp()
            except (KeyError, ValueError):
                continue
            if ts >= cutoff:
                title = (ph.get("title") or "").strip().upper()
                if title in _OVERLAY_TO_SLUG:
                    used.add(_OVERLAY_TO_SLUG[title])

    return used


def _fetch_rss_items() -> list[dict[str, str]]:
    """Fetch RSS items from multiple popular anime news sources."""
    import xml.etree.ElementTree as ET
    try:
        import requests
    except ImportError:
        return []

    rss_urls = [
        "https://www.animenewsnetwork.com/news/rss.xml",
        "https://otakunews.com/rss/world",
    ]

    items: list[dict[str, str]] = []
    seen_links: set[str] = set()
    for url in rss_urls:
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code != 200:
                continue
            # Validate content is actual RSS XML before parsing
            if b"<rss" not in resp.content[:500] and b"<feed" not in resp.content[:500]:
                continue
            root = ET.fromstring(resp.content)
            channel = root.find("channel")
            if channel is None:
                continue
            for el in channel.findall("item"):
                link = (el.findtext("link") or "").strip()
                title = (el.findtext("title") or "").strip()
                if link and link not in seen_links:
                    seen_links.add(link)
                    items.append({"link": link, "title": title})
        except Exception:
            continue

    return items


def _used_article_links(since_days: int = RSS_COOLDOWN_DAYS) -> set[str]:
    """Return RSS article links used in the last N days."""
    log = _load_batch_log()
    cutoff = datetime.now(timezone.utc).timestamp() - since_days * 86400
    used: set[str] = set()
    for entry in log:
        ts = datetime.fromisoformat(entry["planned_at"]).timestamp()
        if ts >= cutoff:
            for item in entry.get("items", []):
                links = item.get("article_links") or []
                used.update(links)
    return used


def _fresh_rss_links(count: int = 3) -> list[str]:
    """Pick fresh RSS article links that haven't been used recently.

    Returns list of article link URLs. Falls back to any articles
    when all have been used.
    """
    all_items = _fetch_rss_items()
    if not all_items:
        return []
    used = _used_article_links()
    fresh = [it["link"] for it in all_items if it["link"] not in used]
    random.shuffle(fresh)
    if len(fresh) < count:
        fresh = [it["link"] for it in all_items]
        random.shuffle(fresh)
    # Ensure no duplicates
    seen: set[str] = set()
    deduped = []
    for link in fresh:
        if link not in seen:
            seen.add(link)
            deduped.append(link)
    return deduped[:count]


def plan_batch(
    available_scenes: list[str],
    rss_links_override: list[str] | None = None,
    slot_label: str = "morning",
    exclude_slugs: set[str] | None = None,
) -> dict[str, Any]:
    """Build a batch plan. Focused on reels per Division 2 strategy.

    Picks N reels per slot (based on SLOT_REEL_COUNTS), 0-1 cards per slot.
    Uses scene_ranker for prioritized trending-aware selection.
    """
    try:
        from src.scene_ranker import rank_scenes
        from src.scene_pool import SCENES
        from src.auto_scene import AUTO_SCENES
        all_scenes = {**SCENES, **AUTO_SCENES}
        ranked = rank_scenes(all_scenes, count=20)
        ranked_slugs = [s[0] for s in ranked]
    except Exception:
        ranked_slugs = list(available_scenes)
        random.shuffle(ranked_slugs)

    # Scene dedup: 28-day cooldown (but reel_checker also enforces NEVER reuse)
    used = used_scene_slugs(since_days=SCENE_COOLDOWN_DAYS)
    if exclude_slugs:
        used = used | exclude_slugs

    reel_count = SLOT_REEL_COUNTS.get(slot_label, 2)
    card_count = SLOT_CARD_COUNTS.get(slot_label, 0)

    # Pick fresh scenes — ranked scenes first, then fallback
    fresh = [s for s in ranked_slugs if s not in used]
    if len(fresh) < reel_count:
        all_available = [s for s in available_scenes if s not in used]
        random.shuffle(all_available)
        fresh.extend(all_available)
    chosen_scenes = fresh[:min(reel_count, len(fresh))]

    # Pick RSS articles for cards
    card_rss_count = max(card_count, 1)  # need at least 1 for dedup
    rss_links = rss_links_override if rss_links_override is not None else _fresh_rss_links(count=card_rss_count)
    all_items = _fetch_rss_items()
    link_to_idx = {it["link"]: i for i, it in enumerate(all_items)}
    rss_indices_resolved: list[int] = []
    article_links: list[str] = []
    for link in rss_links:
        idx = link_to_idx.get(link)
        if idx is not None and idx not in rss_indices_resolved:
            rss_indices_resolved.append(idx)
            article_links.append(link)
    if len(rss_indices_resolved) < card_rss_count:
        used_indices = set(rss_indices_resolved)
        for i, it in enumerate(all_items):
            if i not in used_indices:
                rss_indices_resolved.append(i)
                article_links.append(it["link"])
                used_indices.add(i)
                if len(rss_indices_resolved) >= card_rss_count:
                    break

    items: list[dict[str, Any]] = []
    order = 0

    # Add reels (Division 2 — main focus)
    for slug in chosen_scenes:
        items.append({"type": "scene_reel", "slug": slug, "order": order})
        order += 1

    # Add cards (Division 1 — reduced, 1-2 per day total)
    for i in range(card_count):
        if i < len(article_links):
            items.append({
                "type": "story",
                "mode": "news_card",
                "rss_index": rss_indices_resolved[i],
                "article_links": [article_links[i]],
                "order": order,
            })
            order += 1

    return {"planned_at": datetime.now(timezone.utc).isoformat(), "slot": slot_label, "items": items}


def append_batch(batch: dict[str, Any]) -> None:
    """Append a batch plan to the batch log."""
    log = _load_batch_log()
    log.append(batch)
    _save_batch_log(log)


def summary() -> str:
    """Return a human-readable summary of recent batches."""
    log = _load_batch_log()
    if not log:
        return "No batches planned yet."
    lines = [f"Batches planned: {len(log)}"]
    for b in log[-7:]:
        dt = b["planned_at"][:19].replace("T", " ")
        items = ", ".join(
            f"{i['type']}:{i.get('slug', i.get('rss_index',''))}"
            for i in b["items"]
        )
        lines.append(f"  {dt} [{b['slot']}] {items}")
    return "\n".join(lines)
