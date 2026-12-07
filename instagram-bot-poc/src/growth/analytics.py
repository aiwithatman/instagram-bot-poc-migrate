"""Fetch and score Instagram post performance."""

from __future__ import annotations

import json
import os
from pathlib import Path

import requests

from src.util import data_path, project_root


def load_post_history() -> list[dict]:
    """Load the post history from the JSONL file."""
    path = data_path("post_history.jsonl")
    if not path.is_file():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def fetch_media_insights(*, limit: int = 30) -> list[dict]:
    """Fetch recent post insights from Instagram Graph API.

    Args:
        limit: Max number of posts.

    Returns:
        List of insight dicts.
    """
    from dotenv import load_dotenv

    load_dotenv(project_root() / ".env")
    token = os.getenv("META_ACCESS_TOKEN", "").strip() or os.getenv("IG_TOKEN", "").strip()
    ig = os.getenv("IG_USER_ID", "").strip()
    ver = os.getenv("GRAPH_API_VERSION", "v22.0")
    base = f"https://graph.facebook.com/{ver}" if not token.startswith("IGA") else f"https://graph.instagram.com/{ver}"

    response = requests.get(
        f"{base}/{ig}/media",
        params={
            "fields": "id,media_type,caption,timestamp,like_count,comments_count",
            "limit": limit,
            "access_token": token,
        },
        timeout=30,
    )
    response.raise_for_status()
    items = response.json().get("data", [])

    metrics = "reach,likes,comments,saved,shares,total_interactions,views"
    rows: list[dict] = []
    for item in items:
        ins_resp = requests.get(
            f"{base}/{item['id']}/insights",
            params={"metric": metrics, "access_token": token},
            timeout=30,
        )
        insights: dict[str, int] = {}
        if ins_resp.ok:
            for row in ins_resp.json().get("data", []):
                insights[row["name"]] = row["values"][0]["value"]

        caption = (item.get("caption") or "").replace("\n", " ")[:80]
        rows.append(
            {
                "id": item["id"],
                "type": item.get("media_type", "?"),
                "caption": caption,
                "reach": insights.get("reach", 0),
                "likes": item.get("like_count", 0) or insights.get("likes", 0),
                "comments": item.get("comments_count", 0) or insights.get("comments", 0),
                "saved": insights.get("saved", 0),
                "shares": insights.get("shares", 0),
                "views": insights.get("views", 0),
                "interactions": insights.get("total_interactions", 0),
            }
        )
    return rows


def score_post_types(insights: list[dict], history: list[dict]) -> dict[str, float]:
    """Average reach per post_type from history join."""
    by_id = {str(h.get("media_id")): h for h in history}
    buckets: dict[str, list[int]] = {}
    for row in insights:
        hist = by_id.get(row["id"], {})
        ptype = hist.get("post_type", row["type"].lower())
        if row["type"] in {"VIDEO", "REELS"} and ptype not in {"reel", "story"}:
            ptype = hist.get("post_type") or "reel"
        buckets.setdefault(ptype, []).append(row["reach"])

    scores: dict[str, float] = {}
    for ptype, reaches in buckets.items():
        scores[ptype] = sum(reaches) / len(reaches) if reaches else 0.0
    return scores
