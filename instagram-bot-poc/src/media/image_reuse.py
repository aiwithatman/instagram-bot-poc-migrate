"""Track and avoid reusing the same source images across posts."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from src.util import data_path

from src.content.anilist import AnilistArt
from src.media.stock import StockImage, StockImageError, fetch_stock_image

logger = logging.getLogger(__name__)



def _used_images_path() -> Path:
    return data_path("images_used.jsonl")


def load_used_image_ids() -> set[str]:
    """Load the set of used image IDs from the JSONL log."""
    path = _used_images_path()
    if not path.exists():
        return set()
    used: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            iid = str(row.get("image_id", "")).strip()
            if iid:
                used.add(iid)
        except json.JSONDecodeError:
            continue
    return used


def sha256_image_id(image_bytes: bytes) -> str:
    """Generate a content-based image ID from SHA-256 hash.

    Args:
        image_bytes: Image data.

    Returns:
        Image ID string.
    """
    digest = hashlib.sha256(image_bytes).hexdigest()[:16]
    return f"sha256:{digest}"


def anilist_image_id(art: AnilistArt) -> str:
    """Generate a unique image ID for an AniList art object.

    Args:
        art: The AniList art.

    Returns:
        Image ID string.
    """
    return f"anilist:{art.kind}:{art.anilist_id}"


def stock_image_id(stock: StockImage) -> str:
    """Generate a unique image ID for a stock image.

    Args:
        stock: The stock image.

    Returns:
        Image ID string.
    """
    if stock.photo_id:
        return f"{stock.source}:{stock.photo_id}"
    return sha256_image_id(stock.image_bytes)


def count_prior_posts(batch_key: str) -> int:
    """How many times this batch_key was published — used to rotate stock indices."""
    from src.growth.analytics import load_post_history
    from src.growth.duplicate_check import canonical_batch_key

    n = 0
    for hist in load_post_history():
        extra = hist.get("extra") or {}
        key = canonical_batch_key(
            title=hist.get("title", ""),
            batch_key=str(extra.get("batch_key") or ""),
            post_type=hist.get("post_type", ""),
        )
        if key == batch_key:
            n += 1
    return n


def bootstrap_character_art_used(*names: str) -> None:
    """Mark AniList character IDs as used (e.g. after a prior debate post)."""
    from src.content.anilist import fetch_character_art

    used = load_used_image_ids()
    ids: list[str] = []
    for name in names:
        try:
            art = fetch_character_art(name)
            if art:
                iid = anilist_image_id(art)
                if iid not in used:
                    ids.append(iid)
        except Exception:
            continue
    if ids:
        record_used_images(ids, label="+".join(names), source="bootstrap")


def record_used_images(
    image_ids: list[str],
    *,
    label: str = "",
    batch_key: str = "",
    source: str = "",
) -> None:
    if not image_ids:
        return
    image_ids = list(set(image_ids))
    path = _used_images_path()
    now = datetime.now(timezone.utc).isoformat()
    with path.open("a", encoding="utf-8") as fh:
        for iid in image_ids:
            if not iid:
                continue
            row = {
                "image_id": iid,
                "label": label,
                "batch_key": batch_key,
                "source": source,
                "used_at": now,
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def fetch_fresh_stock_image(
    query: str,
    *,
    pexels_api_key: str = "",
    pixabay_api_key: str = "",
    unsplash_access_key: str = "",
    prefer: str = "pexels",
    max_tries: int = 15,
    start_index: int = 0,
    allow_reuse: bool = False,
    also_skip: set[str] | None = None,
) -> tuple[StockImage, str]:
    """Pick the first stock result whose ID has not been used before."""
    used = load_used_image_ids() | (also_skip or set())
    last_exc: Exception | None = None

    for index in range(start_index, start_index + max_tries):
        try:
            stock = fetch_stock_image(
                query,
                pexels_api_key=pexels_api_key,
                pixabay_api_key=pixabay_api_key,
                unsplash_access_key=unsplash_access_key,
                index=index,
                prefer=prefer,
            )
            iid = stock_image_id(stock)
            if allow_reuse or iid not in used:
                if iid in used:
                    logger.warning("Reusing stock image %s (pool exhausted)", iid)
                return stock, iid
        except (StockImageError, Exception) as exc:
            last_exc = exc
            continue

    if last_exc:
        raise StockImageError(f"No fresh stock for '{query}': {last_exc}")
    raise StockImageError(f"No fresh stock results for '{query}'")
