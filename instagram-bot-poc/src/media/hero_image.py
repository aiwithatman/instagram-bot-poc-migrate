"""Hero images for templates — AniList → AniPub → stock fallback (CV-filtered)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from src.content.anilist import attribution, fetch_anime_art, fetch_character_art, series_from_text
from src.gemini_client import is_anime_art_gemini
from src.media.image_cv import is_anime_art as is_anime_art_cv
from src.media.image_reuse import (
    anilist_image_id,
    fetch_fresh_stock_image,
    load_used_image_ids,
)
from src.media.stock import stock_query_for_news
from src.util import download_bytes

logger = logging.getLogger(__name__)


_GEMINI_CONFIGURED = False

def _ensure_gemini():
    global _GEMINI_CONFIGURED
    if not _GEMINI_CONFIGURED:
        import os
        from dotenv import load_dotenv
        load_dotenv()
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if key:
            from src.gemini_client import configure as gemini_configure
            gemini_configure(key)
        _GEMINI_CONFIGURED = True

def _is_anime_art(img_bytes: bytes) -> bool:
    """Gemini Vision first, fallback to OpenCV heuristic."""
    _ensure_gemini()
    try:
        return is_anime_art_gemini(img_bytes)
    except Exception as exc:
        logger.debug("Gemini CV failed, falling back to OpenCV: %s", exc)
        return is_anime_art_cv(img_bytes)

ANIPUB_BASE = "https://www.anipub.xyz"
ANIPUB_TIMEOUT = 20

def _fetch_anipub_bytes(path: str) -> bytes | None:
    """Fetch image bytes from AniPub API (no API key needed)."""
    import requests
    try:
        resp = requests.get(f"{ANIPUB_BASE}{path}", timeout=ANIPUB_TIMEOUT, headers={
            "User-Agent": "AnimeNewsBot/1.0 (Instagram automation; +https://github.com/animebot)"
        })
        resp.raise_for_status()
        return resp.content
    except Exception as exc:
        logger.debug("AniPub fetch failed %s: %s", path, exc)
        return None

def fetch_anipub_hero(title: str, prefer_banner: bool = False) -> tuple[bytes | None, str, str]:
    """Fetch anime hero image from AniPub's TMDB-backed API (free, no key).

    Returns:
        (image_bytes, source_label, image_id)
    """
    from src.content.anilist import _clean_search
    series = series_from_text(title)
    search_name = (series or _clean_search(title)).lower().strip()
    if len(search_name) < 3:
        return None, "", ""
    import requests
    try:
        resp = requests.get(
            f"{ANIPUB_BASE}/api/search/{requests.utils.quote(search_name)}",
            headers={"User-Agent": "AnimeNewsBot/1.0 (Instagram automation; +https://github.com/animebot)"},
            timeout=ANIPUB_TIMEOUT,
        )
        if resp.status_code != 200:
            return None, "", ""
        results = resp.json()
        if not results or not isinstance(results, list):
            return None, "", ""

        best = results[0]
        image_url = best.get("Image", "")
        anipub_id = best.get("Id", "")
        name = best.get("Name", title)

        if not image_url or not image_url.startswith("http"):
            return None, "", ""

        img_bytes = download_bytes(image_url)
        if img_bytes:
            return img_bytes, f"anipub:{name}", f"anipub_{anipub_id}"
    except Exception as exc:
        logger.debug("AniPub search failed for %s: %s", title, exc)

    return None, "", ""


@dataclass(frozen=True)
class HeroImage:
    source: str  # local | anilist | anipub | pexels | pixabay | none
    label: str
    image_bytes: bytes
    attribution: str = ""
    image_id: str = ""


def fetch_hero_for_title(
    title: str,
    *,
    local_path: Path | None = None,
    pexels_api_key: str = "",
    pixabay_api_key: str = "",
    unsplash_access_key: str = "",
    prefer_banner: bool = False,
    start_index: int = 0,
) -> HeroImage | None:
    """Best hero image for a news/trending headline.

    Fallback chain: AniList → AniPub (free, no key) → stock (pexels/pixabay)
    """
    if local_path and local_path.exists():
        return HeroImage(
            source="local",
            label=local_path.name,
            image_bytes=local_path.read_bytes(),
            attribution="",
        )

    try:
        art = fetch_anime_art(title, prefer_banner=prefer_banner)
        if art:
            iid = anilist_image_id(art)
            used = load_used_image_ids()
            if iid in used:
                logger.info("AniList art for %s already used (%s) — falling through", art.title, iid)
            else:
                logger.info("Hero from AniList: %s (%s)", art.title, art.kind)
                return HeroImage(
                    source="anilist",
                    label=art.title,
                    image_bytes=art.image_bytes,
                    attribution=attribution(art),
                    image_id=iid,
                )
    except Exception as exc:
        logger.warning("AniList hero failed: %s", exc)

    img_bytes, src_label, img_id = fetch_anipub_hero(title, prefer_banner=prefer_banner)
    if img_bytes:
        logger.info("Hero from AniPub: %s", src_label)
        return HeroImage(
            source="anipub",
            label=src_label,
            image_bytes=img_bytes,
            image_id=img_id,
        )

    if not pexels_api_key and not pixabay_api_key and not unsplash_access_key:
        return None

    series = series_from_text(title)
    if series:
        query = f"{series} anime key art"
    else:
        query = stock_query_for_news(title)
        # If stock query is too vague, use a safe generic fallback
        if len(query.split()) < 4:
            query = "anime key art character illustration"
    max_cv_tries = 10
    for attempt in range(max_cv_tries):
        try:
            stock, image_id = fetch_fresh_stock_image(
                query,
                pexels_api_key=pexels_api_key,
                pixabay_api_key=pixabay_api_key,
                unsplash_access_key=unsplash_access_key,
                start_index=start_index + attempt,
            )
            if _is_anime_art(stock.image_bytes):
                logger.info("Hero from stock (%s): %s  (CV passed, attempt=%d)", stock.source, query, attempt)
                from src.media.stock import attribution_line

                return HeroImage(
                    source=stock.source,
                    label=query,
                    image_bytes=stock.image_bytes,
                    attribution=attribution_line(stock),
                    image_id=image_id,
                )
            else:
                logger.info("CV rejected stock #%d for '%s' — trying next", start_index + attempt, query)
        except Exception as exc:
            logger.warning("Stock hero attempt %d failed: %s", attempt, exc)
            continue

    # Lenient fallback: try 3 more with lower CV threshold (30 instead of 50)
    for attempt in range(3):
        try:
            stock, image_id = fetch_fresh_stock_image(
                query,
                pexels_api_key=pexels_api_key,
                pixabay_api_key=pixabay_api_key,
                unsplash_access_key=unsplash_access_key,
                start_index=start_index + max_cv_tries + attempt,
            )
            from src.media.image_cv import anime_score
            score = anime_score(stock.image_bytes)
            if score >= 45:
                logger.info("Hero from stock (LENIENT CV): %s (score=%.1f)", stock.source, score)
                from src.media.stock import attribution_line
                return HeroImage(
                    source=stock.source,
                    label=query,
                    image_bytes=stock.image_bytes,
                    attribution=attribution_line(stock),
                    image_id=image_id,
                )
        except Exception as exc:
            logger.warning("Lenient stock attempt %d failed: %s", attempt, exc)
            continue

    logger.warning("All %d stock attempts (including lenient) rejected for '%s'", max_cv_tries + 3, query)
    return None


_DEBATE_STOCK_QUERIES: dict[str, list[str]] = {
    "rock lee": [
        "rock lee naruto anime key art",
        "rock lee naruto anime poster",
    ],
    "gaara": [
        "gaara naruto anime key art",
        "gaara naruto anime poster",
    ],
}


def _fresh_character_or_stock(
    name: str,
    *,
    pexels_api_key: str,
    pixabay_api_key: str,
    unsplash_access_key: str = "",
    also_skip: set[str] | None = None,
) -> tuple[bytes | None, str, str]:
    """AniList character art if unused, else AniPub, else fresh stock photo."""
    used = load_used_image_ids() | (also_skip or set())
    key = name.lower().strip()

    try:
        art = fetch_character_art(name.title())
        if art:
            iid = anilist_image_id(art)
            if iid not in used:
                return art.image_bytes, f"anilist:{art.title}", iid
            logger.info("AniList art for %s already used — trying AniPub", name)
    except Exception as exc:
        logger.warning("Character art for %s failed: %s", name, exc)

    img_bytes, src_label, img_id = fetch_anipub_hero(name)
    if img_bytes:
        return img_bytes, src_label, img_id

    if not pexels_api_key and not pixabay_api_key and not unsplash_access_key:
        return None, "none", ""

    queries = _DEBATE_STOCK_QUERIES.get(key, [f"{name} anime key art", f"{name} anime poster"])
    for query in queries:
        for attempt in range(8):
            try:
                stock, iid = fetch_fresh_stock_image(
                    query,
                    pexels_api_key=pexels_api_key,
                    pixabay_api_key=pixabay_api_key,
                    unsplash_access_key=unsplash_access_key,
                    also_skip=also_skip,
                    start_index=attempt,
                )
                if _is_anime_art(stock.image_bytes):
                    return stock.image_bytes, f"{stock.source}:{stock.query}", iid
                logger.info("CV rejected stock #%d for '%s' — trying next", attempt, query)
            except Exception as exc:
                logger.warning("Stock for %s (%s) attempt %d failed: %s", name, query, attempt, exc)
                break  # stock exhausted for this query

    return None, "none", ""


def fetch_debate_heroes(
    left_name: str,
    right_name: str,
    *,
    pexels_api_key: str = "",
    pixabay_api_key: str = "",
    unsplash_access_key: str = "",
) -> tuple[bytes | None, bytes | None, str, str, list[str]]:
    """Character art from AniList for VS cards, with AniPub/stock fallback."""
    session_skip: set[str] = set()
    left_bytes, left_src, left_id = _fresh_character_or_stock(
        left_name,
        pexels_api_key=pexels_api_key,
        pixabay_api_key=pixabay_api_key,
        unsplash_access_key=unsplash_access_key,
        also_skip=session_skip,
    )
    if left_id:
        session_skip.add(left_id)
    right_bytes, right_src, right_id = _fresh_character_or_stock(
        right_name,
        pexels_api_key=pexels_api_key,
        pixabay_api_key=pixabay_api_key,
        unsplash_access_key=unsplash_access_key,
        also_skip=session_skip,
    )
    image_ids = list({i for i in (left_id, right_id) if i})
    return left_bytes, right_bytes, left_src, right_src, image_ids
