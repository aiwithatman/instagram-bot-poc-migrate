"""Fetches Instagram post insights and updates scene metrics in popular_scenes.json.

Flow:
  1. Read reel_log.json for entries with both slug + media_id
  2. For entries with stale/no metrics, call IG Insights API
  3. Update each scene's metrics (views, likes, comments, reposts) in popular_scenes.json
  4. Compute per-anime average engagement for content planner ranking
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
REEL_LOG_PATH = ROOT / "output" / "reel_log.json"
SCENES_PATH = ROOT / "data" / "popular_scenes.json"

METRICS_FRESH_HOURS = 6
IG_API_WAIT = 0.5  # seconds between insight calls to avoid rate limits


def _load_json(path: Path) -> list | dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {} if path.suffix == ".json" and "popular" in path.name else []


def _insights_for(media_id: str, token: str, ig: str, ver: str) -> dict:
    """Fetch single post insights from IG Graph API.
    Uses graph.facebook.com for EAG tokens, graph.instagram.com for IGA tokens.
    """
    base = (
        "https://graph.instagram.com"
        if token.startswith("IGA")
        else "https://graph.facebook.com"
    )
    try:
        r = requests.get(
            f"{base}/{ver}/{media_id}/insights",
            params={
                "metric": "reach,likes,comments,saved,shares,total_interactions,views",
                "access_token": token,
            },
            timeout=30,
        )
        if not r.ok:
            return {}
        insights = {}
        for row in r.json().get("data", []):
            insights[row["name"]] = row["values"][0]["value"]
        return insights
    except Exception:
        return {}


def _api_reachable(token: str, ig: str, ver: str) -> bool:
    """Quick probe (5s) to fail fast when the Meta API is unreachable.

    Without this, a blocked network makes every log entry wait its full 30s
    timeout, which can hang the batch for hours.
    """
    base = (
        "https://graph.instagram.com"
        if token.startswith("IGA")
        else "https://graph.facebook.com"
    )
    try:
        r = requests.get(
            f"{base}/{ver}/me",
            params={"fields": "id", "access_token": token},
            timeout=5,
        )
        return r.ok
    except Exception:
        return False


def update_scene_metrics() -> tuple[int, int]:
    """Fetch live IG insights for logged reels and update scene metrics.

    Returns:
        (updated_scenes, skipped_entries)
    """
    token = (os.getenv("META_ACCESS_TOKEN", "") or os.getenv("IG_TOKEN", "") or "").strip()
    ig = (os.getenv("IG_USER_ID", "") or "").strip()
    ver = os.getenv("GRAPH_API_VERSION", "v22.0")

    if not token or not ig:
        print("  [SCORER] No IG credentials — skipping")
        return 0, 0

    if not _api_reachable(token, ig, ver):
        print("  [SCORER] Meta API unreachable — skipping metrics (fail-fast)")
        return 0, 0

    log = _load_json(REEL_LOG_PATH)
    if not isinstance(log, list):
        return 0, 0

    scenes = _load_json(SCENES_PATH)
    if not isinstance(scenes, dict):
        return 0, 0

    now = datetime.now(timezone.utc)
    updated = 0
    skipped = 0

    # Cap work per run so a large log can never hang a batch slot.
    max_requests = int(os.getenv("SCENE_SCORER_MAX_REQUESTS", "50"))
    requests_made = 0

    # Build slug -> (anime, scene_index) lookup
    slug_index: dict[str, tuple[str, int]] = {}
    for anime, scene_list in scenes.items():
        for idx, s in enumerate(scene_list):
            slug_index[s["slug"]] = (anime, idx)

    for entry in log:
        if requests_made >= max_requests:
            print(f"  [SCORER] Reached {max_requests} request cap — stopping")
            break
        slug = entry.get("slug")
        media_id = entry.get("media_id")
        if not slug or not media_id:
            skipped += 1
            continue

        meta = slug_index.get(slug)
        if not meta:
            continue

        anime, scene_idx = meta
        scene = scenes[anime][scene_idx]
        metrics = scene.get("metrics", {})
        last_update = metrics.get("last_updated")

        # Skip if recently updated
        if last_update:
            last_dt = datetime.fromisoformat(last_update)
            if (now - last_dt) < timedelta(hours=METRICS_FRESH_HOURS):
                skipped += 1
                continue

        insights = _insights_for(media_id, token, ig=ig, ver=ver)
        requests_made += 1
        if not insights:
            skipped += 1
            continue

        scene["metrics"] = {
            "reach": insights.get("reach", 0),
            "views": insights.get("views", 0),
            "likes": insights.get("likes", 0),
            "comments": insights.get("comments", 0),
            "shares": insights.get("shares", 0),
            "saved": insights.get("saved", 0),
            "reposts": insights.get("shares", 0) + insights.get("saved", 0),
            "interactions": insights.get("total_interactions", 0),
            "last_updated": now.isoformat(),
        }
        updated += 1
        time.sleep(IG_API_WAIT)

    if updated:
        SCENES_PATH.write_text(json.dumps(scenes, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  [SCORER] Updated {updated} scene(s), skipped {skipped}")

    return updated, skipped


def per_anime_scores(min_samples: int = 2) -> dict[str, float]:
    """Compute average engagement per anime from scene metrics.

    Args:
        min_samples: Minimum number of scenes with data to include an anime.

    Returns:
        Dict of anime_name -> average_engagement_score.
    """
    scenes = _load_json(SCENES_PATH)
    if not isinstance(scenes, dict):
        return {}

    buckets: dict[str, list[float]] = {}
    for anime, scene_list in scenes.items():
        for s in scene_list:
            m = s.get("metrics", {})
            views = m.get("views", 0) or 0
            likes = m.get("likes", 0) or 0
            comments = m.get("comments", 0) or 0
            shares = m.get("shares", 0) or 0
            saved = m.get("saved", 0) or 0
            reposts = m.get("reposts", shares + saved) or 0
            if views > 0:
                # Weighted score: views baseline + engagement rate bonus.
                # Saves (bookmark intent) weighted highest, then comments,
                # reposts (shares+saves), likes.
                score = views + (comments * 10) + (saved * 8) + (shares * 4) + (likes * 2)
                buckets.setdefault(anime, []).append(score)

    scores: dict[str, float] = {}
    for anime, vals in buckets.items():
        if len(vals) >= min_samples:
            scores[anime] = round(sum(vals) / len(vals), 1)

    return dict(sorted(scores.items(), key=lambda x: -x[1]))


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    updated, skipped = update_scene_metrics()
    scores = per_anime_scores()
    if scores:
        print(f"\n  Top anime by engagement:")
        for anime, score in list(scores.items())[:10]:
            print(f"    {anime:40s} {score:>10.0f}")
