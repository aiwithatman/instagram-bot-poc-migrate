"""Build anime-related B-roll image sets from AniList official art."""

from __future__ import annotations

import logging

from src.content.anilist import fetch_anime_visual_set, series_from_text

logger = logging.getLogger(__name__)


def gather_anime_broll(
    *,
    search: str,
    preset: dict,
    hero_bytes: bytes | None = None,
    hero_label: str = "",
) -> tuple[list[bytes], str]:
    """Collect unique official images for Ken Burns reel segments."""
    images: list[bytes] = []
    seen: set[int] = set()
    labels: list[str] = []

    def _add_bytes(data: bytes | None, label: str) -> None:
        if not data:
            return
        key = hash(data)
        if key in seen:
            return
        seen.add(key)
        images.append(data)
        if label:
            labels.append(label)

    _add_bytes(hero_bytes, hero_label)

    character_name = ""
    anime_query = search or series_from_text(search) or ""
    if preset.get("hero"):
        kind, name = preset["hero"].split(":", 1)
        if kind == "character":
            character_name = name
        elif kind == "anime":
            anime_query = name

    if not anime_query:
        anime_query = search

    try:
        for art in fetch_anime_visual_set(
            anime_query,
            character_name=character_name,
            include_character=bool(character_name),
        ):
            _add_bytes(art.image_bytes, art.title)
    except Exception as exc:
        logger.warning("AniList visual set failed: %s", exc)

    label = " · ".join(labels[:3]) if labels else "AniList art"
    if len(labels) > 3:
        label += f" (+{len(labels) - 3} more)"
    return images, label
