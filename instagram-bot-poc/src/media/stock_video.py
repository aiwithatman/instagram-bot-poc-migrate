"""Search and download royalty-free stock video (Pexels, Pixabay) for reel B-roll."""

from __future__ import annotations

import json
import logging
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from src.util import data_path, assets_path, download_bytes

import requests

logger = logging.getLogger(__name__)

PEXELS_VIDEOS = "https://api.pexels.com/videos/search"
PIXABAY_VIDEOS = "https://pixabay.com/api/videos/"

PRESET_VIDEO_QUERIES: dict[str, str] = {
    "kaiju": "anime aesthetic japan city neon",
    "big3": "one piece naruto bleach anime aesthetic",
    "frieren": "frieren anime aesthetic fantasy landscape",
    "elbaph": "one piece elbaph anime aesthetic",
    "brook": "one piece pirate anime aesthetic",
    "jjk": "jujutsu kaisen kaisen anime aesthetic domain expansion",
    "dandadan": "dandadan anime aesthetic supernatural",
    "boruto": "boruto naruto anime aesthetic",
    "one_piece": "one piece anime aesthetic grand line",
}

_FALLBACK_VIDEO_QUERIES = (
    "anime aesthetic japan cityscape",
    "manga library aesthetic",
    "anime sunset city skyline",
    "japanese city night neon anime style",
    "akihabara street anime aesthetic",
)


class StockVideoError(Exception):
    """Raised when stock video fetching fails."""


@dataclass(frozen=True)
class StockVideo:
    """A royalty-free stock video clip from Pexels or Pixabay."""

    source: str
    query: str
    video_bytes: bytes
    width: int
    height: int
    track_id: str
    duration: float
    creator: str
    page_url: str



def _used_videos_path() -> Path:
    return data_path("video_used.jsonl")


def _load_used_video_ids() -> set[str]:
    path = _used_videos_path()
    if not path.exists():
        return set()
    used: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            tid = str(row.get("track_id", "")).strip()
            if tid:
                used.add(tid)
        except json.JSONDecodeError:
            continue
    return used


def _record_used_video(*, track_id: str, source: str, query: str, creator: str) -> None:
    row = {
        "track_id": track_id,
        "source": source,
        "query": query,
        "creator": creator,
        "used_at": datetime.now(timezone.utc).isoformat(),
    }
    with _used_videos_path().open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")



def video_query_for_title(title: str, preset: str = "") -> str:
    """Determine a stock video search query from a title and optional preset.

    Args:
        title: Content title.
        preset: Preset name.

    Returns:
        Search query string.
    """
    if preset and preset in PRESET_VIDEO_QUERIES:
        return PRESET_VIDEO_QUERIES[preset]
    t = title.lower()
    rules: list[tuple[list[str], str]] = [
        (["one piece", "luffy", "pirate", "elbaph", "brook"], "ocean sailing ship cinematic"),
        (["naruto", "boruto", "hokage"], "martial arts training japan"),
        (["jujutsu", "gojo", "sukuna", "jjk"], "tokyo neon night city"),
        (["dandadan"], "ufo night sky mysterious"),
        (["frieren", "fantasy"], "fantasy forest magical nature"),
        (["kaiju"], "monster city cinematic"),
        (["demon slayer"], "japanese sword festival"),
        (["convention", "cosplay"], "anime convention cosplay"),
    ]
    for patterns, query in rules:
        if any(p in t for p in patterns):
            return query
    return _FALLBACK_VIDEO_QUERIES[hash(title) % len(_FALLBACK_VIDEO_QUERIES)]


def _pick_local_video(preset: str, used_ids: set[str]) -> StockVideo | None:
    root = assets_path("video")
    if not root.is_dir():
        return None
    patterns = ("*.mp4", "*.mov", "*.webm")
    candidates: list[Path] = []
    if preset:
        tag_dir = root / preset
        if tag_dir.is_dir():
            for pattern in patterns:
                candidates.extend(tag_dir.glob(pattern))
    for pattern in patterns:
        candidates.extend(root.glob(pattern))
    if not candidates:
        return None
    fresh = [
        p
        for p in candidates
        if f"local:{p.stem}" not in used_ids
    ]
    pool = fresh if fresh else candidates
    random.shuffle(pool)
    path = pool[0]
    data = path.read_bytes()
    if len(data) < 50_000:
        return None
    return StockVideo(
        source="local",
        query=preset or path.stem,
        video_bytes=data,
        width=0,
        height=0,
        track_id=f"local:{path.stem}",
        duration=0.0,
        creator="local",
        page_url=str(path),
    )


def _best_pexels_link(files: list[dict]) -> str | None:
    mp4s = [
        f
        for f in files
        if str(f.get("file_type", "")).startswith("video/") or f.get("link", "").endswith(".mp4")
    ]
    if not mp4s:
        mp4s = files
    mp4s = sorted(mp4s, key=lambda f: f.get("width", 0), reverse=True)
    for f in mp4s:
        if f.get("width", 0) >= 720 and f.get("link"):
            return f["link"]
    return mp4s[0].get("link") if mp4s else None


