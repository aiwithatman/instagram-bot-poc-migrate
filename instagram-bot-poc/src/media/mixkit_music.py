"""Download royalty-free studio music from Mixkit (better than concert crowd clips)."""

from __future__ import annotations

import json
import logging
import random
from pathlib import Path
from src.util import data_path, assets_path

import requests

logger = logging.getLogger(__name__)

MIXKIT_MP3 = "https://assets.mixkit.co/music/{id}/{id}.mp3"


def _catalog_path() -> Path:
    return data_path("music_catalog.json")


def load_catalog() -> dict:
    """Load the Mixkit music catalog JSON."""
    path = _catalog_path()
    if not path.is_file():
        raise FileNotFoundError(f"Music catalog not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _candidate_ids(preset: str = "", tags: list[str] = ()) -> list[str]:
    catalog = load_catalog()
    tag_map = catalog.get("tags", {})
    preset_map = catalog.get("preset_tags", {})

    chosen_tags = list(tags)
    if preset and preset in preset_map:
        chosen_tags = preset_map[preset]

    ids: list[str] = []
    seen: set[str] = set()
    for tag in chosen_tags:
        for track_id in tag_map.get(tag, []):
            if track_id not in seen:
                seen.add(track_id)
                ids.append(track_id)
    return ids


def pick_mixkit_track_id(
    *,
    preset: str = "",
    tags: list[str] = (),
    used_ids: set[str],
) -> tuple[str, str]:
    """Return (track_id, tag_label) for an unused Mixkit track."""
    catalog = load_catalog()
    preset_map = catalog.get("preset_tags", {})
    tag_list = list(tags) or preset_map.get(preset, ["cinematic", "piano", "orchestral"])

    pool: list[tuple[str, str]] = []
    for tag in tag_list:
        for track_id in catalog.get("tags", {}).get(tag, []):
            pool.append((track_id, tag))

    if not pool:
        raise RuntimeError("Mixkit catalog has no tracks for requested mood")

    fresh = [(tid, tag) for tid, tag in pool if f"mixkit:{tid}" not in used_ids]
    choices = fresh if fresh else pool
    if not fresh:
        logger.warning("All Mixkit tracks in mood pool were used — reusing")

    random.shuffle(choices)
    track_id, tag = choices[0]
    return track_id, tag


def library_path_for(track_id: str) -> Path | None:
    """Return path if track already lives in assets/music."""
    root = assets_path("music")
    if not root.is_dir():
        return None
    name = f"mixkit_{track_id}.mp3"
    for path in root.rglob(name):
        if path.is_file() and path.stat().st_size > 10_000:
            return path
    return None


def download_mixkit_mp3(track_id: str, *, cache_dir: Path) -> Path:
    existing = library_path_for(track_id)
    if existing:
        return existing

    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / f"mixkit_{track_id}.mp3"
    if dest.is_file() and dest.stat().st_size > 10_000:
        return dest

    url = MIXKIT_MP3.format(id=track_id)
    response = requests.get(url, timeout=120)
    response.raise_for_status()
    if len(response.content) < 10_000:
        raise RuntimeError(f"Mixkit download too small for {track_id}")
    dest.write_bytes(response.content)
    logger.info("Downloaded Mixkit track %s (%d KB)", track_id, len(response.content) // 1024)
    return dest