def _search_pexels_videos(
    query: str,
    *,
    api_key: str,
    used_ids: set[str],
    per_page: int = 15,
) -> StockVideo:
    rows: list[tuple[str, int, int, float, str, str, str]] = []
    for page in (1, 2):
        response = requests.get(
            PEXELS_VIDEOS,
            params={"query": query, "per_page": per_page, "page": page},
            headers={"Authorization": api_key},
            timeout=30,
        )
        response.raise_for_status()
        for video in response.json().get("videos", []):
            vid = str(video.get("id", ""))
            if not vid:
                continue
            track_id = f"video:pexels:{vid}"
            files = video.get("video_files", [])
            url = _best_pexels_link(files)
            if not url:
                continue
            width = max((f.get("width", 0) for f in files), default=0)
            height = max((f.get("height", 0) for f in files), default=0)
            duration = float(video.get("duration", 0) or 0)
            creator = video.get("user", {}).get("name", "Pexels")
            page_url = video.get("url", "https://www.pexels.com")
            reuse_penalty = 0 if track_id not in used_ids else -10_000
            rows.append(
                (track_id, width + reuse_penalty, width, height, duration, creator, page_url, url)
            )

    if not rows:
        raise StockVideoError(f"Pexels: no videos for '{query}'")

    rows.sort(key=lambda r: r[1], reverse=True)
    fresh = [r for r in rows if r[1] > 0]
    pick = random.choice(fresh[:8]) if fresh else rows[0]
    track_id, _, width, height, duration, creator, page_url, url = pick
    data = download_bytes(url)
    return StockVideo(
        source="pexels",
        query=query,
        video_bytes=data,
        width=width,
        height=height,
        track_id=track_id,
        duration=duration,
        creator=creator,
        page_url=page_url,
    )


def _search_pixabay_videos(
    query: str,
    *,
    api_key: str,
    used_ids: set[str],
    per_page: int = 15,
) -> StockVideo:
    response = requests.get(
        PIXABAY_VIDEOS,
        params={"key": api_key, "q": query, "per_page": per_page},
        timeout=30,
    )
    response.raise_for_status()
    hits = response.json().get("hits", [])
    if not hits:
        raise StockVideoError(f"Pixabay: no videos for '{query}'")

    candidates: list[tuple[StockVideo, int]] = []
    for video in hits:
        vid = str(video.get("id", ""))
        if not vid:
            continue
        track_id = f"video:pixabay:{vid}"
        sizes = video.get("videos", {})
        large = sizes.get("large") or sizes.get("medium") or sizes.get("small")
        if not large:
            continue
        url = large.get("url")
        if not url:
            continue
        width = int(large.get("width", 0) or 0)
        height = int(large.get("height", 0) or 0)
        duration = float(video.get("duration", 0) or 0)
        creator = video.get("user", "Pixabay")
        page_url = video.get("pageURL", "https://pixabay.com")
        candidate = StockVideo(
            source="pixabay",
            query=query,
            video_bytes=b"",
            width=width,
            height=height,
            track_id=track_id,
            duration=duration,
            creator=creator,
            page_url=page_url,
        )
        reuse_penalty = 0 if track_id not in used_ids else -10_000
        candidates.append((candidate, width + reuse_penalty))

    if not candidates:
        raise StockVideoError(f"Pixabay: no downloadable videos for '{query}'")

    candidates.sort(key=lambda c: c[1], reverse=True)
    fresh = [c for c, score in candidates if score > 0]
    pick = random.choice(fresh[:8]) if fresh else candidates[0][0]

    for video in hits:
        if str(video.get("id")) == pick.track_id.rsplit(":", 1)[-1]:
            sizes = video.get("videos", {})
            large = sizes.get("large") or sizes.get("medium") or sizes.get("small")
            url = large.get("url") if large else None
            if url:
                data = download_bytes(url)
                return StockVideo(
                    source=pick.source,
                    query=pick.query,
                    video_bytes=data,
                    width=pick.width,
                    height=pick.height,
                    track_id=pick.track_id,
                    duration=pick.duration,
                    creator=pick.creator,
                    page_url=pick.page_url,
                )
    raise StockVideoError(f"Pixabay: download failed for '{query}'")


def fetch_stock_video(
    query: str,
    *,
    preset: str = "",
    pexels_api_key: str = "",
    pixabay_api_key: str = "",
    avoid_reuse: bool = True,
    prefer: str = "pexels",
) -> StockVideo:
    """Fetch B-roll clip — local assets/video first, then Pexels/Pixabay."""
    used_ids = _load_used_video_ids() if avoid_reuse else set()

    local = _pick_local_video(preset, used_ids)
    if local:
        logger.info("Using local video: %s", local.page_url)
        _record_used_video(
            track_id=local.track_id, source=local.source, query=query, creator=local.creator
        )
        return local

    order = ["pexels", "pixabay"] if prefer == "pexels" else ["pixabay", "pexels"]
    errors: list[str] = []
    for source in order:
        try:
            if source == "pexels" and pexels_api_key:
                video = _search_pexels_videos(
                    query, api_key=pexels_api_key, used_ids=used_ids
                )
            elif source == "pixabay" and pixabay_api_key:
                video = _search_pixabay_videos(
                    query, api_key=pixabay_api_key, used_ids=used_ids
                )
            else:
                continue
            _record_used_video(
                track_id=video.track_id,
                source=video.source,
                query=query,
                creator=video.creator,
            )
            logger.info(
                "Stock video %s (%s, %dx%d, %.1fs) — %s",
                video.track_id,
                query,
                video.width,
                video.height,
                video.duration,
                video.creator,
            )
            return video
        except (StockVideoError, requests.RequestException) as exc:
            errors.append(f"{source}: {exc}")

    if not pexels_api_key and not pixabay_api_key:
        raise StockVideoError(
            "Set PEXELS_API_KEY and/or PIXABAY_API_KEY, or add clips to assets/video/"
        )
    raise StockVideoError(" | ".join(errors) or "No stock video provider available")
